"""Tests that a timed-out run_tree call leaves no descendant process behind.

The /proc tests record the pid and start time (field 22 of /proc/<pid>/stat)
of every process they start. A recorded pid is signalled only after its start
time still matches, never by name, and never when it equals this process or
its parent. Cleanup SIGKILLs any recorded process that is still alive.
"""

from __future__ import annotations

import ctypes
import io
import json
import os
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from tools.eval_runner import adapters, judges, process_tree, scaffold
from tools.eval_runner.contracts import CaseSpec
from tools.eval_runner.scaffold import ScaffoldError, StagedWorkspace

REPO_ROOT = str(Path(__file__).resolve().parents[3])
PY = sys.executable
SH = shutil.which("sh") or "/bin/sh"
LIMIT = 30.0  # bound on every wait for an event: a pid record, a death, a join
LONG = 300  # how long test commands sleep; far longer than LIMIT

_PRELUDE = """\
import os, signal, subprocess, sys, time
DIR = @DIR@
LIMIT = @LIMIT@
LONG = @LONG@

def _start_time(pid):
    with open("/proc/%d/stat" % pid) as fh:
        data = fh.read()
    return data[data.rindex(")") + 2:].split()[19]

def record(name):
    tmp = os.path.join(DIR, name + ".tmp")
    with open(tmp, "w") as fh:
        fh.write("%d %s\\n" % (os.getpid(), _start_time(os.getpid())))
    os.rename(tmp, os.path.join(DIR, name + ".pid"))

def record_parent(name):
    tmp = os.path.join(DIR, name + ".ppid.tmp")
    with open(tmp, "w") as fh:
        fh.write("%d %s\\n" % (os.getppid(), _start_time(os.getppid())))
    os.rename(tmp, os.path.join(DIR, name + ".ppid"))

"""


def _lit(value):
    """Return value as a Python string literal safe for generated scripts."""
    return json.dumps(str(value))


def _text(value):
    """Return optional subprocess output as text."""
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    return value


def _proc_stat(pid):
    """Return (state, start_time) from /proc/<pid>/stat, or None if absent."""
    try:
        with open("/proc/%d/stat" % pid, encoding="ascii", errors="replace") as fh:
            data = fh.read()
    except OSError:
        return None
    fields = data[data.rindex(")") + 2 :].split()
    return fields[0], fields[19]


def _alive(pid, start):
    """True when pid exists with the recorded start time and is not a zombie."""
    stat = _proc_stat(pid)
    return stat is not None and stat[1] == start and stat[0] != "Z"


def _wait_dead(pid, start, timeout):
    """Poll until pid is dead or timeout seconds pass; return True when dead."""
    deadline = time.monotonic() + timeout
    while _alive(pid, start):
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.05)
    return True


def _wait_for_file(path, timeout):
    """Poll until path exists or timeout seconds pass."""
    deadline = time.monotonic() + timeout
    while not os.path.exists(path):
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.02)
    return True


def _read_pid_file(path):
    """Parse a 'pid start_time' record file."""
    with open(path, encoding="ascii") as fh:
        pid_text, start = fh.read().split()
    return int(pid_text), start


