from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
TOOL_DIR = os.path.dirname(TESTS_DIR)
WRAPPER = os.path.join(TOOL_DIR, "friction-telemetry.sh")
RUN_SH = os.path.join(TESTS_DIR, "run.sh")
PY_SCRIPT = os.path.join(TOOL_DIR, "friction_telemetry.py")
ENV_LOG_NAME = "STS_TELEMETRY_LOG"
TEMP_PREFIX = "ft sp\u00e4ce "
SHEBANG = b"#!/bin/sh\n"
DEFAULT_TS = "2026-01-01T00:00:00Z"
SKILL_WITH_SPACE = "test ing skill"
SKILL_NON_ASCII = "t\u00e9sting"
STUB_PRINT_CDPATH = """printf 'CDPATH=%s\\n' "${CDPATH-unset}"
"""
STUB_PRINT_ALL_ARGS = """printf '%s\\n' "$@"
"""
STUB_EXEC_REAL_PYTHON = """exec "%s" "$@"
"""
RUN_SH_FILTER = "test_wrapper_is_regular_file_with_execute_bits"

CLAIM_OPTIONS: tuple[tuple[str, str], ...] = (
    ("--session-id", "sess-1"),
    ("--skill", "testing"),
    ("--polarity", "hurt"),
    ("--restriction", "mild"),
    ("--kind", "extra_turns"),
    ("--summary", "Extra turn before the test ran."),
)


def canonical_line(obj: dict) -> bytes:
    """Encode one object the way the tool writes a JSON Lines row."""
    text = json.dumps(
        obj, ensure_ascii=True, separators=(",", ":"), sort_keys=True
    )
    return text.encode("ascii") + b"\n"


def make_event(event_id: str, session_id: str, kind: str) -> dict:
    """Build a valid event object for an events file."""
    return {
        "schema_version": "1",
        "event_id": event_id,
        "session_id": session_id,
        "source": "hook",
        "ts": DEFAULT_TS,
        "harness": "claude",
        "kind": kind,
        "detail": "",
    }


def make_claim(claim_id: str, session_id: str, evidence: list[str]) -> dict:
    """Build a valid claim object for a claims file."""
    return {
        "schema_version": "1",
        "claim_id": claim_id,
        "session_id": session_id,
        "skill": "testing",
        "summary": "Extra turn before the test ran.",
        "polarity": "hurt",
        "restriction_level": "mild",
        "friction_kind": "extra_turns",
        "evidence_ids": list(evidence),
    }


def claim_args(out: str | None, extra: list[str] | None = None) -> list[str]:
    """Build a claim command line from the valid base options."""
    argv = ["claim"]
    if out is not None:
        argv += ["--out", out]
    for name, value in CLAIM_OPTIONS:
        argv += [name, value]
    argv += extra or []
    return argv


def summarize_args(events_path: str) -> list[str]:
    return ["summarize", "--events", events_path]


class WrapperTestCase(unittest.TestCase):
    """Base class: the wrapper is run by its absolute path, never via PATH.

    The tests import nothing from the tool modules. A missing wrapper or
    runner fails through an assertion on its existence, not an error.
    """

    def setUp(self) -> None:
        self._tmp_root = tempfile.mkdtemp(prefix=TEMP_PREFIX)

    def tearDown(self) -> None:
        shutil.rmtree(self._tmp_root, ignore_errors=True)

    def clean_env(self, **extra: str) -> dict[str, str]:
        env = dict(os.environ)
        env.pop(ENV_LOG_NAME, None)
        env.update(extra)
        return env

    def make_dir(self, *parts: str) -> str:
        path = os.path.join(self._tmp_root, *parts)
        os.makedirs(path, exist_ok=True)
        return path

    def write_python_stub(self, folder: str, body: str) -> str:
        """Write an executable POSIX sh named python3 into a new folder."""
        bin_dir = self.make_dir(folder)
        path = os.path.join(bin_dir, "python3")
        with open(path, "w", encoding="ascii") as handle:
            handle.write("#!/bin/sh\n" + body)
        os.chmod(path, 0o755)
        return bin_dir

    def out_path(self, name: str = "claims.jsonl") -> str:
        return os.path.join(self._tmp_root, name)

    def write_events(
        self, events: list[dict], name: str = "events.jsonl"
    ) -> str:
        path = os.path.join(self._tmp_root, name)
        with open(path, "wb") as handle:
            for obj in events:
                handle.write(canonical_line(obj))
        return path

    def write_claims(self, claims: list[dict]) -> str:
        path = os.path.join(self._tmp_root, "claims-in.jsonl")
        with open(path, "wb") as handle:
            for obj in claims:
                handle.write(canonical_line(obj))
        return path

    def require_file(self, path: str) -> None:
        self.assertTrue(os.path.isfile(path), f"{path} must exist")

    def run_wrapper(
        self,
        args: list[str],
        *,
        cwd: str | None = None,
        env: dict[str, str] | None = None,
        stdin=subprocess.DEVNULL,
        script: str = WRAPPER,
    ) -> subprocess.CompletedProcess:
        self.require_file(script)
        return subprocess.run(
            [script, *args],
            cwd=cwd or self._tmp_root,
            env=env if env is not None else self.clean_env(),
            stdin=stdin,
            capture_output=True,
            check=False,
        )

    def run_direct(
        self, args: list[str], cwd: str | None = None
    ) -> subprocess.CompletedProcess:
        self.require_file(PY_SCRIPT)
        return subprocess.run(
            ["python3", "-B", PY_SCRIPT, *args],
            cwd=cwd or self._tmp_root,
            env=self.clean_env(),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            check=False,
        )

    def assert_ascii_diagnostic(self, result) -> str:
        self.assertEqual(result.stdout, b"", "stdout must stay empty")
        err = result.stderr.decode("ascii")
        self.assertTrue(err, "stderr must name the problem")
        self.assertNotIn("Traceback", err)
        self.assertIn("friction-telemetry:", err)
        return err

    def assert_sessions_line(self, result) -> None:
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.decode("ascii").splitlines()
        self.assertIn("sessions: 1", lines)

    def one_event_file(self, name: str = "events.jsonl") -> str:
        event = make_event("e1", "sess-A", "gate_denied")
        return self.write_events([event], name)


