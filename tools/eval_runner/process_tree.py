"""Run a command and every process it starts; kill the whole tree on timeout.

This file is both the library (run_tree) and the supervisor program that
run_tree starts with the same interpreter. Standard library only.

The names main, stop_reason, supervisor_argv, subreaper_supported, kill_process,
signal_group, sweep_children and run_front are the interface the tests use.
"""

from __future__ import annotations

import argparse
import ctypes
import errno
import json
import os
import selectors
import signal
import subprocess
import sys
import time

PR_SET_CHILD_SUBREAPER = 36
POLL_INTERVAL = 0.05
CHUNK = 65536
PARENT_SLACK = 30.0

_received = 0
_forward_pid = None


def run_tree(
    cmd: list[str],
    *,
    timeout: float,
    cwd=None,
    env=None,
    stdin=subprocess.DEVNULL,
    input: str | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run cmd with captured text output; kill its whole tree at timeout.

    When input is not None, that text is the command's standard input and
    replaces stdin.
    """
    options = dict(
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        errors="replace",
        check=False,
    )
    if input is None:
        options["stdin"] = stdin
    else:
        options["input"] = input
    if os.name != "posix":
        return subprocess.run(cmd, timeout=timeout, **options)
    report_r, report_w = os.pipe()
    try:
        try:
            argv = supervisor_argv(cmd, timeout, env, report_w)
            try:
                completed = subprocess.run(
                    argv,
                    timeout=timeout + PARENT_SLACK,
                    pass_fds=(report_w,),
                    **options,
                )
            except OSError as exc:
                if exc.errno == errno.E2BIG:
                    raise OSError(errno.E2BIG, exc.strerror, cmd[0]) from exc
                raise
        finally:
            os.close(report_w)
        report = _read_all(report_r)
    finally:
        os.close(report_r)
    return _outcome(cmd, timeout, completed, report)


def subreaper_supported() -> bool:
    """True when the platform can make the supervisor a child subreaper."""
    return sys.platform.startswith("linux")


def supervisor_argv(cmd, timeout, env, report_fd: int) -> list[str]:
    """Build the argv that starts this file as the supervisor."""
    argv = [
        sys.executable,
        "-I",
        os.path.abspath(__file__),
        "--report-fd",
        str(report_fd),
        "--timeout",
        repr(float(timeout)),
        "--parent",
        str(os.getpid()),
    ]
    if not subreaper_supported():
        argv.append("--no-subreaper")
    source = os.environ if env is None else env
    if "LC_CTYPE" in source:
        argv.append("--lc-ctype=" + source["LC_CTYPE"])
    return argv + ["--", *cmd]


def _read_all(fd: int) -> bytes:
    """Read fd to end of file."""
    chunks = []
    while True:
        chunk = os.read(fd, CHUNK)
        if not chunk:
            return b"".join(chunks)
        chunks.append(chunk)


def _outcome(cmd, timeout, completed, report: bytes):
    """Turn the supervisor report into a result or the matching exception."""
    if not report:
        return completed
    records = [
        json.loads(line)
        for line in report.decode("utf-8", "replace").splitlines()
        if line.strip()
    ]
    result = next((r for r in records if "returncode" in r or "error" in r), None)
    if result is None:
        tail = (completed.stderr or "")[-300:]
        raise OSError(
            "process supervisor ended without a result (status %s): %s"
            % (completed.returncode, tail.strip())
        )
    if "error" in result:
        err = result["error"]
        raise OSError(err["errno"], err["strerror"], err["filename"])
    if "survivors" in result:
        sys.stderr.write(
            "process_tree: could not kill pids: %s\n"
            % ", ".join(str(pid) for pid in result["survivors"])
        )
    if result["timed_out"]:
        raise subprocess.TimeoutExpired(
            cmd, timeout, output=completed.stdout, stderr=completed.stderr
        )
    return subprocess.CompletedProcess(
        cmd, result["returncode"], completed.stdout, completed.stderr
    )


# ---------------------------------------------------------------- supervisor


def _parse_args(argv: list[str]) -> argparse.Namespace:
    """Split argv at the first '--' and parse the supervisor options."""
    split = argv.index("--")
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--report-fd", type=int, required=True)
    parser.add_argument("--timeout", type=float, required=True)
    parser.add_argument("--parent", type=int, required=True)
    parser.add_argument("--no-subreaper", action="store_true")
    parser.add_argument("--lc-ctype", default=None)
    args = parser.parse_args(argv[:split])
    args.command = argv[split + 1 :]
    return args


def _write_all(fd: int, data: bytes) -> None:
    """Write all of data to fd; ignore a closed or broken descriptor."""
    view = memoryview(data)
    while view:
        try:
            written = os.write(fd, view)
        except OSError:
            return
        view = view[written:]


def _write_report(fd: int, record: dict) -> None:
    """Append one JSON line to the report pipe."""
    _write_all(fd, (json.dumps(record) + "\n").encode("ascii"))


def _on_signal(signum, frame) -> None:
    """Record the signal; the supervisor loop acts on it."""
    global _received
    _received = signum


def _forward(signum, frame) -> None:
    """Pass a caller signal to the worker while the worker is unreaped."""
    if _forward_pid is not None:
        kill_process(_forward_pid, signum)


def _short(value):
    """Text of value cut to 1000 characters, or None."""
    return None if value is None else str(value)[:1000]


def _install_handlers() -> None:
    """Handle SIGINT, SIGTERM and SIGHUP unless the caller ignores them."""
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        if signal.getsignal(sig) is not signal.SIG_IGN:
            signal.signal(sig, _on_signal)


def _enable_subreaper() -> bool:
    """Make this process a child subreaper; False when that is not possible."""
    try:
        libc = ctypes.CDLL(None, use_errno=True)
        return libc.prctl(PR_SET_CHILD_SUBREAPER, 1, 0, 0, 0) == 0
    except (AttributeError, OSError):
        return False


def _child_env(lc_ctype):
    """Environment for the command: LC_CTYPE only as the caller set it."""
    env = dict(os.environ)
    if lc_ctype is not None:
        env["LC_CTYPE"] = lc_ctype
    else:
        env.pop("LC_CTYPE", None)
    return env


def _pump_once(sel, wait: float) -> None:
    """Copy one ready chunk per pipe to fd 1 or fd 2; close a pipe at EOF."""
    for key, _ in sel.select(wait):
        data = os.read(key.fd, CHUNK)
        if data:
            _write_all(key.data, data)
        else:
            sel.unregister(key.fileobj)
            key.fileobj.close()


def _wait_relay(sel, seconds: float) -> None:
    """Wait the full time while relaying output."""
    end = time.monotonic() + seconds
    while True:
        left = end - time.monotonic()
        if left <= 0:
            return
        if sel.get_map():
            _pump_once(sel, min(left, POLL_INTERVAL))
        else:
            time.sleep(min(left, POLL_INTERVAL))


def _drain(sel, seconds: float) -> None:
    """Relay output for at most seconds; stop early when both pipes end."""
    end = time.monotonic() + seconds
    while sel.get_map():
        left = end - time.monotonic()
        if left <= 0:
            return
        _pump_once(sel, min(left, POLL_INTERVAL))


def _collect_command(child) -> bool:
    """Reap the command without blocking; True when it has exited."""
    pid, status = os.waitpid(child.pid, os.WNOHANG)
    if pid == 0:
        return False
    child.returncode = os.waitstatus_to_exitcode(status)
    return True


def _reap_adopted(command_pid: int) -> None:
    """Reap finished adopted processes, leaving the command unreaped."""
    try:
        info = os.waitid(os.P_ALL, 0, os.WEXITED | os.WNOHANG | os.WNOWAIT)
    except ChildProcessError:
        return
    if info is None or info.si_pid == command_pid:
        return
    try:
        os.waitpid(info.si_pid, 0)
    except ChildProcessError:
        pass


def stop_reason(deadline: float, parent_pid: int):
    """Return why the loop must stop, or None to keep going."""
    if _received:
        return "signal"
    if os.getppid() != parent_pid:
        return "parent"
    if time.monotonic() >= deadline:
        return "timeout"
    return None


def _supervise(child, sel, deadline: float, parent_pid: int, subreaper: bool):
    """Relay output until the command ends or a stop condition holds."""
    while True:
        if sel.get_map():
            _pump_once(sel, POLL_INTERVAL)
        elif _collect_command(child):
            return "done"
        else:
            time.sleep(POLL_INTERVAL)
        if subreaper:
            _reap_adopted(child.pid)
        reason = stop_reason(deadline, parent_pid)
        if reason is not None:
            return reason


def signal_group(pgid: int, sig: int) -> None:
    """Send sig to a process group; ignore groups that are gone."""
    try:
        os.killpg(pgid, sig)
    except (ProcessLookupError, PermissionError):
        pass


def kill_process(pid: int, sig: int) -> None:
    """Send sig to one pid; ignore pids that are gone."""
    try:
        os.kill(pid, sig)
    except (ProcessLookupError, PermissionError):
        pass


def _direct_children() -> list[int]:
    """Pids whose parent is this process, read from /proc."""
    me = os.getpid()
    pids = []
    for name in os.listdir("/proc"):
        if not name.isdigit():
            continue
        try:
            with open("/proc/%s/stat" % name, encoding="ascii", errors="replace") as fh:
                data = fh.read()
            fields = data[data.rindex(")") + 2 :].split()
            if int(fields[1]) == me:
                pids.append(int(name))
        except (OSError, ValueError, IndexError):
            continue
    return pids


def _children_except(command_pid: int):
    """Return a lister of direct children that skips the command itself."""

    def children() -> list[int]:
        return [pid for pid in _direct_children() if pid != command_pid]

    return children


def _reap(pid: int) -> bool:
    """Collect pid if it has exited; True when collected or already gone."""
    try:
        done, _ = os.waitpid(pid, os.WNOHANG)
    except ChildProcessError:
        return True
    return done != 0


def sweep_children(
    timeout, *, children=_direct_children, kill=kill_process, reap=_reap
):
    """SIGKILL direct children until none remain or timeout passes."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        pids = children()
        if not pids:
            return []
        for pid in pids:
            kill(pid, signal.SIGKILL)
            reap(pid)
        time.sleep(0.02)
    return children()


def _wait_command_dead(child, sel, seconds: float) -> bool:
    """Poll until the killed command has exited, unreaped, relaying output meanwhile.

    A command that exits slowly after SIGKILL (for example while it frees a lot
    of memory) still parents its children until it is dead, so the sweep must
    not run before this returns True. Returns False when seconds pass first.
    """
    end = time.monotonic() + seconds
    while True:
        try:
            info = os.waitid(os.P_PID, child.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
        except ChildProcessError:
            return True
        if info is not None:
            return True
        left = end - time.monotonic()
        if left <= 0:
            return False
        _wait_relay(sel, min(left, POLL_INTERVAL))


def _collect_after_kill(child) -> None:
    """Block until the killed command is collected."""
    try:
        os.waitpid(child.pid, 0)
    except ChildProcessError:
        pass


def _kill_tree(child, sel, reason: str, subreaper: bool):
    """Kill the command's group and descendants; return the outcome triple."""
    sig = _received
    if reason == "signal":
        signal_group(child.pid, sig)
        _wait_relay(sel, 0.1)
        signal_group(child.pid, signal.SIGKILL)
        linger = 0.1
    else:
        signal_group(child.pid, signal.SIGTERM)
        _wait_relay(sel, 0.5)
        signal_group(child.pid, signal.SIGKILL)
        linger = 1.0
    survivors = []
    if subreaper:
        if not _wait_command_dead(child, sel, 5.0):
            survivors.append(child.pid)
        survivors += sweep_children(5.0, children=_children_except(child.pid))
    _drain(sel, linger)
    _collect_after_kill(child)
    if reason == "signal":
        return -sig, False, survivors
    if reason == "parent":
        return -9, False, survivors
    return -1, True, survivors


def _close_pipes(child) -> None:
    """Close whatever pipe objects are still open."""
    for pipe in (child.stdout, child.stderr):
        if pipe is not None and not pipe.closed:
            pipe.close()


def _ignore_sigchld() -> None:
    """Child-side hook: the command keeps SIGCHLD ignored, as the caller had it."""
    signal.signal(signal.SIGCHLD, signal.SIG_IGN)


def run_front(report_fd: int, worker: int, parent_pid: int) -> None:
    """Front supervisor: forward signals, wait for the worker, then exit."""
    global _forward_pid
    os.close(report_fd)
    _forward_pid = worker
    forwarded = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)
    for sig in forwarded:
        if signal.getsignal(sig) is not signal.SIG_IGN:
            signal.signal(sig, _forward)
    while True:
        saved = signal.pthread_sigmask(signal.SIG_BLOCK, forwarded)
        try:
            done, status = os.waitpid(worker, os.WNOHANG)
            if done:
                _forward_pid = None
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, saved)
        if done:
            os._exit(0 if os.waitstatus_to_exitcode(status) == 0 else 1)
        if os.getppid() != parent_pid:
            os._exit(1)
        time.sleep(POLL_INTERVAL)


