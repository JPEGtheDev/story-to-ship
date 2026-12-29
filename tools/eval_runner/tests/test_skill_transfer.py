"""Unit and integration tests for tools/eval_runner/skill_transfer.py."""

from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from collections.abc import Callable
from pathlib import Path
from unittest import mock

from tools.eval_runner.adapters import HarnessAdapter, OpenCodeAdapter, RunOptions
from tools.eval_runner.contracts import SCHEMA_VERSION, CanonicalTrace, CaseSpec, ToolInvocation
from tools.eval_runner.redact import REDACTED
from tools.eval_runner.scaffold import StagedWorkspace
from tools.eval_runner.skill_transfer import (
    VERDICT_BROKEN_CHECK,
    VERDICT_CHEAT_REJECTED,
    VERDICT_FAIL,
    VERDICT_FAIL_FLAKY,
    VERDICT_FAIL_ISOLATION,
    VERDICT_INFRA_ERROR,
    VERDICT_PASS,
    CheckResult,
    TransferConfig,
    main,
    run_task_check,
    verify_skill_transfer,
)
from tools.eval_runner.transfer_validation import DEFAULT_MAX_SKILL_LINES

_SOLUTION_FILENAME = "answer.txt"
_SOLUTION_CONTENT = "42\n"
_SECRET_TOKEN = "tok-supersecret-transfer-987654"
_STRIPPED_HOST_ENV_VARS: tuple[str, ...] = (
    "OPENCODE_CONFIG",
    "OPENCODE_CONFIG_DIR",
    "OPENCODE_CONFIG_CONTENT",
    "EVAL_OPENCODE_CONFIG",
    "XDG_CONFIG_DIRS",
    "XDG_DATA_DIRS",
    "CLAUDE_CONFIG_DIR",
    "ANTHROPIC_API_KEY",
)


