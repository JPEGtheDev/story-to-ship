"""Specification tests for redaction at every place the eval runner writes or prints.

Every secret here is invented. Each secret reaches the code under the fake name MY_API_TOKEN
(or another fake name) through unittest.mock.patch.dict on os.environ with clear=True, so the
host environment has no effect. The entry point test passes its secret in the subprocess
environment, not through patch.dict. No test reads, prints or lists the real environment.
No test calls the network or a model program: adapters and judges are in-memory doubles.
"""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from collections.abc import Callable
from pathlib import Path
from typing import Any
from unittest import mock

import tools.eval_runner.redact as redact_mod
from tools.eval_runner import cli, eval_audit, grader_selftest, process_tree
from tools.eval_runner.adapters import HarnessAdapter, RunOptions
from tools.eval_runner.checkpoint import CHECKPOINT_FILENAME, CheckpointError, CheckpointStore
from tools.eval_runner.cli import EXIT_ERROR, EXIT_PASS
from tools.eval_runner.contracts import (
    SCHEMA_VERSION,
    CanonicalTrace,
    CaseSpec,
    CheckpointRecord,
    GraderResult,
    RunKey,
    ToolInvocation,
)
from tools.eval_runner.eval_audit import AuditReport
from tools.eval_runner.fingerprint import _CLAUDE_ENV_FIELDS, build_fingerprint
from tools.eval_runner.redact import REDACTED, redact_data, redact_text
from tools.eval_runner.report import (
    REPORT_FILENAME,
    build_aggregate_report,
    render_comparison_table,
    write_report,
)
from tools.eval_runner.run_state import META_FILENAME, open_run_state
from tools.eval_runner.scaffold import StagedWorkspace

SECRET = "Vk4Tq9Hz2Lm8Xw3Pc"
NON_ASCII_SECRET = "S\u00e9c7ret-T\u00f6k\u00e9n-\u00dcn\u00ef"
SECRET_ENV_NAME = "MY_API_TOKEN"
FRAGMENT_LENGTH = 6
SAMPLE_TIMESTAMP = "2026-12-27T00:00:00Z"
# Runs one entry point as a program (argv[2]) with argparse.parse_args raising an error that
# carries the fake secret from MY_API_TOKEN, so the uncaught traceback reaches the excepthook.
_ENTRY_STUB = (
    "import argparse, os, runpy, sys\n"
    "sys.path.insert(0, sys.argv[1])\n"
    "def _fail(self, *args, **kwargs):\n"
    "    raise RuntimeError('boom ' + os.environ['MY_API_TOKEN'])\n"
    "argparse.ArgumentParser.parse_args = _fail\n"
    "runpy.run_module(sys.argv[2], run_name='__main__')\n"
)


def _fragments(secret: str) -> list[str]:
    """Return every run of FRAGMENT_LENGTH consecutive characters of the secret."""
    return [
        secret[start : start + FRAGMENT_LENGTH]
        for start in range(len(secret) - FRAGMENT_LENGTH + 1)
    ]


def _record(
    *,
    run_index: int = 0,
    case_id: str = "case-alpha",
    arm: str = "with",
    tool_invocations: tuple[ToolInvocation, ...] = (),
    grader_results: tuple[GraderResult, ...] = (),
    workspace_snapshot: dict[str, Any] | None = None,
) -> CheckpointRecord:
    """Build one finished checkpoint record with invented, non-secret content."""
    trace = CanonicalTrace(
        case_id=case_id,
        harness="claude",
        arm=arm,
        exit_status=0,
        tool_invocations=tool_invocations,
        assistant_final_message="done",
        full_trace_text="assistant: done",
        rate_limited=False,
        timed_out=False,
        workspace_snapshot=workspace_snapshot,
        duration_seconds=1.5,
        schema_version=SCHEMA_VERSION,
    )
    return CheckpointRecord(
        run_key=RunKey(
            case_id=case_id,
            harness="claude",
            arm=arm,
            run_index=run_index,
            judge="none",
        ),
        trace=trace,
        grader_results=grader_results,
        score=1.0,
        passed=True,
        unscored=False,
        timestamp=SAMPLE_TIMESTAMP,
    )