def _worker(args, front: int, ignored_sigchld: bool) -> int:
    """Worker supervisor: run the command and report its outcome."""
    _write_report(args.report_fd, {"started": True})
    _install_handlers()
    subreaper = not args.no_subreaper and _enable_subreaper()
    start = time.monotonic()
    try:
        child = subprocess.Popen(
            args.command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=_child_env(args.lc_ctype),
            start_new_session=True,
            preexec_fn=_ignore_sigchld if ignored_sigchld else None,
        )
    except OSError as exc:
        _write_report(
            args.report_fd,
            {
                "error": {
                    "errno": exc.errno,
                    "strerror": _short(exc.strerror),
                    "filename": _short(exc.filename),
                }
            },
        )
        return 0
    sel = selectors.DefaultSelector()
    sel.register(child.stdout, selectors.EVENT_READ, 1)
    sel.register(child.stderr, selectors.EVENT_READ, 2)
    try:
        reason = _supervise(child, sel, start + args.timeout, front, subreaper)
        if reason == "done":
            returncode, timed_out, survivors = child.returncode, False, []
        else:
            returncode, timed_out, survivors = _kill_tree(
                child, sel, reason, subreaper
            )
        report = {"returncode": returncode, "timed_out": timed_out}
        if survivors:
            report["survivors"] = survivors
        _write_report(args.report_fd, report)
    finally:
        sel.close()
        _close_pipes(child)
    return 0


def main(argv: list[str]) -> int:
    """Supervisor entry point: fork the worker and act as its front."""
    ignored_sigchld = False
    if hasattr(signal, "SIGCHLD"):
        ignored_sigchld = signal.getsignal(signal.SIGCHLD) == signal.SIG_IGN
        signal.signal(signal.SIGCHLD, signal.SIG_DFL)
    args = _parse_args(argv)
    os.set_inheritable(args.report_fd, False)
    front = os.getpid()
    worker = os.fork()
    if worker != 0:
        run_front(args.report_fd, worker, args.parent)
    os.setpgrp()
    return _worker(args, front, ignored_sigchld)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