def _kill_recorded(tmp):
    """SIGKILL every recorded process in tmp that is still alive."""
    for name in sorted(os.listdir(tmp)):
        if not name.endswith(".pid"):
            continue
        try:
            pid, start = _read_pid_file(os.path.join(tmp, name))
        except (OSError, ValueError):
            continue
        if pid <= 1 or pid in (os.getpid(), os.getppid()):
            continue
        if _alive(pid, start):
            try:
                os.kill(pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass


def _reap_popen(proc):
    """Kill and collect a Popen object this test started."""
    if proc.poll() is None:
        proc.kill()
    proc.wait(timeout=LIMIT)


class _TreeCase(unittest.TestCase):
    """Shared helpers: temp dir with cleanup, script writing, record reading."""

    def new_tmp(self):
        tmp = tempfile.mkdtemp(prefix="tree \u00e9 ")
        self.addCleanup(shutil.rmtree, tmp, True)
        self.addCleanup(_kill_recorded, tmp)
        return tmp

    def script(self, tmp, name, body):
        path = os.path.join(tmp, name + ".py")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(
                _PRELUDE.replace("@DIR@", json.dumps(tmp))
                .replace("@LIMIT@", repr(LIMIT))
                .replace("@LONG@", str(LONG))
                + body
            )
        return path

    def fake_binary(self, tmp, name, script_path):
        """Write an executable shell wrapper that runs script_path with Python."""
        path = os.path.join(tmp, name)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(
                "#!/bin/sh\nexec %s %s \"$@\"\n"
                % (shlex.quote(PY), shlex.quote(script_path))
            )
        os.chmod(path, 0o755)
        return path

    def read_record(self, tmp, name, timeout=LIMIT):
        path = os.path.join(tmp, name + ".pid")
        self.assertTrue(
            _wait_for_file(path, timeout),
            "process %r never recorded its pid" % name,
        )
        return _read_pid_file(path)

    def assert_dead(self, record, label, timeout=LIMIT):
        pid, start = record
        self.assertTrue(
            _wait_dead(pid, start, timeout),
            "%s (pid %d) still alive %.1fs after the timeout" % (label, pid, timeout),
        )

    def assert_gated_timeouts(self, tmp, *expected):
        """Assert each gated supervisor got an expected timeout and a near deadline.

        Every supervisor started through gate_timeout must have been started with
        one of the expected timeouts. Each supervisor also writes how far its
        deadline was at its first stop check; the nearest one must not be later
        than the smallest expected timeout.
        """
        self.assertEqual(
            sorted(self.gated_timeouts), sorted(float(e) for e in expected)
        )
        windows = []
        for name in sorted(os.listdir(tmp)):
            if name.startswith("window-"):
                with open(os.path.join(tmp, name), encoding="ascii") as fh:
                    windows.append(float(fh.read()))
        self.assertTrue(windows, "no supervisor wrote a window file")
        self.assertLessEqual(min(windows), min(float(e) for e in expected))
        elapsed = time.monotonic() - self.gate_prepared_at
        self.assertLess(
            elapsed,
            LONG / 2,
            "the timed-out run_tree call did not end in time: %.1fs taken, "
            "limit %.1fs" % (elapsed, LONG / 2),
        )

    def gate_timeout(self, tmp, *names):
        """Let a 1 s timeout fire only after the named processes recorded pids.

        Writes a gate script into tmp and starts the supervisor through it. The
        gate postpones only the "timeout" stop reason while a named pid file is
        missing and LIMIT has not passed beyond the deadline. Any other stop
        reason, and a timeout at or after the real deadline, is returned as is.
        """
        gate = os.path.join(tmp, "gate.py")
        with open(gate, "w", encoding="utf-8") as fh:
            fh.write(
                "import sys\n"
                "sys.dont_write_bytecode = True\n"
                "sys.path.insert(0, %s)\n"
                "import os, time\n"
                "from tools.eval_runner import process_tree as pt\n"
                "DIR = %s\n"
                "LIMIT = %r\n"
                "NAMES = [%s]\n"
                "_real_stop_reason = pt.stop_reason\n"
                "_window_written = []\n"
                "def _gated_stop_reason(deadline, parent_pid):\n"
                "    if not _window_written:\n"
                "        _window_written.append(True)\n"
                "        with open(os.path.join(DIR, 'window-' + str(os.getpid())), 'w') as fh:\n"
                "            fh.write(repr(deadline - time.monotonic()))\n"
                "    reason = _real_stop_reason(deadline, parent_pid)\n"
                "    if reason == 'timeout' and time.monotonic() < deadline + LIMIT:\n"
                "        for name in NAMES:\n"
                "            if not os.path.exists(os.path.join(DIR, name + '.pid')):\n"
                "                return None\n"
                "    return reason\n"
                "pt.stop_reason = _gated_stop_reason\n"
                "sys.exit(pt.main(sys.argv[1:]))\n"
                % (_lit(REPO_ROOT), _lit(tmp), LIMIT, ", ".join(_lit(n) for n in names))
            )
        real_argv = process_tree.supervisor_argv
        self.gated_timeouts = []
        script = os.path.abspath(process_tree.__file__)

        def gated_argv(*args, **kwargs):
            argv = real_argv(*args, **kwargs)
            self.gated_timeouts.append(float(args[1]))
            argv[argv.index(script)] = gate
            return argv

        patcher = mock.patch.object(process_tree, "supervisor_argv", new=gated_argv)
        patcher.start()
        self.addCleanup(patcher.stop)
        # The caller's own limit is PARENT_SLACK past the timeout. Widen it so only
        # the supervisor's deadline check can end the call.
        slack = mock.patch.object(process_tree, "PARENT_SLACK", LONG * 2)
        slack.start()
        self.addCleanup(slack.stop)
        self.gate_prepared_at = time.monotonic()


@unittest.skipUnless(sys.platform.startswith("linux"), "needs Linux /proc")
class TimedOutCallLeavesNoDescendantTests(_TreeCase):
    """Timed-out subprocess calls must not leave any descendant running."""

    def test_01_timeout_kills_child_and_grandchild(self):
        # Arrange: command -> child -> grandchild that ignores SIGTERM
        tmp = self.new_tmp()
        grand = self.script(
            tmp,
            "grand",
            "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
            "record('grand')\n"
            "time.sleep(LONG)\n",
        )
        child = self.script(
            tmp,
            "child",
            "record('child')\n"
            "subprocess.Popen([%s, %s])\n"
            "time.sleep(LONG)\n" % (_lit(PY), _lit(grand)),
        )
        cmd = self.script(
            tmp,
            "cmd",
            "record('cmd')\n"
            "subprocess.Popen([%s, %s])\n"
            "time.sleep(LONG)\n" % (_lit(PY), _lit(child)),
        )
        expected_timeout = 1.0
        self.gate_timeout(tmp, "cmd", "child", "grand")
        # Act
        with self.assertRaises(subprocess.TimeoutExpired):
            process_tree.run_tree([PY, cmd], timeout=1.0)
        # Assert
        self.assert_gated_timeouts(tmp, expected_timeout)
        for name in ("cmd", "child", "grand"):
            self.assert_dead(self.read_record(tmp, name), name)

    def test_02_setsid_grandchild_with_devnull_output_is_killed(self):
        # Arrange: grandchild calls setsid and has stdout/stderr on DEVNULL
        tmp = self.new_tmp()
        grand = self.script(
            tmp,
            "grand",
            "os.setsid()\nrecord('grand')\ntime.sleep(LONG)\n",
        )
        cmd = self.script(
            tmp,
            "cmd",
            "record('cmd')\n"
            "subprocess.Popen([%s, %s], stdout=subprocess.DEVNULL, "
            "stderr=subprocess.DEVNULL)\n"
            "time.sleep(LONG)\n" % (_lit(PY), _lit(grand)),
        )
        expected_timeout = 1.0
        self.gate_timeout(tmp, "cmd", "grand")
        # Act
        with self.assertRaises(subprocess.TimeoutExpired):
            process_tree.run_tree([PY, cmd], timeout=1.0)
        # Assert
        self.assert_gated_timeouts(tmp, expected_timeout)
        for name in ("cmd", "grand"):
            self.assert_dead(self.read_record(tmp, name), name)

    def test_03_double_fork_daemon_without_pipe_is_killed(self):
        # Arrange: intermediate exits at once; the daemon holds no pipe
        tmp = self.new_tmp()
        cmd = self.script(
            tmp,
            "cmd",
            "record('cmd')\n"
            "pid = os.fork()\n"
            "if pid == 0:\n"
            "    if os.fork() == 0:\n"
            "        os.setsid()\n"
            "        devnull = os.open(os.devnull, os.O_RDWR)\n"
            "        for fd in (0, 1, 2):\n"
            "            os.dup2(devnull, fd)\n"
            "        record('daemon')\n"
            "        time.sleep(LONG)\n"
            "        os._exit(0)\n"
            "    os._exit(0)\n"
            "os.waitpid(pid, 0)\n"
            "time.sleep(LONG)\n",
        )
        expected_timeout = 1.0
        self.gate_timeout(tmp, "cmd", "daemon")
        # Act
        with self.assertRaises(subprocess.TimeoutExpired):
            process_tree.run_tree([PY, cmd], timeout=1.0)
        # Assert
        self.assert_gated_timeouts(tmp, expected_timeout)
        for name in ("cmd", "daemon"):
            self.assert_dead(self.read_record(tmp, name), name)

    def test_04_exit_zero_with_grandchild_holding_stdout_times_out(self):
        # Arrange: command exits 0 at once; grandchild holds stdout open
        tmp = self.new_tmp()
        grand = self.script(tmp, "grand", "record('grand')\ntime.sleep(LONG)\n")
        cmd = self.script(
            tmp,
            "cmd",
            "record('cmd')\nsubprocess.Popen([%s, %s])\n" % (_lit(PY), _lit(grand)),
        )
        expected_timeout = 1.0
        self.gate_timeout(tmp, "cmd", "grand")
        # Act
        with self.assertRaises(subprocess.TimeoutExpired):
            process_tree.run_tree([PY, cmd], timeout=1.0)
        # Assert
        self.assert_gated_timeouts(tmp, expected_timeout)
        self.assert_dead(self.read_record(tmp, "grand"), "grand")

    def test_05_judge_subprocess_timeout_kills_grandchild(self):
        # Arrange: judge command starts a grandchild and sleeps
        tmp = self.new_tmp()
        grand = self.script(tmp, "grand", "record('grand')\ntime.sleep(LONG)\n")
        cmd = self.script(
            tmp,
            "cmd",
            "record('cmd')\nsubprocess.Popen([%s, %s])\ntime.sleep(LONG)\n"
            % (_lit(PY), _lit(grand)),
        )
        binary = self.fake_binary(tmp, "claude", cmd)
        expected_timeout = 1.0
        self.gate_timeout(tmp, "cmd", "grand")
        # Act
        judge = judges.ClaudeCliJudge(timeout_seconds=1, binary_path=binary)
        vote = judge.vote("criteria", "subject")
        # Assert
        self.assert_gated_timeouts(tmp, expected_timeout)
        self.assertIn("timed out", vote.error)
        self.assert_dead(self.read_record(tmp, "grand"), "grand")

    def test_06_scaffold_timeout_kills_python_grandchild(self):
        # Arrange: bash scaffold starts a python grandchild and sleeps
        tmp = self.new_tmp()
        grand = self.script(tmp, "grand", "record('grand')\ntime.sleep(LONG)\n")
        case_dir = os.path.join(tmp, "case")
        repo_root = os.path.join(tmp, "repo")
        base_tmp = os.path.join(tmp, "base")
        host_home = os.path.join(tmp, "host_home")
        for path in (case_dir, repo_root, host_home):
            os.mkdir(path)
        with open(os.path.join(case_dir, "scaffold.sh"), "w", encoding="utf-8") as fh:
            fh.write(
                "#!/bin/bash\n%s %s &\nsleep %d\n"
                % (shlex.quote(PY), shlex.quote(grand), LONG)
            )
        case = CaseSpec(
            name="timeout-case",
            schema_version="1.1",
            case_dir=case_dir,
            scaffold_script="scaffold.sh",
            prompt="Run the task.",
            max_turns=3,
            allowed_tools=("Read", "Bash"),
            graders=(),
        )
        expected_timeout = 1.0
        self.gate_timeout(tmp, "grand")
        # Act
        with self.assertRaises(ScaffoldError):
            scaffold.stage_workspace(
                case,
                repo_root=Path(repo_root),
                base_tmp=Path(base_tmp),
                host_home=Path(host_home),
                timeout_seconds=1,
            )
        # Assert
        self.assert_gated_timeouts(tmp, expected_timeout)
        self.assert_dead(self.read_record(tmp, "grand"), "grand")

    def test_07_harness_timeout_returns_partial_output_and_kills_grandchild(self):
        # Arrange: harness command prints partial output, starts a grandchild
        tmp = self.new_tmp()
        home = os.path.join(tmp, "home")
        workspace = os.path.join(tmp, "ws")
        os.makedirs(os.path.join(home, "bin"))
        os.makedirs(workspace)
        staged = StagedWorkspace(
            run_root=Path(tmp),
            workspace_dir=Path(workspace),
            home_dir=Path(home),
            bin_dir=Path(home) / "bin",
        )
        grand = self.script(tmp, "grand", "record('grand')\ntime.sleep(LONG)\n")
        cmd = self.script(
            tmp,
            "cmd",
            "sys.stdout.write('partial-out')\n"
            "sys.stdout.flush()\n"
            "sys.stderr.write('partial-err')\n"
            "sys.stderr.flush()\n"
            "record('cmd')\n"
            "subprocess.Popen([%s, %s])\n"
            "time.sleep(LONG)\n" % (_lit(PY), _lit(grand)),
        )
        expected_timeout = 1.0
        self.gate_timeout(tmp, "cmd", "grand")
        # Act
        code, out, err, timed_out = adapters.run_harness_subprocess(
            "claude", [PY, cmd], staged, 1
        )
        # Assert
        self.assert_gated_timeouts(tmp, expected_timeout)
        self.assertEqual((code, timed_out), (-1, True))
        self.assertIn("partial-out", out)
        self.assertIn("partial-err", err)
        self.assert_dead(self.read_record(tmp, "grand"), "grand")

    def test_08_concurrent_timeout_does_not_disturb_other_run(self):
        # Arrange: thread A times out with a grandchild; thread B finishes
        tmp = self.new_tmp()
        grand = self.script(tmp, "a_grand", "record('a_grand')\ntime.sleep(LONG)\n")
        a_cmd = self.script(
            tmp,
            "a_cmd",
            "record('a_cmd')\nsubprocess.Popen([%s, %s])\ntime.sleep(LONG)\n"
            % (_lit(PY), _lit(grand)),
        )
        b_cmd = self.script(
            tmp,
            "b_cmd",
            "deadline = time.monotonic() + LIMIT\n"
            "while not os.path.exists(os.path.join(DIR, 'a_done')):\n"
            "    if time.monotonic() >= deadline:\n"
            "        break\n"
            "    time.sleep(0.05)\n"
            "print('ok')\nsys.exit(7)\n",
        )
        results = {}

        def run_a():
            try:
                process_tree.run_tree([PY, a_cmd], timeout=1.0)
            except BaseException as exc:  # recorded for the main thread
                results["a"] = exc
            finally:
                open(os.path.join(tmp, "a_done"), "w").close()

        def run_b():
            try:
                results["b"] = process_tree.run_tree([PY, b_cmd], timeout=120)
            except BaseException as exc:  # recorded for the main thread
                results["b"] = exc

        threads = [threading.Thread(target=run_a), threading.Thread(target=run_b)]
        expected_a_timeout = 1.0
        expected_b_timeout = 120.0
        self.gate_timeout(tmp, "a_cmd", "a_grand")
        # Act
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(LIMIT)
        # Assert
        self.assert_gated_timeouts(tmp, expected_a_timeout, expected_b_timeout)
        self.assertIsInstance(results.get("a"), subprocess.TimeoutExpired)
        self.assert_dead(self.read_record(tmp, "a_grand"), "a_grand")
        other = results.get("b")
        self.assertIsInstance(other, subprocess.CompletedProcess, repr(other))
        self.assertEqual(other.returncode, 7)
        self.assertEqual(other.stdout, "ok\n")

    def test_09_partial_output_is_on_timeout_exception(self):
        # Arrange: partial output printed before the timeout
        tmp = self.new_tmp()
        grand = self.script(tmp, "grand", "record('grand')\ntime.sleep(LONG)\n")
        partial = self.script(
            tmp,
            "partial",
            "sys.stdout.write('partial-out')\n"
            "sys.stdout.flush()\n"
            "sys.stderr.write('partial-err')\n"
            "sys.stderr.flush()\n"
            "record('partial')\n"
            "subprocess.Popen([%s, %s])\n"
            "time.sleep(LONG)\n" % (_lit(PY), _lit(grand)),
        )
        expected_timeout = 1.0
        self.gate_timeout(tmp, "partial", "grand")
        # Act
        with self.assertRaises(subprocess.TimeoutExpired) as ctx:
            process_tree.run_tree([PY, partial], timeout=1.0)
        # Assert
        self.assert_gated_timeouts(tmp, expected_timeout)
        self.assertIn("partial-out", _text(ctx.exception.stdout))
        self.assertIn("partial-err", _text(ctx.exception.stderr))
        self.assert_dead(self.read_record(tmp, "grand"), "grand")

    def test_10_without_subreaper_process_group_fallback_kills_tree(self):
        # Arrange: child and grandchild share the process group
        self.assertTrue(
            hasattr(process_tree, "subreaper_supported"),
            "process_tree has no subreaper_supported",
        )
        tmp = self.new_tmp()
        grand = self.script(
            tmp,
            "grand",
            "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
            "record('grand')\n"
            "time.sleep(LONG)\n",
        )
        child = self.script(
            tmp,
            "child",
            "record('child')\nsubprocess.Popen([%s, %s])\ntime.sleep(LONG)\n"
            % (_lit(PY), _lit(grand)),
        )
        cmd = self.script(
            tmp,
            "cmd",
            "record('cmd')\nsubprocess.Popen([%s, %s])\ntime.sleep(LONG)\n"
            % (_lit(PY), _lit(child)),
        )
        expected_timeout = 1.0
        self.gate_timeout(tmp, "cmd", "child", "grand")
        # Act
        with mock.patch.object(
            process_tree, "subreaper_supported", return_value=False
        ):
            with self.assertRaises(subprocess.TimeoutExpired):
                process_tree.run_tree([PY, cmd], timeout=1.0)
        # Assert
        self.assert_gated_timeouts(tmp, expected_timeout)
        for name in ("cmd", "child", "grand"):
            self.assert_dead(self.read_record(tmp, name), name)

    def test_13_supervisor_sigint_ends_tree_with_negative_returncode(self):
        # Arrange: command records its parent, starts a grandchild, sleeps
        tmp = self.new_tmp()
        grand = self.script(tmp, "grand", "record('grand')\ntime.sleep(LONG)\n")
        cmd = self.script(
            tmp,
            "cmd",
            "record('cmd')\nrecord_parent('parent')\n"
            "subprocess.Popen([%s, %s])\ntime.sleep(LONG)\n" % (_lit(PY), _lit(grand)),
        )
        previous = signal.signal(signal.SIGINT, signal.default_int_handler)
        self.addCleanup(signal.signal, signal.SIGINT, previous)
        state = {"self": False}

        def fire():
            """Timer thread: SIGINT the recorded supervisor, never self."""
            path = os.path.join(tmp, "parent.ppid")
            if not _wait_for_file(path, LIMIT):
                return
            if not _wait_for_file(os.path.join(tmp, "grand.pid"), LIMIT):
                return
            ppid, pstart = _read_pid_file(path)
            if ppid in (os.getpid(), os.getppid()):
                state["self"] = True
                return
            if _alive(ppid, pstart):
                os.kill(ppid, signal.SIGINT)

        timer = threading.Timer(0.5, fire)
        self.addCleanup(timer.join)
        # Act
        timer.start()
        timed_out = False
        try:
            result = process_tree.run_tree([PY, cmd], timeout=120)
        except subprocess.TimeoutExpired:
            timed_out = True
        timer.join(LIMIT)
        # Assert
        if state["self"]:
            self.fail("no supervisor process")
        self.assertFalse(timed_out, "run_tree raised TimeoutExpired instead of returning")
        self.assertLess(result.returncode, 0)
        self.assert_dead(self.read_record(tmp, "grand"), "grand")

    def test_14_killing_caller_process_kills_command(self):
        # Arrange: a separate python process runs run_tree on a long command
        tmp = self.new_tmp()
        cmd = self.script(tmp, "cmd", "record('cmd')\ntime.sleep(LONG)\n")
        helper_code = (
            "import sys; sys.path.insert(0, %s); "
            "from tools.eval_runner import process_tree; "
            "process_tree.run_tree([%s, %s], timeout=120)"
            % (_lit(REPO_ROOT), _lit(PY), _lit(cmd))
        )
        helper = subprocess.Popen(
            [PY, "-B", "-c", helper_code],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.addCleanup(_reap_popen, helper)
        # Act
        pid, start = self.read_record(tmp, "cmd")
        helper.kill()
        helper.wait(timeout=LIMIT)
        # Assert
        self.assert_dead((pid, start), "command")

    def test_15_normal_end_returns_status_and_output(self):
        # Arrange: command prints to both streams and exits 3
        tmp = self.new_tmp()
        cmd = self.script(
            tmp,
            "cmd",
            "print('out')\nprint('err', file=sys.stderr)\nsys.exit(3)\n",
        )
        # Act
        result = process_tree.run_tree([PY, cmd], timeout=120)
        # Assert
        self.assertEqual(result.returncode, 3)
        self.assertEqual(result.stdout, "out\n")
        self.assertEqual(result.stderr, "err\n")

    def test_16_detached_grandchild_survives_normal_end(self):
        # Arrange: detached grandchild with redirected output
        tmp = self.new_tmp()
        grand = self.script(tmp, "grand", "record('grand')\ntime.sleep(LONG)\n")
        cmd = self.script(
            tmp,
            "cmd",
            "record('cmd')\n"
            "subprocess.Popen([%s, %s], start_new_session=True, "
            "stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, "
            "stderr=subprocess.DEVNULL)\n" % (_lit(PY), _lit(grand)),
        )
        # Act
        result = process_tree.run_tree([PY, cmd], timeout=120)
        # Assert
        self.assertEqual(result.returncode, 0)
        pid, start = self.read_record(tmp, "grand")
        self.assertTrue(_alive(pid, start), "detached grandchild should still be alive")

    def test_17_self_sigkill_gives_returncode_minus_nine(self):
        # Arrange: command kills itself with SIGKILL
        tmp = self.new_tmp()
        cmd = self.script(tmp, "cmd", "os.kill(os.getpid(), signal.SIGKILL)\n")
        # Act
        result = process_tree.run_tree([PY, cmd], timeout=120)
        # Assert
        self.assertEqual(result.returncode, -9)

    def test_18_missing_binary_raises_file_not_found(self):
        # Arrange: absolute path to a binary that does not exist
        tmp = self.new_tmp()
        missing = os.path.join(tmp, "no-such-binary")
        # Act / Assert
        with self.assertRaises(FileNotFoundError):
            process_tree.run_tree([missing], timeout=120)

    def test_19_test_process_is_not_child_subreaper(self):
        # Arrange: run one command first
        process_tree.run_tree([PY, "-c", "pass"], timeout=120)
        # Act
        libc = ctypes.CDLL(None, use_errno=True)
        value = ctypes.c_int(-1)
        rc = libc.prctl(37, ctypes.byref(value), 0, 0, 0)  # PR_GET_CHILD_SUBREAPER
        # Assert
        self.assertEqual(rc, 0)
        self.assertEqual(value.value, 0)

    def test_20_env_without_lc_ctype_is_passed_through(self):
        # Arrange: explicit env with no LC_CTYPE; sh does not coerce locale
        env = {"PATH": os.environ.get("PATH", ""), "LANG": "C"}
        # Act
        result = process_tree.run_tree(
            [SH, "-c", 'printf "%s\\n" "${LC_CTYPE-absent}"'],
            env=env,
            timeout=120,
        )
        # Assert
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "absent\n")

    def test_21_sighup_ignored_in_caller_is_not_fatal(self):
        # Arrange: SIGHUP ignored in the test process, restored after
        previous = signal.signal(signal.SIGHUP, signal.SIG_IGN)
        self.addCleanup(signal.signal, signal.SIGHUP, previous)
        tmp = self.new_tmp()
        cmd = self.script(
            tmp,
            "cmd",
            "os.kill(os.getppid(), signal.SIGHUP)\nprint('done')\n",
        )
        # Act
        result = process_tree.run_tree([PY, cmd], timeout=120)
        # Assert
        self.assertEqual(result.returncode, 0)
        self.assertIn("done", result.stdout)

    def test_22_symlinked_command_runs_from_subfolder(self):
        # Arrange: command path is a symlink; cwd is a subfolder
        tmp = self.new_tmp()
        real = self.script(tmp, "real", "print(os.getcwd())\n")
        link = os.path.join(tmp, "link.py")
        os.symlink(real, link)
        sub = os.path.join(tmp, "sub folder")
        os.mkdir(sub)
        # Act
        result = process_tree.run_tree([PY, link], cwd=sub, timeout=120)
        # Assert
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            Path(result.stdout.strip()).resolve(), Path(sub).resolve()
        )

    def test_23_supervisor_sigint_alone_ends_setsid_grandchild(self):
        # Arrange: helper process runs run_tree; grandchild calls setsid, ignores SIGTERM
        tmp = self.new_tmp()
        grand = self.script(
            tmp,
            "grand",
            "os.setsid()\n"
            "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
            "record('grand')\n"
            "time.sleep(LONG)\n",
        )
        cmd = self.script(
            tmp,
            "cmd",
            "record('cmd')\n"
            "subprocess.Popen([%s, %s])\n"
            "time.sleep(LONG)\n" % (_lit(PY), _lit(grand)),
        )
        helper_code = (
            "import signal, sys; sys.path.insert(0, %s); "
            "signal.signal(signal.SIGINT, signal.default_int_handler); "
            "from tools.eval_runner import process_tree; "
            "process_tree.run_tree([%s, %s], timeout=120)"
            % (_lit(REPO_ROOT), _lit(PY), _lit(cmd))
        )
        helper = subprocess.Popen(
            [PY, "-B", "-c", helper_code],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        self.addCleanup(_reap_popen, helper)
        cmd_record = self.read_record(tmp, "cmd")
        grand_record = self.read_record(tmp, "grand")
        # Act: SIGINT goes to the helper only, never to the command tree
        helper.send_signal(signal.SIGINT)
        # Assert
        self.assert_dead(cmd_record, "command")
        self.assert_dead(grand_record, "setsid grandchild")

    def test_34_sigterm_ignoring_command_with_memory_leaves_no_process(self):
        # Arrange: the command ignores SIGTERM and holds 300 MB of touched memory,
        # so its exit after SIGKILL takes a while; its setsid grandchild has all
        # standard streams on DEVNULL and starts after the memory is touched
        tmp = self.new_tmp()
        grand = self.script(tmp, "grand", "record('grand')\ntime.sleep(LONG)\n")
        cmd = self.script(
            tmp,
            "cmd",
            "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
            "memory = bytearray(300 * 1024 * 1024)\n"
            "for offset in range(0, len(memory), 4096):\n"
            "    memory[offset] = 1\n"
            "record('cmd')\n"
            "devnull = subprocess.DEVNULL\n"
            "subprocess.Popen([%s, %s], start_new_session=True,\n"
            "                 stdin=devnull, stdout=devnull, stderr=devnull)\n"
            "time.sleep(LONG)\n" % (_lit(PY), _lit(grand)),
        )
        expected_timeout = 1.0
        self.gate_timeout(tmp, "cmd", "grand")
        # Act
        with self.assertRaises(subprocess.TimeoutExpired):
            process_tree.run_tree([PY, cmd], timeout=1.0)
        # Assert
        self.assert_gated_timeouts(tmp, expected_timeout)
        for name in ("cmd", "grand"):
            self.assert_dead(self.read_record(tmp, name), name)


class SeamHelperTests(unittest.TestCase):
    """Seam helpers that need no /proc access."""

    def test_11_signal_helpers_swallow_process_lookup_error(self):
        # Arrange: helpers must exist before they can be exercised
        self.assertTrue(hasattr(process_tree, "signal_group"), "signal_group missing")
        self.assertTrue(hasattr(process_tree, "kill_process"), "kill_process missing")
        # Act
        with mock.patch("os.killpg", side_effect=ProcessLookupError), mock.patch(
            "os.kill", side_effect=ProcessLookupError
        ):
            try:
                process_tree.signal_group(999999999, signal.SIGKILL)
                process_tree.kill_process(999999999, signal.SIGKILL)
            except ProcessLookupError as exc:
                self.fail("helper raised %r instead of returning" % (exc,))

    def test_12_sweep_children_returns_pids_still_left(self):
        # Arrange: sweep_children must exist before it can be exercised
        self.assertTrue(
            hasattr(process_tree, "sweep_children"), "sweep_children missing"
        )
        # Act
        left = process_tree.sweep_children(
            0.2,
            children=lambda: [999999999],
            kill=lambda pid, sig: None,
            reap=lambda pid: False,
        )
        # Assert
        self.assertEqual(left, [999999999])

    @unittest.skipUnless(hasattr(signal, "SIGCHLD"), "needs SIGCHLD")
    def test_24_ignored_sigchld_normal_end_returns_status_and_output(self):
        # Arrange: SIGCHLD ignored in the test process, restored after
        previous = signal.signal(signal.SIGCHLD, signal.SIG_IGN)
        self.addCleanup(signal.signal, signal.SIGCHLD, previous)
        # Act
        try:
            result = process_tree.run_tree([PY, "-c", "print('ok')"], timeout=120)
        except Exception as exc:
            self.fail("run_tree raised %r with SIGCHLD ignored" % (exc,))
        # Assert
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "ok\n")

    def test_25_survivors_reported_on_report_pipe_go_to_stderr(self):
        # Arrange: fake supervisor writes one survivor pid on the report pipe
        def fake_run(argv, **kwargs):
            fd = kwargs["pass_fds"][0]
            os.write(
                fd,
                b'{"started": true}\n'
                b'{"returncode": 0, "timed_out": false, "survivors": [999999999]}\n',
            )
            return subprocess.CompletedProcess(args=[], returncode=0, stdout="", stderr="")

        buf = io.StringIO()
        # Act
        with mock.patch.object(process_tree.subprocess, "run", side_effect=fake_run), mock.patch(
            "sys.stderr", buf
        ):
            process_tree.run_tree(["x"], timeout=1)
        # Assert
        self.assertIn("999999999", buf.getvalue())

    def test_26_huge_argv0_raises_oserror_quickly(self):
        # Arrange: argv[0] is 100000 bytes long
        huge = "x" * 100000
        start = time.monotonic()
        # Act
        try:
            process_tree.run_tree([huge], timeout=2)
        except subprocess.TimeoutExpired:
            self.fail("run_tree raised TimeoutExpired instead of OSError")
        except OSError:
            elapsed = time.monotonic() - start
            self.assertLess(elapsed, 20.0, "OSError took %.1fs" % elapsed)
        else:
            self.fail("run_tree returned instead of raising OSError")

    @unittest.skipUnless(hasattr(signal, "SIGCHLD"), "needs SIGCHLD")
    def test_27_ignored_sigchld_reaches_command_as_ignored(self):
        # Arrange: SIGCHLD ignored in the test process, restored after
        previous = signal.signal(signal.SIGCHLD, signal.SIG_IGN)
        self.addCleanup(signal.signal, signal.SIGCHLD, previous)
        code = (
            "import signal; "
            "print(int(signal.getsignal(signal.SIGCHLD) == signal.SIG_IGN))"
        )
        # Act
        try:
            result = process_tree.run_tree([PY, "-c", code], timeout=120)
        except Exception as exc:
            self.fail("run_tree raised %r with SIGCHLD ignored" % (exc,))
        # Assert
        self.assertEqual(result.stdout, "1\n")

    def test_28_no_signal_forwarded_after_worker_is_reaped(self):
        # Arrange: a helper process forks a worker that exits at once; the
        # patched waitpid raises SIGTERM right after it reaps the worker
        helper_code = (
            "import os, signal, sys; sys.path.insert(0, %s)\n"
            "from tools.eval_runner import process_tree\n"
            "real_waitpid = os.waitpid\n"
            "def waitpid(pid, options):\n"
            "    result = real_waitpid(pid, options)\n"
            "    if result[0] != 0:\n"
            "        signal.raise_signal(signal.SIGTERM)\n"
            "    return result\n"
            "os.waitpid = waitpid\n"
            "def fake_kill(pid, sig):\n"
            "    os.write(1, b'forwarded\\n')\n"
            "process_tree.kill_process = fake_kill\n"
            "worker = os.fork()\n"
            "if worker == 0:\n"
            "    os._exit(0)\n"
            "devnull = os.open(os.devnull, os.O_WRONLY)\n"
            "process_tree.run_front(devnull, worker, os.getppid())\n"
        ) % _lit(REPO_ROOT)
        # Act
        result = subprocess.run(
            [PY, "-B", "-c", helper_code],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=60,
        )
        # Assert
        self.assertNotIn("forwarded", result.stdout)
        self.assertEqual(result.returncode, 0)