class FileFactsTests(WrapperTestCase):
    def test_wrapper_is_regular_file_with_execute_bits(self) -> None:
        # Arrange
        self.require_file(WRAPPER)
        # Act
        mode = os.stat(WRAPPER).st_mode
        # Assert
        self.assertTrue(mode & stat.S_IXUSR, "owner execute bit must be set")
        self.assertTrue(os.access(WRAPPER, os.X_OK))

    def test_wrapper_begins_with_sh_shebang_line(self) -> None:
        # Arrange
        self.require_file(WRAPPER)
        # Act
        with open(WRAPPER, "rb") as handle:
            first = handle.readline()
        # Assert
        self.assertEqual(first, SHEBANG)

    def test_run_sh_is_regular_file_with_execute_bits(self) -> None:
        # Arrange
        self.require_file(RUN_SH)
        # Act
        mode = os.stat(RUN_SH).st_mode
        # Assert
        self.assertTrue(mode & stat.S_IXUSR, "owner execute bit must be set")
        self.assertTrue(os.access(RUN_SH, os.X_OK))

    def test_run_sh_begins_with_sh_shebang_line(self) -> None:
        # Arrange
        self.require_file(RUN_SH)
        # Act
        with open(RUN_SH, "rb") as handle:
            first = handle.readline()
        # Assert
        self.assertEqual(first, SHEBANG)

    def shellcheck_clean(self, path: str) -> None:
        self.require_file(path)
        tool = shutil.which("shellcheck")
        if tool is None:
            self.skipTest("shellcheck is not installed on this system")
        # Act
        result = subprocess.run(
            [tool, path],
            capture_output=True,
            check=False,
        )
        # Assert
        output = result.stdout + result.stderr
        text = output.decode("ascii", "replace")
        self.assertEqual(result.returncode, 0, text)
        self.assertEqual(output, b"")

    def test_wrapper_passes_shellcheck_with_no_output(self) -> None:
        self.shellcheck_clean(WRAPPER)

    def test_run_sh_passes_shellcheck_with_no_output(self) -> None:
        self.shellcheck_clean(RUN_SH)


class ForwardingTests(WrapperTestCase):
    def test_claim_with_out_writes_one_claim_line_and_exits_zero(self) -> None:
        # Arrange
        out = self.out_path()
        argv = claim_args(out, extra=["--evidence-id", "evt-1"])
        # Act
        result = self.run_wrapper(argv)
        # Assert
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(os.path.isfile(out), "the claim file must exist")
        with open(out, "rb") as handle:
            data = handle.read()
        self.assertEqual(data.count(b"\n"), 1, "exactly one claim line")
        self.assertEqual(json.loads(data)["skill"], "testing")

    def test_summarize_events_prints_sessions_line(self) -> None:
        # Arrange
        events = self.one_event_file()
        # Act
        result = self.run_wrapper(summarize_args(events))
        # Assert
        self.assert_sessions_line(result)

    def test_success_output_equals_direct_run_stdout_stderr_and_status(
        self,
    ) -> None:
        # Arrange
        events = self.one_event_file()
        args = summarize_args(events)
        # Act
        wrapped = self.run_wrapper(args)
        direct = self.run_direct(args)
        # Assert
        self.assertEqual(wrapped.returncode, 0, wrapped.stderr)
        self.assertEqual(wrapped.stdout, direct.stdout)
        self.assertEqual(wrapped.stderr, direct.stderr)
        self.assertEqual(wrapped.returncode, direct.returncode)

    def test_usage_error_output_equals_direct_run_stdout_stderr_and_status(
        self,
    ) -> None:
        # Arrange
        args = ["summarize", "--no-such-option"]
        # Act
        wrapped = self.run_wrapper(args)
        direct = self.run_direct(args)
        # Assert
        self.assertEqual(wrapped.returncode, 2, wrapped.stderr)
        self.assertEqual(wrapped.stdout, direct.stdout)
        self.assertEqual(wrapped.stderr, direct.stderr)
        self.assertEqual(wrapped.returncode, direct.returncode)