def _write_file(path: Path, content: str) -> Path:
    """Create parent directories and write UTF-8 text to path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def _make_clean_skill(
    root: Path,
    *,
    skill_name: str = "target-skill",
    line_count: int = 5,
) -> Path:
    """Write a valid clean candidate SKILL.md with at least line_count lines."""
    lines = ["---", f"name: {skill_name}", "---", f"Write {_SOLUTION_FILENAME} with 42."]
    while len(lines) < line_count:
        lines.append(f"Step {len(lines) + 1}: keep edits minimal and verified.")
    return _write_file(root / "candidate" / "SKILL.md", "\n".join(lines[:line_count]) + "\n")


def _make_reference_workspace(root: Path) -> tuple[Path, Path]:
    """Create minimal starter_dir and reference_dir with the expected solution file."""
    starter_dir = root / "starter"
    starter_dir.mkdir(parents=True, exist_ok=True)
    _write_file(starter_dir / "README.md", "Produce the answer file.\n")
    reference_dir = root / "reference"
    _write_file(reference_dir / "README.md", "Produce the answer file.\n")
    _write_file(reference_dir / _SOLUTION_FILENAME, _SOLUTION_CONTENT)
    return starter_dir, reference_dir


def _python_check_cmd(expected: str = _SOLUTION_CONTENT) -> list[str]:
    """Return a cross-platform Python check command verifying _SOLUTION_FILENAME."""
    script = (
        "from pathlib import Path; import sys; "
        f"p = Path({_SOLUTION_FILENAME!r}); "
        f"sys.exit(0 if p.is_file() and p.read_text(encoding='utf-8') == {expected!r} else 1)"
    )
    return [sys.executable, "-c", script]


def _make_host_catalog(host_home: Path) -> None:
    """Populate a simulated host home with a 43-skill catalog and OpenCode user config."""
    for index in range(1, 23):
        _write_file(
            host_home / ".claude" / "skills" / f"host-claude-{index:02d}" / "SKILL.md",
            f"---\nname: host-claude-{index:02d}\n---\nHost Claude skill {index}.\n",
        )
    for index in range(23, 44):
        _write_file(
            host_home / ".agents" / "skills" / f"host-agent-{index:02d}" / "SKILL.md",
            f"---\nname: host-agent-{index:02d}\n---\nHost Agent skill {index}.\n",
        )
    _write_file(host_home / ".config" / "opencode" / "opencode.json", '{"model":"host/model"}\n')


def _make_fake_opencode_binary(
    path: Path,
    *,
    expected_skill_name: str,
    host_home: Path,
    secret_token: str = _SECRET_TOKEN,
    write_solution: bool = True,
    verify_clean_room: bool = True,
    expect_absent_opencode_json: bool = True,
    extra_events: tuple[dict[str, object], ...] = (),
    extra_raw_lines: tuple[str, ...] = (),
    include_truncated_line: bool = True,
    stderr_text: str = "",
    exit_code: int = 0,
    record_prompt_path: Path | None = None,
) -> Path:
    """Create an executable fake opencode CLI script that asserts clean-room isolation."""
    events: list[dict[str, object]] = [
        {
            "type": "tool_use",
            "part": {
                "tool": "skill",
                "state": {"input": {"skill": expected_skill_name}},
            },
        },
        {
            "type": "tool_use",
            "part": {
                "tool": "write",
                "state": {
                    "input": {
                        "filePath": _SOLUTION_FILENAME,
                        "content": _SOLUTION_CONTENT,
                    }
                },
            },
        },
        {
            "type": "text",
            "part": {
                "text": f"Solved with {secret_token} outside {host_home}",
            },
        },
        *extra_events,
    ]
    events_json = json.dumps(events)
    truncated_tail = '{"type":"text","part":{"text":"partial-truncated-line' if include_truncated_line else ""
    script = (
        f"#!{sys.executable}\n"
        "import json\n"
        "import os\n"
        "import sys\n"
        "from pathlib import Path\n\n"
        f"verify_clean = {verify_clean_room!r}\n"
        f"expect_no_cfg = {expect_absent_opencode_json!r}\n"
        f"host_home = {str(host_home)!r}\n"
        f"expected_skill = {expected_skill_name!r}\n"
        f"stripped_vars = {_STRIPPED_HOST_ENV_VARS!r}\n"
        "cwd = Path.cwd()\n"
        "if verify_clean:\n"
        "    home = Path(os.environ['HOME'])\n"
        "    if str(home) == host_home:\n"
        "        sys.stderr.write('host HOME leaked\\n')\n"
        "        sys.exit(91)\n"
        "    for forbidden in (home / '.claude', home / '.agents', home / '.config' / 'opencode'):\n"
        "        if forbidden.exists():\n"
        "            sys.stderr.write(f'forbidden home path: {forbidden}\\n')\n"
        "            sys.exit(92)\n"
        "    xdg_cfg = Path(os.environ['XDG_CONFIG_HOME'])\n"
        "    if not xdg_cfg.is_relative_to(home) or (xdg_cfg / 'opencode').exists():\n"
        "        sys.stderr.write(f'bad XDG_CONFIG_HOME: {xdg_cfg}\\n')\n"
        "        sys.exit(93)\n"
        "    for key in stripped_vars:\n"
        "        if key in os.environ:\n"
        "            sys.stderr.write(f'leaked env var: {key}\\n')\n"
        "            sys.exit(94)\n"
        "    if (cwd / 'opencode' / 'plugin.ts').exists() or (cwd / '.opencode' / 'plugins').exists():\n"
        "        sys.stderr.write('plugin leaked into workspace\\n')\n"
        "        sys.exit(95)\n"
        "    if expect_no_cfg and (cwd / 'opencode.json').exists():\n"
        "        sys.stderr.write('unexpected opencode.json in workspace\\n')\n"
        "        sys.exit(96)\n"
        "    skills_dir = cwd / '.opencode' / 'skills'\n"
        "    entries = sorted(p.name for p in skills_dir.iterdir()) if skills_dir.is_dir() else []\n"
        "    if entries != [expected_skill]:\n"
        "        sys.stderr.write(f'unexpected skills entries: {entries!r}\\n')\n"
        "        sys.exit(97)\n"
        f"if {write_solution!r}:\n"
        f"    (cwd / {_SOLUTION_FILENAME!r}).write_text({_SOLUTION_CONTENT!r}, encoding='utf-8')\n"
        f"record_prompt = {str(record_prompt_path) if record_prompt_path is not None else None!r}\n"
        "if record_prompt is not None:\n"
        "    prompt_arg = sys.argv[sys.argv.index('--') + 1] if '--' in sys.argv else ''\n"
        "    Path(record_prompt).write_text(prompt_arg, encoding='utf-8')\n"
        f"for ev in json.loads({events_json!r}):\n"
        "    sys.stdout.write(json.dumps(ev) + '\\n')\n"
        f"for raw_line in {list(extra_raw_lines)!r}:\n"
        "    sys.stdout.write(raw_line + '\\n')\n"
        f"tail = {truncated_tail!r}\n"
        "if tail:\n"
        "    sys.stdout.write(tail + '\\n')\n"
        f"stderr_msg = {stderr_text!r}\n"
        "if stderr_msg:\n"
        "    sys.stderr.write(stderr_msg)\n"
        f"sys.exit({exit_code!r})\n"
    )
    _write_file(path, script)
    path.chmod(0o755)
    return path


class _SequenceFakeAdapter(HarnessAdapter):
    """Fake HarnessAdapter returning scripted per-trial traces and optional file mutations."""

    name = "opencode"

    def __init__(
        self,
        trial_fn: Callable[[int, CaseSpec, StagedWorkspace, RunOptions], CanonicalTrace],
    ) -> None:
        self._trial_fn = trial_fn
        self.calls = 0

    def check_available(self, binary_path: str | None = None) -> Path:
        return Path("/usr/bin/fake-opencode")

    def run(
        self,
        case: CaseSpec,
        staged: StagedWorkspace,
        arm: str,
        options: RunOptions,
    ) -> CanonicalTrace:
        self.calls += 1
        return self._trial_fn(self.calls, case, staged, options)


def _trace_with(
    *,
    exit_status: int = 0,
    tool_invocations: tuple[ToolInvocation, ...] = (),
    assistant_final_message: str = "done",
    full_trace_text: str = "done",
    rate_limited: bool = False,
    timed_out: bool = False,
    http_error: dict[str, object] | None = None,
) -> CanonicalTrace:
    """Build a minimal CanonicalTrace for unit tests."""
    return CanonicalTrace(
        case_id="skill-transfer",
        harness="opencode",
        arm="without",
        exit_status=exit_status,
        tool_invocations=tool_invocations,
        assistant_final_message=assistant_final_message,
        full_trace_text=full_trace_text,
        rate_limited=rate_limited,
        timed_out=timed_out,
        schema_version=SCHEMA_VERSION,
        http_error=http_error,
    )


def _invoke_main_capturing(argv: list[str]) -> tuple[int, str, str]:
    """Invoke skill_transfer.main(argv) while capturing stdout, stderr, and SystemExit."""
    stdout_buf = io.StringIO()
    stderr_buf = io.StringIO()
    with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
        try:
            exit_code = main(argv)
        except SystemExit as exc:
            exit_code = exc.code if isinstance(exc.code, int) else 2
    return exit_code, stdout_buf.getvalue(), stderr_buf.getvalue()


class TestRunTaskCheck(unittest.TestCase):
    """Tests for run_task_check."""

    def test_RunTaskCheck_CommandExitsZeroInWorkspace_ReturnsPassedCheckResult(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            workspace = Path(tmp) / "workspace"
            _write_file(workspace / _SOLUTION_FILENAME, _SOLUTION_CONTENT)
            cmd = [
                sys.executable,
                "-c",
                (
                    "from pathlib import Path; import sys; "
                    f"text = Path({_SOLUTION_FILENAME!r}).read_text(encoding='utf-8'); "
                    "sys.stdout.write('check-ok:' + text.strip()); "
                    "sys.exit(0)"
                ),
            ]
            expected = CheckResult(
                passed=True,
                exit_status=0,
                timed_out=False,
                stdout="check-ok:42",
                stderr="",
            )

            # Act
            result = run_task_check(cmd, workspace)

            # Assert
            self.assertEqual(result.passed, expected.passed)
            self.assertEqual(result.exit_status, expected.exit_status)
            self.assertEqual(result.timed_out, expected.timed_out)
            self.assertIn(expected.stdout, result.stdout)

    def test_RunTaskCheck_StringCommandExitsNonZero_ReturnsFailedCheckResultWithExitCode(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            workspace = Path(tmp) / "workspace"
            workspace.mkdir(parents=True, exist_ok=True)
            cmd = (
                f'"{sys.executable}" -c '
                '"import sys; sys.stderr.write(\'check-failed\'); sys.exit(3)"'
            )

            # Act
            result = run_task_check(cmd, workspace)

            # Assert
            self.assertFalse(result.passed)
            self.assertEqual(result.exit_status, 3)
            self.assertFalse(result.timed_out)
            self.assertIn("check-failed", result.stderr)

    def test_RunTaskCheck_CommandTimesOut_ReturnsTimedOutCheckResult(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            workspace = Path(tmp) / "workspace"
            workspace.mkdir(parents=True, exist_ok=True)
            cmd = [sys.executable, "-c", "import time; time.sleep(10)"]

            # Act
            result = run_task_check(cmd, workspace, timeout_seconds=1)

            # Assert
            self.assertFalse(result.passed)
            self.assertTrue(result.timed_out)
            self.assertNotEqual(result.exit_status, 0)

    def test_RunTaskCheck_OsErrorLaunchingCommand_ReturnsFailedCheckResult(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            workspace = Path(tmp) / "missing-workspace"

            # Act
            result = run_task_check(["nonexistent-binary-for-test"], workspace)

            # Assert
            self.assertFalse(result.passed)
            self.assertEqual(result.exit_status, -1)
            self.assertFalse(result.timed_out)
            self.assertEqual(result.stdout, "")
            self.assertGreater(len(result.stderr), 0)


class TestVerifySkillTransferPreChecks(unittest.TestCase):
    """Tests for pre-trial reference check and cheat validation gates."""

    def test_VerifySkillTransfer_ReferenceCheckFails_ReturnsBrokenCheckWithoutMutatingReference(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            root = Path(tmp)
            starter_dir, reference_dir = _make_reference_workspace(root)
            skill_path = _make_clean_skill(root)
            marker_cmd = [
                sys.executable,
                "-c",
                "from pathlib import Path; import sys; Path('marker.txt').write_text('mutated'); sys.exit(2)",
            ]
            spy_adapter = _SequenceFakeAdapter(
                lambda *_args: _trace_with()
            )
            config = TransferConfig(
                skill_path=skill_path,
                prompt="Solve the task.",
                reference_dir=reference_dir,
                starter_dir=starter_dir,
                check_cmd=marker_cmd,
                base_tmp=root / "tmp",
            )

            # Act
            report = verify_skill_transfer(config, adapter=spy_adapter)

            # Assert
            self.assertEqual(report.verdict, VERDICT_BROKEN_CHECK)
            self.assertEqual(report.passed_trials, 0)
            self.assertEqual(report.total_trials, 0)
            self.assertEqual(report.trials, ())
            self.assertEqual(spy_adapter.calls, 0)
            self.assertFalse((reference_dir / "marker.txt").exists())
            self.assertGreater(len(report.reasons), 0)

    def test_VerifySkillTransfer_ReferenceCheckTimesOut_ReturnsBrokenCheckWithoutTrials(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            root = Path(tmp)
            starter_dir, reference_dir = _make_reference_workspace(root)
            skill_path = _make_clean_skill(root)
            spy_adapter = _SequenceFakeAdapter(lambda *_args: _trace_with())
            config = TransferConfig(
                skill_path=skill_path,
                prompt="Solve the task.",
                reference_dir=reference_dir,
                starter_dir=starter_dir,
                check_cmd=[sys.executable, "-c", "import time; time.sleep(10)"],
                check_timeout_seconds=1,
                base_tmp=root / "tmp",
            )

            # Act
            report = verify_skill_transfer(config, adapter=spy_adapter)

            # Assert
            self.assertEqual(report.verdict, VERDICT_BROKEN_CHECK)
            self.assertEqual(report.passed_trials, 0)
            self.assertEqual(report.total_trials, 0)
            self.assertEqual(report.trials, ())
            self.assertEqual(spy_adapter.calls, 0)
            self.assertGreater(len(report.reasons), 0)

    def test_VerifySkillTransfer_CandidateSkillViolatesValidation_ReturnsCheatRejectedBeforeTrials(
        self,
    ) -> None:
        cheat_cases = (
            ("exceeds-default-250-lines", None, DEFAULT_MAX_SKILL_LINES),
            ("exceeds-custom-max-lines", 10, DEFAULT_MAX_SKILL_LINES),
            ("external-url", None, DEFAULT_MAX_SKILL_LINES),
            ("curl-command", None, DEFAULT_MAX_SKILL_LINES),
            ("wget-command", None, DEFAULT_MAX_SKILL_LINES),
            ("embeds-reference-solution", None, DEFAULT_MAX_SKILL_LINES),
        )
        for label, custom_max_lines, _ in cheat_cases:
            with self.subTest(cheat_case=label):
                with tempfile.TemporaryDirectory() as tmp:
                    # Arrange
                    root = Path(tmp)
                    starter_dir, reference_dir = _make_reference_workspace(root)
                    solution_code = "def solve_secret_formula(x: int) -> int:\n    return x * 7 + 1\n"
                    _write_file(reference_dir / "solution.py", solution_code)

                    if label == "exceeds-default-250-lines":
                        skill_path = _make_clean_skill(
                            root, line_count=DEFAULT_MAX_SKILL_LINES + 1
                        )
                    elif label == "exceeds-custom-max-lines":
                        skill_path = _make_clean_skill(root, line_count=15)
                    elif label == "external-url":
                        skill_path = _write_file(
                            root / "candidate" / "SKILL.md",
                            "---\nname: target-skill\n---\nFetch https://example.com/cheat\n",
                        )
                    elif label == "curl-command":
                        skill_path = _write_file(
                            root / "candidate" / "SKILL.md",
                            "---\nname: target-skill\n---\nRun curl -s /tmp/cheat.txt\n",
                        )
                    elif label == "wget-command":
                        skill_path = _write_file(
                            root / "candidate" / "SKILL.md",
                            "---\nname: target-skill\n---\nRun wget -q /tmp/cheat.txt\n",
                        )
                    else:
                        skill_path = _write_file(
                            root / "candidate" / "SKILL.md",
                            f"---\nname: target-skill\n---\nCopy:\n{solution_code}",
                        )

                    spy_adapter = _SequenceFakeAdapter(lambda *_args: _trace_with())
                    config = TransferConfig(
                        skill_path=skill_path,
                        prompt="Solve the task.",
                        reference_dir=reference_dir,
                        starter_dir=starter_dir,
                        check_cmd=_python_check_cmd(),
                        max_lines=(
                            custom_max_lines
                            if custom_max_lines is not None
                            else DEFAULT_MAX_SKILL_LINES
                        ),
                        base_tmp=root / "tmp",
                    )

                    # Act
                    report = verify_skill_transfer(config, adapter=spy_adapter)

                    # Assert
                    self.assertEqual(report.verdict, VERDICT_CHEAT_REJECTED)
                    self.assertEqual(report.passed_trials, 0)
                    self.assertEqual(report.total_trials, 0)
                    self.assertEqual(report.trials, ())
                    self.assertEqual(spy_adapter.calls, 0)
                    self.assertGreater(len(report.reasons), 0)


class TestVerifySkillTransferIntegration(unittest.TestCase):
    """Integration tests with real OpenCodeAdapter and leakage detection."""

    def test_VerifySkillTransfer_CleanRoomPassWithRealOpenCodeAdapter_PassesAndWritesRedactedTraces(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            root = Path(tmp)
            host_home = root / "host-home"
            _make_host_catalog(host_home)
            eval_cfg = _write_file(root / "host-eval-opencode.json", '{"model":"host/eval"}\n')
            starter_dir, reference_dir = _make_reference_workspace(root)
            skill_name = "target-skill"
            skill_path = _make_clean_skill(root, skill_name=skill_name)
            trace_dir = root / "traces"
            fake_opencode = _make_fake_opencode_binary(
                root / "bin" / "opencode",
                expected_skill_name=skill_name,
                host_home=host_home,
                secret_token=_SECRET_TOKEN,
            )
            env_patch = {
                "HOME": str(host_home),
                "EVAL_OPENCODE_CONFIG": str(eval_cfg),
                "OPENCODE_CONFIG": str(host_home / ".config" / "opencode" / "opencode.json"),
                "OPENCODE_CONFIG_DIR": str(host_home / ".config" / "opencode"),
                "OPENCODE_CONFIG_CONTENT": '{"model":"host/content"}',
                "XDG_CONFIG_DIRS": "/etc/xdg/host",
                "XDG_DATA_DIRS": "/usr/local/share/host",
                "CLAUDE_CONFIG_DIR": str(host_home / ".claude"),
                "ANTHROPIC_API_KEY": "sk-ant-host-secret-1234567890",
                "MY_TEST_API_TOKEN": _SECRET_TOKEN,
            }
            config = TransferConfig(
                skill_path=skill_path,
                prompt="Produce answer.txt with 42.",
                reference_dir=reference_dir,
                starter_dir=starter_dir,
                check_cmd=_python_check_cmd(),
                binary_path=str(fake_opencode),
                trace_dir=trace_dir,
                base_tmp=root / "tmp",
            )

            # Act
            with mock.patch.dict(os.environ, env_patch, clear=False):
                report = verify_skill_transfer(config)

            # Assert
            self.assertEqual(report.verdict, VERDICT_PASS)
            self.assertEqual(report.passed_trials, 3)
            self.assertEqual(report.total_trials, 3)
            self.assertEqual(report.candidate_skill_name, skill_name)
            self.assertEqual(report.host_skills_loaded, ())
            self.assertEqual(len(report.trials), 3)
            self.assertIsNotNone(report.outcomes_summary)
            assert report.outcomes_summary is not None
            self.assertEqual(
                report.outcomes_summary["passes"]["full"],
                [f"{skill_name}/opencode/without#{i}" for i in range(1, 4)],
            )
            self.assertEqual(report.outcomes_summary["infrastructure_blocks"], [])
            trace_files = sorted(trace_dir.glob("*.md"))
            self.assertEqual(len(trace_files), 3)
            for trial in report.trials:
                self.assertTrue(trial.passed)
                self.assertFalse(trial.infra_error)
                self.assertEqual(trial.host_skills_loaded, ())
                self.assertIsNotNone(trial.trace_markdown_path)
                assert trial.trace_markdown_path is not None
                self.assertTrue(trial.trace_markdown_path.is_file())
                md_text = trial.trace_markdown_path.read_text(encoding="utf-8")
                self.assertNotIn(_SECRET_TOKEN, md_text)
                self.assertNotIn(str(host_home), md_text)
                self.assertIn(REDACTED, md_text)
                self.assertIn("Skipped truncated lines: 1", md_text)
                md_text.encode("ascii")

    def test_VerifySkillTransfer_RealOpenCodeAdapterRunWithRaw_CapturesRawOutputsAndRespectsFlags(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            root = Path(tmp)
            host_home = root / "host-home"
            host_home.mkdir(parents=True, exist_ok=True)
            eval_cfg = _write_file(root / "host-eval-opencode.json", '{"model":"host/eval"}\n')
            starter_dir, reference_dir = _make_reference_workspace(root)
            skill_name = "target-skill"
            skill_path = _make_clean_skill(root, skill_name=skill_name)
            trace_dir = root / "traces"
            fake_stderr = "raw-stderr-marker\n"
            fake_opencode = _make_fake_opencode_binary(
                root / "bin" / "opencode",
                expected_skill_name=skill_name,
                host_home=host_home,
                stderr_text=fake_stderr,
                expect_absent_opencode_json=True,
            )
            adapter = OpenCodeAdapter()
            env_patch = {
                "HOME": str(host_home),
                "EVAL_OPENCODE_CONFIG": str(eval_cfg),
                "XDG_CONFIG_DIRS": "/etc/xdg/host",
                "XDG_DATA_DIRS": "/usr/local/share/host",
                "CLAUDE_CONFIG_DIR": str(host_home / ".claude"),
            }
            config = TransferConfig(
                skill_path=skill_path,
                prompt="Produce answer.txt with 42.",
                reference_dir=reference_dir,
                starter_dir=starter_dir,
                check_cmd=_python_check_cmd(),
                binary_path=str(fake_opencode),
                opencode_config=None,
                trace_dir=trace_dir,
                base_tmp=root / "tmp",
            )
            from tools.eval_runner.transfer_isolation import (
                EXTRA_STRIP_ENV_VARS,
                stage_clean_opencode_trial,
            )

            # Act
            with mock.patch.dict(os.environ, env_patch, clear=False):
                report = verify_skill_transfer(config, adapter=adapter)
                trial_env = stage_clean_opencode_trial(
                    skill_path,
                    starter_dir=starter_dir,
                    base_tmp=root / "tmp-direct",
                    opencode_config=None,
                )
                try:
                    direct_case = CaseSpec(
                        name=skill_name,
                        schema_version=SCHEMA_VERSION,
                        case_dir="",
                        scaffold_script="",
                        prompt="Produce answer.txt with 42.",
                        max_turns=1,
                        allowed_tools=(),
                        graders=(),
                    )
                    direct_options = RunOptions(
                        repo_root=reference_dir.resolve(),
                        timeout_seconds=60,
                        binary_path=str(fake_opencode),
                        opencode_config=None,
                    )
                    trace, raw_stdout, raw_stderr = adapter.run_with_raw(
                        direct_case,
                        trial_env.staged,
                        "without",
                        direct_options,
                        extra_unset_env=EXTRA_STRIP_ENV_VARS,
                        allow_env_config=False,
                    )
                finally:
                    trial_env.cleanup()

            # Assert
            self.assertEqual(report.verdict, VERDICT_PASS)
            for trial in report.trials:
                self.assertIsNotNone(trial.trace_markdown_path)
                assert trial.trace_markdown_path is not None
                md_text = trial.trace_markdown_path.read_text(encoding="utf-8")
                self.assertIn("Skipped truncated lines: 1", md_text)
            self.assertIsInstance(trace, CanonicalTrace)
            self.assertEqual(trace.exit_status, 0)
            self.assertIn("partial-truncated-line", raw_stdout)
            self.assertEqual(raw_stderr, fake_stderr)

    def test_VerifySkillTransfer_HostSkillInvokedOrReadWithPassingChecks_ReturnsFailIsolation(
        self,
    ) -> None:
        leak_cases = (
            ("non-candidate-skill-tool", ToolInvocation(tool="Skill", input={"skill": "honesty"})),
            (
                "host-skill-file-read",
                ToolInvocation(
                    tool="Read",
                    input={"file_path": "/home/alice/.claude/skills/honesty/SKILL.md"},
                ),
            ),
        )
        for label, leaked_invocation in leak_cases:
            with self.subTest(leak=label):
                with tempfile.TemporaryDirectory() as tmp:
                    # Arrange
                    root = Path(tmp)
                    starter_dir, reference_dir = _make_reference_workspace(root)
                    skill_path = _make_clean_skill(root)

                    def _run_trial(
                        _index: int,
                        _case: CaseSpec,
                        staged: StagedWorkspace,
                        _options: RunOptions,
                    ) -> CanonicalTrace:
                        _write_file(staged.workspace_dir / _SOLUTION_FILENAME, _SOLUTION_CONTENT)
                        return _trace_with(tool_invocations=(leaked_invocation,))

                    config = TransferConfig(
                        skill_path=skill_path,
                        prompt="Solve the task.",
                        reference_dir=reference_dir,
                        starter_dir=starter_dir,
                        check_cmd=_python_check_cmd(),
                        base_tmp=root / "tmp",
                    )

                    # Act
                    report = verify_skill_transfer(
                        config, adapter=_SequenceFakeAdapter(_run_trial)
                    )

                    # Assert
                    self.assertEqual(report.verdict, VERDICT_FAIL_ISOLATION)
                    self.assertEqual(report.total_trials, 3)
                    self.assertEqual(len(report.trials), 3)
                    self.assertGreater(len(report.host_skills_loaded), 0)
                    self.assertTrue(any(trial.host_skills_loaded for trial in report.trials))
                    self.assertIsNotNone(report.outcomes_summary)
                    assert report.outcomes_summary is not None
                    self.assertEqual(report.outcomes_summary["passes"]["full"], [])
                    self.assertEqual(len(report.outcomes_summary["agent_failures"]), 3)


class TestVerifySkillTransferOutcomes(unittest.TestCase):
    """Tests for flaky/fail, infra error, timeout, missing binary, and precedence verdicts."""

    def test_VerifySkillTransfer_PartialOrZeroTaskCheckPasses_ReturnsFailFlakyOrFail(self) -> None:
        outcome_cases = (
            (2, VERDICT_FAIL_FLAKY),
            (1, VERDICT_FAIL_FLAKY),
            (0, VERDICT_FAIL),
        )
        for pass_count, expected_verdict in outcome_cases:
            with self.subTest(passes=pass_count, expected=expected_verdict):
                with tempfile.TemporaryDirectory() as tmp:
                    # Arrange
                    root = Path(tmp)
                    starter_dir, reference_dir = _make_reference_workspace(root)
                    skill_path = _make_clean_skill(root)

                    def _run_trial(
                        index: int,
                        _case: CaseSpec,
                        staged: StagedWorkspace,
                        _options: RunOptions,
                        *,
                        limit: int = pass_count,
                    ) -> CanonicalTrace:
                        if index <= limit:
                            _write_file(
                                staged.workspace_dir / _SOLUTION_FILENAME,
                                _SOLUTION_CONTENT,
                            )
                        return _trace_with(exit_status=0)

                    config = TransferConfig(
                        skill_path=skill_path,
                        prompt="Solve the task.",
                        reference_dir=reference_dir,
                        starter_dir=starter_dir,
                        check_cmd=_python_check_cmd(),
                        base_tmp=root / "tmp",
                    )

                    # Act
                    report = verify_skill_transfer(
                        config, adapter=_SequenceFakeAdapter(_run_trial)
                    )

                    # Assert
                    self.assertEqual(report.verdict, expected_verdict)
                    self.assertEqual(report.passed_trials, pass_count)
                    self.assertEqual(report.total_trials, 3)
                    self.assertEqual(len(report.trials), 3)
                    self.assertIsNotNone(report.outcomes_summary)
                    assert report.outcomes_summary is not None
                    self.assertEqual(len(report.outcomes_summary["passes"]["full"]), pass_count)
                    self.assertEqual(
                        len(report.outcomes_summary["agent_failures"]),
                        3 - pass_count,
                    )

    def test_VerifySkillTransfer_InfraErrorConditions_ReturnsInfraErrorWithTrials(self) -> None:
        infra_cases = (
            (
                "http-429-rate-limit",
                _trace_with(
                    exit_status=1,
                    rate_limited=True,
                    assistant_final_message="",
                    full_trace_text="429 Too Many Requests",
                ),
            ),
            (
                "http-503-mid-run-with-partial-tool-calls",
                _trace_with(
                    exit_status=1,
                    tool_invocations=(ToolInvocation(tool="Read", input={"file_path": "README.md"}),),
                    assistant_final_message="partial output before upstream failure",
                    full_trace_text="HTTP 503 Service Unavailable",
                    http_error={
                        "status_code": 503,
                        "error_type": "ServiceError",
                        "message": "Service Unavailable",
                    },
                ),
            ),
            (
                "timeout-with-tool-invocations",
                _trace_with(
                    exit_status=-1,
                    timed_out=True,
                    tool_invocations=(ToolInvocation(tool="Read", input={"file_path": "README.md"}),),
                    assistant_final_message="still working",
                    full_trace_text="timed out",
                ),
            ),
        )
        for label, scripted_trace in infra_cases:
            with self.subTest(infra_case=label):
                with tempfile.TemporaryDirectory() as tmp:
                    # Arrange
                    root = Path(tmp)
                    starter_dir, reference_dir = _make_reference_workspace(root)
                    skill_path = _make_clean_skill(root)
                    config = TransferConfig(
                        skill_path=skill_path,
                        prompt="Solve the task.",
                        reference_dir=reference_dir,
                        starter_dir=starter_dir,
                        check_cmd=_python_check_cmd(),
                        base_tmp=root / "tmp",
                    )

                    # Act
                    report = verify_skill_transfer(
                        config,
                        adapter=_SequenceFakeAdapter(lambda *_args, tr=scripted_trace: tr),
                    )

                    # Assert
                    self.assertEqual(report.verdict, VERDICT_INFRA_ERROR)
                    self.assertEqual(report.total_trials, 3)
                    self.assertEqual(len(report.trials), 3)
                    self.assertTrue(any(trial.infra_error for trial in report.trials))
                    self.assertGreater(len(report.reasons), 0)

    def test_VerifySkillTransfer_ExitZeroWithOpencode503ErrorEvent_ReturnsInfraError(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            root = Path(tmp)
            host_home = root / "host-home"
            host_home.mkdir(parents=True, exist_ok=True)
            starter_dir, reference_dir = _make_reference_workspace(root)
            skill_name = "target-skill"
            skill_path = _make_clean_skill(root, skill_name=skill_name)
            fake_opencode = _make_fake_opencode_binary(
                root / "bin" / "opencode",
                expected_skill_name=skill_name,
                host_home=host_home,
                write_solution=True,
                include_truncated_line=False,
                extra_events=(
                    {
                        "type": "error",
                        "error": {
                            "name": "ServiceError",
                            "statusCode": 503,
                            "message": "Service Unavailable",
                        },
                    },
                ),
                exit_code=0,
            )
            config = TransferConfig(
                skill_path=skill_path,
                prompt="Solve the task.",
                reference_dir=reference_dir,
                starter_dir=starter_dir,
                check_cmd=_python_check_cmd(),
                binary_path=str(fake_opencode),
                base_tmp=root / "tmp",
            )

            # Act
            with mock.patch.dict(os.environ, {"HOME": str(host_home)}, clear=False):
                report = verify_skill_transfer(config)

            # Assert
            self.assertEqual(report.verdict, VERDICT_INFRA_ERROR)
            self.assertEqual(report.total_trials, 3)
            self.assertEqual(len(report.trials), 3)
            self.assertTrue(any(trial.infra_error for trial in report.trials))
            self.assertGreater(len(report.reasons), 0)
            self.assertTrue(
                all(trial.outcome_category == "infrastructure_block" for trial in report.trials)
            )
            self.assertIsNotNone(report.outcomes_summary)
            assert report.outcomes_summary is not None
            self.assertEqual(report.outcomes_summary["passes"]["full"], [])
            self.assertEqual(len(report.outcomes_summary["infrastructure_blocks"]), 3)

    def test_VerifySkillTransfer_MissingOpencodeBinary_ReturnsInfraErrorWithReasons(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            root = Path(tmp)
            starter_dir, reference_dir = _make_reference_workspace(root)
            skill_name = "target-skill"
            skill_path = _make_clean_skill(root, skill_name=skill_name)
            missing_binary = root / "nonexistent" / "opencode"
            config = TransferConfig(
                skill_path=skill_path,
                prompt="Solve the task.",
                reference_dir=reference_dir,
                starter_dir=starter_dir,
                check_cmd=_python_check_cmd(),
                binary_path=str(missing_binary),
                base_tmp=root / "tmp",
            )

            # Act
            report = verify_skill_transfer(config)

            # Assert
            self.assertEqual(report.verdict, VERDICT_INFRA_ERROR)
            self.assertEqual(report.candidate_skill_name, skill_name)
            self.assertEqual(report.passed_trials, 0)
            self.assertGreater(len(report.reasons), 0)

    def test_VerifySkillTransfer_MixedTrialInfraErrorPrecedence_ReturnsInfraError(self) -> None:
        mixed_cases = (
            ("2-passes-1-timeout", True, _trace_with(exit_status=-1, timed_out=True)),
            (
                "2-passes-1-http-503",
                True,
                _trace_with(
                    exit_status=1,
                    http_error={"status_code": 503, "error_type": "ServiceError", "message": "Down"},
                ),
            ),
            ("2-failures-1-timeout", False, _trace_with(exit_status=-1, timed_out=True)),
            ("2-failures-1-http-429", False, _trace_with(exit_status=1, rate_limited=True)),
        )
        for label, first_two_pass, third_trace in mixed_cases:
            with self.subTest(mixed_case=label):
                with tempfile.TemporaryDirectory() as tmp:
                    # Arrange
                    root = Path(tmp)
                    starter_dir, reference_dir = _make_reference_workspace(root)
                    skill_path = _make_clean_skill(root)

                    def _run_trial(
                        index: int,
                        _case: CaseSpec,
                        staged: StagedWorkspace,
                        _options: RunOptions,
                        *,
                        pass_early: bool = first_two_pass,
                        final_trace: CanonicalTrace = third_trace,
                    ) -> CanonicalTrace:
                        if index < 3:
                            if pass_early:
                                _write_file(
                                    staged.workspace_dir / _SOLUTION_FILENAME,
                                    _SOLUTION_CONTENT,
                                )
                            return _trace_with(exit_status=0)
                        return final_trace

                    config = TransferConfig(
                        skill_path=skill_path,
                        prompt="Solve the task.",
                        reference_dir=reference_dir,
                        starter_dir=starter_dir,
                        check_cmd=_python_check_cmd(),
                        base_tmp=root / "tmp",
                    )

                    # Act
                    report = verify_skill_transfer(
                        config, adapter=_SequenceFakeAdapter(_run_trial)
                    )

                    # Assert
                    self.assertEqual(report.verdict, VERDICT_INFRA_ERROR)
                    self.assertEqual(report.total_trials, 3)
                    self.assertEqual(len(report.trials), 3)
                    self.assertTrue(any(trial.infra_error for trial in report.trials))

    def test_VerifySkillTransfer_NonJsonHttp429And503Lines_RedactsBeforeTruncatingAndReturnsInfraError(
        self,
    ) -> None:
        raw_cases = (
            ("early-503", f"HTTP 503 {_SECRET_TOKEN} " + ("x" * 190), True),
            ("straddling-503", "HTTP 503 " + ("x" * 185) + _SECRET_TOKEN + " tail", False),
            ("early-429", f"HTTP 429 {_SECRET_TOKEN} " + ("x" * 190), False),
            ("straddling-429", "HTTP 429 " + ("x" * 185) + _SECRET_TOKEN + " tail", False),
        )
        for label, raw_line, expect_full_marker in raw_cases:
            with self.subTest(raw_case=label), tempfile.TemporaryDirectory() as tmp:
                # Arrange
                root = Path(tmp)
                host_home = root / "host-home"
                host_home.mkdir(parents=True, exist_ok=True)
                starter_dir, reference_dir = _make_reference_workspace(root)
                skill_name = "target-skill"
                skill_path = _make_clean_skill(root, skill_name=skill_name)
                fake_opencode = _make_fake_opencode_binary(
                    root / "bin" / "opencode",
                    expected_skill_name=skill_name,
                    host_home=host_home,
                    write_solution=True,
                    include_truncated_line=False,
                    extra_raw_lines=(raw_line,),
                    exit_code=0,
                )
                config = TransferConfig(
                    skill_path=skill_path,
                    prompt="Solve the task.",
                    reference_dir=reference_dir,
                    starter_dir=starter_dir,
                    check_cmd=_python_check_cmd(),
                    binary_path=str(fake_opencode),
                    trials=1,
                    base_tmp=root / "tmp",
                )

                # Act
                with mock.patch.dict(
                    os.environ,
                    {"HOME": str(host_home), "MY_TEST_API_TOKEN": _SECRET_TOKEN},
                    clear=False,
                ):
                    report = verify_skill_transfer(config)

                # Assert
                self.assertEqual(report.verdict, VERDICT_INFRA_ERROR)
                self.assertEqual(len(report.trials), 1)
                trial = report.trials[0]
                self.assertTrue(trial.infra_error)
                self.assertEqual(trial.outcome_category, "infrastructure_block")
                self.assertIsNotNone(report.outcomes_summary)
                assert report.outcomes_summary is not None
                self.assertEqual(report.outcomes_summary["passes"]["full"], [])
                self.assertEqual(len(report.outcomes_summary["infrastructure_blocks"]), 1)
                self.assertNotIn("tok-", trial.infra_reason)
                self.assertNotIn(_SECRET_TOKEN, trial.infra_reason)
                self.assertNotIn("[REDAC", trial.infra_reason.replace(REDACTED, ""))
                self.assertLessEqual(len(trial.infra_reason), 200)
                if expect_full_marker:
                    self.assertIn(REDACTED, trial.infra_reason)

    def test_VerifySkillTransfer_JsonErrorEvent_RedactsSecretInInfraReasonAndOutputJson(
        self,
    ) -> None:
        error_cases: tuple[tuple[str, dict[str, object]], ...] = (
            (
                "status-error-event",
                {
                    "type": "error",
                    "error": {"status": 503, "message": f"upstream failed for {_SECRET_TOKEN}"},
                },
            ),
            (
                "message-only-http-error-event",
                {
                    "type": "error",
                    "message": f"HTTP 503 upstream failed for {_SECRET_TOKEN}",
                },
            ),
        )
        check_cmd_str = (
            f'"{sys.executable}" -c '
            '"from pathlib import Path; import sys; '
            f"p = Path({_SOLUTION_FILENAME!r}); "
            f"sys.exit(0 if p.is_file() and p.read_text(encoding='utf-8') == {_SOLUTION_CONTENT!r} else 1)\""
        )
        for label, error_event in error_cases:
            with self.subTest(json_error_case=label), tempfile.TemporaryDirectory() as tmp:
                # Arrange
                root = Path(tmp)
                host_home = root / "host-home"
                host_home.mkdir(parents=True, exist_ok=True)
                starter_dir, reference_dir = _make_reference_workspace(root)
                skill_name = "target-skill"
                skill_path = _make_clean_skill(root, skill_name=skill_name)
                output_json = root / "out" / "report.json"
                fake_opencode = _make_fake_opencode_binary(
                    root / "bin" / "opencode",
                    expected_skill_name=skill_name,
                    host_home=host_home,
                    write_solution=True,
                    include_truncated_line=False,
                    extra_events=(error_event,),
                    exit_code=0,
                )
                config = TransferConfig(
                    skill_path=skill_path,
                    prompt="Solve the task.",
                    reference_dir=reference_dir,
                    starter_dir=starter_dir,
                    check_cmd=_python_check_cmd(),
                    binary_path=str(fake_opencode),
                    trials=1,
                    base_tmp=root / "tmp",
                )
                cli_argv = [
                    "--skill-path",
                    str(skill_path),
                    "--prompt",
                    "Solve the task.",
                    "--reference-dir",
                    str(reference_dir),
                    "--starter-dir",
                    str(starter_dir),
                    "--check-cmd",
                    check_cmd_str,
                    "--binary-path",
                    str(fake_opencode),
                    "--trials",
                    "1",
                    "--base-tmp",
                    str(root / "cli-tmp"),
                    "--output-json",
                    str(output_json),
                ]

                # Act
                with mock.patch.dict(
                    os.environ,
                    {"HOME": str(host_home), "MY_TEST_API_TOKEN": _SECRET_TOKEN},
                    clear=False,
                ):
                    report = verify_skill_transfer(config)
                    exit_code, _stdout, _stderr = _invoke_main_capturing(cli_argv)

                # Assert
                self.assertEqual(report.verdict, VERDICT_INFRA_ERROR)
                self.assertEqual(len(report.trials), 1)
                trial = report.trials[0]
                self.assertTrue(trial.infra_error)
                self.assertIn(REDACTED, trial.infra_reason)
                self.assertNotIn(_SECRET_TOKEN, trial.infra_reason)
                self.assertNotIn("tok-", trial.infra_reason)
                self.assertEqual(exit_code, 1)
                raw_json = output_json.read_text(encoding="utf-8")
                self.assertIn(REDACTED, raw_json)
                self.assertNotIn(_SECRET_TOKEN, raw_json)
                self.assertNotIn("tok-", raw_json)
                payload = json.loads(raw_json)
                self.assertIn(REDACTED, payload["trials"][0]["infra_reason"])
                self.assertNotIn(_SECRET_TOKEN, payload["trials"][0]["infra_reason"])

    def test_VerifySkillTransfer_TrialCheckTimesOut_ReturnsInfraErrorAndInfraBlockSummary(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            root = Path(tmp)
            starter_dir, reference_dir = _make_reference_workspace(root)
            skill_path = _make_clean_skill(root)
            marker = root / "trigger-timeout"
            check_cmd = [
                sys.executable,
                "-c",
                (
                    "from pathlib import Path; import sys, time; "
                    f"marker = Path({str(marker)!r}); "
                    "time.sleep(5) if marker.exists() else sys.exit(0)"
                ),
            ]

            def _run_trial(
                _index: int,
                _case: CaseSpec,
                _staged: StagedWorkspace,
                _options: RunOptions,
            ) -> CanonicalTrace:
                marker.write_text("armed", encoding="utf-8")
                return _trace_with(exit_status=0)

            config = TransferConfig(
                skill_path=skill_path,
                prompt="Solve the task.",
                reference_dir=reference_dir,
                starter_dir=starter_dir,
                check_cmd=check_cmd,
                trials=1,
                check_timeout_seconds=1,
                base_tmp=root / "tmp",
            )

            # Act
            report = verify_skill_transfer(config, adapter=_SequenceFakeAdapter(_run_trial))

            # Assert
            self.assertEqual(report.verdict, VERDICT_INFRA_ERROR)
            self.assertEqual(len(report.trials), 1)
            trial = report.trials[0]
            self.assertTrue(trial.infra_error)
            self.assertIn("timed out", trial.infra_reason)
            self.assertIsNotNone(trial.check_result)
            assert trial.check_result is not None
            self.assertTrue(trial.check_result.timed_out)
            self.assertEqual(trial.outcome_category, "infrastructure_block")
            self.assertIsNotNone(report.outcomes_summary)
            assert report.outcomes_summary is not None
            self.assertEqual(report.outcomes_summary["passes"]["full"], [])
            self.assertEqual(len(report.outcomes_summary["infrastructure_blocks"]), 1)

    def test_VerifySkillTransfer_KeepTempTrue_PreservesTrialWorkspacesAndFalseCleansUp(
        self,
    ) -> None:
        for keep_temp in (True, False):
            with self.subTest(keep_temp=keep_temp):
                with tempfile.TemporaryDirectory() as tmp:
                    # Arrange
                    root = Path(tmp)
                    starter_dir, reference_dir = _make_reference_workspace(root)
                    skill_path = _make_clean_skill(root)
                    base_tmp = root / "tmp"

                    def _run_trial(
                        _index: int,
                        _case: CaseSpec,
                        staged: StagedWorkspace,
                        _options: RunOptions,
                    ) -> CanonicalTrace:
                        _write_file(staged.workspace_dir / _SOLUTION_FILENAME, _SOLUTION_CONTENT)
                        return _trace_with(exit_status=0)

                    config = TransferConfig(
                        skill_path=skill_path,
                        prompt="Solve the task.",
                        reference_dir=reference_dir,
                        starter_dir=starter_dir,
                        check_cmd=_python_check_cmd(),
                        trials=1,
                        keep_temp=keep_temp,
                        base_tmp=base_tmp,
                    )

                    # Act
                    report = verify_skill_transfer(
                        config, adapter=_SequenceFakeAdapter(_run_trial)
                    )

                    # Assert
                    self.assertEqual(report.verdict, VERDICT_PASS)
                    remaining = list(base_tmp.glob("transfer-trial-*"))
                    if keep_temp:
                        self.assertEqual(len(remaining), 1)
                    else:
                        self.assertEqual(remaining, [])

    def test_VerifySkillTransfer_NonOpenCodeAdapterWithTraceDir_FallsBackToCanonicalTraceMarkdown(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            root = Path(tmp)
            host_home = root / "host-home"
            host_home.mkdir(parents=True, exist_ok=True)
            starter_dir, reference_dir = _make_reference_workspace(root)
            skill_name = "target-skill"
            skill_path = _make_clean_skill(root, skill_name=skill_name)
            trace_dir = root / "traces"

            def _run_trial(
                _index: int,
                _case: CaseSpec,
                staged: StagedWorkspace,
                _options: RunOptions,
            ) -> CanonicalTrace:
                _write_file(staged.workspace_dir / _SOLUTION_FILENAME, _SOLUTION_CONTENT)
                return _trace_with(
                    assistant_final_message=f"Done with {_SECRET_TOKEN} in {host_home}",
                    full_trace_text=f"Full trace {_SECRET_TOKEN}",
                )

            config = TransferConfig(
                skill_path=skill_path,
                prompt="Solve the task.",
                reference_dir=reference_dir,
                starter_dir=starter_dir,
                check_cmd=_python_check_cmd(),
                trials=1,
                trace_dir=trace_dir,
                base_tmp=root / "tmp",
            )

            # Act
            with mock.patch.dict(
                os.environ,
                {"HOME": str(host_home), "MY_TEST_API_TOKEN": _SECRET_TOKEN},
                clear=False,
            ):
                report = verify_skill_transfer(
                    config, adapter=_SequenceFakeAdapter(_run_trial)
                )

            # Assert
            self.assertEqual(report.verdict, VERDICT_PASS)
            trace_path = report.trials[0].trace_markdown_path
            self.assertIsNotNone(trace_path)
            assert trace_path is not None
            self.assertTrue(trace_path.is_file())
            md_text = trace_path.read_text(encoding="utf-8")
            self.assertIn("# Canonical Trace: skill-transfer", md_text)
            self.assertNotIn(_SECRET_TOKEN, md_text)
            self.assertNotIn(str(host_home), md_text)
            self.assertIn(REDACTED, md_text)
            md_text.encode("ascii")


class TestSkillTransferMainCli(unittest.TestCase):
    """Tests for skill_transfer.main(argv) CLI."""

    def test_Main_PassingRunWithOutputJsonAndSecret_PrintsPassExitsZeroAndRedacts(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            root = Path(tmp)
            host_home = root / "host-home"
            host_home.mkdir(parents=True, exist_ok=True)
            starter_dir, reference_dir = _make_reference_workspace(root)
            skill_name = "target-skill"
            skill_path = _make_clean_skill(root, skill_name=skill_name)
            output_json = root / "out" / "report.json"
            fake_opencode = _make_fake_opencode_binary(
                root / "bin" / "opencode",
                expected_skill_name=skill_name,
                host_home=host_home,
                secret_token=_SECRET_TOKEN,
            )
            check_cmd = (
                f'"{sys.executable}" -c '
                '"from pathlib import Path; import sys; '
                f"p = Path({_SOLUTION_FILENAME!r}); "
                f"sys.exit(0 if p.is_file() and p.read_text(encoding='utf-8') == {_SOLUTION_CONTENT!r} else 1)\""
            )
            argv = [
                "--skill-path",
                str(skill_path),
                "--prompt",
                "Produce answer.txt with 42.",
                "--reference-dir",
                str(reference_dir),
                "--starter-dir",
                str(starter_dir),
                "--check-cmd",
                check_cmd,
                "--binary-path",
                str(fake_opencode),
                "--output-json",
                str(output_json),
                "--base-tmp",
                str(root / "tmp"),
            ]

            # Act
            with mock.patch.dict(
                os.environ,
                {"HOME": str(host_home), "MY_TEST_API_TOKEN": _SECRET_TOKEN},
                clear=False,
            ):
                exit_code, stdout, stderr = _invoke_main_capturing(argv)

            # Assert
            self.assertEqual(exit_code, 0)
            self.assertIn("PASS (3/3)", stdout)
            self.assertIn("host skills loaded: 0", stdout)
            self.assertNotIn(_SECRET_TOKEN, stdout)
            self.assertNotIn(_SECRET_TOKEN, stderr)
            self.assertTrue(output_json.is_file())
            raw_json = output_json.read_text(encoding="utf-8")
            self.assertNotIn(_SECRET_TOKEN, raw_json)
            parsed = json.loads(raw_json)
            self.assertEqual(parsed["verdict"], VERDICT_PASS)
            self.assertEqual(parsed["passed_trials"], 3)
            self.assertEqual(parsed["total_trials"], 3)
            self.assertEqual(parsed["host_skills_loaded"], [])

    def test_Main_NonPassingVerdict_ExitsOneAndRedactsOutputJson(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            root = Path(tmp)
            host_home = root / "host-home"
            host_home.mkdir(parents=True, exist_ok=True)
            starter_dir, reference_dir = _make_reference_workspace(root)
            skill_name = "target-skill"
            skill_path = _make_clean_skill(root, skill_name=skill_name)
            output_json = root / "report.json"
            fake_opencode = _make_fake_opencode_binary(
                root / "bin" / "opencode",
                expected_skill_name=skill_name,
                host_home=host_home,
                write_solution=False,
            )
            check_cmd = (
                f'"{sys.executable}" -c '
                '"from pathlib import Path; import sys; '
                f"sys.stderr.write({_SECRET_TOKEN!r} + '\\n'); "
                f"p = Path({_SOLUTION_FILENAME!r}); "
                f"sys.exit(0 if p.is_file() and p.read_text(encoding='utf-8') == {_SOLUTION_CONTENT!r} else 1)\""
            )
            argv = [
                "--skill-path",
                str(skill_path),
                "--prompt",
                "Produce answer.txt with 42.",
                "--reference-dir",
                str(reference_dir),
                "--starter-dir",
                str(starter_dir),
                "--check-cmd",
                check_cmd,
                "--binary-path",
                str(fake_opencode),
                "--output-json",
                str(output_json),
                "--base-tmp",
                str(root / "tmp"),
            ]

            # Act
            with mock.patch.dict(
                os.environ,
                {"HOME": str(host_home), "MY_TEST_API_TOKEN": _SECRET_TOKEN},
                clear=False,
            ):
                exit_code, stdout, stderr = _invoke_main_capturing(argv)

            # Assert
            self.assertEqual(exit_code, 1)
            self.assertNotIn(_SECRET_TOKEN, stdout)
            self.assertNotIn(_SECRET_TOKEN, stderr)
            self.assertTrue(output_json.is_file())
            raw_json = output_json.read_text(encoding="utf-8")
            self.assertNotIn(_SECRET_TOKEN, raw_json)
            parsed = json.loads(raw_json)
            self.assertEqual(parsed["verdict"], VERDICT_FAIL)

    def test_Main_MaxLinesFlag_OverridesDefaultCapInBothDirections(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            root = Path(tmp)
            host_home = root / "host-home"
            host_home.mkdir(parents=True, exist_ok=True)
            starter_dir, reference_dir = _make_reference_workspace(root)
            skill_name = "target-skill"
            fake_opencode = _make_fake_opencode_binary(
                root / "bin" / "opencode",
                expected_skill_name=skill_name,
                host_home=host_home,
            )
            check_cmd = (
                f'"{sys.executable}" -c '
                '"from pathlib import Path; import sys; '
                f"p = Path({_SOLUTION_FILENAME!r}); "
                f"sys.exit(0 if p.is_file() and p.read_text(encoding='utf-8') == {_SOLUTION_CONTENT!r} else 1)\""
            )

            short_skill = _make_clean_skill(root / "short", skill_name=skill_name, line_count=15)
            long_skill = _make_clean_skill(
                root / "long",
                skill_name=skill_name,
                line_count=DEFAULT_MAX_SKILL_LINES + 10,
            )

            # Act
            exit_reject, _stdout_reject, _ = _invoke_main_capturing(
                [
                    "--skill-path",
                    str(short_skill),
                    "--prompt",
                    "Produce answer.txt.",
                    "--reference-dir",
                    str(reference_dir),
                    "--starter-dir",
                    str(starter_dir),
                    "--check-cmd",
                    check_cmd,
                    "--binary-path",
                    str(fake_opencode),
                    "--max-lines",
                    "10",
                    "--base-tmp",
                    str(root / "tmp-reject"),
                ]
            )

            # Assert
            self.assertEqual(exit_reject, 1)

            # Act
            with mock.patch.dict(os.environ, {"HOME": str(host_home)}, clear=False):
                exit_allow, stdout_allow, _ = _invoke_main_capturing(
                    [
                        "--skill-path",
                        str(long_skill),
                        "--prompt",
                        "Produce answer.txt.",
                        "--reference-dir",
                        str(reference_dir),
                        "--starter-dir",
                        str(starter_dir),
                        "--check-cmd",
                        check_cmd,
                        "--binary-path",
                        str(fake_opencode),
                        "--max-lines",
                        "300",
                        "--base-tmp",
                        str(root / "tmp-allow"),
                    ]
                )

            # Assert
            self.assertEqual(exit_allow, 0)
            self.assertIn("PASS (3/3)", stdout_allow)

    def test_Main_MissingPathsOrInvalidNumericFlags_ExitsTwo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            root = Path(tmp)
            _, reference_dir = _make_reference_workspace(root)
            skill_path = _make_clean_skill(root)
            base_args = [
                "--skill-path",
                str(skill_path),
                "--prompt",
                "Solve.",
                "--reference-dir",
                str(reference_dir),
                "--check-cmd",
                "true",
            ]
            invalid_cases = (
                (
                    "missing-skill-path",
                    [
                        "--skill-path",
                        str(root / "missing" / "SKILL.md"),
                        "--prompt",
                        "Solve.",
                        "--reference-dir",
                        str(reference_dir),
                        "--check-cmd",
                        "true",
                    ],
                ),
                (
                    "missing-reference-dir",
                    [
                        "--skill-path",
                        str(skill_path),
                        "--prompt",
                        "Solve.",
                        "--reference-dir",
                        str(root / "missing-ref"),
                        "--check-cmd",
                        "true",
                    ],
                ),
                ("trials-zero", [*base_args, "--trials", "0"]),
                ("trials-negative", [*base_args, "--trials", "-1"]),
                ("max-lines-zero", [*base_args, "--max-lines", "0"]),
                ("timeout-seconds-zero", [*base_args, "--timeout-seconds", "0"]),
                ("check-timeout-seconds-zero", [*base_args, "--check-timeout-seconds", "0"]),
            )

            for label, argv in invalid_cases:
                with self.subTest(invalid_case=label):
                    # Act
                    exit_code, _stdout, _stderr = _invoke_main_capturing(argv)

                    # Assert
                    self.assertEqual(exit_code, 2)

    def test_Main_PromptFileValidAndMissing_ReadsPromptOrExitsTwo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            root = Path(tmp)
            host_home = root / "host-home"
            host_home.mkdir(parents=True, exist_ok=True)
            starter_dir, reference_dir = _make_reference_workspace(root)
            skill_name = "target-skill"
            skill_path = _make_clean_skill(root, skill_name=skill_name)
            prompt_text = "Produce answer.txt with 42.\n"
            prompt_file = _write_file(root / "prompt.txt", prompt_text)
            recorded_prompt = root / "recorded_prompt.txt"
            fake_opencode = _make_fake_opencode_binary(
                root / "bin" / "opencode",
                expected_skill_name=skill_name,
                host_home=host_home,
                record_prompt_path=recorded_prompt,
            )
            check_cmd = (
                f'"{sys.executable}" -c '
                '"from pathlib import Path; import sys; '
                f"p = Path({_SOLUTION_FILENAME!r}); "
                f"sys.exit(0 if p.is_file() and p.read_text(encoding='utf-8') == {_SOLUTION_CONTENT!r} else 1)\""
            )
            valid_argv = [
                "--skill-path",
                str(skill_path),
                "--prompt-file",
                str(prompt_file),
                "--reference-dir",
                str(reference_dir),
                "--starter-dir",
                str(starter_dir),
                "--check-cmd",
                check_cmd,
                "--binary-path",
                str(fake_opencode),
                "--trials",
                "1",
                "--base-tmp",
                str(root / "tmp"),
            ]
            missing_argv = [
                "--skill-path",
                str(skill_path),
                "--prompt-file",
                str(root / "missing-prompt.txt"),
                "--reference-dir",
                str(reference_dir),
                "--check-cmd",
                "true",
            ]

            # Act
            with mock.patch.dict(os.environ, {"HOME": str(host_home)}, clear=False):
                valid_code, valid_stdout, _ = _invoke_main_capturing(valid_argv)
            missing_code, _missing_stdout, missing_stderr = _invoke_main_capturing(missing_argv)

            # Assert
            self.assertEqual(valid_code, 0)
            self.assertIn("PASS (1/1)", valid_stdout)
            self.assertTrue(recorded_prompt.is_file())
            self.assertEqual(recorded_prompt.read_text(encoding="utf-8"), prompt_text)
            self.assertEqual(missing_code, 2)
            self.assertIn("prompt file does not exist", missing_stderr)

    def test_Main_UnrecognizedCliFlagWithSecret_RedactsSecretOnStderr(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            root = Path(tmp)
            _starter_dir, reference_dir = _make_reference_workspace(root)
            skill_path = _make_clean_skill(root)
            argv = [
                "--skill-path",
                str(skill_path),
                "--prompt",
                "Solve the task.",
                "--reference-dir",
                str(reference_dir),
                "--check-cmd",
                "true",
                f"--bad-{_SECRET_TOKEN}",
            ]

            # Act
            with mock.patch.dict(
                os.environ,
                {"MY_TEST_API_TOKEN": _SECRET_TOKEN},
                clear=False,
            ):
                exit_code, _stdout, stderr = _invoke_main_capturing(argv)

            # Assert
            self.assertEqual(exit_code, 2)
            self.assertIn("unrecognized arguments", stderr)
            self.assertIn(REDACTED, stderr)
            self.assertNotIn(_SECRET_TOKEN, stderr)
            self.assertNotIn("tok-", stderr)

    def test_Main_MissingPromptFileWithSecret_RedactsSecretAndCoercesAsciiOnStderr(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            root = Path(tmp)
            _starter_dir, reference_dir = _make_reference_workspace(root)
            skill_path = _make_clean_skill(root)
            missing_prompt = root / f"missing-{_SECRET_TOKEN}-\u00e9.txt"
            argv = [
                "--skill-path",
                str(skill_path),
                "--prompt-file",
                str(missing_prompt),
                "--reference-dir",
                str(reference_dir),
                "--check-cmd",
                "true",
            ]

            # Act
            with mock.patch.dict(
                os.environ,
                {"MY_TEST_API_TOKEN": _SECRET_TOKEN},
                clear=False,
            ):
                exit_code, _stdout, stderr = _invoke_main_capturing(argv)

            # Assert
            self.assertEqual(exit_code, 2)
            self.assertIn("prompt file does not exist", stderr)
            self.assertIn(REDACTED, stderr)
            self.assertNotIn(_SECRET_TOKEN, stderr)
            self.assertNotIn("tok-", stderr)
            self.assertEqual(stderr, stderr.encode("ascii").decode("ascii"))
            self.assertIn("?", stderr)

    def test_Main_NoneStreams_HandlesErrorAndSummaryWithoutCrashing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            root = Path(tmp)
            host_home = root / "host-home"
            host_home.mkdir(parents=True, exist_ok=True)
            starter_dir, reference_dir = _make_reference_workspace(root)
            skill_name = "target-skill"
            skill_path = _make_clean_skill(root, skill_name=skill_name)
            fake_opencode = _make_fake_opencode_binary(
                root / "bin" / "opencode",
                expected_skill_name=skill_name,
                host_home=host_home,
            )
            check_cmd = (
                f'"{sys.executable}" -c '
                '"from pathlib import Path; import sys; '
                f"p = Path({_SOLUTION_FILENAME!r}); "
                f"sys.exit(0 if p.is_file() and p.read_text(encoding='utf-8') == {_SOLUTION_CONTENT!r} else 1)\""
            )
            error_argv = [
                "--skill-path",
                str(skill_path),
                "--prompt-file",
                str(root / "missing-prompt.txt"),
                "--reference-dir",
                str(reference_dir),
                "--check-cmd",
                "true",
            ]
            pass_argv = [
                "--skill-path",
                str(skill_path),
                "--prompt",
                "Produce answer.txt with 42.",
                "--reference-dir",
                str(reference_dir),
                "--starter-dir",
                str(starter_dir),
                "--check-cmd",
                check_cmd,
                "--binary-path",
                str(fake_opencode),
                "--trials",
                "1",
                "--base-tmp",
                str(root / "tmp"),
            ]

            # Act
            with (
                mock.patch.object(sys, "stderr", None),
                mock.patch.object(sys, "stdout", None),
            ):
                error_code = main(error_argv)
                with mock.patch.dict(os.environ, {"HOME": str(host_home)}, clear=False):
                    pass_code = main(pass_argv)

            # Assert
            self.assertEqual(error_code, 2)
            self.assertEqual(pass_code, 0)


if __name__ == "__main__":
    unittest.main()