@unittest.skipUnless(sys.platform.startswith("linux"), "needs Linux /proc")
class InputTextTests(_TreeCase):
    """run_tree passes input text to the command on standard input."""

    def test_29_input_text_reaches_command_in_full_and_ends(self):
        # Arrange: the command copies its standard input to standard output,
        # so reading to end of file is what makes it finish
        tmp = self.new_tmp()
        cmd = self.script(tmp, "cmd", "sys.stdout.write(sys.stdin.read())\n")
        payload = "".join("%07d\n" % i for i in range(40000))
        self.assertGreaterEqual(len(payload), 250 * 1024)
        # Act
        result = process_tree.run_tree([PY, cmd], timeout=120, input=payload)
        # Assert
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, payload)

    def test_30_timeout_with_input_read_leaves_no_process(self):
        # Arrange: the command reads all of its input, then starts a grandchild
        tmp = self.new_tmp()
        grand = self.script(tmp, "grand", "record('grand')\ntime.sleep(LONG)\n")
        cmd = self.script(
            tmp,
            "cmd",
            "record('cmd')\n"
            "data = sys.stdin.read()\n"
            "with open(os.path.join(DIR, 'got.txt'), 'w') as fh:\n"
            "    fh.write(str(len(data)))\n"
            "subprocess.Popen([%s, %s])\n"
            "time.sleep(LONG)\n" % (_lit(PY), _lit(grand)),
        )
        payload = "".join("%07d\n" % i for i in range(40000))
        self.assertGreaterEqual(len(payload), 250 * 1024)
        self.gate_timeout(tmp, "cmd", "grand")
        # Act
        with self.assertRaises(subprocess.TimeoutExpired):
            process_tree.run_tree([PY, cmd], timeout=1.0, input=payload)
        # Assert
        self.assert_gated_timeouts(tmp, 1.0)
        with open(os.path.join(tmp, "got.txt"), encoding="ascii") as fh:
            self.assertEqual(fh.read(), str(len(payload)))
        for name in ("cmd", "grand"):
            self.assert_dead(self.read_record(tmp, name), name)

    def test_31_timeout_with_input_never_read_leaves_no_process(self):
        # Arrange: the command never reads its input; the input is larger
        # than the pipe buffer, so the write cannot finish on its own
        tmp = self.new_tmp()
        grand = self.script(tmp, "grand", "record('grand')\ntime.sleep(LONG)\n")
        cmd = self.script(
            tmp,
            "cmd",
            "record('cmd')\nsubprocess.Popen([%s, %s])\ntime.sleep(LONG)\n"
            % (_lit(PY), _lit(grand)),
        )
        payload = "".join("%07d\n" % i for i in range(40000))
        self.assertGreaterEqual(len(payload), 250 * 1024)
        self.gate_timeout(tmp, "cmd", "grand")
        # Act
        with self.assertRaises(subprocess.TimeoutExpired):
            process_tree.run_tree([PY, cmd], timeout=1.0, input=payload)
        # Assert
        self.assert_gated_timeouts(tmp, 1.0)
        for name in ("cmd", "grand"):
            self.assert_dead(self.read_record(tmp, name), name)

    def test_32_exit_without_reading_large_input_is_not_an_error(self):
        # Arrange: the command exits at once, leaving its input unread
        tmp = self.new_tmp()
        cmd = self.script(tmp, "cmd", "print('done')\n")
        payload = "".join("%07d\n" % i for i in range(40000))
        self.assertGreaterEqual(len(payload), 250 * 1024)
        # Act
        result = process_tree.run_tree([PY, cmd], timeout=120, input=payload)
        # Assert
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "done\n")

    def test_33_agy_judge_oversized_prompt_returns_failed_vote(self):
        # Arrange: a fake agy binary; the prompt of about 200 KiB is one argument,
        # which exceeds the Linux per-argument limit
        tmp = self.new_tmp()
        binary = os.path.join(tmp, "agy")
        with open(binary, "w", encoding="utf-8") as fh:
            fh.write("#!/bin/sh\nexit 0\n")
        os.chmod(binary, 0o755)
        judge = judges.AgyCliJudge(binary_path=binary, host_home=Path(tmp))
        # Act
        vote = judge.vote("x" * (200 * 1024), "subject")
        # Assert: the error names the judge binary, not the Python interpreter
        self.assertFalse(vote.passed)
        self.assertIn("E2BIG", vote.error)
        self.assertIn(binary, vote.error)
        self.assertNotIn(PY, vote.error)


class LargeOutputTests(_TreeCase):
    """run_tree returns the whole output of a command that exits normally."""

    def test_35_large_output_on_success_is_returned_whole(self):
        # Arrange: more than 200000 bytes on both streams, exit 0
        tmp = self.new_tmp()
        big = self.script(
            tmp,
            "big",
            "sys.stdout.write('o' * 250000)\nsys.stderr.write('e' * 250000)\n",
        )
        # Act
        result = process_tree.run_tree([PY, big], timeout=120)
        # Assert
        self.assertEqual(result.returncode, 0)
        self.assertEqual(len(result.stdout), 250000)
        self.assertEqual(len(result.stderr), 250000)


if __name__ == "__main__":
    unittest.main()