class ExitCodePassThroughTests(WrapperTestCase):
    def test_unknown_subcommand_exits_two_with_ascii_stderr_and_no_stdout(
        self,
    ) -> None:
        # Arrange
        args = ["no-such-command"]
        # Act
        result = self.run_wrapper(args)
        # Assert
        self.assertEqual(result.returncode, 2)
        err = self.assert_ascii_diagnostic(result)
        self.assertIn("friction-telemetry: error:", err)

    def test_missing_events_file_exits_two_with_no_stdout(self) -> None:
        # Arrange
        missing = os.path.join(self._tmp_root, "no-such-events.jsonl")
        # Act
        result = self.run_wrapper(summarize_args(missing))
        # Assert
        self.assertEqual(result.returncode, 2)
        self.assert_ascii_diagnostic(result)

    def test_verify_require_backed_unbacked_claim_exits_one(self) -> None:
        # Arrange
        events = self.one_event_file()
        claims = self.write_claims([make_claim("c1", "sess-A", [])])
        argv = [
            "verify",
            "--events",
            events,
            "--claims",
            claims,
            "--require-backed",
        ]
        # Act
        result = self.run_wrapper(argv)
        # Assert
        self.assertEqual(result.returncode, 1, result.stderr)


class ArgumentForwardingTests(WrapperTestCase):
    def test_claim_skill_with_spaces_reaches_python_intact(self) -> None:
        # Arrange
        out = self.out_path()
        argv = claim_args(out, extra=["--evidence-id", "evt-1"])
        argv[argv.index("--skill") + 1] = SKILL_WITH_SPACE
        # Act
        result = self.run_wrapper(argv)
        # Assert
        self.assertEqual(result.returncode, 0, result.stderr)
        with open(out, "rb") as handle:
            obj = json.loads(handle.read())
        self.assertEqual(obj["skill"], SKILL_WITH_SPACE)

    def test_claim_non_ascii_skill_rejected_same_as_direct_run(self) -> None:
        # Arrange
        out = self.out_path()
        argv = claim_args(out, extra=["--evidence-id", "evt-1"])
        argv[argv.index("--skill") + 1] = SKILL_NON_ASCII
        # Act
        wrapped = self.run_wrapper(argv)
        direct = self.run_direct(argv)
        # Assert
        self.assertEqual(wrapped.returncode, 2)
        err = self.assert_ascii_diagnostic(wrapped)
        self.assertIn("non-ASCII", err)
        self.assertEqual(wrapped.stderr, direct.stderr)
        self.assertFalse(os.path.exists(out), "no file may be created")

    def test_non_ascii_events_path_reaches_python_intact(self) -> None:
        # Arrange
        folder = self.make_dir("ev\u00e9nts folder")
        path = os.path.join(folder, "events.jsonl")
        with open(path, "wb") as handle:
            handle.write(
                canonical_line(make_event("e1", "sess-A", "gate_denied"))
            )
        # Act
        result = self.run_wrapper(summarize_args(path))
        # Assert
        self.assert_sessions_line(result)

    def test_empty_argument_forwarded_and_rejected_with_no_file(self) -> None:
        # Arrange
        out = self.out_path()
        argv = claim_args(out, extra=["--evidence-id", "evt-1"])
        argv[argv.index("--summary") + 1] = ""
        # Act
        result = self.run_wrapper(argv)
        # Assert
        self.assertEqual(result.returncode, 2)
        self.assert_ascii_diagnostic(result)
        self.assertFalse(os.path.exists(out), "no file may be created")