class _SecretAdapter(HarnessAdapter):
    """Fake adapter whose final message is the invented secret."""

    name = "claude"

    def check_available(self, binary_path: str | None = None) -> Path:
        del binary_path
        return Path("/usr/local/bin/claude")

    def run(
        self,
        case: CaseSpec,
        staged: StagedWorkspace,
        arm: str,
        options: RunOptions,
    ) -> CanonicalTrace:
        del staged, options
        return CanonicalTrace(
            case_id=case.name,
            harness="claude",
            arm=arm,
            exit_status=0,
            tool_invocations=(ToolInvocation(tool="Read", input={"file_path": "README.md"}),),
            assistant_final_message=SECRET,
            full_trace_text=f"assistant: {SECRET}",
            rate_limited=False,
            timed_out=False,
            workspace_snapshot=None,
            duration_seconds=0.01,
            schema_version=SCHEMA_VERSION,
        )


class RedactWiringTests(unittest.TestCase):
    """Redaction at the write and print sites of the eval runner."""

    def _temp_dir(self) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return Path(tmp.name)

    def _write_secret_case(self, eval_dir: Path) -> None:
        """Write one case whose only regex grader matches the invented secret."""
        case_dir = eval_dir / "case-alpha"
        (case_dir / "graders").mkdir(parents=True)
        (case_dir / "case.yaml").write_text(
            'schema_version: "1.1"\nname: case-alpha\n'
            "context:\n  scaffold_script: scaffold.sh\n",
            encoding="utf-8",
        )
        (case_dir / "prompt.md").write_text(
            "---\nmax_turns: 5\nallowed_tools: [Read, Bash]\n---\n\nFix the issue.\n",
            encoding="utf-8",
        )
        (case_dir / "scaffold.sh").write_text("#!/bin/sh\necho ok\n", encoding="utf-8")
        (case_dir / "graders" / "check-secret.md").write_text(
            "---\n"
            "type: regex\n"
            "arm: both\n"
            "target: last_message\n"
            f"pattern: '{SECRET}'\n"
            "flags: ''\n"
            "match: contains\n"
            "---\n"
            "Final message must contain the token.\n",
            encoding="utf-8",
        )

    def _stage_fn(self, base: Path) -> Callable[..., StagedWorkspace]:
        """Return a stage function that creates a fresh invented workspace per run."""

        def _stage(case: CaseSpec, repo_root: Path, **kwargs: Any) -> StagedWorkspace:
            del case, repo_root, kwargs
            run_root = Path(tempfile.mkdtemp(dir=base))
            workspace_dir = run_root / "workspace"
            home_dir = run_root / "home"
            bin_dir = home_dir / "bin"
            for folder in (workspace_dir, bin_dir):
                folder.mkdir(parents=True, exist_ok=True)
            return StagedWorkspace(
                run_root=run_root,
                workspace_dir=workspace_dir,
                home_dir=home_dir,
                bin_dir=bin_dir,
            )

        return _stage

    def _run_cli(self, root: Path, name: str, token_value: str) -> tuple[int, str, str, Path]:
        """Run cli.main once with MY_API_TOKEN set to token_value; return exit, stdout, stderr, out dir."""
        eval_dir = root / "evals"
        if not eval_dir.exists():
            self._write_secret_case(eval_dir)
        output_dir = root / name
        stdout = io.StringIO()
        stderr = io.StringIO()
        env = {
            "HOME": str(root / "home"),
            "CLAUDE_CONFIG_DIR": str(root / "config"),
            SECRET_ENV_NAME: token_value,
        }
        with mock.patch.dict(os.environ, env, clear=True):
            code = cli.main(
                [
                    "--eval-dir",
                    str(eval_dir),
                    "--harness",
                    "claude",
                    "--output-dir",
                    str(output_dir),
                ],
                adapter_resolver=lambda _name: _SecretAdapter(),
                stage_fn=self._stage_fn(root),
                repo_root=root,
                stdout=stdout,
                stderr=stderr,
            )
        return code, stdout.getvalue(), stderr.getvalue(), output_dir

    def _passed_verdicts(self, output_dir: Path) -> list[bool | None]:
        """Return the passed value of every saved record, in key order."""
        records = CheckpointStore(output_dir).load_completed()
        return [records[key].passed for key in sorted(records, key=lambda key: key.run_index)]

    def test_Main_SecretInFinalMessage_RegexVerdictMatchesBaselineAndNoPartInOutputs(self) -> None:
        # Arrange
        root = self._temp_dir()
        # Act
        with_secret = self._run_cli(root, "out-secret", SECRET)
        baseline = self._run_cli(root, "out-plain", "")
        # Assert
        secret_code, secret_stdout, secret_stderr, secret_out = with_secret
        plain_code, _, _, plain_out = baseline
        self.assertEqual(secret_code, plain_code)
        self.assertEqual(secret_code, EXIT_PASS)
        self.assertEqual(self._passed_verdicts(secret_out), self._passed_verdicts(plain_out))
        self.assertTrue(self._passed_verdicts(secret_out))
        outputs = {
            "checkpoint.jsonl": (secret_out / CHECKPOINT_FILENAME).read_text(encoding="utf-8"),
            "aggregate-report.json": (secret_out / REPORT_FILENAME).read_text(encoding="utf-8"),
            "stdout": secret_stdout,
            "stderr": secret_stderr,
        }
        for label, text in outputs.items():
            for fragment in _fragments(SECRET):
                self.assertNotIn(fragment, text, f"secret part found in {label}")

    def test_RedactData_RecordFingerprintAndReportRoundTrip_LeavesEachUnchanged(self) -> None:
        # Arrange
        root = self._temp_dir()
        tool_inputs = (
            ToolInvocation(tool="Bash", input={"command": "ls -la"}),
            ToolInvocation(tool="Read", input={"file_path": "README.md"}),
            ToolInvocation(
                tool="Edit",
                input={"file_path": "a.py", "old_string": "x = 1", "new_string": "x = 2"},
            ),
            ToolInvocation(tool="Write", input={"file_path": "b.py", "content": "print(1)"}),
            ToolInvocation(
                tool="Task",
                input={
                    "description": "find files",
                    "prompt": "look around",
                    "subagent_type": "general",
                    "model": "haiku",
                },
            ),
            ToolInvocation(tool="Skill", input={"skill": "writing-plans", "args": "draft"}),
        )
        grader_results = (
            GraderResult(name="g-regex", grader_type="regex", passed=True, details="matched"),
            GraderResult(
                name="g-tool-used", grader_type="tool_used", passed=False, details="not used"
            ),
            GraderResult(
                name="g-tool-order", grader_type="tool_order", passed=True, votes=(True,)
            ),
            GraderResult(
                name="g-llm", grader_type="llm", passed=True, votes=(True, True, False)
            ),
            GraderResult(name="g-skipped", grader_type="llm", passed=None, skipped=True),
        )
        record = _record(tool_invocations=tool_inputs, grader_results=grader_results)
        config_dir = root / "config"
        config_dir.mkdir()
        (config_dir / "settings.json").write_text(
            json.dumps(
                {
                    "model": "fake-settings-model",
                    "effortLevel": "high",
                    "alwaysThinkingEnabled": True,
                    "env": {name: f"fake-settings-{name.lower()}" for name in _CLAUDE_ENV_FIELDS},
                }
            ),
            encoding="utf-8",
        )
        opencode_config = root / "opencode.json"
        opencode_config.write_text('{"model": "fake-opencode"}\n', encoding="utf-8")
        env = {"HOME": str(root / "home"), "CLAUDE_CONFIG_DIR": str(config_dir)}
        env.update({name: f"fake-{name.lower()}" for name in _CLAUDE_ENV_FIELDS})
        fingerprint = build_fingerprint(
            repo_root=root,
            cases=(),
            harness_models={"claude": "fake-claude-model", "opencode": None},
            judge="claude",
            judge_model=None,
            timeout_seconds=600,
            opencode_config=opencode_config,
            env=env,
        )
        records = [
            _record(case_id=case_id, arm=arm, run_index=index)
            for index, (case_id, arm) in enumerate(
                (("case-alpha", "with"), ("case-alpha", "without"), ("case-beta", "with"))
            )
        ]
        report = build_aggregate_report(
            [*records, record], skipped_cases=("case-gamma",)
        ).to_dict()
        # Act
        redacted_record = redact_data(record.to_dict(), {})
        redacted_fingerprint = redact_data(fingerprint, {})
        redacted_report = redact_data(report, {})
        # Assert
        with self.subTest("checkpoint record"):
            self.assertEqual(redacted_record, record.to_dict())
        with self.subTest("fingerprint meta payload"):
            self.assertEqual(redacted_fingerprint, fingerprint)
        with self.subTest("aggregate report"):
            self.assertEqual(redacted_report, report)

    def _local_judge_fingerprint(self, root: Path, judge_url: str) -> dict[str, Any]:
        """Build a fingerprint that uses the local judge at judge_url, with no environment values."""
        return build_fingerprint(
            repo_root=root,
            cases=(),
            harness_models={"claude": "fake-claude-model", "opencode": None},
            judge="local",
            judge_model=None,
            timeout_seconds=600,
            opencode_config=None,
            env={},
            judge_url=judge_url,
        )

    def test_RedactData_LocalJudgeFingerprintWithJudgeUrl_LeavesJudgeUrlUnchanged(self) -> None:
        # Arrange
        root = self._temp_dir()
        fingerprint = self._local_judge_fingerprint(root, "http://127.0.0.1:8080")
        # Act
        redacted = redact_data(fingerprint, {})
        # Assert
        self.assertEqual(redacted["global"]["judge_url"], "http://127.0.0.1:8080")
        self.assertEqual(redacted, fingerprint)

    def test_RedactData_LocalJudgeFingerprintsDifferingOnlyInJudgeUrl_StayDifferent(self) -> None:
        # Arrange
        root = self._temp_dir()
        first = self._local_judge_fingerprint(root, "http://127.0.0.1:8080")
        second = self._local_judge_fingerprint(root, "http://127.0.0.1:9090")
        # Act
        redacted_first = redact_data(first, {})
        redacted_second = redact_data(second, {})
        # Assert
        self.assertNotEqual(redacted_first, redacted_second)

    def test_Append_RecordWithWorkspaceSnapshot_HidesFileContentsAndLoads(self) -> None:
        # Arrange
        output_dir = self._temp_dir() / "out"
        store = CheckpointStore(output_dir)
        contents = "def add(a, b): return a + b"
        record = _record(workspace_snapshot={"files": {"app.py": contents}})
        # Act
        with mock.patch.dict(os.environ, {}, clear=True):
            store.append(record)
            saved_text = (output_dir / CHECKPOINT_FILENAME).read_text(encoding="utf-8")
            loaded = store.load_completed()
        # Assert
        self.assertNotIn(contents, saved_text)
        self.assertIn(record.run_key.case_id, saved_text)
        self.assertIn(record.run_key, loaded)
        self.assertEqual(
            loaded[record.run_key].trace.workspace_snapshot,
            {"files": {"app.py": REDACTED}},
        )

    def test_SaveThenLoad_CompletedRecord_EqualsOriginalWithoutSecretsOrSnapshot(self) -> None:
        # Arrange
        output_dir = self._temp_dir() / "out"
        store = CheckpointStore(output_dir)
        record = _record(
            tool_invocations=(ToolInvocation(tool="Read", input={"file_path": "README.md"}),),
            grader_results=(GraderResult(name="g-regex", grader_type="regex", passed=True),),
        )
        # Act
        with mock.patch.dict(os.environ, {}, clear=True):
            store.append(record)
            loaded = CheckpointStore(output_dir).load_completed()
        # Assert
        self.assertEqual(loaded, {record.run_key: record})

    def test_AppendStarted_CaseIdEqualToSecret_StartLineHoldsNoPart(self) -> None:
        # Arrange
        output_dir = self._temp_dir() / "out"
        store = CheckpointStore(output_dir)
        run_key = RunKey(case_id=SECRET, harness="claude", arm="with", run_index=0, judge="none")
        # Act
        with mock.patch.dict(os.environ, {SECRET_ENV_NAME: SECRET}, clear=True):
            store.append_started(run_key)
        # Assert
        saved_text = (output_dir / CHECKPOINT_FILENAME).read_text(encoding="utf-8")
        for fragment in _fragments(SECRET):
            self.assertNotIn(fragment, saved_text, "secret part found in the start record")
        self.assertIn(REDACTED, saved_text)

    def test_OpenRunState_SecretInFingerprintField_ResumeAllowedAndChangedSettingsRefused(
        self,
    ) -> None:
        # Arrange
        output_dir = self._temp_dir() / "out"
        store = CheckpointStore(output_dir)

        def fingerprint(timeout: int, env_model: str, claude_model: str) -> dict[str, Any]:
            return {
                "global": {
                    "skill": "sha256:0",
                    "judge": "none",
                    "timeout": timeout,
                    "judge_settings_env": {"ANTHROPIC_MODEL": env_model},
                },
                "harnesses": {"claude": {"model": claude_model}},
                "cases": {},
            }

        saved = fingerprint(60, "fake-model-a", SECRET)
        with mock.patch.dict(os.environ, {SECRET_ENV_NAME: SECRET}, clear=True):
            with open_run_state(store, saved, no_resume=False):
                pass
            store.append(_record())
            meta_text = (output_dir / META_FILENAME).read_text(encoding="utf-8")
            # Act and Assert
            with self.subTest("secret in a fingerprint field does not refuse the resume"):
                with open_run_state(store, saved, no_resume=False):
                    pass
            with self.subTest("secret is not written to the meta file"):
                self.assertNotIn(SECRET, meta_text)
            with self.subTest("changed timeout still refuses"):
                with self.assertRaises(CheckpointError):
                    with open_run_state(store, fingerprint(90, "fake-model-a", SECRET), no_resume=False):
                        pass
            with self.subTest("changed settings_env value still refuses"):
                with self.assertRaises(CheckpointError):
                    with open_run_state(store, fingerprint(60, "fake-model-b", SECRET), no_resume=False):
                        pass

    def test_OpenRunState_ResumeWithOtherHarness_SavedSecretIsNotRewritten(self) -> None:
        # Arrange
        output_dir = self._temp_dir() / "out"
        store = CheckpointStore(output_dir)
        current = {
            "global": {"skill": "sha256:0", "judge": "none", "timeout": 60},
            "harnesses": {"claude": {"model": "fake-model-a"}},
            "cases": {},
        }
        with mock.patch.dict(os.environ, {SECRET_ENV_NAME: SECRET}, clear=True):
            with open_run_state(store, current, no_resume=False):
                pass
            meta_path = output_dir / META_FILENAME
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            # An invented secret saved under a harness the new run does not use
            meta["fingerprint"]["harnesses"]["opencode"] = {"model": SECRET}
            meta_path.write_text(json.dumps(meta), encoding="utf-8")
            # Act
            with open_run_state(store, current, no_resume=False):
                pass
            meta_text = meta_path.read_text(encoding="utf-8")
        # Assert
        self.assertNotIn(SECRET, meta_text)

    def test_PrintedErrorLine_NonAsciiSecret_ShowsRedactedAndNoOtherPart(self) -> None:
        # Arrange
        root = self._temp_dir()
        missing_eval_dir = root / NON_ASCII_SECRET
        cli_err = io.StringIO()
        with mock.patch.dict(os.environ, {SECRET_ENV_NAME: NON_ASCII_SECRET}, clear=True):
            err_stream = io.StringIO()
            out_stream = io.StringIO()
            # Act
            code = cli.main(
                [
                    "--eval-dir",
                    str(missing_eval_dir),
                    "--harness",
                    "claude",
                    "--output-dir",
                    str(root / "out"),
                ],
                adapter_resolver=lambda _name: _SecretAdapter(),
                repo_root=root,
                stdout=out_stream,
                stderr=cli_err,
            )
            with mock.patch.object(sys, "stderr", err_stream), mock.patch.object(
                sys, "stdout", out_stream
            ):
                grader_selftest.emit(
                    grader_selftest.Report(errors=[f"bad {NON_ASCII_SECRET}"]),
                    as_json=False,
                )
        # Assert
        with self.subTest("cli main error line"):
            self.assertEqual(code, EXIT_ERROR)
            self.assertTrue(cli_err.getvalue().isascii(), "cli error line is not ASCII")
            self.assertIn(REDACTED, cli_err.getvalue())
            for fragment in _fragments(NON_ASCII_SECRET):
                self.assertNotIn(fragment, cli_err.getvalue(), "secret part found in cli stderr")
        with self.subTest("grader_selftest text output"):
            self.assertEqual(
                err_stream.getvalue(),
                f"{grader_selftest.PROGRAM}: bad [REDACTED]\n",
            )
            for fragment in _fragments(NON_ASCII_SECRET):
                self.assertNotIn(fragment, err_stream.getvalue())

    def test_InstallExcepthook_ChainedAndFailingHook_PrintsNoSecretAndFixedLine(self) -> None:
        # Arrange
        install = getattr(redact_mod, "install_excepthook", None)
        self.assertIsNotNone(install, "redact.install_excepthook is not defined")
        original_hook = sys.excepthook
        self.addCleanup(setattr, sys, "excepthook", original_hook)

        def chained_error() -> BaseException:
            try:
                raise KeyError(SECRET)
            except KeyError as first:
                try:
                    raise RuntimeError(f"request failed with {SECRET}") from first
                except RuntimeError as second:
                    return second

        with mock.patch.dict(os.environ, {SECRET_ENV_NAME: SECRET}, clear=True):
            # Act and Assert
            with self.subTest("chained exception prints no secret"):
                install()
                error = chained_error()
                stderr = io.StringIO()
                with mock.patch.object(sys, "stderr", stderr):
                    sys.excepthook(type(error), error, error.__traceback__)
                self.assertTrue(stderr.getvalue(), "hook printed nothing")
                for fragment in _fragments(SECRET):
                    self.assertNotIn(fragment, stderr.getvalue())
            with self.subTest("failing redaction inside the hook prints only the fixed line"):
                sys.excepthook = original_hook
                install()
                error = chained_error()
                stderr = io.StringIO()
                failure = RuntimeError("redaction broke")
                with mock.patch.object(sys, "stderr", stderr), mock.patch.object(
                    redact_mod, "redact_text", side_effect=failure
                ), mock.patch.object(redact_mod, "redact_data", side_effect=failure):
                    sys.excepthook(type(error), error, error.__traceback__)
                lines = stderr.getvalue().splitlines()
                self.assertEqual(len(lines), 1, "hook printed more than one line")
                self.assertNotIn("Traceback", stderr.getvalue())
                for fragment in _fragments(SECRET):
                    self.assertNotIn(fragment, stderr.getvalue())

    def test_RunTree_SupervisorEndsWithoutResult_ErrorStraddlingSecretLeavesNoPart(self) -> None:
        # Arrange
        secret_start = 40
        filler_head = "." * secret_start
        filler_tail = "." * 289
        stderr_text = filler_head + SECRET + filler_tail

        def fake_run(argv, **kwargs):
            """Report a start and no result, then return the supervisor's stderr."""
            del argv
            os.write(kwargs["pass_fds"][0], b'{"started": true}\n')
            return subprocess.CompletedProcess(
                args=["probe"], returncode=1, stdout="", stderr=stderr_text
            )

        # Act
        with mock.patch.dict(os.environ, {SECRET_ENV_NAME: SECRET}, clear=True), mock.patch.object(
            process_tree.subprocess, "run", side_effect=fake_run
        ):
            with self.assertRaises(OSError) as raised:
                process_tree.run_tree(["probe"], timeout=1)
        # Assert
        message = str(raised.exception)
        self.assertIn(REDACTED, message)
        for fragment in _fragments(SECRET):
            self.assertNotIn(fragment, message, "secret part found in supervisor error")

    def test_RedactData_SnapshotFilesMapWithAllowlistedKeys_HidesEveryValue(self) -> None:
        # Arrange
        data = {"workspace_snapshot": {"files": {"content": "text", "description": "text"}}}
        expected = {
            "workspace_snapshot": {
                "files": {"content": REDACTED, "description": REDACTED},
            }
        }
        # Act
        actual = redact_data(data, env={})
        # Assert
        self.assertEqual(actual, expected)
        self.assertEqual(
            redact_text("text", env={}),
            "text",
            "control: plain text outside a files map is unchanged",
        )

    def test_EvalAuditMain_ArgumentEqualToSecret_ArgparseErrorShowsRedacted(self) -> None:
        # Arrange
        stderr = io.StringIO()
        # Act
        with mock.patch.dict(os.environ, {SECRET_ENV_NAME: SECRET}, clear=True), mock.patch.object(
            sys, "stderr", stderr
        ), mock.patch.object(sys, "stdout", io.StringIO()):
            with self.assertRaises(SystemExit):
                eval_audit.main([SECRET])
        # Assert
        for fragment in _fragments(SECRET):
            self.assertNotIn(fragment, stderr.getvalue(), "secret part found in argparse error")
        self.assertIn(REDACTED, stderr.getvalue())

    def test_PrintRedactedTraceback_KeyboardInterruptInsideHook_PrintsOnlyFixedLine(self) -> None:
        # Arrange
        original_hook = sys.excepthook
        self.addCleanup(setattr, sys, "excepthook", original_hook)
        redact_mod.install_excepthook()
        hook = sys.excepthook
        try:
            raise ValueError("plain failure")
        except ValueError as caught:
            error = caught
        stderr = io.StringIO()
        escaped: BaseException | None = None
        # Act
        with mock.patch.object(sys, "stderr", stderr), mock.patch.object(
            redact_mod, "redact_text", side_effect=KeyboardInterrupt
        ):
            try:
                hook(type(error), error, error.__traceback__)
            except BaseException as exc:
                escaped = exc
        # Assert
        self.assertIsNone(escaped, "KeyboardInterrupt escaped the excepthook")
        self.assertEqual(
            stderr.getvalue(),
            "eval runner failed; the traceback could not be redacted and is withheld.\n",
        )

    def test_WriteReport_CaseIdEqualToSecret_ReportFileHoldsNoPart(self) -> None:
        # Arrange
        root = self._temp_dir()
        report = build_aggregate_report([_record(case_id=SECRET)])
        # Act
        with mock.patch.dict(os.environ, {SECRET_ENV_NAME: SECRET}, clear=True):
            path = write_report(report, root / "aggregate-report.json")
        text = path.read_text(encoding="ascii")
        # Assert
        for fragment in _fragments(SECRET):
            self.assertNotIn(fragment, text, "secret part found in report.json")
        self.assertIn(REDACTED, text)

    def test_RenderComparisonTable_CaseIdEqualToSecret_TableHoldsNoPart(self) -> None:
        # Arrange
        report = build_aggregate_report([_record(case_id=SECRET)])
        # Act
        with mock.patch.dict(os.environ, {SECRET_ENV_NAME: SECRET}, clear=True):
            table = render_comparison_table(report)
        # Assert
        for fragment in _fragments(SECRET):
            self.assertNotIn(fragment, table, "secret part found in the comparison table")
        self.assertIn(REDACTED, table)

    def test_CliMain_UnknownArgumentEqualToSecret_StreamsHoldNoPart(self) -> None:
        # Arrange
        stdout = io.StringIO()
        stderr = io.StringIO()
        # Act
        with mock.patch.dict(os.environ, {SECRET_ENV_NAME: SECRET}, clear=True):
            code = cli.main(
                ["--harness", "claude", "--output-dir", "out", SECRET],
                stdout=stdout,
                stderr=stderr,
            )
        # Assert
        self.assertNotEqual(code, EXIT_PASS)
        for label, text in (("stdout", stdout.getvalue()), ("stderr", stderr.getvalue())):
            for fragment in _fragments(SECRET):
                self.assertNotIn(fragment, text, f"secret part found in cli {label}")
        self.assertIn(REDACTED, stderr.getvalue())

    def test_EvalAuditMain_FindingWithSecret_StdoutHoldsNoPart(self) -> None:
        # Arrange
        root = self._temp_dir()
        fake_report = AuditReport(
            findings=(f"FINDING fake-kind: detail {SECRET}",),
            graders=1,
            classified=1,
            unclassified=0,
            by_category={1: 0, 2: 0, 3: 0},
            by_area={},
        )
        stdout = io.StringIO()
        # Act
        with mock.patch.dict(os.environ, {SECRET_ENV_NAME: SECRET}, clear=True), mock.patch.object(
            eval_audit, "verify_audit", return_value=fake_report
        ), mock.patch.object(sys, "stdout", stdout):
            code = eval_audit.main(["--repo-root", str(root)])
        # Assert
        self.assertEqual(code, 1)
        for fragment in _fragments(SECRET):
            self.assertNotIn(fragment, stdout.getvalue(), "secret part found in eval_audit stdout")
        self.assertIn(REDACTED, stdout.getvalue())

    def test_GraderSelftestEmit_JsonWithSecretError_StdoutHoldsNoPart(self) -> None:
        # Arrange
        report = grader_selftest.Report(errors=[f"bad {SECRET}"])
        stdout = io.StringIO()
        stderr = io.StringIO()
        # Act
        with mock.patch.dict(os.environ, {SECRET_ENV_NAME: SECRET}, clear=True), mock.patch.object(
            sys, "stdout", stdout
        ), mock.patch.object(sys, "stderr", stderr):
            grader_selftest.emit(report, as_json=True)
        # Assert
        for fragment in _fragments(SECRET):
            self.assertNotIn(fragment, stdout.getvalue(), "secret part found in --json stdout")
        self.assertIn(REDACTED, stdout.getvalue())

    def test_GraderSelftestEmit_JsonSecretAfterEscapedNewline_StdoutDecodesWithoutSecret(
        self,
    ) -> None:
        # Arrange
        secret = "nabcdefghij"
        report = grader_selftest.Report(errors=["line\nabcdefghij end"])
        stdout = io.StringIO()
        # Act
        with mock.patch.dict(os.environ, {"MY_FAKE_KEY": secret}, clear=True), mock.patch.object(
            sys, "stdout", stdout
        ), mock.patch.object(sys, "stderr", io.StringIO()):
            grader_selftest.emit(report, as_json=True)
        # Assert
        decoded = json.loads(stdout.getvalue())
        for text in decoded["errors"]:
            self.assertNotIn(secret, text)

    def test_GraderSelftestEmit_TextModeNonAsciiSecretInLabel_StdoutHoldsNoPart(self) -> None:
        # Arrange
        report = grader_selftest.Report(
            results=[
                {
                    "grader": "g-regex",
                    "label": f"case {NON_ASCII_SECRET}",
                    "expected": "pass",
                    "actual": "pass",
                    "ok": True,
                    "details": "",
                }
            ],
            graders_checked=1,
        )
        stdout = io.StringIO()
        # Act
        with mock.patch.dict(os.environ, {SECRET_ENV_NAME: NON_ASCII_SECRET}, clear=True), mock.patch.object(
            sys, "stdout", stdout
        ), mock.patch.object(sys, "stderr", io.StringIO()):
            code = grader_selftest.emit(report, as_json=False)
        # Assert
        self.assertEqual(code, 0)
        for fragment in _fragments(NON_ASCII_SECRET):
            self.assertNotIn(fragment, stdout.getvalue(), "secret part found in text stdout")
        self.assertIn(REDACTED, stdout.getvalue())

    def test_EvalAuditMain_AuditDirNameHoldsSecret_StderrHoldsNoPart(self) -> None:
        # Arrange
        root = self._temp_dir()
        stderr = io.StringIO()
        missing_dir = f"/nonexistent/{SECRET}"
        # Act
        with mock.patch.dict(os.environ, {SECRET_ENV_NAME: SECRET}, clear=True), mock.patch.object(
            sys, "stderr", stderr
        ), mock.patch.object(sys, "stdout", io.StringIO()):
            code = eval_audit.main(["--repo-root", str(root), "--audit-dir", missing_dir])
        # Assert
        self.assertEqual(code, 2)
        for fragment in _fragments(SECRET):
            self.assertNotIn(fragment, stderr.getvalue(), "secret part found in audit input error")
        self.assertIn(REDACTED, stderr.getvalue())

    def test_RenderJson_SecretAfterWrittenNewline_JsonParsesAndHoldsNoPart(self) -> None:
        # Arrange
        secret = "nabcdefghij"
        report = grader_selftest.Report(errors=[f"line\n{secret} end"])
        # Act
        with mock.patch.dict(os.environ, {"MY_FAKE_KEY": secret}, clear=True):
            text = grader_selftest.render_json(report, 2)
        # Assert
        payload = json.loads(text)
        self.assertEqual(payload["errors"], ["line\n[REDACTED] end"])
        self.assertNotIn(secret, text)

    def test_EntryPoint_UncaughtErrorWithSecret_HookPrintsRedactedTraceback(self) -> None:
        # Arrange
        root = self._temp_dir()
        repo_root = Path(redact_mod.__file__).resolve().parents[2]
        env = {"PATH": "/usr/bin:/bin", "HOME": str(root), SECRET_ENV_NAME: SECRET}
        for module in (
            "tools.eval_runner",
            "tools.eval_runner.eval_audit",
            "tools.eval_runner.grader_selftest",
        ):
            with self.subTest(entry_point=module):
                # Act
                completed = subprocess.run(
                    [sys.executable, "-B", "-c", _ENTRY_STUB, str(repo_root), module],
                    env=env,
                    cwd=root,
                    capture_output=True,
                    text=True,
                    timeout=120,
                    check=False,
                )
                # Assert
                self.assertIn("RuntimeError", completed.stderr)
                self.assertIn(REDACTED, completed.stderr)
                for fragment in _fragments(SECRET):
                    self.assertNotIn(fragment, completed.stderr, "secret part found in stderr")


if __name__ == "__main__":
    unittest.main()