class LocationTests(WrapperTestCase):
    def test_runs_from_other_directory(self) -> None:
        # Arrange
        events = self.one_event_file()
        elsewhere = self.make_dir("elsewhere sp\u00e4ce")
        # Act
        result = self.run_wrapper(summarize_args(events), cwd=elsewhere)
        # Assert
        self.assert_sessions_line(result)

    def test_runs_from_subfolder_of_tool_directory(self) -> None:
        # Arrange
        events = self.one_event_file()
        # Act
        result = self.run_wrapper(summarize_args(events), cwd=TESTS_DIR)
        # Assert
        self.assert_sessions_line(result)

    def test_exported_cdpath_is_unset_before_wrapper_runs_python(
        self,
    ) -> None:
        # Arrange
        stub_dir = self.write_python_stub("stub cdpath", STUB_PRINT_CDPATH)
        env = self.clean_env(
            CDPATH=self.make_dir("cdpath decoy"),
            PATH=f"{stub_dir}:/usr/bin:/bin",
        )
        # Act
        result = self.run_wrapper(["summarize"], env=env)
        # Assert
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.splitlines()
        self.assertIn(b"CDPATH=unset", lines)

    def test_readlink_missing_falls_back_to_wrapper_dir(self) -> None:
        # Arrange
        real_dirname = shutil.which("dirname")
        if real_dirname is None:
            self.skipTest("dirname is not installed on this system")
        stub_dir = self.write_python_stub(
            "stub no readlink", STUB_PRINT_ALL_ARGS
        )
        os.symlink(real_dirname, os.path.join(stub_dir, "dirname"))
        env = self.clean_env(PATH=stub_dir)
        # Act
        result = self.run_wrapper(["summarize"], env=env)
        # Assert
        self.assertEqual(result.returncode, 0, result.stderr)
        printed = os.fsdecode(result.stdout).splitlines()
        scripts = [
            line
            for line in printed
            if os.path.basename(line) == "friction_telemetry.py"
        ]
        self.assertEqual(len(scripts), 1, f"no script path in {printed}")
        self.assertEqual(os.path.dirname(scripts[0]), TOOL_DIR)

    def test_reached_through_symlink_chain_in_other_folder(self) -> None:
        # Arrange
        events = self.one_event_file()
        other = self.make_dir("linkhome")
        first = os.path.join(other, "ft-first.sh")
        second = os.path.join(other, "ft-second.sh")
        os.symlink(WRAPPER, first)
        os.symlink(first, second)
        # Act
        result = self.run_wrapper(summarize_args(events), script=second)
        # Assert
        self.assert_sessions_line(result)


class StandardInputTests(WrapperTestCase):
    def test_standard_input_passes_through_to_summarize(self) -> None:
        # Arrange
        if not os.path.exists("/dev/stdin"):
            self.skipTest("/dev/stdin is not usable on this system")
        events = self.one_event_file()
        # Act
        with open(events, "rb") as handle:
            result = self.run_wrapper(
                ["summarize", "--events", "/dev/stdin"], stdin=handle
            )
        # Assert
        self.assert_sessions_line(result)


class RunnerTests(WrapperTestCase):
    def test_run_sh_forwards_help_to_unittest_discover(self) -> None:
        # Act
        result = self.run_wrapper(["-h"], script=RUN_SH)
        # Assert
        self.assertEqual(result.returncode, 0, result.stderr)
        text = (result.stdout + result.stderr).decode("ascii", "replace")
        self.assertIn("unittest discover", text)

    def test_run_sh_filtered_run_executes_one_named_test(self) -> None:
        # Arrange
        # Act
        result = self.run_wrapper(["-k", RUN_SH_FILTER], script=RUN_SH)
        # Assert
        self.assertEqual(result.returncode, 0, result.stderr)
        text = (result.stdout + result.stderr).decode("ascii", "replace")
        self.assertIn("Ran 1 test", text)

    def test_run_sh_reached_through_symlink_runs_the_suite(self) -> None:
        # Arrange
        other = self.make_dir("run link home")
        link = os.path.join(other, "ft-run.sh")
        os.symlink(RUN_SH, link)
        # Act
        result = self.run_wrapper(["-k", RUN_SH_FILTER], script=link)
        # Assert
        self.assertEqual(result.returncode, 0, result.stderr)
        text = (result.stdout + result.stderr).decode("ascii", "replace")
        self.assertIn("Ran 1 test", text)

    def test_run_sh_without_readlink_falls_back_to_its_own_dir(self) -> None:
        # Arrange
        real_dirname = shutil.which("dirname")
        if real_dirname is None:
            self.skipTest("dirname is not installed on this system")
        stub_dir = self.write_python_stub(
            "stub run no readlink", STUB_EXEC_REAL_PYTHON % sys.executable
        )
        os.symlink(real_dirname, os.path.join(stub_dir, "dirname"))
        env = self.clean_env(PATH=stub_dir)
        # Act
        result = self.run_wrapper(
            ["-k", RUN_SH_FILTER], env=env, script=RUN_SH
        )
        # Assert
        self.assertEqual(result.returncode, 0, result.stderr)
        text = (result.stdout + result.stderr).decode("ascii", "replace")
        self.assertIn("Ran 1 test", text)


if __name__ == "__main__":
    unittest.main()
