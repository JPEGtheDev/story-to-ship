"""End-to-end CLI orchestrator tests for the portable eval runner."""

from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from unittest import mock

from tools.eval_runner.adapters import (
    AdapterError,
    ClaudeAdapter,
    HarnessAdapter,
    MissingBinaryError,
    RunOptions,
    UnsupportedAdapterError,
    resolve_opencode_config_path,
)
from tools.eval_runner.cases import load_cases
from tools.eval_runner.checkpoint import CHECKPOINT_FILENAME, CheckpointError, CheckpointStore
from tools.eval_runner.cli import (
    EXIT_BELOW_THRESHOLD,
    EXIT_ERROR,
    EXIT_PASS,
    EXIT_RATE_LIMITED,
    build_parser,
    main,
)
from tools.eval_runner.contracts import (
    SCHEMA_VERSION,
    AggregateReport,
    CanonicalTrace,
    CaseSpec,
    CheckpointRecord,
    GraderResult,
    RateLimitError,
    RunKey,
    ToolInvocation,
)
from tools.eval_runner.fingerprint import build_fingerprint
from tools.eval_runner.judges import JudgeBackend, JudgeVote, MissingJudgeBinaryError
from tools.eval_runner.report import REPORT_FILENAME
from tools.eval_runner.scaffold import StagedWorkspace

META_FILENAME = "checkpoint.meta.json"
META_SCHEMA_VERSION = 1
REPO_ROOT = Path(__file__).resolve().parents[3]
CHILD_TIMEOUT_SECONDS = 60
CHILD_POLL_SECONDS = 0.05
MARKER_WAIT_SECONDS = 60
DEEP_NESTING_DEPTH = 100000
# A child process runs the CLI with an adapter that signals it started, then blocks.
# argv: the CLI arguments. Env: CHILD_MARKER (file to create), CHILD_TMP, CHILD_REPO_ROOT.
BLOCKING_CHILD_SCRIPT = """
import os
import sys
import time
from pathlib import Path

from tools.eval_runner.adapters import HarnessAdapter
from tools.eval_runner.cli import main
from tools.eval_runner.scaffold import StagedWorkspace


class BlockingAdapter(HarnessAdapter):
    name = "claude"

    def check_available(self, binary_path=None):
        return Path("/usr/bin/true")

    def run(self, case, staged, arm, options):
        Path(os.environ["CHILD_MARKER"]).write_text("started", encoding="utf-8")
        time.sleep(600)


def stage(case, repo_root, **kwargs):
    run_root = Path(os.environ["CHILD_TMP"]) / "staged"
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


sys.exit(
    main(
        sys.argv[1:],
        adapter_resolver=lambda name: BlockingAdapter(),
        stage_fn=stage,
        repo_root=Path(os.environ["CHILD_REPO_ROOT"]),
    )
)
"""


class _TrackingStagedWorkspace(StagedWorkspace):
    """StagedWorkspace double that records cleanup calls."""

    def __init__(
        self,
        *,
        run_root: Path,
        workspace_dir: Path,
        home_dir: Path,
        bin_dir: Path,
        cleaned_paths: list[Path],
        lock: threading.Lock,
    ) -> None:
        super().__init__(
            run_root=run_root,
            workspace_dir=workspace_dir,
            home_dir=home_dir,
            bin_dir=bin_dir,
        )
        self._cleaned_paths = cleaned_paths
        self._lock = lock

    def cleanup(self) -> None:
        with self._lock:
            self._cleaned_paths.append(self.run_root)
        super().cleanup()


class _FakeAdapter(HarnessAdapter):
    """In-memory HarnessAdapter double for CLI orchestrator tests."""

    def __init__(
        self,
        name: str = "claude",
        *,
        missing_binary: bool = False,
        run_handler: Callable[[CaseSpec, StagedWorkspace, str, RunOptions], CanonicalTrace]
        | None = None,
    ) -> None:
        self.name = name
        self._missing_binary = missing_binary
        self._run_handler = run_handler
        self._lock = threading.Lock()
        self.recorded_runs: list[tuple[str, str, str, RunOptions]] = []

    def check_available(self, binary_path: str | None = None) -> Path:
        del binary_path
        if self._missing_binary:
            raise MissingBinaryError(f"missing {self.name} binary")
        return Path(f"/usr/local/bin/{self.name}")

    def run(
        self,
        case: CaseSpec,
        staged: StagedWorkspace,
        arm: str,
        options: RunOptions,
    ) -> CanonicalTrace:
        with self._lock:
            self.recorded_runs.append((case.name, self.name, arm, options))
        if self._run_handler is not None:
            return self._run_handler(case, staged, arm, options)
        return CanonicalTrace(
            case_id=case.name,
            harness=self.name,
            arm=arm,
            exit_status=0,
            tool_invocations=(ToolInvocation(tool="Read", input={"file_path": "README.md"}),),
            assistant_final_message="ok",
            full_trace_text="assistant: ok",
            rate_limited=False,
            timed_out=False,
            workspace_snapshot=None,
            duration_seconds=0.01,
            schema_version=SCHEMA_VERSION,
        )


class _FakeJudge(JudgeBackend):
    """In-memory JudgeBackend double for CLI orchestrator tests."""

    def __init__(
        self,
        name: str = "claude",
        *,
        model: str | None = None,
        missing_binary: bool = False,
        vote_handler: Callable[[str, str], JudgeVote] | None = None,
    ) -> None:
        self.name = name
        self.model = model
        self._missing_binary = missing_binary
        self._vote_handler = vote_handler
        self._lock = threading.Lock()
        self.recorded_votes: list[tuple[str, str]] = []

    def check_available(self) -> Path:
        if self._missing_binary:
            raise MissingJudgeBinaryError(f"missing {self.name} judge binary")
        return Path(f"/usr/local/bin/{self.name}")

    def vote(self, criteria: str, subject: str) -> JudgeVote:
        with self._lock:
            self.recorded_votes.append((criteria, subject))
        if self._vote_handler is not None:
            return self._vote_handler(criteria, subject)
        return JudgeVote(passed=True, raw_output="PASS")


class _CliFixtureMixin:
    """Helpers for creating isolated eval directories, staged workspaces, and doubles."""

    def _create_temp_dir(self) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return Path(tmp.name)

    def _write_case(
        self,
        eval_dir: Path,
        case_name: str,
        *,
        graders: dict[str, str] | None = None,
        skip_block: str | None = None,
        prompt_text: str = "Fix the issue.\n",
        case_yaml_override: str | None = None,
        prompt_md_override: str | None = None,
        create_case_yaml: bool = True,
    ) -> Path:
        case_dir = eval_dir / case_name
        case_dir.mkdir(parents=True, exist_ok=True)
        if create_case_yaml:
            if case_yaml_override is not None:
                (case_dir / "case.yaml").write_text(case_yaml_override, encoding="utf-8")
            else:
                skip_text = f"skip:\n{skip_block}" if skip_block else ""
                (case_dir / "case.yaml").write_text(
                    f'schema_version: "1.1"\nname: {case_name}\n'
                    f"context:\n  scaffold_script: scaffold.sh\n{skip_text}",
                    encoding="utf-8",
                )
        if prompt_md_override is not None:
            (case_dir / "prompt.md").write_text(prompt_md_override, encoding="utf-8")
        else:
            (case_dir / "prompt.md").write_text(
                f"---\nmax_turns: 5\nallowed_tools: [Read, Bash]\n---\n\n{prompt_text}",
                encoding="utf-8",
            )
        (case_dir / "scaffold.sh").write_text("#!/bin/sh\necho ok\n", encoding="utf-8")
        graders_dir = case_dir / "graders"
        graders_dir.mkdir(exist_ok=True)
        grader_map = (
            graders
            if graders is not None
            else {
                "check-ok.md": (
                    "---\n"
                    "type: regex\n"
                    "arm: both\n"
                    "target: last_message\n"
                    "pattern: 'ok'\n"
                    "flags: ''\n"
                    "match: contains\n"
                    "---\n"
                    "Final message must contain ok.\n"
                )
            }
        )
        for filename, content in grader_map.items():
            (graders_dir / filename).write_text(content, encoding="utf-8")
        return case_dir

    def _make_stage_tracker(
        self, base_tmp: Path
    ) -> tuple[Callable[..., StagedWorkspace], list[Path], list[Path]]:
        created: list[Path] = []
        cleaned: list[Path] = []
        lock = threading.Lock()
        counter = [0]

        def _stage_fn(case: CaseSpec, repo_root: Path, **kwargs: Any) -> StagedWorkspace:
            del repo_root, kwargs
            with lock:
                idx = counter[0]
                counter[0] += 1
                run_root = base_tmp / f"staged-{case.name}-{idx}"
                created.append(run_root)
            workspace_dir = run_root / "workspace"
            home_dir = run_root / "home"
            bin_dir = home_dir / "bin"
            workspace_dir.mkdir(parents=True, exist_ok=True)
            bin_dir.mkdir(parents=True, exist_ok=True)
            return _TrackingStagedWorkspace(
                run_root=run_root,
                workspace_dir=workspace_dir,
                home_dir=home_dir,
                bin_dir=bin_dir,
                cleaned_paths=cleaned,
                lock=lock,
            )

        return _stage_fn, created, cleaned

    def _make_adapter_resolver(
        self, adapters: dict[str, HarnessAdapter]
    ) -> Callable[[str], HarnessAdapter]:
        def _resolve(name: str) -> HarnessAdapter:
            adapter = adapters.get(name)
            if adapter is None:
                raise UnsupportedAdapterError(f"unsupported adapter: {name}")
            return adapter

        return _resolve

    def _make_judge_resolver(
        self,
        judge: JudgeBackend | None = None,
        recorded_calls: list[tuple[str, str | None]] | None = None,
    ) -> Callable[..., JudgeBackend | None]:
        def _resolve(name: str, model: str | None = None, **kwargs: Any) -> JudgeBackend | None:
            del kwargs
            if recorded_calls is not None:
                recorded_calls.append((name, model))
            if name == "none":
                return None
            return judge

        return _resolve

    def _make_trace(
        self,
        *,
        case_id: str,
        harness: str = "claude",
        arm: str = "with",
        final_message: str = "ok",
        rate_limited: bool = False,
        exit_status: int | None = None,
        timed_out: bool = False,
    ) -> CanonicalTrace:
        resolved_exit_status = (1 if rate_limited else 0) if exit_status is None else exit_status
        return CanonicalTrace(
            case_id=case_id,
            harness=harness,
            arm=arm,
            exit_status=resolved_exit_status,
            tool_invocations=(),
            assistant_final_message=final_message,
            full_trace_text=final_message,
            rate_limited=rate_limited,
            timed_out=timed_out,
            workspace_snapshot=None,
            duration_seconds=0.01,
            schema_version=SCHEMA_VERSION,
        )

    def _make_checkpoint_record(
        self,
        *,
        case_id: str,
        harness: str = "claude",
        arm: str = "with",
        run_index: int = 0,
        judge: str = "none",
        score: float | None = 1.0,
        passed: bool | None = True,
        unscored: bool = False,
        final_message: str = "ok",
        exit_status: int | None = None,
        timed_out: bool = False,
    ) -> CheckpointRecord:
        return CheckpointRecord(
            run_key=RunKey(
                case_id=case_id,
                harness=harness,
                arm=arm,
                run_index=run_index,
                judge=judge,
            ),
            trace=self._make_trace(
                case_id=case_id,
                harness=harness,
                arm=arm,
                final_message=final_message,
                exit_status=exit_status,
                timed_out=timed_out,
            ),
            grader_results=(
                GraderResult(
                    name="check-ok",
                    grader_type="regex",
                    passed=passed,
                    skipped=False,
                    details="ok",
                    votes=(),
                ),
            ),
            score=score,
            passed=passed,
            unscored=unscored,
            timestamp="2026-12-15T06:00:00Z",
            schema_version=SCHEMA_VERSION,
        )

    def _read_report(self, output_dir: Path) -> AggregateReport:
        payload = json.loads((output_dir / REPORT_FILENAME).read_text(encoding="utf-8"))
        return AggregateReport.from_dict(payload)

    def _expected_fingerprint(
        self,
        *,
        repo_root: Path,
        eval_dir: Path,
        harnesses: tuple[str, ...] = ("claude",),
        harness_models: dict[str, str | None] | None = None,
        judge: str = "none",
        judge_model: str | None = None,
        timeout_seconds: int = 300,
        opencode_config: str | None = None,
    ) -> dict[str, Any]:
        """Build the fingerprint with the arguments the CLI uses for the same flags."""
        models = harness_models or {}
        return build_fingerprint(
            repo_root=repo_root,
            cases=load_cases(eval_dir),
            harness_models={name: models.get(name) for name in harnesses},
            judge=judge,
            judge_model=judge_model,
            timeout_seconds=timeout_seconds,
            opencode_config=resolve_opencode_config_path(opencode_config),
            env=os.environ,
        )

    def _write_configuration_meta(
        self,
        output_dir: Path,
        *,
        repo_root: Path,
        eval_dir: Path,
        harnesses: tuple[str, ...] = ("claude",),
        harness_models: dict[str, str | None] | None = None,
        judge: str = "none",
        judge_model: str | None = None,
        timeout_seconds: int = 300,
        opencode_config: str | None = None,
        max_runs: int | None = None,
    ) -> dict[str, Any]:
        """Write checkpoint.meta.json with the fingerprint the CLI would save for these flags."""
        fingerprint = self._expected_fingerprint(
            repo_root=repo_root,
            eval_dir=eval_dir,
            harnesses=harnesses,
            harness_models=harness_models,
            judge=judge,
            judge_model=judge_model,
            timeout_seconds=timeout_seconds,
            opencode_config=opencode_config,
        )
        output_dir.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema_version": META_SCHEMA_VERSION,
            "fingerprint": fingerprint,
            "max_runs": max_runs,
        }
        (output_dir / META_FILENAME).write_text(
            json.dumps(payload, sort_keys=True, indent=2) + "\n",
            encoding="utf-8",
        )
        return fingerprint

    def _finished_checkpoint_lines(self, output_dir: Path) -> list[str]:
        """Return the checkpoint lines that are finished records (no status key)."""
        lines = (output_dir / CHECKPOINT_FILENAME).read_text(encoding="utf-8").splitlines()
        return [line for line in lines if "status" not in json.loads(line)]

    def _start_blocking_child(self, argv: list[str], root: Path) -> subprocess.Popen[str]:
        """Start a CLI child that blocks inside its adapter; return it while it still runs."""
        marker = root / "child-started.marker"
        env = dict(
            os.environ,
            CHILD_MARKER=str(marker),
            CHILD_TMP=str(root / "child-tmp"),
            CHILD_REPO_ROOT=str(root),
        )
        child = subprocess.Popen(
            [sys.executable, "-B", "-c", BLOCKING_CHILD_SCRIPT, *argv],
            cwd=str(REPO_ROOT),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        self.addCleanup(self._stop_child, child)
        deadline = time.monotonic() + MARKER_WAIT_SECONDS
        while not marker.exists() and child.poll() is None and time.monotonic() < deadline:
            time.sleep(CHILD_POLL_SECONDS)
        self.assertTrue(marker.exists(), "child never reached the adapter")
        return child

    def _stop_child(self, child: subprocess.Popen[str]) -> None:
        if child.poll() is None:
            child.kill()
            child.communicate(timeout=CHILD_TIMEOUT_SECONDS)


class TestCliParserContract(unittest.TestCase):
    """Verify CLI parser flags, defaults, and required option handling."""

    def test_BuildParser_MinimalRequiredFlags_AppliesExpectedDefaults(self) -> None:
        # Arrange
        argv = ["--harness", "claude", "--output-dir", "/tmp/eval-out"]
        expected_eval_dir = "evals"
        expected_cases: list[str] = []
        expected_ablation = "with"
        expected_judge = "none"
        expected_runs = 1
        expected_concurrency = 1
        expected_threshold = 1.0
        expected_timeout = 300
        expected_output_dir = "/tmp/eval-out"

        # Act
        args = build_parser().parse_args(argv)

        # Assert
        self.assertEqual(str(args.eval_dir), expected_eval_dir)
        self.assertEqual(list(args.case), expected_cases)
        self.assertEqual(str(args.output_dir), expected_output_dir)
        self.assertEqual(args.ablation, expected_ablation)
        self.assertEqual(args.judge, expected_judge)
        self.assertIsNone(args.judge_model)
        self.assertEqual(args.runs, expected_runs)
        self.assertFalse(args.no_resume)
        self.assertFalse(args.retry_errors)
        self.assertFalse(args.include_skipped)
        self.assertEqual(args.concurrency, expected_concurrency)
        self.assertEqual(args.threshold, expected_threshold)
        self.assertEqual(args.timeout, expected_timeout)
        self.assertIsNone(args.claude_model)
        self.assertIsNone(args.agy_model)
        self.assertIsNone(args.opencode_model)
        self.assertIsNone(args.opencode_config)
        self.assertFalse(args.keep_temp)

    def test_BuildParser_AllExplicitFlags_ParsesEveryOptionCorrectly(self) -> None:
        # Arrange
        argv = [
            "--eval-dir",
            "custom-evals",
            "--case",
            "alpha*",
            "--case",
            "beta*",
            "--harness",
            "claude",
            "--harness",
            "agy",
            "--ablation",
            "with-without",
            "--judge",
            "agy",
            "--judge-model",
            "judge-fast",
            "--runs",
            "3",
            "--output-dir",
            "/tmp/out-explicit",
            "--no-resume",
            "--retry-errors",
            "--include-skipped",
            "--concurrency",
            "4",
            "--threshold",
            "0.75",
            "--timeout",
            "120",
            "--claude-model",
            "sonnet",
            "--agy-model",
            "gemini-pro",
            "--opencode-model",
            "steamdeck/qwen4-35b-a3b",
            "--opencode-config",
            "/tmp/opencode.json",
            "--keep-temp",
        ]
        expected_cases = ["alpha*", "beta*"]
        expected_harnesses = ["claude", "agy"]
        expected_eval_dir = "custom-evals"
        expected_ablation = "with-without"
        expected_judge = "agy"
        expected_judge_model = "judge-fast"
        expected_runs = 3
        expected_output_dir = "/tmp/out-explicit"
        expected_concurrency = 4
        expected_threshold = 0.75
        expected_timeout = 120
        expected_claude_model = "sonnet"
        expected_agy_model = "gemini-pro"
        expected_opencode_model = "steamdeck/qwen4-35b-a3b"
        expected_opencode_config = "/tmp/opencode.json"

        # Act
        args = build_parser().parse_args(argv)

        # Assert
        self.assertEqual(str(args.eval_dir), expected_eval_dir)
        self.assertEqual(list(args.case), expected_cases)
        self.assertEqual(list(args.harness), expected_harnesses)
        self.assertEqual(args.ablation, expected_ablation)
        self.assertEqual(args.judge, expected_judge)
        self.assertEqual(args.judge_model, expected_judge_model)
        self.assertEqual(args.runs, expected_runs)
        self.assertEqual(str(args.output_dir), expected_output_dir)
        self.assertTrue(args.no_resume)
        self.assertTrue(args.retry_errors)
        self.assertTrue(args.include_skipped)
        self.assertEqual(args.concurrency, expected_concurrency)
        self.assertEqual(args.threshold, expected_threshold)
        self.assertEqual(args.timeout, expected_timeout)
        self.assertEqual(args.claude_model, expected_claude_model)
        self.assertEqual(args.agy_model, expected_agy_model)
        self.assertEqual(args.opencode_model, expected_opencode_model)
        self.assertEqual(args.opencode_config, expected_opencode_config)
        self.assertTrue(args.keep_temp)

    def test_BuildParser_OpencodeFlags_DefaultsToNoneAndRejectsOpencodeJudge(self) -> None:
        # Arrange
        parser = build_parser()
        default_argv = ["--harness", "opencode", "--output-dir", "/tmp/out"]
        invalid_judge_argv = [
            "--harness",
            "opencode",
            "--output-dir",
            "/tmp/out",
            "--judge",
            "opencode",
        ]
        expected_exit_code = 2

        # Act
        default_args = parser.parse_args(default_argv)
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as ctx:
                parser.parse_args(invalid_judge_argv)

        # Assert
        self.assertIsNone(default_args.opencode_model)
        self.assertIsNone(default_args.opencode_config)
        self.assertEqual(ctx.exception.code, expected_exit_code)

    def test_BuildParser_MissingRequiredOrInvalidChoices_ExitsWithCode2(self) -> None:
        # Arrange
        invalid_invocations = [
            ["--output-dir", "/tmp/out"],
            ["--harness", "claude"],
            ["--harness", "claude", "--output-dir", "/tmp/out", "--ablation", "invalid"],
            ["--harness", "claude", "--output-dir", "/tmp/out", "--judge", "invalid"],
        ]
        expected_exit_code = 2
        parser = build_parser()

        # Act & Assert
        for argv in invalid_invocations:
            with self.subTest(argv=argv):
                with contextlib.redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as ctx:
                        parser.parse_args(argv)
                self.assertEqual(ctx.exception.code, expected_exit_code)

    def test_Main_HelpFlag_ExitsZeroAndWritesUsage(self) -> None:
        # Arrange
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_PASS
        expected_usage_token = "--harness"

        # Act
        exit_code = main(["--help"], stdout=stdout, stderr=stderr)

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertIn(expected_usage_token, stdout.getvalue())

    def test_Main_UnknownFlag_ExitsErrorAndWritesStderr(self) -> None:
        # Arrange
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_ERROR
        expected_error_token = "error:"

        # Act
        exit_code = main(["--unknown-flag"], stdout=stdout, stderr=stderr)

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertIn(expected_error_token, stderr.getvalue())

    def test_BuildParser_MinimalRequiredFlags_JudgeUrlDefaultsToNone(self) -> None:
        # Arrange
        argv = ["--harness", "claude", "--output-dir", "/tmp/o"]

        # Act
        args = build_parser().parse_args(argv)

        # Assert
        self.assertTrue(hasattr(args, "judge_url"))
        self.assertIsNone(args.judge_url)

    def test_BuildParser_LocalJudgeFlags_ParsesJudgeUrlAndJudgeModel(self) -> None:
        # Arrange
        expected_judge = "local"
        expected_judge_url = "http://127.0.0.1:8080"
        expected_judge_model = "local-qwen"
        argv = [
            "--harness",
            "claude",
            "--output-dir",
            "/tmp/o",
            "--judge",
            expected_judge,
            "--judge-url",
            expected_judge_url,
            "--judge-model",
            expected_judge_model,
        ]

        # Act
        args = build_parser().parse_args(argv)

        # Assert
        self.assertEqual(args.judge, expected_judge)
        self.assertEqual(args.judge_url, expected_judge_url)
        self.assertEqual(args.judge_model, expected_judge_model)

    def test_Main_HelpFlag_DocumentsLocalJudgeUrlAndModelInPlainAscii(self) -> None:
        # Arrange
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_PASS
        expected_tokens = ("local", "--judge-url", "--judge-model")

        # Act
        exit_code = main(["--help"], stdout=stdout, stderr=stderr)
        help_text = stdout.getvalue()

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertTrue(help_text.isascii())
        for token in expected_tokens:
            self.assertIn(token, help_text)
        self.assertTrue(
            '"default"' in help_text
            or "'default'" in help_text
            or "EVAL_JUDGE_URL" in help_text
        )


class TestCliCompletionAndAblation(_CliFixtureMixin, unittest.TestCase):
    """Verify normal completion exit codes, workspace cleanup, ablation, and model wiring."""

    def test_Main_ScoredRunsMeetThreshold_ExitsPassWritesReportAndPrintsAsciiTable(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-alpha")
        self._write_case(eval_dir, "case-beta")
        adapter = _FakeAdapter("claude")
        stage_fn, created_workspaces, cleaned_workspaces = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_PASS
        expected_total_runs = 2
        expected_table_tokens = ("case-alpha", "case-beta", "claude")

        # Act
        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
            judge_resolver=self._make_judge_resolver(),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertTrue((output_dir / REPORT_FILENAME).is_file())
        report = self._read_report(output_dir)
        self.assertEqual(report.total_runs, expected_total_runs)
        self.assertTrue(report.meets_threshold)
        table_output = stdout.getvalue()
        self.assertTrue(bool(table_output.strip()))
        self.assertTrue(table_output.isascii())
        for token in expected_table_tokens:
            self.assertIn(token, table_output)
        self.assertEqual(cleaned_workspaces, created_workspaces)
        self.assertTrue(all(not path.exists() for path in created_workspaces))

    def test_Main_ScoredRunsBelowThreshold_ExitsBelowThresholdAndWritesReport(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-pass")
        self._write_case(eval_dir, "case-fail")
        adapter = _FakeAdapter(
            "claude",
            run_handler=lambda case, staged, arm, opts: self._make_trace(
                case_id=case.name,
                arm=arm,
                final_message="ok" if case.name == "case-pass" else "nope",
            ),
        )
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_BELOW_THRESHOLD
        expected_total_runs = 2

        # Act
        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--output-dir",
                str(output_dir),
                "--threshold",
                "1.0",
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
            judge_resolver=self._make_judge_resolver(),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        report = self._read_report(output_dir)
        self.assertEqual(report.total_runs, expected_total_runs)
        self.assertFalse(report.meets_threshold)
        self.assertTrue(stdout.getvalue().isascii())

    def test_Main_KeepTempFlag_PreservesStagedWorkspacesWithoutCleanup(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-alpha")
        adapter = _FakeAdapter("claude")
        stage_fn, created_workspaces, cleaned_workspaces = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_PASS
        expected_cleaned: list[Path] = []
        expected_created_count = 1

        # Act
        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--output-dir",
                str(output_dir),
                "--keep-temp",
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
            judge_resolver=self._make_judge_resolver(),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertEqual(len(created_workspaces), expected_created_count)
        self.assertEqual(cleaned_workspaces, expected_cleaned)
        self.assertTrue(all(path.exists() for path in created_workspaces))

    def test_Main_AblationWithWithout_ComputesDeltaAndGatesThresholdOnWithArm(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-ablation")
        adapter = _FakeAdapter(
            "claude",
            run_handler=lambda case, staged, arm, opts: self._make_trace(
                case_id=case.name,
                arm=arm,
                final_message="ok" if arm == "with" else "missing",
            ),
        )
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_PASS
        expected_total_runs = 2
        expected_delta = 1.0
        expected_arms = ["with", "without"]

        # Act
        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--ablation",
                "with-without",
                "--output-dir",
                str(output_dir),
                "--threshold",
                "1.0",
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
            judge_resolver=self._make_judge_resolver(),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        observed_arms = sorted(entry[2] for entry in adapter.recorded_runs)
        self.assertEqual(observed_arms, expected_arms)
        report = self._read_report(output_dir)
        self.assertEqual(report.total_runs, expected_total_runs)
        self.assertTrue(report.meets_threshold)
        self.assertEqual(report.cases["case-ablation"]["claude"]["ablation_delta"], expected_delta)
        self.assertEqual(report.summary["by_harness"]["claude"]["ablation_delta"], expected_delta)

    def test_Main_ModelTimeoutAndMultiHarnessFlags_ForwardsOptionsToAdaptersAndJudge(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        llm_grader = {
            "check-llm.md": (
                "---\n"
                "type: llm\n"
                "arm: both\n"
                "focus: last_message\n"
                "---\n"
                "Check answer quality.\n"
            )
        }
        self._write_case(eval_dir, "case-wire", graders=llm_grader)
        claude_adapter = _FakeAdapter("claude")
        agy_adapter = _FakeAdapter("agy")
        judge = _FakeJudge("claude", model="judge-custom")
        judge_calls: list[tuple[str, str | None]] = []
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_PASS
        expected_claude_model = "claude-sonnet-4-6"
        expected_agy_model = "gemini-custom"
        expected_judge_calls = [("claude", "judge-custom")]
        expected_run_count = 1
        expected_unscored_runs = 0
        expected_timeout = 180

        # Act
        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude,agy",
                "--judge",
                "claude",
                "--judge-model",
                "judge-custom",
                "--claude-model",
                "claude-sonnet-4-6",
                "--agy-model",
                "gemini-custom",
                "--timeout",
                "180",
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver(
                {"claude": claude_adapter, "agy": agy_adapter}
            ),
            judge_resolver=self._make_judge_resolver(judge=judge, recorded_calls=judge_calls),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertEqual(len(claude_adapter.recorded_runs), expected_run_count)
        self.assertEqual(claude_adapter.recorded_runs[0][3].model, expected_claude_model)
        self.assertEqual(claude_adapter.recorded_runs[0][3].timeout_seconds, expected_timeout)
        self.assertEqual(len(agy_adapter.recorded_runs), expected_run_count)
        self.assertEqual(agy_adapter.recorded_runs[0][3].model, expected_agy_model)
        self.assertEqual(agy_adapter.recorded_runs[0][3].timeout_seconds, expected_timeout)
        self.assertEqual(judge_calls, expected_judge_calls)
        report = self._read_report(output_dir)
        self.assertEqual(report.summary["unscored_runs"], expected_unscored_runs)

    def test_Main_RunsTwo_ExecutesBothRunIndicesAndWritesTwoRecords(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-alpha")
        adapter = _FakeAdapter("claude")
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_PASS
        expected_run_count = 2
        expected_run_indices = [0, 1]

        # Act
        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--runs",
                "2",
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
            judge_resolver=self._make_judge_resolver(),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertEqual(len(adapter.recorded_runs), expected_run_count)
        completed_keys = sorted(
            key.run_index for key in CheckpointStore(output_dir).load_completed()
        )
        self.assertEqual(completed_keys, expected_run_indices)
        report = self._read_report(output_dir)
        self.assertEqual(report.total_runs, expected_run_count)

    def test_Main_RelativeEvalDir_ResolvesAgainstRepoRoot(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "custom-evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-relative")
        adapter = _FakeAdapter("claude")
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_PASS
        expected_total_runs = 1
        expected_case_keys = ["case-relative"]

        # Act
        exit_code = main(
            [
                "--eval-dir",
                "custom-evals",
                "--harness",
                "claude",
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
            judge_resolver=self._make_judge_resolver(),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        report = self._read_report(output_dir)
        self.assertEqual(report.total_runs, expected_total_runs)
        self.assertEqual(list(report.cases.keys()), expected_case_keys)

    def test_Main_OpencodeModelAndConfigFlags_ForwardsOptionsAndWritesArtifacts(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        config_file = root / "opencode.json"
        config_file.write_text('{"model":"steamdeck/qwen4-35b-a3b"}\n', encoding="utf-8")
        self._write_case(eval_dir, "case-opencode")
        opencode_adapter = _FakeAdapter("opencode")
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_PASS
        expected_model = "steamdeck/qwen4-35b-a3b"
        expected_config = str(config_file)
        expected_total_runs = 1

        # Act
        with mock.patch.dict(os.environ, {"EVAL_OPENCODE_CONFIG": ""}):
            exit_code = main(
                [
                    "--eval-dir",
                    str(eval_dir),
                    "--harness",
                    "opencode",
                    "--opencode-model",
                    expected_model,
                    "--opencode-config",
                    expected_config,
                    "--output-dir",
                    str(output_dir),
                ],
                adapter_resolver=self._make_adapter_resolver({"opencode": opencode_adapter}),
                judge_resolver=self._make_judge_resolver(),
                stage_fn=stage_fn,
                repo_root=root,
                stdout=stdout,
                stderr=stderr,
            )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertEqual(len(opencode_adapter.recorded_runs), expected_total_runs)
        recorded_options = opencode_adapter.recorded_runs[0][3]
        self.assertEqual(recorded_options.model, expected_model)
        self.assertEqual(recorded_options.opencode_config, expected_config)
        self.assertTrue((output_dir / CHECKPOINT_FILENAME).is_file())
        self.assertTrue((output_dir / REPORT_FILENAME).is_file())
        completed = CheckpointStore(output_dir).load_completed()
        self.assertEqual(len(completed), expected_total_runs)
        report = self._read_report(output_dir)
        self.assertEqual(report.total_runs, expected_total_runs)
        self.assertTrue(report.meets_threshold)


class TestCliFailFastValidation(_CliFixtureMixin, unittest.TestCase):
    """Verify fail-fast EXIT_ERROR behavior with stderr diagnostics and zero adapter runs."""

    def test_Main_UnsupportedAdapterName_ExitsErrorWithDiagnosticAndZeroRuns(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        self._write_case(eval_dir, "case-alpha")
        claude_adapter = _FakeAdapter("claude")
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        expected_exit = EXIT_ERROR
        expected_runs: list[Any] = []
        unsupported_names = ["local"]
        results: list[tuple[str, int, str]] = []

        # Act
        for bad_harness in unsupported_names:
            stdout = io.StringIO()
            stderr = io.StringIO()
            exit_code = main(
                [
                    "--eval-dir",
                    str(eval_dir),
                    "--harness",
                    bad_harness,
                    "--output-dir",
                    str(root / f"out-{bad_harness}"),
                ],
                adapter_resolver=self._make_adapter_resolver({"claude": claude_adapter}),
                judge_resolver=self._make_judge_resolver(),
                stage_fn=stage_fn,
                repo_root=root,
                stdout=stdout,
                stderr=stderr,
            )
            results.append((bad_harness, exit_code, stderr.getvalue()))

        # Assert
        for bad_harness, exit_code, err_text in results:
            with self.subTest(harness=bad_harness):
                self.assertEqual(exit_code, expected_exit)
                self.assertTrue(bool(err_text.strip()))
        self.assertEqual(claude_adapter.recorded_runs, expected_runs)

    def test_Main_MissingHarnessBinary_ExitsErrorWithDiagnosticAndZeroRuns(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-alpha")
        adapter = _FakeAdapter("claude", missing_binary=True)
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_ERROR
        expected_runs: list[Any] = []

        # Act
        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
            judge_resolver=self._make_judge_resolver(),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertTrue(bool(stderr.getvalue().strip()))
        self.assertEqual(adapter.recorded_runs, expected_runs)

    def test_Main_RuntimeAdapterError_ExitsErrorWritesStderrAndCleansStagedWorkspace(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-alpha")
        expected_error_detail = "adapter execution crashed"

        def _failing_run(
            case: CaseSpec,
            staged: StagedWorkspace,
            arm: str,
            opts: RunOptions,
        ) -> CanonicalTrace:
            del case, staged, arm, opts
            raise AdapterError(expected_error_detail)

        adapter = _FakeAdapter("claude", run_handler=_failing_run)
        stage_fn, created_workspaces, cleaned_workspaces = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_ERROR
        expected_staged_count = 1

        # Act
        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
            judge_resolver=self._make_judge_resolver(),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertIn(expected_error_detail, stderr.getvalue())
        self.assertEqual(len(created_workspaces), expected_staged_count)
        self.assertEqual(cleaned_workspaces, created_workspaces)
        self.assertTrue(all(not path.exists() for path in created_workspaces))

    def test_Main_WriteReportRaisesOsError_ExitsErrorWithStderrDiagnostic(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-alpha")
        adapter = _FakeAdapter("claude")
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_ERROR
        expected_error_prefix = "Error: failed to write report: disk full"

        # Act
        with mock.patch(
            "tools.eval_runner.cli.write_report",
            side_effect=OSError("disk full"),
        ):
            exit_code = main(
                [
                    "--eval-dir",
                    str(eval_dir),
                    "--harness",
                    "claude",
                    "--output-dir",
                    str(output_dir),
                ],
                adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
                judge_resolver=self._make_judge_resolver(),
                stage_fn=stage_fn,
                repo_root=root,
                stdout=stdout,
                stderr=stderr,
            )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertIn(expected_error_prefix, stderr.getvalue())

    def test_Main_MissingJudgeBinary_ExitsErrorWithDiagnosticAndZeroRuns(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-alpha")
        adapter = _FakeAdapter("claude")
        judge = _FakeJudge("claude", missing_binary=True)
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_ERROR
        expected_runs: list[Any] = []

        # Act
        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--judge",
                "claude",
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
            judge_resolver=self._make_judge_resolver(judge=judge),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertTrue(bool(stderr.getvalue().strip()))
        self.assertEqual(adapter.recorded_runs, expected_runs)

    def test_Main_InvalidNumericBounds_ExitsErrorWithDiagnosticAndZeroRuns(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        self._write_case(eval_dir, "case-alpha")
        adapter = _FakeAdapter("claude")
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        invalid_flag_sets = [
            ["--concurrency", "0"],
            ["--runs", "0"],
            ["--threshold", "1.5"],
            ["--threshold", "-0.1"],
            ["--timeout", "0"],
        ]
        expected_exit = EXIT_ERROR
        expected_runs: list[Any] = []
        results: list[tuple[list[str], int, str]] = []

        # Act
        for extra_flags in invalid_flag_sets:
            stdout = io.StringIO()
            stderr = io.StringIO()
            code = main(
                [
                    "--eval-dir",
                    str(eval_dir),
                    "--harness",
                    "claude",
                    "--output-dir",
                    str(root / "out"),
                    *extra_flags,
                ],
                adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
                judge_resolver=self._make_judge_resolver(),
                stage_fn=stage_fn,
                repo_root=root,
                stdout=stdout,
                stderr=stderr,
            )
            results.append((extra_flags, code, stderr.getvalue()))

        # Assert
        for extra_flags, code, err_text in results:
            with self.subTest(flags=extra_flags):
                self.assertEqual(code, expected_exit)
                self.assertTrue(bool(err_text.strip()))
        self.assertEqual(adapter.recorded_runs, expected_runs)

    def test_Main_UnmatchedCaseGlob_ExitsErrorWithDiagnosticAndZeroRuns(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-alpha")
        adapter = _FakeAdapter("claude")
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_ERROR
        expected_runs: list[Any] = []

        # Act
        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--case",
                "nonexistent-*",
                "--harness",
                "claude",
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
            judge_resolver=self._make_judge_resolver(),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertTrue(bool(stderr.getvalue().strip()))
        self.assertEqual(adapter.recorded_runs, expected_runs)

    def test_Main_MalformedCaseOrMissingCaseYaml_ExitsErrorWithDiagnosticAndZeroRuns(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        bad_frontmatter_dir = root / "evals-bad-fm"
        self._write_case(
            bad_frontmatter_dir,
            "case-bad-fm",
            prompt_md_override="no frontmatter fence here\n",
        )
        missing_yaml_dir = root / "evals-no-yaml"
        self._write_case(
            missing_yaml_dir,
            "case-no-yaml",
            create_case_yaml=False,
        )
        adapter = _FakeAdapter("claude")
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        expected_exit = EXIT_ERROR
        expected_runs: list[Any] = []
        observed: list[tuple[str, int, str]] = []

        # Act
        for label, target_dir in (
            ("bad_frontmatter", bad_frontmatter_dir),
            ("missing_case_yaml", missing_yaml_dir),
        ):
            stdout = io.StringIO()
            stderr = io.StringIO()
            code = main(
                [
                    "--eval-dir",
                    str(target_dir),
                    "--harness",
                    "claude",
                    "--output-dir",
                    str(root / f"out-{label}"),
                ],
                adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
                judge_resolver=self._make_judge_resolver(),
                stage_fn=stage_fn,
                repo_root=root,
                stdout=stdout,
                stderr=stderr,
            )
            observed.append((label, code, stderr.getvalue()))

        # Assert
        for label, code, err_text in observed:
            with self.subTest(case=label):
                self.assertEqual(code, expected_exit)
                self.assertTrue(bool(err_text.strip()))
        self.assertEqual(adapter.recorded_runs, expected_runs)

    def test_Main_CorruptedNonTrailingCheckpointLine_ExitsErrorWithDiagnosticAndZeroRuns(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        output_dir.mkdir(parents=True, exist_ok=True)
        self._write_case(eval_dir, "case-alpha")
        valid_line = json.dumps(
            self._make_checkpoint_record(case_id="case-alpha").to_dict(),
            separators=(",", ":"),
        )
        self._write_configuration_meta(output_dir, repo_root=root, eval_dir=eval_dir)
        (output_dir / CHECKPOINT_FILENAME).write_text(
            f"{valid_line}\n{{corrupted-non-trailing-json\n{valid_line}\n",
            encoding="utf-8",
        )
        adapter = _FakeAdapter("claude")
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_ERROR
        expected_line_text = "line 2"
        expected_runs: list[Any] = []

        # Act
        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
            judge_resolver=self._make_judge_resolver(),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertTrue(bool(stderr.getvalue().strip()))
        self.assertIn(expected_line_text, stderr.getvalue())
        self.assertEqual(adapter.recorded_runs, expected_runs)

    def test_Main_InvalidExplicitOpencodeConfig_ExitsErrorAtPreflightWithZeroRuns(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        self._write_case(eval_dir, "case-alpha")
        valid_env_config = root / "valid-env-opencode.json"
        valid_env_config.write_text("{}\n", encoding="utf-8")
        config_dir = root / "config-dir"
        config_dir.mkdir()
        nonexistent_config = root / "missing-opencode.json"
        invalid_cases = [
            ("opencode", ""),
            ("opencode", "   "),
            ("opencode", str(nonexistent_config)),
            ("opencode", str(config_dir)),
            ("claude", ""),
            ("claude", str(nonexistent_config)),
        ]
        expected_exit = EXIT_ERROR
        expected_error_token = "missing opencode config file"
        expected_runs: list[Any] = []

        # Act & Assert
        with mock.patch.dict(os.environ, {"EVAL_OPENCODE_CONFIG": str(valid_env_config)}):
            for idx, (harness_name, bad_config) in enumerate(invalid_cases):
                with self.subTest(harness=harness_name, opencode_config=bad_config):
                    adapter = _FakeAdapter(harness_name)
                    stage_fn, created_workspaces, _ = self._make_stage_tracker(root / f"tmp-{idx}")
                    stdout = io.StringIO()
                    stderr = io.StringIO()
                    exit_code = main(
                        [
                            "--eval-dir",
                            str(eval_dir),
                            "--harness",
                            harness_name,
                            "--opencode-config",
                            bad_config,
                            "--output-dir",
                            str(root / f"out-{idx}"),
                        ],
                        adapter_resolver=self._make_adapter_resolver({harness_name: adapter}),
                        judge_resolver=self._make_judge_resolver(),
                        stage_fn=stage_fn,
                        repo_root=root,
                        stdout=stdout,
                        stderr=stderr,
                    )
                    self.assertEqual(exit_code, expected_exit)
                    self.assertIn(expected_error_token, stderr.getvalue())
                    self.assertEqual(adapter.recorded_runs, expected_runs)
                    self.assertEqual(created_workspaces, [])

    def test_Main_OpencodeHarnessInvalidEnvConfig_ExitsErrorAtPreflightWithZeroRuns(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        self._write_case(eval_dir, "case-alpha")
        config_dir = root / "env-config-dir"
        config_dir.mkdir()
        nonexistent_config = root / "env-missing-opencode.json"
        invalid_env_paths = [str(nonexistent_config), str(config_dir)]
        expected_exit = EXIT_ERROR
        expected_error_token = "missing opencode config file"
        expected_runs: list[Any] = []

        # Act & Assert
        for idx, bad_env_path in enumerate(invalid_env_paths):
            with self.subTest(env_config=bad_env_path):
                adapter = _FakeAdapter("opencode")
                stage_fn, created_workspaces, _ = self._make_stage_tracker(root / f"tmp-{idx}")
                stdout = io.StringIO()
                stderr = io.StringIO()
                with mock.patch.dict(os.environ, {"EVAL_OPENCODE_CONFIG": bad_env_path}):
                    exit_code = main(
                        [
                            "--eval-dir",
                            str(eval_dir),
                            "--harness",
                            "opencode",
                            "--output-dir",
                            str(root / f"out-{idx}"),
                        ],
                        adapter_resolver=self._make_adapter_resolver({"opencode": adapter}),
                        judge_resolver=self._make_judge_resolver(),
                        stage_fn=stage_fn,
                        repo_root=root,
                        stdout=stdout,
                        stderr=stderr,
                    )
                self.assertEqual(exit_code, expected_exit)
                self.assertIn(expected_error_token, stderr.getvalue())
                self.assertEqual(adapter.recorded_runs, expected_runs)
                self.assertEqual(created_workspaces, [])

    def test_Main_NonOpencodeHarnessInvalidEnvConfig_IgnoresEnvAndSucceeds(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-alpha")
        claude_adapter = _FakeAdapter("claude")
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        missing_env_path = str(root / "missing-opencode.json")
        expected_exit = EXIT_PASS
        expected_run_count = 1

        # Act
        with mock.patch.dict(os.environ, {"EVAL_OPENCODE_CONFIG": missing_env_path}):
            exit_code = main(
                [
                    "--eval-dir",
                    str(eval_dir),
                    "--harness",
                    "claude",
                    "--output-dir",
                    str(output_dir),
                ],
                adapter_resolver=self._make_adapter_resolver({"claude": claude_adapter}),
                judge_resolver=self._make_judge_resolver(),
                stage_fn=stage_fn,
                repo_root=root,
                stdout=stdout,
                stderr=stderr,
            )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertEqual(len(claude_adapter.recorded_runs), expected_run_count)
        self.assertIsNone(claude_adapter.recorded_runs[0][3].opencode_config)

    def test_Main_OpencodeHarnessValidEnvConfig_PassesPreflightAndExecutesRun(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-alpha")
        valid_env_config = root / "env-opencode.json"
        valid_env_config.write_text('{"provider": "test"}\n', encoding="utf-8")
        opencode_adapter = _FakeAdapter("opencode")
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_PASS
        expected_run_count = 1

        # Act
        with mock.patch.dict(os.environ, {"EVAL_OPENCODE_CONFIG": str(valid_env_config)}):
            exit_code = main(
                [
                    "--eval-dir",
                    str(eval_dir),
                    "--harness",
                    "opencode",
                    "--output-dir",
                    str(output_dir),
                ],
                adapter_resolver=self._make_adapter_resolver({"opencode": opencode_adapter}),
                judge_resolver=self._make_judge_resolver(),
                stage_fn=stage_fn,
                repo_root=root,
                stdout=stdout,
                stderr=stderr,
            )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertEqual(len(opencode_adapter.recorded_runs), expected_run_count)
        self.assertIsNone(opencode_adapter.recorded_runs[0][3].opencode_config)

    def test_Main_OpencodeHarnessUnsetOrEmptyEnvConfig_PassesPreflightAndExecutesRun(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        self._write_case(eval_dir, "case-alpha")
        env_variants: list[tuple[str, dict[str, str]]] = [
            ("unset", {}),
            ("empty", {"EVAL_OPENCODE_CONFIG": ""}),
            ("whitespace", {"EVAL_OPENCODE_CONFIG": "   "}),
        ]
        expected_exit = EXIT_PASS
        expected_run_count = 1

        # Act & Assert
        for idx, (label, overrides) in enumerate(env_variants):
            with self.subTest(env_state=label):
                opencode_adapter = _FakeAdapter("opencode")
                stage_fn, _, _ = self._make_stage_tracker(root / f"tmp-{idx}")
                stdout = io.StringIO()
                stderr = io.StringIO()
                env = dict(os.environ)
                env.pop("EVAL_OPENCODE_CONFIG", None)
                env.update(overrides)
                with mock.patch.dict(os.environ, env, clear=True):
                    exit_code = main(
                        [
                            "--eval-dir",
                            str(eval_dir),
                            "--harness",
                            "opencode",
                            "--output-dir",
                            str(root / f"out-{idx}"),
                        ],
                        adapter_resolver=self._make_adapter_resolver(
                            {"opencode": opencode_adapter}
                        ),
                        judge_resolver=self._make_judge_resolver(),
                        stage_fn=stage_fn,
                        repo_root=root,
                        stdout=stdout,
                        stderr=stderr,
                    )
                self.assertEqual(exit_code, expected_exit)
                self.assertEqual(len(opencode_adapter.recorded_runs), expected_run_count)
                self.assertIsNone(opencode_adapter.recorded_runs[0][3].opencode_config)


class TestCliRateLimitAndResume(_CliFixtureMixin, unittest.TestCase):
    """Verify rate-limit exit codes, partial reports, automatic resume, and report scoping."""

    def test_Main_RateLimitOnFirstRun_ExitsRateLimitedWritesZeroRunReportAndNoCheckpoint(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-01")
        adapter = _FakeAdapter(
            "claude",
            run_handler=lambda case, staged, arm, opts: self._make_trace(
                case_id=case.name,
                arm=arm,
                final_message="429 rate limit exceeded",
                rate_limited=True,
            ),
        )
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_RATE_LIMITED
        expected_total_runs = 0
        expected_completed: dict[RunKey, CheckpointRecord] = {}

        # Act
        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
            judge_resolver=self._make_judge_resolver(),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        report = self._read_report(output_dir)
        self.assertEqual(report.total_runs, expected_total_runs)
        self.assertTrue(stdout.getvalue().isascii())
        self.assertTrue(bool(stdout.getvalue().strip()))
        self.assertEqual(CheckpointStore(output_dir).load_completed(), expected_completed)

    def test_Main_RateLimitMidBatchThenRerun_PersistsCompletedAndResumesRemaining(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        for idx in range(1, 6):
            self._write_case(eval_dir, f"case-0{idx}")
        first_adapter = _FakeAdapter(
            "claude",
            run_handler=lambda case, staged, arm, opts: self._make_trace(
                case_id=case.name,
                arm=arm,
                final_message="429 too many requests" if case.name == "case-03" else "ok",
                rate_limited=(case.name == "case-03"),
            ),
        )
        resume_adapter = _FakeAdapter("claude")
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout_first = io.StringIO()
        stderr_first = io.StringIO()
        stdout_resume = io.StringIO()
        stderr_resume = io.StringIO()
        expected_first_exit = EXIT_RATE_LIMITED
        expected_first_executed = ["case-01", "case-02", "case-03"]
        expected_first_checkpoint_cases = {"case-01", "case-02"}
        expected_first_total_runs = 2
        expected_resume_exit = EXIT_PASS
        expected_resume_executed = ["case-03", "case-04", "case-05"]
        expected_resume_total_runs = 5

        # Act
        first_exit = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--concurrency",
                "1",
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": first_adapter}),
            judge_resolver=self._make_judge_resolver(),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout_first,
            stderr=stderr_first,
        )
        first_report = self._read_report(output_dir)
        first_checkpoint = CheckpointStore(output_dir).load_completed()

        resume_exit = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--concurrency",
                "1",
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": resume_adapter}),
            judge_resolver=self._make_judge_resolver(),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout_resume,
            stderr=stderr_resume,
        )
        resume_report = self._read_report(output_dir)

        # Assert
        self.assertEqual(first_exit, expected_first_exit)
        self.assertEqual([entry[0] for entry in first_adapter.recorded_runs], expected_first_executed)
        self.assertEqual({key.case_id for key in first_checkpoint}, expected_first_checkpoint_cases)
        self.assertEqual(first_report.total_runs, expected_first_total_runs)

        self.assertEqual(resume_exit, expected_resume_exit)
        self.assertEqual([entry[0] for entry in resume_adapter.recorded_runs], expected_resume_executed)
        self.assertEqual(resume_report.total_runs, expected_resume_total_runs)
        self.assertTrue(resume_report.meets_threshold)

    def test_Main_JudgeRateLimitErrorDuringLlmGrading_ExitsRateLimitedPreservesCheckpoint(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        llm_grader = {
            "check-llm.md": (
                "---\n"
                "type: llm\n"
                "arm: both\n"
                "focus: last_message\n"
                "---\n"
                "Evaluate output.\n"
            )
        }
        self._write_case(eval_dir, "case-01", graders=llm_grader)
        self._write_case(eval_dir, "case-02", graders=llm_grader)
        adapter = _FakeAdapter(
            "claude",
            run_handler=lambda case, staged, arm, opts: self._make_trace(
                case_id=case.name,
                arm=arm,
                final_message=case.name,
            ),
        )

        def _judge_vote(criteria: str, subject: str) -> JudgeVote:
            del criteria
            if subject == "case-02":
                raise RateLimitError("judge 429 rate limit")
            return JudgeVote(passed=True, raw_output="PASS")

        judge = _FakeJudge("claude", vote_handler=_judge_vote)
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_RATE_LIMITED
        expected_saved_cases = {"case-01"}
        expected_total_runs = 1

        # Act
        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--judge",
                "claude",
                "--concurrency",
                "1",
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
            judge_resolver=self._make_judge_resolver(judge=judge),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        saved = CheckpointStore(output_dir).load_completed()
        self.assertEqual({key.case_id for key in saved}, expected_saved_cases)
        report = self._read_report(output_dir)
        self.assertEqual(report.total_runs, expected_total_runs)
        self.assertTrue(stdout.getvalue().isascii())

    def test_Main_NoResumeFlag_IgnoresAndResetsPriorCheckpoint(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-01")
        self._write_case(eval_dir, "case-02")
        self._write_configuration_meta(output_dir, repo_root=root, eval_dir=eval_dir)
        CheckpointStore(output_dir).append(
            self._make_checkpoint_record(
                case_id="case-01",
                score=0.0,
                passed=False,
            )
        )
        adapter = _FakeAdapter("claude")
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_PASS
        expected_executed = ["case-01", "case-02"]
        expected_total_runs = 2
        expected_passed_runs = 2

        # Act
        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--no-resume",
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
            judge_resolver=self._make_judge_resolver(),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertEqual(sorted(entry[0] for entry in adapter.recorded_runs), expected_executed)
        report = self._read_report(output_dir)
        self.assertEqual(report.total_runs, expected_total_runs)
        self.assertEqual(report.summary["passed_runs"], expected_passed_runs)
        self.assertTrue(report.meets_threshold)

    def test_Main_CheckpointHasOtherHarnessesJudgesOrRuns_ScopesReportToCurrentInvocation(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-alpha")
        self._write_case(eval_dir, "case-beta")
        self._write_configuration_meta(output_dir, repo_root=root, eval_dir=eval_dir)
        store = CheckpointStore(output_dir)
        store.append(self._make_checkpoint_record(case_id="case-alpha", harness="agy", arm="with", run_index=0, judge="none"))
        store.append(self._make_checkpoint_record(case_id="case-alpha", harness="claude", arm="with", run_index=0, judge="claude"))
        store.append(self._make_checkpoint_record(case_id="case-alpha", harness="claude", arm="without", run_index=0, judge="none"))
        store.append(self._make_checkpoint_record(case_id="case-alpha", harness="claude", arm="with", run_index=1, judge="none"))
        store.append(self._make_checkpoint_record(case_id="case-beta", harness="claude", arm="with", run_index=0, judge="none"))
        adapter = _FakeAdapter("claude")
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_PASS
        expected_total_runs = 1
        expected_case_keys = ["case-alpha"]
        expected_harness_keys = ["claude"]
        expected_case_harness_keys = ["ablation_delta", "with"]

        # Act
        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--case",
                "case-alpha",
                "--harness",
                "claude",
                "--ablation",
                "with",
                "--judge",
                "none",
                "--runs",
                "1",
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
            judge_resolver=self._make_judge_resolver(),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        report = self._read_report(output_dir)
        self.assertEqual(report.total_runs, expected_total_runs)
        self.assertEqual(list(report.cases.keys()), expected_case_keys)
        self.assertEqual(list(report.cases["case-alpha"].keys()), expected_harness_keys)
        self.assertEqual(sorted(report.cases["case-alpha"]["claude"].keys()), expected_case_harness_keys)
        self.assertEqual(list(report.summary["by_harness"].keys()), expected_harness_keys)

    def test_Main_AdapterRaisesRateLimitError_ExitsRateLimitedAndWritesPartialReport(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-01")
        self._write_case(eval_dir, "case-02")

        def _rate_limit_on_second(
            case: CaseSpec,
            staged: StagedWorkspace,
            arm: str,
            opts: RunOptions,
        ) -> CanonicalTrace:
            del staged, opts
            if case.name == "case-02":
                raise RateLimitError("upstream 429")
            return self._make_trace(case_id=case.name, arm=arm)

        adapter = _FakeAdapter("claude", run_handler=_rate_limit_on_second)
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_RATE_LIMITED
        expected_saved_cases = {"case-01"}
        expected_total_runs = 1

        # Act
        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--concurrency",
                "1",
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
            judge_resolver=self._make_judge_resolver(),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        saved = CheckpointStore(output_dir).load_completed()
        self.assertEqual({key.case_id for key in saved}, expected_saved_cases)
        report = self._read_report(output_dir)
        self.assertEqual(report.total_runs, expected_total_runs)

    def test_Main_TrailingTruncatedCheckpointLine_ExitsErrorNamingLineWithZeroRunsAndKeepsFile(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        output_dir.mkdir(parents=True, exist_ok=True)
        self._write_case(eval_dir, "case-01")
        self._write_case(eval_dir, "case-02")
        valid_line = json.dumps(
            self._make_checkpoint_record(case_id="case-01").to_dict(),
            separators=(",", ":"),
        )
        self._write_configuration_meta(output_dir, repo_root=root, eval_dir=eval_dir)
        checkpoint_path = output_dir / CHECKPOINT_FILENAME
        checkpoint_path.write_text(
            f"{valid_line}\n{{\"run_key\":",
            encoding="utf-8",
        )
        original_bytes = checkpoint_path.read_bytes()
        adapter = _FakeAdapter("claude")
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_ERROR
        expected_line_text = "line 2"
        expected_runs: list[Any] = []

        # Act
        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
            judge_resolver=self._make_judge_resolver(),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertIn(expected_line_text, stderr.getvalue())
        self.assertEqual(adapter.recorded_runs, expected_runs)
        self.assertEqual(checkpoint_path.read_bytes(), original_bytes)

    def test_Main_RetryErrorsWithExistingCheckpoint_PreservesCleanAndRerunsErroredAndTimedOut(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        harnesses = ("claude", "agy", "opencode")
        self._write_case(eval_dir, "case-clean")
        self._write_case(eval_dir, "case-crashed")
        self._write_case(eval_dir, "case-timed-out")
        self._write_configuration_meta(
            output_dir,
            repo_root=root,
            eval_dir=eval_dir,
            harnesses=harnesses,
        )
        store = CheckpointStore(output_dir)
        expected_preserved_message = "ok-preserved"
        for harness in harnesses:
            store.append(
                self._make_checkpoint_record(
                    case_id="case-clean",
                    harness=harness,
                    final_message=expected_preserved_message,
                    exit_status=0,
                    timed_out=False,
                    score=1.0,
                    passed=True,
                )
            )
            store.append(
                self._make_checkpoint_record(
                    case_id="case-crashed",
                    harness=harness,
                    final_message="crashed",
                    exit_status=1,
                    timed_out=False,
                    score=0.0,
                    passed=False,
                )
            )
            store.append(
                self._make_checkpoint_record(
                    case_id="case-timed-out",
                    harness=harness,
                    final_message="timed out",
                    exit_status=-1,
                    timed_out=True,
                    score=0.0,
                    passed=False,
                )
            )
        initial_checkpoint_lines = (
            (output_dir / CHECKPOINT_FILENAME).read_text(encoding="utf-8").splitlines()
        )
        adapters = {harness: _FakeAdapter(harness) for harness in harnesses}
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_PASS
        expected_rerun_cases = ["case-crashed", "case-timed-out"]
        expected_total_runs = 9
        expected_errored_runs = 0
        expected_timed_out_runs = 0
        expected_appended_line_count = len(initial_checkpoint_lines) + (len(harnesses) * 2)

        # Act
        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--harness",
                "agy",
                "--harness",
                "opencode",
                "--retry-errors",
                "--concurrency",
                "1",
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver(adapters),
            judge_resolver=self._make_judge_resolver(),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        for harness in harnesses:
            with self.subTest(harness=harness):
                executed_cases = sorted(entry[0] for entry in adapters[harness].recorded_runs)
                self.assertEqual(executed_cases, expected_rerun_cases)
        updated_lines = self._finished_checkpoint_lines(output_dir)
        self.assertEqual(len(updated_lines), expected_appended_line_count)
        self.assertEqual(updated_lines[: len(initial_checkpoint_lines)], initial_checkpoint_lines)
        completed = CheckpointStore(output_dir).load_completed()
        for harness in harnesses:
            clean_key = RunKey(
                case_id="case-clean",
                harness=harness,
                arm="with",
                run_index=0,
                judge="none",
            )
            self.assertEqual(completed[clean_key].trace.assistant_final_message, expected_preserved_message)
        report = self._read_report(output_dir)
        self.assertEqual(report.total_runs, expected_total_runs)
        self.assertEqual(report.summary["errored_runs"], expected_errored_runs)
        self.assertEqual(report.summary["timed_out_runs"], expected_timed_out_runs)
        self.assertTrue(report.meets_threshold)

    def test_Main_RetryErrorsWithoutExistingCheckpoint_ExecutesAllRunsAndPasses(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-01")
        self._write_case(eval_dir, "case-02")
        adapter = _FakeAdapter("claude")
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_PASS
        expected_executed_cases = ["case-01", "case-02"]
        expected_total_runs = 2
        expected_errored_runs = 0
        expected_timed_out_runs = 0

        # Act
        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--retry-errors",
                "--concurrency",
                "1",
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
            judge_resolver=self._make_judge_resolver(),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertEqual(sorted(entry[0] for entry in adapter.recorded_runs), expected_executed_cases)
        self.assertTrue((output_dir / CHECKPOINT_FILENAME).exists())
        report = self._read_report(output_dir)
        self.assertEqual(report.total_runs, expected_total_runs)
        self.assertEqual(report.summary["errored_runs"], expected_errored_runs)
        self.assertEqual(report.summary["timed_out_runs"], expected_timed_out_runs)
        self.assertTrue(report.meets_threshold)

    def test_Main_CrashedAndTimedOutBatchAcrossHarnesses_ExitsBelowThresholdAndReportsErrorCounts(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        harnesses = ("claude", "agy", "opencode")
        self._write_case(eval_dir, "case-01-clean")
        self._write_case(eval_dir, "case-02-crashed")
        self._write_case(eval_dir, "case-03-timed-out")

        def _make_handler(harness_name: str) -> Callable[[CaseSpec, StagedWorkspace, str, RunOptions], CanonicalTrace]:
            def _run(case: CaseSpec, staged: StagedWorkspace, arm: str, opts: RunOptions) -> CanonicalTrace:
                del staged, opts
                if case.name == "case-02-crashed":
                    return self._make_trace(
                        case_id=case.name,
                        harness=harness_name,
                        arm=arm,
                        exit_status=1,
                        timed_out=False,
                    )
                if case.name == "case-03-timed-out":
                    return self._make_trace(
                        case_id=case.name,
                        harness=harness_name,
                        arm=arm,
                        exit_status=-1,
                        timed_out=True,
                    )
                return self._make_trace(
                    case_id=case.name,
                    harness=harness_name,
                    arm=arm,
                    exit_status=0,
                    timed_out=False,
                )

            return _run

        adapters = {
            harness: _FakeAdapter(harness, run_handler=_make_handler(harness))
            for harness in harnesses
        }
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_BELOW_THRESHOLD
        expected_total_runs = 9
        expected_summary_errored_runs = 6
        expected_summary_timed_out_runs = 3
        expected_per_harness_runs = 3
        expected_per_harness_errored = 2
        expected_per_harness_timed_out = 1
        expected_error_score = 0.0
        expected_errored_header = "Errored"
        expected_timed_out_header = "Timed Out"
        expected_threshold_fail = "Meets threshold: FAIL"

        # Act
        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--harness",
                "agy",
                "--harness",
                "opencode",
                "--threshold",
                "1.0",
                "--concurrency",
                "1",
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver(adapters),
            judge_resolver=self._make_judge_resolver(),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )
        report = self._read_report(output_dir)
        completed = CheckpointStore(output_dir).load_completed()
        stdout_text = stdout.getvalue()

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertEqual(report.total_runs, expected_total_runs)
        self.assertIs(report.meets_threshold, False)
        self.assertEqual(report.summary["errored_runs"], expected_summary_errored_runs)
        self.assertEqual(
            report.summary["timed_out_runs"], expected_summary_timed_out_runs
        )
        self.assertIn("Harness Summary\n", stdout_text)
        summary_section = stdout_text.split("Harness Summary\n", maxsplit=1)[1]
        summary_lines = [line for line in summary_section.splitlines() if " | " in line]
        header_cells = [cell.strip() for cell in summary_lines[0].split("|")]
        errored_col = header_cells.index(expected_errored_header)
        timed_out_col = header_cells.index(expected_timed_out_header)
        harness_rows = {
            cells[0]: cells
            for line in summary_lines[1:]
            if (cells := [cell.strip() for cell in line.split("|")])
        }
        for harness in harnesses:
            with self.subTest(harness=harness):
                harness_stats = report.summary["by_harness"][harness]
                self.assertEqual(harness_stats["runs"], expected_per_harness_runs)
                self.assertEqual(harness_stats["errored_runs"], expected_per_harness_errored)
                self.assertEqual(harness_stats["timed_out_runs"], expected_per_harness_timed_out)
                self.assertIn(harness, harness_rows)
                self.assertEqual(
                    harness_rows[harness][errored_col], str(expected_per_harness_errored)
                )
                self.assertEqual(
                    harness_rows[harness][timed_out_col], str(expected_per_harness_timed_out)
                )
                for error_case_id in ("case-02-crashed", "case-03-timed-out"):
                    run_key = RunKey(
                        case_id=error_case_id,
                        harness=harness,
                        arm="with",
                        run_index=0,
                        judge="none",
                    )
                    record = completed[run_key]
                    self.assertIs(record.passed, False)
                    self.assertEqual(record.score, expected_error_score)
                    self.assertIs(record.unscored, False)
        self.assertIn(expected_errored_header, stdout_text)
        self.assertIn(expected_timed_out_header, stdout_text)
        self.assertIn(expected_threshold_fail, stdout_text)

    def test_Main_ErroredAndTimedOutRunsBeforeRateLimit_HaltsAndExitsRateLimitedWithoutPersistingRateLimitedRun(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-01-crashed")
        self._write_case(eval_dir, "case-02-timed-out")
        self._write_case(eval_dir, "case-03-rate-limited")
        self._write_case(eval_dir, "case-04-unreached")

        def _mixed_errors_then_rate_limit(
            case: CaseSpec,
            staged: StagedWorkspace,
            arm: str,
            opts: RunOptions,
        ) -> CanonicalTrace:
            del staged, opts
            if case.name == "case-01-crashed":
                return self._make_trace(
                    case_id=case.name,
                    arm=arm,
                    final_message="crashed",
                    exit_status=1,
                    timed_out=False,
                )
            if case.name == "case-02-timed-out":
                return self._make_trace(
                    case_id=case.name,
                    arm=arm,
                    final_message="timed out",
                    exit_status=-1,
                    timed_out=True,
                )
            if case.name == "case-03-rate-limited":
                return self._make_trace(
                    case_id=case.name,
                    arm=arm,
                    final_message="429 rate limited",
                    rate_limited=True,
                )
            return self._make_trace(case_id=case.name, arm=arm)

        adapter = _FakeAdapter("claude", run_handler=_mixed_errors_then_rate_limit)
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_RATE_LIMITED
        expected_executed_cases = [
            "case-01-crashed",
            "case-02-timed-out",
            "case-03-rate-limited",
        ]
        expected_persisted_cases = {"case-01-crashed", "case-02-timed-out"}
        expected_unpersisted_case = "case-03-rate-limited"
        expected_unreached_case = "case-04-unreached"
        expected_total_runs = 2
        expected_errored_runs = 2
        expected_timed_out_runs = 1

        # Act
        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--concurrency",
                "1",
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
            judge_resolver=self._make_judge_resolver(),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )
        checkpoint_lines = self._finished_checkpoint_lines(output_dir)
        completed = CheckpointStore(output_dir).load_completed()
        report = self._read_report(output_dir)

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertEqual([entry[0] for entry in adapter.recorded_runs], expected_executed_cases)
        self.assertEqual(len(checkpoint_lines), expected_total_runs)
        persisted_case_ids = {key.case_id for key in completed}
        self.assertEqual(persisted_case_ids, expected_persisted_cases)
        self.assertNotIn(expected_unpersisted_case, persisted_case_ids)
        self.assertNotIn(expected_unreached_case, persisted_case_ids)
        self.assertEqual(report.total_runs, expected_total_runs)
        self.assertEqual(report.summary["errored_runs"], expected_errored_runs)
        self.assertEqual(report.summary["timed_out_runs"], expected_timed_out_runs)

    def test_Main_NoResumeWithRetryErrors_ResetsCheckpointAndRerunsAllIncludingClean(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-01-clean")
        self._write_case(eval_dir, "case-02-crashed")
        self._write_case(eval_dir, "case-03-timed-out")
        self._write_configuration_meta(output_dir, repo_root=root, eval_dir=eval_dir)
        store = CheckpointStore(output_dir)
        store.append(
            self._make_checkpoint_record(
                case_id="case-01-clean",
                final_message="old-clean",
                exit_status=0,
                timed_out=False,
                score=1.0,
                passed=True,
            )
        )
        store.append(
            self._make_checkpoint_record(
                case_id="case-02-crashed",
                final_message="old-crashed",
                exit_status=1,
                timed_out=False,
                score=0.0,
                passed=False,
            )
        )
        store.append(
            self._make_checkpoint_record(
                case_id="case-03-timed-out",
                final_message="old-timed-out",
                exit_status=-1,
                timed_out=True,
                score=0.0,
                passed=False,
            )
        )
        expected_fresh_message = "ok-fresh"
        adapter = _FakeAdapter(
            "claude",
            run_handler=lambda case, staged, arm, opts: self._make_trace(
                case_id=case.name,
                arm=arm,
                final_message=expected_fresh_message,
            ),
        )
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_PASS
        expected_executed_cases = ["case-01-clean", "case-02-crashed", "case-03-timed-out"]
        expected_checkpoint_line_count = 3
        expected_total_runs = 3
        expected_errored_runs = 0
        expected_timed_out_runs = 0

        # Act
        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--no-resume",
                "--retry-errors",
                "--concurrency",
                "1",
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
            judge_resolver=self._make_judge_resolver(),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )
        updated_lines = self._finished_checkpoint_lines(output_dir)
        completed = CheckpointStore(output_dir).load_completed()
        report = self._read_report(output_dir)

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertEqual([entry[0] for entry in adapter.recorded_runs], expected_executed_cases)
        self.assertEqual(len(updated_lines), expected_checkpoint_line_count)
        for case_id in expected_executed_cases:
            run_key = RunKey(
                case_id=case_id,
                harness="claude",
                arm="with",
                run_index=0,
                judge="none",
            )
            self.assertEqual(
                completed[run_key].trace.assistant_final_message, expected_fresh_message
            )
        self.assertEqual(report.total_runs, expected_total_runs)
        self.assertEqual(report.summary["errored_runs"], expected_errored_runs)
        self.assertEqual(report.summary["timed_out_runs"], expected_timed_out_runs)
        self.assertTrue(report.meets_threshold)


class TestCliSkippingFilteringAndConcurrency(_CliFixtureMixin, unittest.TestCase):
    """Verify skip handling, unscored llm cases, multi-pattern globs, and concurrency."""

    def test_Main_CaseWithSkipBlock_SkipsExecutionAndListsInReport(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-active")
        self._write_case(eval_dir, "case-skipped", skip_block="  reason: baseline verified\n")
        adapter = _FakeAdapter("claude")
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_PASS
        expected_executed = ["case-active"]
        expected_skipped = ("case-skipped",)
        expected_total_runs = 1

        # Act
        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
            judge_resolver=self._make_judge_resolver(),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertEqual([entry[0] for entry in adapter.recorded_runs], expected_executed)
        report = self._read_report(output_dir)
        self.assertEqual(report.skipped_cases, expected_skipped)
        self.assertEqual(report.total_runs, expected_total_runs)

    def test_Main_IncludeSkippedFlag_ExecutesSkippedCases(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-active")
        self._write_case(eval_dir, "case-skipped", skip_block="  reason: baseline verified\n")
        adapter = _FakeAdapter("claude")
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_PASS
        expected_executed = ["case-active", "case-skipped"]
        expected_skipped: tuple[str, ...] = ()
        expected_total_runs = 2

        # Act
        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--include-skipped",
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
            judge_resolver=self._make_judge_resolver(),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertEqual(sorted(entry[0] for entry in adapter.recorded_runs), expected_executed)
        report = self._read_report(output_dir)
        self.assertEqual(report.skipped_cases, expected_skipped)
        self.assertEqual(report.total_runs, expected_total_runs)

    def test_Main_JudgeNoneOnLlmOnlyCase_MakesZeroJudgeCallsRecordsUnscoredAndExitsPass(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        llm_grader = {
            "check-llm.md": (
                "---\n"
                "type: llm\n"
                "arm: both\n"
                "focus: last_message\n"
                "---\n"
                "Grade clarity.\n"
            )
        }
        self._write_case(eval_dir, "case-llm-only", graders=llm_grader)
        adapter = _FakeAdapter("claude")
        judge = _FakeJudge("claude")
        judge_calls: list[tuple[str, str | None]] = []
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_PASS
        expected_votes: list[tuple[str, str]] = []
        expected_judge_calls = [("none", None)]
        expected_record_count = 1
        expected_unscored_runs = 1

        # Act
        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--judge",
                "none",
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
            judge_resolver=self._make_judge_resolver(judge=judge, recorded_calls=judge_calls),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertEqual(judge_calls, expected_judge_calls)
        self.assertEqual(judge.recorded_votes, expected_votes)
        records = list(CheckpointStore(output_dir).load_completed().values())
        self.assertEqual(len(records), expected_record_count)
        self.assertTrue(records[0].unscored)
        self.assertIsNone(records[0].score)
        report = self._read_report(output_dir)
        self.assertEqual(report.summary["unscored_runs"], expected_unscored_runs)
        self.assertTrue(report.meets_threshold)

    def test_Main_JudgeNoneWithDefaultResolver_DoesNotCallGetJudge(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-alpha")
        adapter = _FakeAdapter("claude")
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_PASS

        # Act
        with mock.patch("tools.eval_runner.cli.get_judge") as mock_get_judge:
            exit_code = main(
                [
                    "--eval-dir",
                    str(eval_dir),
                    "--harness",
                    "claude",
                    "--judge",
                    "none",
                    "--output-dir",
                    str(output_dir),
                ],
                adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
                judge_resolver=None,
                stage_fn=stage_fn,
                repo_root=root,
                stdout=stdout,
                stderr=stderr,
            )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        mock_get_judge.assert_not_called()

    def test_Main_RepeatableAndCommaSeparatedCaseGlobs_SelectsUnionOfMatchingCases(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        for name in ("alpha-one", "beta-two", "gamma-three", "delta-four"):
            self._write_case(eval_dir, name)
        adapter = _FakeAdapter("claude")
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_PASS
        expected_cases = ["alpha-one", "beta-two", "gamma-three"]
        expected_total_runs = 3

        # Act
        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--case",
                "alpha*,beta*",
                "--case",
                "gamma*",
                "--harness",
                "claude",
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
            judge_resolver=self._make_judge_resolver(),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertEqual(sorted(entry[0] for entry in adapter.recorded_runs), expected_cases)
        report = self._read_report(output_dir)
        self.assertEqual(report.total_runs, expected_total_runs)
        self.assertEqual(sorted(report.cases.keys()), expected_cases)

    def test_Main_ConcurrencyTwo_ExecutesConcurrentlyWithValidCheckpointAndReport(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        for idx in range(1, 5):
            self._write_case(eval_dir, f"case-0{idx}")

        state_lock = threading.Lock()
        active_count = [0]
        max_active = [0]
        barrier = threading.Barrier(2, timeout=1.0)
        barrier_used = [0]

        def _concurrent_run(
            case: CaseSpec,
            staged: StagedWorkspace,
            arm: str,
            opts: RunOptions,
        ) -> CanonicalTrace:
            del staged, opts
            with state_lock:
                active_count[0] += 1
                max_active[0] = max(max_active[0], active_count[0])
                should_sync = barrier_used[0] < 2
                if should_sync:
                    barrier_used[0] += 1
            try:
                if should_sync:
                    try:
                        barrier.wait()
                    except threading.BrokenBarrierError:
                        pass
                return self._make_trace(case_id=case.name, arm=arm)
            finally:
                with state_lock:
                    active_count[0] -= 1

        adapter = _FakeAdapter("claude", run_handler=_concurrent_run)
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_PASS
        expected_total_runs = 4
        expected_min_concurrency = 2

        # Act
        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--concurrency",
                "2",
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
            judge_resolver=self._make_judge_resolver(),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertGreaterEqual(max_active[0], expected_min_concurrency)
        store = CheckpointStore(output_dir)
        completed = store.load_completed()
        self.assertEqual(len(completed), expected_total_runs)
        report = self._read_report(output_dir)
        self.assertEqual(report.total_runs, expected_total_runs)
        self.assertTrue(report.meets_threshold)

    def test_Main_ConcurrentRateLimit_CancelsQueuedRunsAndExitsRateLimited(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        total_cases = 6
        for idx in range(1, total_cases + 1):
            self._write_case(eval_dir, f"case-0{idx}")

        barrier = threading.Barrier(2, timeout=2.0)
        state_lock = threading.Lock()
        entered_count = [0]

        def _concurrent_rate_limit(
            case: CaseSpec,
            staged: StagedWorkspace,
            arm: str,
            opts: RunOptions,
        ) -> CanonicalTrace:
            del staged, opts
            with state_lock:
                entered_count[0] += 1
                worker_slot = entered_count[0]
            if worker_slot <= 2:
                try:
                    barrier.wait()
                except threading.BrokenBarrierError:
                    pass
            if worker_slot == 1:
                raise RateLimitError("concurrent 429")
            time.sleep(0.1)
            return self._make_trace(case_id=case.name, arm=arm)

        adapter = _FakeAdapter("claude", run_handler=_concurrent_rate_limit)
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_RATE_LIMITED

        # Act
        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--concurrency",
                "2",
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
            judge_resolver=self._make_judge_resolver(),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertLess(len(adapter.recorded_runs), total_cases)

    def test_Main_ConcurrentWorkerAdapterError_CancelsQueuedFuturesAndExitsError(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        total_cases = 6
        for idx in range(1, total_cases + 1):
            self._write_case(eval_dir, f"case-0{idx}")

        barrier = threading.Barrier(2, timeout=2.0)
        state_lock = threading.Lock()
        entered_count = [0]
        expected_error_detail = "concurrent adapter crash"

        def _concurrent_error(
            case: CaseSpec,
            staged: StagedWorkspace,
            arm: str,
            opts: RunOptions,
        ) -> CanonicalTrace:
            del staged, opts
            with state_lock:
                entered_count[0] += 1
                worker_slot = entered_count[0]
            if worker_slot <= 2:
                try:
                    barrier.wait()
                except threading.BrokenBarrierError:
                    pass
            if worker_slot == 1:
                raise AdapterError(expected_error_detail)
            time.sleep(0.1)
            return self._make_trace(case_id=case.name, arm=arm)

        adapter = _FakeAdapter("claude", run_handler=_concurrent_error)
        stage_fn, created_workspaces, cleaned_workspaces = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_ERROR

        # Act
        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--concurrency",
                "2",
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
            judge_resolver=self._make_judge_resolver(),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertIn(expected_error_detail, stderr.getvalue())
        self.assertLess(len(adapter.recorded_runs), total_cases)
        self.assertEqual(sorted(cleaned_workspaces), sorted(created_workspaces))


class TestMainCheckpointErrorScoring(_CliFixtureMixin, unittest.TestCase):
    """Integration tests for main() checkpoint error and timeout scoring."""

    _HARNESSES = ("claude", "agy", "opencode")

    def _run_error_case_via_main(
        self,
        *,
        case_id: str,
        exit_status: int,
        timed_out: bool,
        graders: dict[str, str] | None = None,
    ) -> tuple[int, list[tuple[str, CheckpointRecord]]]:
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, case_id, graders=graders)

        def _make_handler(
            harness_name: str,
        ) -> Callable[[CaseSpec, StagedWorkspace, str, RunOptions], CanonicalTrace]:
            def _run(
                case: CaseSpec, staged: StagedWorkspace, arm: str, opts: RunOptions
            ) -> CanonicalTrace:
                del staged, opts
                return self._make_trace(
                    case_id=case.name,
                    harness=harness_name,
                    arm=arm,
                    final_message="ok",
                    exit_status=exit_status,
                    timed_out=timed_out,
                )

            return _run

        adapters = {
            harness: _FakeAdapter(harness, run_handler=_make_handler(harness))
            for harness in self._HARNESSES
        }
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()

        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--harness",
                "agy",
                "--harness",
                "opencode",
                "--judge",
                "none",
                "--threshold",
                "1.0",
                "--concurrency",
                "1",
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver(adapters),
            judge_resolver=self._make_judge_resolver(),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )
        completed = CheckpointStore(output_dir).load_completed()
        records = [
            (
                harness,
                completed[
                    RunKey(
                        case_id=case_id,
                        harness=harness,
                        arm="with",
                        run_index=0,
                        judge="none",
                    )
                ],
            )
            for harness in self._HARNESSES
        ]
        return exit_code, records

    def _assert_failed_scored_record(
        self,
        record: CheckpointRecord,
        *,
        expected_score: float,
        expected_grader_name: str,
        expected_grader_type: str,
        expected_grader_passed: bool | None,
        expected_grader_skipped: bool,
    ) -> None:
        self.assertIs(record.passed, False)
        self.assertEqual(record.score, expected_score)
        self.assertIs(record.unscored, False)
        self.assertEqual(len(record.grader_results), 1)
        grader_result = record.grader_results[0]
        self.assertEqual(grader_result.name, expected_grader_name)
        self.assertEqual(grader_result.grader_type, expected_grader_type)
        self.assertIs(grader_result.passed, expected_grader_passed)
        self.assertIs(grader_result.skipped, expected_grader_skipped)

    def test_Main_NonZeroExitStatusWithPassingRegexGrader_PersistsFailedZeroScoreRecord(
        self,
    ) -> None:
        # Arrange
        expected_exit = EXIT_BELOW_THRESHOLD
        expected_exit_status = 1
        expected_score = 0.0
        expected_grader_name = "check-ok"
        expected_grader_type = "regex"

        # Act
        exit_code, records = self._run_error_case_via_main(
            case_id="case-error-exit",
            exit_status=expected_exit_status,
            timed_out=False,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        for harness, record in records:
            with self.subTest(harness=harness):
                self._assert_failed_scored_record(
                    record,
                    expected_score=expected_score,
                    expected_grader_name=expected_grader_name,
                    expected_grader_type=expected_grader_type,
                    expected_grader_passed=True,
                    expected_grader_skipped=False,
                )
                self.assertEqual(record.trace.exit_status, expected_exit_status)

    def test_Main_TimedOutTraceWithPassingRegexGrader_PersistsFailedZeroScoreRecord(
        self,
    ) -> None:
        # Arrange
        expected_exit = EXIT_BELOW_THRESHOLD
        expected_exit_status = -1
        expected_score = 0.0
        expected_grader_name = "check-ok"
        expected_grader_type = "regex"

        # Act
        exit_code, records = self._run_error_case_via_main(
            case_id="case-timed-out",
            exit_status=expected_exit_status,
            timed_out=True,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        for harness, record in records:
            with self.subTest(harness=harness):
                self._assert_failed_scored_record(
                    record,
                    expected_score=expected_score,
                    expected_grader_name=expected_grader_name,
                    expected_grader_type=expected_grader_type,
                    expected_grader_passed=True,
                    expected_grader_skipped=False,
                )
                self.assertIs(record.trace.timed_out, True)
                self.assertEqual(record.trace.exit_status, expected_exit_status)

    def test_Main_ErrorTraceWithJudgeNoneOnLlmOnlyCase_PersistsFailedZeroScoreRecord(
        self,
    ) -> None:
        # Arrange
        expected_exit = EXIT_BELOW_THRESHOLD
        expected_score = 0.0
        expected_grader_name = "check-llm"
        expected_grader_type = "llm"
        llm_graders = {
            "check-llm.md": (
                "---\n"
                "type: llm\n"
                "arm: both\n"
                "focus: last_message\n"
                "---\n"
                "Check answer quality.\n"
            )
        }
        error_modes = (
            ("nonzero_exit", 1, False),
            ("timed_out", -1, True),
        )

        # Act
        mode_results = [
            (
                mode_label,
                *self._run_error_case_via_main(
                    case_id=f"case-error-skipped-{mode_label}",
                    exit_status=exit_status,
                    timed_out=timed_out,
                    graders=llm_graders,
                ),
            )
            for mode_label, exit_status, timed_out in error_modes
        ]

        # Assert
        for mode_label, exit_code, records in mode_results:
            self.assertEqual(exit_code, expected_exit)
            for harness, record in records:
                with self.subTest(harness=harness, mode=mode_label):
                    self._assert_failed_scored_record(
                        record,
                        expected_score=expected_score,
                        expected_grader_name=expected_grader_name,
                        expected_grader_type=expected_grader_type,
                        expected_grader_passed=None,
                        expected_grader_skipped=True,
                    )


class TestCliConfigurationCheck(_CliFixtureMixin, unittest.TestCase):
    """Verify the saved-configuration check, start records and resume paths through the CLI."""

    def setUp(self) -> None:
        home_dir = self._create_temp_dir() / "home"
        env_patch = mock.patch.dict(os.environ, {"HOME": str(home_dir)})
        env_patch.start()
        self.addCleanup(env_patch.stop)

    # ----- helpers -------------------------------------------------------

    def _argv(
        self,
        eval_dir: Path,
        output_dir: Path,
        *,
        harnesses: tuple[str, ...] = ("claude",),
        extra: tuple[str, ...] = (),
    ) -> list[str]:
        argv = ["--eval-dir", str(eval_dir)]
        for name in harnesses:
            argv.extend(["--harness", name])
        argv.extend(["--output-dir", str(output_dir), *extra])
        return argv

    def _adapters(self, *names: str) -> dict[str, _FakeAdapter]:
        return {name: _FakeAdapter(name) for name in names}

    def _invoke(
        self,
        argv: list[str],
        adapters: dict[str, _FakeAdapter],
        *,
        root: Path,
        repo_root: Path | None,
    ) -> tuple[int, str, str]:
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        exit_code = main(
            argv,
            adapter_resolver=self._make_adapter_resolver(adapters),
            judge_resolver=self._make_judge_resolver(),
            stage_fn=stage_fn,
            repo_root=repo_root,
            stdout=stdout,
            stderr=stderr,
        )
        return exit_code, stdout.getvalue(), stderr.getvalue()

    def _read_meta(self, output_dir: Path) -> dict[str, Any]:
        meta_path = output_dir / META_FILENAME
        self.assertTrue(meta_path.is_file(), f"expected {META_FILENAME} in {output_dir}")
        try:
            return json.loads(meta_path.read_text(encoding="utf-8"))
        except ValueError:
            self.fail(f"{META_FILENAME} in {output_dir} is not valid JSON")

    def _start_lines(self, output_dir: Path) -> list[dict[str, Any]]:
        checkpoint_path = output_dir / CHECKPOINT_FILENAME
        if not checkpoint_path.is_file():
            return []
        lines = checkpoint_path.read_text(encoding="utf-8").splitlines()
        parsed = [json.loads(line) for line in lines]
        return [entry for entry in parsed if "status" in entry]

    def _run_child_and_stop_it(self, argv: list[str], root: Path) -> subprocess.Popen[str]:
        child = self._start_blocking_child(argv, root)
        child.kill()
        child.communicate(timeout=CHILD_TIMEOUT_SECONDS)
        return child

    # ----- fingerprint saved by a fresh run ------------------------------

    def test_Main_FreshRun_SavesFingerprintBuiltFromPlannedCasesAndHarnesses(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-alpha")
        argv = self._argv(
            eval_dir,
            output_dir,
            extra=("--claude-model", "model-x", "--timeout", "120"),
        )
        expected_fingerprint = self._expected_fingerprint(
            repo_root=root,
            eval_dir=eval_dir,
            harness_models={"claude": "model-x"},
            timeout_seconds=120,
        )
        adapters = self._adapters("claude")
        expected_exit = EXIT_PASS

        # Act
        exit_code, _, stderr = self._invoke(argv, adapters, root=root, repo_root=root)

        # Assert
        self.assertEqual(exit_code, expected_exit, msg=stderr)
        meta = self._read_meta(output_dir)
        self.assertEqual(meta["schema_version"], META_SCHEMA_VERSION)
        self.assertEqual(meta["fingerprint"], expected_fingerprint)
        self.assertIsNone(meta["max_runs"])

    # ----- refused configuration changes ---------------------------------

    def test_Main_ChangedClaudeModelOnResume_ExitsErrorNamingFieldWithZeroRuns(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-alpha")
        first = self._invoke(self._argv(eval_dir, output_dir), self._adapters("claude"), root=root, repo_root=root)
        resume_adapters = self._adapters("claude")
        resume_argv = self._argv(eval_dir, output_dir, extra=("--claude-model", "model-x"))
        expected_exit = EXIT_ERROR
        expected_field_text = "model (claude)"

        # Act
        exit_code, stdout, stderr = self._invoke(resume_argv, resume_adapters, root=root, repo_root=root)

        # Assert
        self.assertEqual(first[0], EXIT_PASS, msg=first[2])
        self.assertEqual(exit_code, expected_exit)
        self.assertIn(expected_field_text, stderr)
        self.assertNotIn("configuration differs", stdout)
        self.assertEqual(resume_adapters["claude"].recorded_runs, [])

    def test_Main_ChangedGraderOnResume_ExitsErrorNamingCaseWithZeroRuns(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        case_dir = self._write_case(eval_dir, "case-alpha")
        first = self._invoke(self._argv(eval_dir, output_dir), self._adapters("claude"), root=root, repo_root=root)
        grader_path = case_dir / "graders" / "check-ok.md"
        grader_path.write_text(grader_path.read_text(encoding="utf-8").replace("'ok'", "'done'"), encoding="utf-8")
        resume_adapters = self._adapters("claude")
        expected_exit = EXIT_ERROR
        expected_field_text = "grader (case case-alpha)"

        # Act
        exit_code, _, stderr = self._invoke(self._argv(eval_dir, output_dir), resume_adapters, root=root, repo_root=root)

        # Assert
        self.assertEqual(first[0], EXIT_PASS, msg=first[2])
        self.assertEqual(exit_code, expected_exit)
        self.assertIn(expected_field_text, stderr)
        self.assertEqual(resume_adapters["claude"].recorded_runs, [])

    def test_Main_ChangedSkillFileOnResume_ExitsErrorNamingSkillWithZeroRuns(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-alpha")
        skill_file = root / "skills" / "guide.md"
        skill_file.parent.mkdir(parents=True)
        skill_file.write_text("version one\n", encoding="utf-8")
        first = self._invoke(self._argv(eval_dir, output_dir), self._adapters("claude"), root=root, repo_root=root)
        skill_file.write_text("version two\n", encoding="utf-8")
        resume_adapters = self._adapters("claude")
        expected_exit = EXIT_ERROR
        expected_message_text = "changed fields: skill."

        # Act
        exit_code, _, stderr = self._invoke(self._argv(eval_dir, output_dir), resume_adapters, root=root, repo_root=root)

        # Assert
        self.assertEqual(first[0], EXIT_PASS, msg=first[2])
        self.assertEqual(exit_code, expected_exit)
        self.assertIn(expected_message_text, stderr)
        self.assertEqual(resume_adapters["claude"].recorded_runs, [])

    def test_Main_ChangedTimeoutOnResume_ExitsErrorNamingTimeoutWithZeroRuns(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-alpha")
        first = self._invoke(self._argv(eval_dir, output_dir), self._adapters("claude"), root=root, repo_root=root)
        resume_adapters = self._adapters("claude")
        resume_argv = self._argv(eval_dir, output_dir, extra=("--timeout", "600"))
        expected_exit = EXIT_ERROR
        expected_message_text = "changed fields: timeout."

        # Act
        exit_code, _, stderr = self._invoke(resume_argv, resume_adapters, root=root, repo_root=root)

        # Assert
        self.assertEqual(first[0], EXIT_PASS, msg=first[2])
        self.assertEqual(exit_code, expected_exit)
        self.assertIn(expected_message_text, stderr)
        self.assertEqual(resume_adapters["claude"].recorded_runs, [])

    def test_Main_OpencodeConfigChangedOnlyThroughEnvironment_ExitsErrorNamingField(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-alpha")
        config_a = root / "opencode-a.json"
        config_b = root / "opencode-b.json"
        config_a.write_text("{}\n", encoding="utf-8")
        config_b.write_text('{"model": "other"}\n', encoding="utf-8")
        os.environ["EVAL_OPENCODE_CONFIG"] = str(config_a)
        argv = self._argv(eval_dir, output_dir, harnesses=("opencode",))
        first = self._invoke(argv, self._adapters("opencode"), root=root, repo_root=root)
        os.environ["EVAL_OPENCODE_CONFIG"] = str(config_b)
        resume_adapters = self._adapters("opencode")
        expected_exit = EXIT_ERROR
        expected_field_text = "opencode_config (opencode)"

        # Act
        exit_code, _, stderr = self._invoke(argv, resume_adapters, root=root, repo_root=root)

        # Assert
        self.assertEqual(first[0], EXIT_PASS, msg=first[2])
        self.assertEqual(exit_code, expected_exit)
        self.assertIn(expected_field_text, stderr)
        self.assertEqual(resume_adapters["opencode"].recorded_runs, [])

    def test_Main_CheckpointWithoutMeta_ExitsErrorKeepsFileAndRunsNothing(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-alpha")
        CheckpointStore(output_dir).append(self._make_checkpoint_record(case_id="case-alpha"))
        checkpoint_bytes = (output_dir / CHECKPOINT_FILENAME).read_bytes()
        adapters = self._adapters("claude")
        expected_exit = EXIT_ERROR
        expected_message_text = "written without a configuration fingerprint"

        # Act
        exit_code, _, stderr = self._invoke(self._argv(eval_dir, output_dir), adapters, root=root, repo_root=root)

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertIn(expected_message_text, stderr)
        self.assertEqual(adapters["claude"].recorded_runs, [])
        self.assertEqual((output_dir / CHECKPOINT_FILENAME).read_bytes(), checkpoint_bytes)
        self.assertFalse((output_dir / META_FILENAME).exists())

    def test_Main_CorruptMetaOnResume_ExitsErrorNamingMetaFileWithZeroRuns(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-alpha")
        output_dir.mkdir(parents=True)
        (output_dir / META_FILENAME).write_text("{corrupt-meta", encoding="utf-8")
        meta_bytes = (output_dir / META_FILENAME).read_bytes()
        adapters = self._adapters("claude")
        expected_exit = EXIT_ERROR
        expected_name = META_FILENAME

        # Act
        exit_code, _, stderr = self._invoke(self._argv(eval_dir, output_dir), adapters, root=root, repo_root=root)

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertIn(expected_name, stderr)
        self.assertEqual(adapters["claude"].recorded_runs, [])
        self.assertEqual((output_dir / META_FILENAME).read_bytes(), meta_bytes)

    def test_Main_CorruptMetaWithNoResume_ResetsCheckpointAndRunsAllCases(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-01")
        self._write_case(eval_dir, "case-02")
        output_dir.mkdir(parents=True)
        (output_dir / META_FILENAME).write_text("{corrupt-meta", encoding="utf-8")
        CheckpointStore(output_dir).append(self._make_checkpoint_record(case_id="case-01"))
        adapters = self._adapters("claude")
        expected_exit = EXIT_PASS
        expected_executed = ["case-01", "case-02"]
        expected_fingerprint = self._expected_fingerprint(repo_root=root, eval_dir=eval_dir)

        # Act
        exit_code, _, stderr = self._invoke(
            self._argv(eval_dir, output_dir, extra=("--no-resume",)),
            adapters,
            root=root,
            repo_root=root,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit, msg=stderr)
        self.assertEqual(sorted(entry[0] for entry in adapters["claude"].recorded_runs), expected_executed)
        self.assertEqual(self._read_meta(output_dir)["fingerprint"], expected_fingerprint)

    def test_Main_UnreadableLineAndAddedCaseOnResume_ExitsErrorAndKeepsMetaBytes(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-alpha")
        first = self._invoke(self._argv(eval_dir, output_dir), self._adapters("claude"), root=root, repo_root=root)
        self._write_case(eval_dir, "case-beta")
        checkpoint_path = output_dir / CHECKPOINT_FILENAME
        checkpoint_path.write_text(
            checkpoint_path.read_text(encoding="utf-8") + '{"run_key": {"case_id": "case-al',
            encoding="utf-8",
        )
        meta_bytes = (output_dir / META_FILENAME).read_bytes()
        resume_adapters = self._adapters("claude")
        expected_exit = EXIT_ERROR
        expected_message_text = "Nothing was changed."

        # Act
        exit_code, _, stderr = self._invoke(self._argv(eval_dir, output_dir), resume_adapters, root=root, repo_root=root)

        # Assert
        self.assertEqual(first[0], EXIT_PASS, msg=first[2])
        self.assertEqual(exit_code, expected_exit, msg=stderr)
        self.assertIn(expected_message_text, stderr)
        self.assertEqual((output_dir / META_FILENAME).read_bytes(), meta_bytes)
        self.assertEqual(resume_adapters["claude"].recorded_runs, [])

    def test_Main_MetaFingerprintWrongShapeOnResume_ExitsErrorNamingMetaFileAndKeepsIt(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-alpha")
        output_dir.mkdir(parents=True)
        payload = {"schema_version": META_SCHEMA_VERSION, "fingerprint": {"global": 3}, "max_runs": None}
        (output_dir / META_FILENAME).write_text(json.dumps(payload, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        meta_bytes = (output_dir / META_FILENAME).read_bytes()
        resume_adapters = self._adapters("claude")
        expected_exit = EXIT_ERROR
        expected_name = META_FILENAME

        # Act
        try:
            exit_code, _, stderr = self._invoke(self._argv(eval_dir, output_dir), resume_adapters, root=root, repo_root=root)
        except Exception as exc:
            exit_code, stderr = None, f"main raised {type(exc).__name__}: {exc}"

        # Assert
        self.assertEqual(exit_code, expected_exit, msg=stderr)
        self.assertIn(expected_name, stderr)
        self.assertEqual((output_dir / META_FILENAME).read_bytes(), meta_bytes)
        self.assertEqual(resume_adapters["claude"].recorded_runs, [])

    def test_Main_MetaDeeplyNestedOnResume_ExitsErrorNamingMetaFileAndKeepsIt(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-alpha")
        output_dir.mkdir(parents=True)
        nesting = "[" * DEEP_NESTING_DEPTH + "]" * DEEP_NESTING_DEPTH
        raw_meta = '{"schema_version": 1, "fingerprint": ' + nesting + ', "max_runs": null}\n'
        (output_dir / META_FILENAME).write_text(raw_meta, encoding="utf-8")
        meta_bytes = (output_dir / META_FILENAME).read_bytes()
        resume_adapters = self._adapters("claude")
        expected_exit = EXIT_ERROR
        expected_name = META_FILENAME

        # Act
        try:
            exit_code, _, stderr = self._invoke(self._argv(eval_dir, output_dir), resume_adapters, root=root, repo_root=root)
        except Exception as exc:
            exit_code, stderr = None, f"main raised {type(exc).__name__}: {exc}"

        # Assert
        self.assertEqual(exit_code, expected_exit, msg=stderr)
        self.assertIn(expected_name, stderr)
        self.assertEqual((output_dir / META_FILENAME).read_bytes(), meta_bytes)
        self.assertEqual(resume_adapters["claude"].recorded_runs, [])

    def _assert_unchanged_config_refusal_keeps_temp_file(self, *, extra: tuple[str, ...]) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-alpha")
        self._write_configuration_meta(output_dir, repo_root=root, eval_dir=eval_dir)
        valid_line = json.dumps(
            self._make_checkpoint_record(case_id="case-alpha").to_dict(),
            separators=(",", ":"),
        )
        (output_dir / CHECKPOINT_FILENAME).write_text(
            f"{valid_line}\n{{corrupted-non-trailing-json\n{valid_line}\n",
            encoding="utf-8",
        )
        temp_path = output_dir / ".checkpoint.meta.json.zz.tmp"
        temp_path.write_bytes(b"leftover meta temp bytes")
        meta_bytes = (output_dir / META_FILENAME).read_bytes()
        checkpoint_bytes = (output_dir / CHECKPOINT_FILENAME).read_bytes()
        adapters = self._adapters("claude")
        expected_exit = EXIT_ERROR
        expected_temp_bytes = b"leftover meta temp bytes"

        # Act
        exit_code, _, stderr = self._invoke(
            self._argv(eval_dir, output_dir, extra=extra),
            adapters,
            root=root,
            repo_root=root,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit, msg=stderr)
        self.assertTrue(temp_path.is_file(), msg="a refused resume deleted the leftover temp file")
        self.assertEqual(temp_path.read_bytes(), expected_temp_bytes)
        self.assertEqual((output_dir / META_FILENAME).read_bytes(), meta_bytes)
        self.assertEqual((output_dir / CHECKPOINT_FILENAME).read_bytes(), checkpoint_bytes)
        self.assertEqual(adapters["claude"].recorded_runs, [])

    def test_Main_UnchangedConfigUnreadableLineWithLeftoverTemp_RefusalKeepsTempFile(self) -> None:
        self._assert_unchanged_config_refusal_keeps_temp_file(extra=())

    def test_Main_UnchangedConfigUnreadableLineWithLeftoverTempRetryErrors_RefusalKeepsTempFile(self) -> None:
        self._assert_unchanged_config_refusal_keeps_temp_file(extra=("--retry-errors",))

    def _assert_deep_meta_refusal_keeps_meta(self, *, deep_in_case: bool) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-alpha")
        fingerprint = self._write_configuration_meta(output_dir, repo_root=root, eval_dir=eval_dir)
        nesting_levels = 900
        nesting = "[" * nesting_levels + "]" * nesting_levels
        fingerprint_text = json.dumps(fingerprint, sort_keys=True)
        if deep_in_case:
            marker = '"cases": {'
            fingerprint_text = fingerprint_text.replace(
                marker, marker + '"case-deep": {"deep": ' + nesting + "}, ", 1
            )
        else:
            fingerprint_text = '{"deep_extra": ' + nesting + ", " + fingerprint_text[1:]
        raw_meta = '{"schema_version": 1, "fingerprint": ' + fingerprint_text + ', "max_runs": null}\n'
        (output_dir / META_FILENAME).write_text(raw_meta, encoding="utf-8")
        meta_bytes = (output_dir / META_FILENAME).read_bytes()
        resume_adapters = self._adapters("claude")
        expected_exit = EXIT_ERROR
        expected_name = META_FILENAME

        # Act
        try:
            exit_code, _, stderr = self._invoke(self._argv(eval_dir, output_dir), resume_adapters, root=root, repo_root=root)
        except Exception as exc:
            exit_code, stderr = None, f"main raised {type(exc).__name__}: {exc}"

        # Assert
        self.assertEqual(exit_code, expected_exit, msg=stderr)
        self.assertIn(expected_name, stderr)
        self.assertEqual((output_dir / META_FILENAME).read_bytes(), meta_bytes)
        self.assertEqual(resume_adapters["claude"].recorded_runs, [])

    def test_Main_ModerateDeepNestingInExtraFingerprintKey_ExitsErrorNamingMetaFileAndKeepsIt(self) -> None:
        self._assert_deep_meta_refusal_keeps_meta(deep_in_case=False)

    def test_Main_ModerateDeepNestingInOtherCaseEntry_ExitsErrorNamingMetaFileAndKeepsIt(self) -> None:
        self._assert_deep_meta_refusal_keeps_meta(deep_in_case=True)

    def test_Main_AdapterRaisesValueErrorDuringRun_PropagatesOutOfMain(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-alpha")
        adapter_message = "adapter value error"

        def _raise_value_error(
            case: CaseSpec, staged: StagedWorkspace, arm: str, opts: RunOptions
        ) -> CanonicalTrace:
            del case, staged, arm, opts
            raise ValueError(adapter_message)

        adapters = {"claude": _FakeAdapter("claude", run_handler=_raise_value_error)}

        # Act
        raised: ValueError | None = None
        try:
            self._invoke(self._argv(eval_dir, output_dir), adapters, root=root, repo_root=root)
        except ValueError as exc:
            raised = exc

        # Assert
        self.assertIsNotNone(raised, "expected the adapter ValueError to propagate out of main")
        self.assertEqual(str(raised), adapter_message)

    def test_Main_ZeroFinishedRunsAndChangedTimeout_AdoptsNewConfigurationKeepingSavedMaxRuns(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-alpha")
        self._write_configuration_meta(
            output_dir,
            repo_root=root,
            eval_dir=eval_dir,
            timeout_seconds=100,
            max_runs=5,
        )
        start_record = {
            "run_key": RunKey(
                case_id="case-alpha",
                harness="claude",
                arm="with",
                run_index=0,
                judge="none",
            ).to_dict(),
            "timestamp": "2026-12-25T00:00:00Z",
            "status": "started",
        }
        (output_dir / CHECKPOINT_FILENAME).write_text(
            json.dumps(start_record, separators=(",", ":")) + "\n",
            encoding="utf-8",
        )
        adapters = self._adapters("claude")
        expected_exit = EXIT_PASS
        expected_executed = ["case-alpha"]
        expected_max_runs = 5
        expected_fingerprint = self._expected_fingerprint(repo_root=root, eval_dir=eval_dir, timeout_seconds=300)

        # Act
        exit_code, _, stderr = self._invoke(self._argv(eval_dir, output_dir), adapters, root=root, repo_root=root)

        # Assert
        self.assertEqual(exit_code, expected_exit, msg=stderr)
        self.assertEqual([entry[0] for entry in adapters["claude"].recorded_runs], expected_executed)
        meta = self._read_meta(output_dir)
        self.assertEqual(meta["fingerprint"], expected_fingerprint)
        self.assertEqual(meta["max_runs"], expected_max_runs)

    def test_Main_AddedHarnessOnResume_RunsOnlyNewHarnessAndSavesBothInMeta(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-alpha")
        first = self._invoke(self._argv(eval_dir, output_dir), self._adapters("claude"), root=root, repo_root=root)
        resume_adapters = self._adapters("claude", "agy")
        resume_argv = self._argv(eval_dir, output_dir, harnesses=("claude", "agy"))
        expected_exit = EXIT_PASS
        expected_agy_runs = 1
        expected_harnesses = {"claude", "agy"}

        # Act
        exit_code, _, stderr = self._invoke(resume_argv, resume_adapters, root=root, repo_root=root)

        # Assert
        self.assertEqual(first[0], EXIT_PASS, msg=first[2])
        self.assertEqual(exit_code, expected_exit, msg=stderr)
        self.assertEqual(resume_adapters["claude"].recorded_runs, [])
        self.assertEqual(len(resume_adapters["agy"].recorded_runs), expected_agy_runs)
        self.assertEqual(set(self._read_meta(output_dir)["fingerprint"]["harnesses"]), expected_harnesses)

    def test_Main_RaisedRunsOnResume_RunsOnlyNewRunIndex(self) -> None:
        # Pins existing behavior: --runs is not in the fingerprint, so raising it on resume runs only the new indexes.
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-alpha")
        first = self._invoke(
            self._argv(eval_dir, output_dir, extra=("--runs", "1")),
            self._adapters("claude"),
            root=root,
            repo_root=root,
        )
        resume_adapters = self._adapters("claude")
        resume_argv = self._argv(eval_dir, output_dir, extra=("--runs", "2"))
        expected_exit = EXIT_PASS
        expected_new_runs = 1
        expected_total_runs = 2

        # Act
        exit_code, _, stderr = self._invoke(resume_argv, resume_adapters, root=root, repo_root=root)

        # Assert
        self.assertEqual(first[0], EXIT_PASS, msg=first[2])
        self.assertEqual(exit_code, expected_exit, msg=stderr)
        self.assertEqual(len(resume_adapters["claude"].recorded_runs), expected_new_runs)
        self.assertEqual(self._read_report(output_dir).total_runs, expected_total_runs)

    # ----- copied folders and concurrency ---------------------------------

    def test_Main_CopiedFolderResumedWithConcurrencyFour_DoesNotRerunFinishedRuns(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        first_dir = root / "out1"
        second_dir = root / "out2"
        for name in ("case-01", "case-02", "case-03", "case-04"):
            self._write_case(eval_dir, name)
        first = self._invoke(
            self._argv(eval_dir, first_dir, extra=("--case", "case-01,case-02")),
            self._adapters("claude"),
            root=root,
            repo_root=root,
        )
        self.assertEqual(first[0], EXIT_PASS, msg=first[2])
        shutil.copytree(first_dir, second_dir)
        resume_adapters = self._adapters("claude")
        expected_executed = ["case-03", "case-04"]
        expected_finished_lines = 4

        # Act
        exit_code, _, stderr = self._invoke(
            self._argv(eval_dir, second_dir, extra=("--concurrency", "4")),
            resume_adapters,
            root=root,
            repo_root=root,
        )

        # Assert
        self.assertEqual(exit_code, EXIT_PASS, msg=stderr)
        self.assertEqual(
            sorted(entry[0] for entry in resume_adapters["claude"].recorded_runs),
            expected_executed,
        )
        self.assertEqual(len(self._finished_checkpoint_lines(second_dir)), expected_finished_lines)

    # ----- folder paths -------------------------------------------------

    def _assert_path_resume_refused(self, output_dir: Path, root: Path, eval_dir: Path, argv_output: str) -> None:
        """Save with one timeout through argv_output, then refuse a resume with another timeout."""
        first = self._invoke(
            self._argv(eval_dir, Path(argv_output)),
            self._adapters("claude"),
            root=root,
            repo_root=root,
        )
        self.assertEqual(first[0], EXIT_PASS, msg=first[2])
        self._read_meta(output_dir)
        resume_adapters = self._adapters("claude")
        resume_argv = self._argv(eval_dir, Path(argv_output), extra=("--timeout", "600"))

        exit_code, _, stderr = self._invoke(resume_argv, resume_adapters, root=root, repo_root=root)

        self.assertEqual(exit_code, EXIT_ERROR, msg=stderr)
        self.assertIn("changed fields: timeout.", stderr)
        self.assertEqual(resume_adapters["claude"].recorded_runs, [])

    def test_Main_NonAsciiOutputDirOnResume_ChangedTimeoutRefused(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        self._write_case(eval_dir, "case-alpha")
        output_dir = root / "out-\u00e9-caf\u00e9"

        # Act and Assert
        self._assert_path_resume_refused(output_dir, root, eval_dir, str(output_dir))

    def test_Main_OutputDirWithSpaceOnResume_ChangedTimeoutRefused(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        self._write_case(eval_dir, "case-alpha")
        output_dir = root / "out dir with spaces"

        # Act and Assert
        self._assert_path_resume_refused(output_dir, root, eval_dir, str(output_dir))

    def test_Main_SymlinkedOutputDirOnResume_ChangedTimeoutRefused(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        self._write_case(eval_dir, "case-alpha")
        real_dir = root / "real-out"
        real_dir.mkdir()
        link_dir = root / "link-out"
        os.symlink(real_dir, link_dir, target_is_directory=True)

        # Act and Assert: the saved meta lands in the real folder, found through the link
        self._assert_path_resume_refused(real_dir, root, eval_dir, str(link_dir))

    def test_Main_RunFromSubfolderOnResume_ChangedTimeoutRefused(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        self._write_case(root / "evals", "case-alpha")
        subfolder = root / "nested"
        subfolder.mkdir()
        previous_cwd = os.getcwd()
        os.chdir(subfolder)
        self.addCleanup(os.chdir, previous_cwd)
        output_dir = root / "out"
        argv = ["--eval-dir", "../evals", "--harness", "claude", "--output-dir", "../out"]
        first = self._invoke(argv, self._adapters("claude"), root=root, repo_root=None)
        resume_adapters = self._adapters("claude")
        resume_argv = [*argv, "--timeout", "600"]

        # Act
        exit_code, _, stderr = self._invoke(resume_argv, resume_adapters, root=root, repo_root=None)

        # Assert
        self.assertEqual(first[0], EXIT_PASS, msg=first[2])
        self._read_meta(output_dir)
        self.assertEqual(exit_code, EXIT_ERROR, msg=stderr)
        self.assertIn("changed fields: timeout.", stderr)
        self.assertEqual(resume_adapters["claude"].recorded_runs, [])

    # ----- start records and interrupted runs ----------------------------

    def test_Main_SuccessfulRun_WritesOneStartRecordPerRunAndCountsFinishedRunsOnly(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-01")
        self._write_case(eval_dir, "case-02")
        adapters = self._adapters("claude")
        expected_exit = EXIT_PASS
        expected_case_ids = ["case-01", "case-02"]
        expected_start_keys = {"run_key", "timestamp", "status"}

        # Act
        exit_code, _, stderr = self._invoke(self._argv(eval_dir, output_dir, extra=("--concurrency", "1")), adapters, root=root, repo_root=root)

        # Assert
        self.assertEqual(exit_code, expected_exit, msg=stderr)
        start_entries = self._start_lines(output_dir)
        self.assertEqual(len(start_entries), len(expected_case_ids))
        for entry in start_entries:
            self.assertEqual(set(entry), expected_start_keys)
            self.assertEqual(entry["status"], "started")
        self.assertEqual(sorted(entry["run_key"]["case_id"] for entry in start_entries), expected_case_ids)
        self.assertEqual(len(self._finished_checkpoint_lines(output_dir)), len(expected_case_ids))
        self.assertEqual(self._read_report(output_dir).total_runs, len(expected_case_ids))

    def test_Main_StartRecordWriteFails_ExitsErrorBeforeAdapterRuns(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-alpha")
        adapters = self._adapters("claude")
        expected_exit = EXIT_ERROR

        # Act
        with mock.patch.object(
            CheckpointStore,
            "append_started",
            side_effect=CheckpointError("simulated start record failure"),
        ):
            exit_code, _, stderr = self._invoke(self._argv(eval_dir, output_dir), adapters, root=root, repo_root=root)

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertIn("simulated start record failure", stderr)
        self.assertEqual(adapters["claude"].recorded_runs, [])

    def test_Main_ChildKilledMidRun_LeavesStartRecordAndResumeRunsItAgain(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-alpha")
        argv = self._argv(eval_dir, output_dir)
        expected_run_key = RunKey(
            case_id="case-alpha",
            harness="claude",
            arm="with",
            run_index=0,
            judge="none",
        ).to_dict()
        expected_resume_executed = ["case-alpha"]

        # Act
        self._run_child_and_stop_it(argv, root)

        # Assert
        start_entries = self._start_lines(output_dir)
        self.assertEqual(len(start_entries), 1)
        self.assertEqual(set(start_entries[0]), {"run_key", "timestamp", "status"})
        self.assertEqual(start_entries[0]["status"], "started")
        self.assertEqual(start_entries[0]["run_key"], expected_run_key)
        self.assertEqual(CheckpointStore(output_dir).count_finished_runs(), 0)
        resume_adapters = self._adapters("claude")
        exit_code, _, stderr = self._invoke(argv, resume_adapters, root=root, repo_root=root)
        self.assertEqual(exit_code, EXIT_PASS, msg=stderr)
        self.assertEqual([entry[0] for entry in resume_adapters["claude"].recorded_runs], expected_resume_executed)

    def test_BuildParser_TimeoutHelp_SaysResumeWithAnotherTimeoutIsRefused(self) -> None:
        # Arrange
        expected_phrase = "resume with another timeout is refused"
        timeout_action = next(
            action for action in build_parser()._actions if action.dest == "timeout"
        )

        # Act
        help_text = " ".join((timeout_action.help or "").split())

        # Assert
        self.assertIn(expected_phrase, help_text)


class TestCliRunLimit(_CliFixtureMixin, unittest.TestCase):
    """Verify the --max-runs cap: bounds, saved cap, exit codes, retries, rate limits and locks."""

    def setUp(self) -> None:
        home_dir = self._create_temp_dir() / "home"
        env_patch = mock.patch.dict(os.environ, {"HOME": str(home_dir)})
        env_patch.start()
        self.addCleanup(env_patch.stop)

    # ----- helpers -------------------------------------------------------

    def _setup_run(self) -> tuple[Path, Path, Path]:
        """Create a temp root with one eval case; return (root, eval_dir, output_dir)."""
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-alpha")
        return root, eval_dir, output_dir

    def _argv(self, eval_dir: Path, output_dir: Path, *extra: str) -> list[str]:
        return [
            "--eval-dir",
            str(eval_dir),
            "--harness",
            "claude",
            "--output-dir",
            str(output_dir),
            *extra,
        ]

    def _invoke(
        self,
        argv: list[str],
        adapters: dict[str, HarnessAdapter],
        root: Path,
    ) -> tuple[int, str, str]:
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        exit_code = main(
            argv,
            adapter_resolver=self._make_adapter_resolver(adapters),
            judge_resolver=self._make_judge_resolver(),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )
        return exit_code, stdout.getvalue(), stderr.getvalue()

    def _seed_finished_runs(self, output_dir: Path, run_indexes: tuple[int, ...]) -> None:
        store = CheckpointStore(output_dir)
        for run_index in run_indexes:
            store.append(self._make_checkpoint_record(case_id="case-alpha", run_index=run_index))

    def _read_saved_max_runs(self, output_dir: Path) -> int | None:
        meta_path = output_dir / META_FILENAME
        self.assertTrue(meta_path.is_file(), f"expected {META_FILENAME} in {output_dir}")
        payload = json.loads(meta_path.read_text(encoding="utf-8"))
        return payload["max_runs"]

    # ----- flag bounds and help text -------------------------------------

    def test_Main_HelpText_SaysCapCountsFinishedRunsAcrossAllResumes(self) -> None:
        # Arrange
        expected_flag = "--max-runs"
        expected_phrase = "caps finished runs across all resumes"

        # Act
        help_text = " ".join(build_parser().format_help().split())

        # Assert
        self.assertIn(expected_flag, help_text)
        self.assertIn(expected_phrase, help_text)

    def test_Main_MaxRunsBelowOne_ExitsErrorWithoutAdapterRuns(self) -> None:
        for value in ("0", "-1"):
            with self.subTest(value=value):
                # Arrange
                root, eval_dir, output_dir = self._setup_run()
                adapter = _FakeAdapter("claude")
                expected_exit = EXIT_ERROR
                expected_message = f"invalid --max-runs {value}: must be >= 1"

                # Act
                exit_code, _, stderr = self._invoke(
                    self._argv(eval_dir, output_dir, "--max-runs", value),
                    {"claude": adapter},
                    root,
                )

                # Assert
                self.assertEqual(exit_code, expected_exit)
                self.assertEqual(adapter.recorded_runs, [])
                self.assertIn(expected_message, stderr)

    def test_Main_MaxRunsNotAnInteger_ExitsErrorWithoutAdapterRuns(self) -> None:
        # Arrange
        root, eval_dir, output_dir = self._setup_run()
        adapter = _FakeAdapter("claude")
        expected_exit = EXIT_ERROR
        expected_message = "invalid int value: 'abc'"

        # Act
        exit_code, _, stderr = self._invoke(
            self._argv(eval_dir, output_dir, "--max-runs", "abc"),
            {"claude": adapter},
            root,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertEqual(adapter.recorded_runs, [])
        self.assertIn(expected_message, stderr)

    # ----- saved cap and effective minimum -------------------------------

    def test_Main_SavedCapTenCliFive_ExecutesFiveTotalRunsAndExitsOne(self) -> None:
        # Arrange
        root, eval_dir, output_dir = self._setup_run()
        self._write_configuration_meta(
            output_dir, repo_root=root, eval_dir=eval_dir, max_runs=10
        )
        adapter = _FakeAdapter("claude")
        expected_runs = 5
        expected_saved_cap = 5
        expected_exit = EXIT_BELOW_THRESHOLD  # a cap that leaves planned runs gives 1
        expected_cut_text = "3 planned runs were not executed"

        # Act
        exit_code, _, stderr = self._invoke(
            self._argv(eval_dir, output_dir, "--runs", "8", "--max-runs", "5"),
            {"claude": adapter},
            root,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertEqual(len(adapter.recorded_runs), expected_runs)
        self.assertEqual(self._read_saved_max_runs(output_dir), expected_saved_cap)
        self.assertIn(expected_cut_text, stderr)
        self.assertEqual(self._read_report(output_dir).total_runs, expected_runs)

    def test_Main_SavedCapThreeCliTen_ExecutesThreeTotalRunsAndExitsOne(self) -> None:
        # Arrange
        root, eval_dir, output_dir = self._setup_run()
        self._write_configuration_meta(
            output_dir, repo_root=root, eval_dir=eval_dir, max_runs=3
        )
        adapter = _FakeAdapter("claude")
        expected_runs = 3
        expected_saved_cap = 3
        expected_exit = EXIT_BELOW_THRESHOLD

        # Act
        exit_code, _, _ = self._invoke(
            self._argv(eval_dir, output_dir, "--runs", "6", "--max-runs", "10"),
            {"claude": adapter},
            root,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertEqual(len(adapter.recorded_runs), expected_runs)
        self.assertEqual(self._read_saved_max_runs(output_dir), expected_saved_cap)

    def test_Main_LaterLooserMaxRuns_DoesNotLoosenSavedCap(self) -> None:
        # Arrange
        root, eval_dir, output_dir = self._setup_run()
        adapter = _FakeAdapter("claude")
        expected_runs_after_first = 2
        expected_runs_after_second = 2
        expected_exit = EXIT_BELOW_THRESHOLD

        # Act
        first_exit, _, _ = self._invoke(
            self._argv(eval_dir, output_dir, "--runs", "5", "--max-runs", "2"),
            {"claude": adapter},
            root,
        )
        self.assertEqual(len(adapter.recorded_runs), expected_runs_after_first, "first invocation")
        second_exit, _, _ = self._invoke(
            self._argv(eval_dir, output_dir, "--runs", "5", "--max-runs", "10"),
            {"claude": adapter},
            root,
        )

        # Assert
        self.assertEqual(first_exit, expected_exit)
        self.assertEqual(second_exit, expected_exit)
        self.assertEqual(len(adapter.recorded_runs), expected_runs_after_second)
        self.assertEqual(self._read_saved_max_runs(output_dir), expected_runs_after_first)

    def test_Main_OmittedMaxRuns_KeepsSavedCap(self) -> None:
        # Arrange
        root, eval_dir, output_dir = self._setup_run()
        self._write_configuration_meta(
            output_dir, repo_root=root, eval_dir=eval_dir, max_runs=2
        )
        adapter = _FakeAdapter("claude")
        expected_runs = 2
        expected_saved_cap = 2
        expected_exit = EXIT_BELOW_THRESHOLD

        # Act
        exit_code, _, _ = self._invoke(
            self._argv(eval_dir, output_dir, "--runs", "5"),
            {"claude": adapter},
            root,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertEqual(len(adapter.recorded_runs), expected_runs)
        self.assertEqual(self._read_saved_max_runs(output_dir), expected_saved_cap)

    def test_Main_NoResumeIgnoresSavedCap_ExecutesAllPlannedRuns(self) -> None:
        # Arrange
        root, eval_dir, output_dir = self._setup_run()
        self._write_configuration_meta(
            output_dir, repo_root=root, eval_dir=eval_dir, max_runs=2
        )
        adapter = _FakeAdapter("claude")
        expected_runs = 5
        expected_exit = EXIT_PASS

        # Act
        exit_code, _, _ = self._invoke(
            self._argv(eval_dir, output_dir, "--runs", "5", "--no-resume"),
            {"claude": adapter},
            root,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertEqual(len(adapter.recorded_runs), expected_runs)

    def test_Main_NoResumeWithCliCap_ExecutesOnlyCliCapRuns(self) -> None:
        # Arrange
        root, eval_dir, output_dir = self._setup_run()
        self._write_configuration_meta(
            output_dir, repo_root=root, eval_dir=eval_dir, max_runs=4
        )
        adapter = _FakeAdapter("claude")
        expected_runs = 2
        expected_exit = EXIT_BELOW_THRESHOLD

        # Act
        exit_code, _, _ = self._invoke(
            self._argv(eval_dir, output_dir, "--runs", "5", "--no-resume", "--max-runs", "2"),
            {"claude": adapter},
            root,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertEqual(len(adapter.recorded_runs), expected_runs)
        self.assertEqual(self._read_saved_max_runs(output_dir), 2)

    # ----- cap used up by finished runs ----------------------------------

    def test_Main_CapUsedUpByFinishedRuns_ExecutesNothingAndExitsOne(self) -> None:
        # Arrange
        root, eval_dir, output_dir = self._setup_run()
        self._write_configuration_meta(
            output_dir, repo_root=root, eval_dir=eval_dir, max_runs=2
        )
        self._seed_finished_runs(output_dir, run_indexes=(0, 1))
        adapter = _FakeAdapter("claude")
        expected_runs = 0
        expected_exit = EXIT_BELOW_THRESHOLD
        expected_total = 2
        expected_cut_text = "2 planned runs were not executed"

        # Act
        exit_code, _, stderr = self._invoke(
            self._argv(eval_dir, output_dir, "--runs", "4"),
            {"claude": adapter},
            root,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertEqual(len(adapter.recorded_runs), expected_runs)
        self.assertIn(expected_cut_text, stderr)
        self.assertEqual(self._read_report(output_dir).total_runs, expected_total)

    def test_Main_CapBelowFinishedRuns_NeverExecutesNegativeRuns(self) -> None:
        # Arrange
        root, eval_dir, output_dir = self._setup_run()
        self._write_configuration_meta(
            output_dir, repo_root=root, eval_dir=eval_dir, max_runs=None
        )
        self._seed_finished_runs(output_dir, run_indexes=(0, 1))
        adapter = _FakeAdapter("claude")
        expected_runs = 0
        expected_exit = EXIT_BELOW_THRESHOLD
        expected_total = 2

        # Act
        exit_code, _, _ = self._invoke(
            self._argv(eval_dir, output_dir, "--runs", "4", "--max-runs", "1"),
            {"claude": adapter},
            root,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertEqual(len(adapter.recorded_runs), expected_runs)
        self.assertEqual(self._read_report(output_dir).total_runs, expected_total)

    def test_Main_CapCountReadFailsAfterOpen_ExitsErrorWithStderr(self) -> None:
        # Arrange
        root, eval_dir, output_dir = self._setup_run()
        self._write_configuration_meta(
            output_dir, repo_root=root, eval_dir=eval_dir, max_runs=None
        )
        real_load = CheckpointStore.load_completed
        real_count = CheckpointStore.count_finished_runs
        loaded_checkpoint: list[bool] = []

        def _record_load(store: CheckpointStore, **kwargs: Any) -> Any:
            # The open-time count runs before the checkpoint load; the cap split runs after it.
            loaded_checkpoint.append(True)
            return real_load(store, **kwargs)

        def _fail_count_after_load(store: CheckpointStore) -> int:
            if loaded_checkpoint:
                raise CheckpointError("simulated count failure during the cap split")
            return real_count(store)

        adapter = _FakeAdapter("claude")
        expected_exit = EXIT_ERROR
        expected_prefix = "Error:"

        # Act
        with mock.patch.object(CheckpointStore, "load_completed", _record_load), mock.patch.object(
            CheckpointStore, "count_finished_runs", _fail_count_after_load
        ):
            exit_code, _, stderr = self._invoke(
                self._argv(eval_dir, output_dir, "--runs", "2", "--max-runs", "1"),
                {"claude": adapter},
                root,
            )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertIn(expected_prefix, stderr)
        self.assertEqual(len(adapter.recorded_runs), 0)

    def test_Main_ErroredRecordReloadFailsAfterCutRuns_ExitsErrorWithStderr(self) -> None:
        # Arrange
        root, eval_dir, output_dir = self._setup_run()
        self._write_configuration_meta(
            output_dir, repo_root=root, eval_dir=eval_dir, max_runs=None
        )
        CheckpointStore(output_dir).append(
            self._make_checkpoint_record(case_id="case-alpha", run_index=0, exit_status=1, passed=False, score=0.0)
        )

        def _append_bad_line_during_run(
            case: CaseSpec, staged: StagedWorkspace, arm: str, options: RunOptions
        ) -> CanonicalTrace:
            # The checkpoint turns unreadable while the first paid run is in flight.
            with (output_dir / CHECKPOINT_FILENAME).open("a", encoding="utf-8") as handle:
                handle.write("{bad\n")
            return self._make_trace(case_id=case.name)

        adapter = _FakeAdapter("claude", run_handler=_append_bad_line_during_run)
        expected_exit = EXIT_ERROR
        expected_prefix = "Error:"
        expected_runs = 1

        # Act
        exit_code, _, stderr = self._invoke(
            self._argv(eval_dir, output_dir, "--runs", "2", "--max-runs", "2", "--retry-errors"),
            {"claude": adapter},
            root,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertIn(expected_prefix, stderr)
        self.assertEqual(len(adapter.recorded_runs), expected_runs)

    def test_Main_CappedRunLeavesRunsUnexecuted_ReportFailsAndNamesCutRuns(self) -> None:
        # Arrange
        root, eval_dir, output_dir = self._setup_run()
        adapter = _FakeAdapter("claude")
        expected_cut_runs = 3
        expected_summary_key = "runs_not_executed"
        expected_line = f"Runs not executed (run cap): {expected_cut_runs}"

        # Act
        exit_code, stdout, _ = self._invoke(
            self._argv(eval_dir, output_dir, "--runs", "8", "--max-runs", "5"),
            {"claude": adapter},
            root,
        )

        # Assert
        report = self._read_report(output_dir)
        self.assertIn(expected_summary_key, report.summary)
        self.assertEqual(report.summary[expected_summary_key], expected_cut_runs)
        self.assertFalse(report.meets_threshold)
        self.assertIn(expected_line, stdout)
        self.assertEqual(exit_code, EXIT_BELOW_THRESHOLD)

    # ----- retries, rate limits and concurrency --------------------------

    def test_Main_RetryErrorsUnderCap_RetriesWithinRemainingRuns(self) -> None:
        # Arrange
        root, eval_dir, output_dir = self._setup_run()
        self._write_configuration_meta(
            output_dir, repo_root=root, eval_dir=eval_dir, max_runs=None
        )
        CheckpointStore(output_dir).append(
            self._make_checkpoint_record(case_id="case-alpha", run_index=0, exit_status=1, passed=False, score=0.0)
        )
        adapter = _FakeAdapter("claude")
        expected_runs = 1
        expected_exit = EXIT_BELOW_THRESHOLD
        expected_total = 1
        expected_errored = 0

        # Act
        exit_code, _, _ = self._invoke(
            self._argv(eval_dir, output_dir, "--runs", "2", "--max-runs", "2", "--retry-errors"),
            {"claude": adapter},
            root,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertEqual(len(adapter.recorded_runs), expected_runs)
        report = self._read_report(output_dir)
        self.assertEqual(report.total_runs, expected_total)
        self.assertEqual(report.summary["errored_runs"], expected_errored)

    def test_Main_RetryErrorsCutByCap_KeepsErroredRecordInReport(self) -> None:
        # Arrange
        root, eval_dir, output_dir = self._setup_run()
        self._write_configuration_meta(
            output_dir, repo_root=root, eval_dir=eval_dir, max_runs=None
        )
        CheckpointStore(output_dir).append(
            self._make_checkpoint_record(case_id="case-alpha", run_index=0, exit_status=1, passed=False, score=0.0)
        )
        adapter = _FakeAdapter("claude")
        expected_runs = 0
        expected_exit = EXIT_BELOW_THRESHOLD
        expected_total = 1
        expected_errored = 1

        # Act
        exit_code, _, _ = self._invoke(
            self._argv(eval_dir, output_dir, "--runs", "2", "--max-runs", "1", "--retry-errors"),
            {"claude": adapter},
            root,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertEqual(len(adapter.recorded_runs), expected_runs)
        report = self._read_report(output_dir)
        self.assertEqual(report.total_runs, expected_total)
        self.assertEqual(report.summary["errored_runs"], expected_errored)

    def test_Main_RateLimitedRunsDoNotUseCap_LaterResumeExecutesFullCap(self) -> None:
        # Arrange
        root, eval_dir, output_dir = self._setup_run()
        limited = _FakeAdapter(
            "claude",
            run_handler=lambda case, staged, arm, opts: self._make_trace(
                case_id=case.name,
                arm=arm,
                final_message="429 rate limit exceeded",
                rate_limited=True,
            ),
        )
        expected_first_exit = EXIT_RATE_LIMITED
        first_exit, _, _ = self._invoke(
            self._argv(eval_dir, output_dir, "--runs", "3", "--max-runs", "2"),
            {"claude": limited},
            root,
        )
        self.assertEqual(first_exit, expected_first_exit)
        self.assertEqual(CheckpointStore(output_dir).count_finished_runs(), 0)
        adapter = _FakeAdapter("claude")
        expected_runs = 2
        expected_exit = EXIT_BELOW_THRESHOLD

        # Act
        second_exit, _, _ = self._invoke(
            self._argv(eval_dir, output_dir, "--runs", "3", "--max-runs", "2"),
            {"claude": adapter},
            root,
        )

        # Assert
        self.assertEqual(second_exit, expected_exit)
        self.assertEqual(len(adapter.recorded_runs), expected_runs)

    def test_Main_ConcurrencyFourWithCap_ExecutesExactlyCapRuns(self) -> None:
        # Arrange
        root, eval_dir, output_dir = self._setup_run()
        adapter = _FakeAdapter("claude")
        expected_runs = 3
        expected_exit = EXIT_BELOW_THRESHOLD
        expected_finished = 3

        # Act
        exit_code, _, _ = self._invoke(
            self._argv(
                eval_dir, output_dir, "--runs", "8", "--concurrency", "4", "--max-runs", "3"
            ),
            {"claude": adapter},
            root,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertEqual(len(adapter.recorded_runs), expected_runs)
        self.assertEqual(CheckpointStore(output_dir).count_finished_runs(), expected_finished)

    # ----- two processes on one run folder -------------------------------

    def test_Main_CappedRunFolder_RefusesSecondProcess(self) -> None:
        # Arrange
        root, eval_dir, output_dir = self._setup_run()
        child = self._start_blocking_child(
            self._argv(eval_dir, output_dir, "--runs", "1", "--max-runs", "2"),
            root,
        )
        self.assertIsNone(child.poll(), "capped child must still hold the folder")
        adapter = _FakeAdapter("claude")
        expected_exit = EXIT_ERROR
        expected_message = "in use by another process"

        # Act
        exit_code, _, stderr = self._invoke(
            self._argv(eval_dir, output_dir, "--runs", "1"),
            {"claude": adapter},
            root,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertEqual(adapter.recorded_runs, [])
        self.assertIn(expected_message, stderr)

    def test_Main_UncappedRunFolder_AllowsSecondUncappedProcess(self) -> None:
        # Arrange
        root, eval_dir, output_dir = self._setup_run()
        child = self._start_blocking_child(
            self._argv(eval_dir, output_dir, "--runs", "1"),
            root,
        )
        self.assertIsNone(child.poll(), "uncapped child must still hold the folder")
        adapter = _FakeAdapter("claude")
        expected_exit = EXIT_PASS

        # Act
        exit_code, _, stderr = self._invoke(
            self._argv(eval_dir, output_dir, "--runs", "1"),
            {"claude": adapter},
            root,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit, msg=stderr)
        self.assertNotIn("in use by another process", stderr)


FAKE_CLAUDE_TEMPLATE = """#!__PYTHON__
import sys

OUTPUTS = __OUTPUTS__


def main():
    argv = sys.argv[1:]
    prompt = argv[argv.index("-p") + 1] if "-p" in argv else ""
    for token, spec in OUTPUTS.items():
        if token in prompt:
            for line in spec["lines"]:
                sys.stdout.write(line + "\\n")
            sys.stdout.flush()
            sys.stderr.write(spec["stderr"])
            sys.stderr.flush()
            return spec["exit"]
    sys.stderr.write("fake claude: no output configured for this prompt\\n")
    return 2


sys.exit(main())
"""

GREP_OK_GRADER = (
    "---\n"
    "type: regex\n"
    "arm: both\n"
    "target: last_message\n"
    "pattern: 'ok'\n"
    "flags: ''\n"
    "match: contains\n"
    "---\n"
    "Final message must contain ok.\n"
)
GREP_ABSENT_GRADER = (
    "---\n"
    "type: regex\n"
    "arm: both\n"
    "target: last_message\n"
    "pattern: 'absent-token'\n"
    "flags: ''\n"
    "match: contains\n"
    "---\n"
    "Final message must contain absent-token.\n"
)
NOT_CONTAINS_GRADER = (
    "---\n"
    "type: regex\n"
    "arm: both\n"
    "target: last_message\n"
    "pattern: 'error'\n"
    "flags: ''\n"
    "match: not_contains\n"
    "---\n"
    "Final message must not contain error.\n"
)


class TestCliOutcomeCategories(_CliFixtureMixin, unittest.TestCase):
    """Verify the outcome categories: end to end, not_contains, judge and concurrency."""

    def _write_fake_claude(self, path: Path, outputs: dict[str, dict[str, Any]]) -> Path:
        script = FAKE_CLAUDE_TEMPLATE.replace("__PYTHON__", sys.executable).replace(
            "__OUTPUTS__", json.dumps(outputs)
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(script, encoding="utf-8")
        path.chmod(0o755)
        return path

    def _assistant_line(self, text: str) -> str:
        return json.dumps(
            {
                "type": "assistant",
                "message": {
                    "id": "msg_1",
                    "role": "assistant",
                    "content": [{"type": "text", "text": text}],
                },
            }
        )

    def _outcome_runs(self, items: Any) -> list[str]:
        return [item["run"] for item in items]

    def test_Main_ClaudeAdapterFakeBinaryFiveOutcomes_ReportListsEachCategory(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        bin_dir = root / "bin"
        token_full = "outcome-full"
        token_partial = "outcome-partial"
        token_failing = "outcome-failing"
        token_malformed = "outcome-malformed"
        token_rate = "outcome-rate"
        ok_line = self._assistant_line("ok")
        nope_line = self._assistant_line("nope")
        outputs = {
            token_full: {"lines": [ok_line], "stderr": "", "exit": 0},
            token_partial: {"lines": [ok_line], "stderr": "", "exit": 0},
            token_failing: {"lines": [nope_line], "stderr": "", "exit": 0},
            token_malformed: {"lines": ["this line is not stream json"], "stderr": "", "exit": 0},
            token_rate: {
                "lines": [
                    json.dumps(
                        {
                            "type": "result",
                            "is_error": True,
                            "api_error_status": 429,
                            "result": "Request failed",
                        }
                    )
                ],
                "stderr": "HTTP 429 rate limit exceeded\n",
                "exit": 1,
            },
        }
        self._write_fake_claude(bin_dir / "claude", outputs)
        self._write_case(
            eval_dir,
            "e2e-a-full",
            prompt_text=f"Outcome token: {token_full}\n",
        )
        self._write_case(
            eval_dir,
            "e2e-b-partial",
            prompt_text=f"Outcome token: {token_partial}\n",
            graders={"check-ok.md": GREP_OK_GRADER, "check-absent.md": GREP_ABSENT_GRADER},
        )
        self._write_case(
            eval_dir,
            "e2e-c-failing",
            prompt_text=f"Outcome token: {token_failing}\n",
        )
        self._write_case(
            eval_dir,
            "e2e-d-malformed",
            prompt_text=f"Outcome token: {token_malformed}\n",
        )
        self._write_case(
            eval_dir,
            "e2e-e-rate",
            prompt_text=f"Outcome token: {token_rate}\n",
        )
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_RATE_LIMITED
        expected_total_runs = 4
        expected_agent_failures = [
            {"run": "e2e-c-failing/claude/with#0", "reason": "graders_failed"}
        ]
        expected_format_mismatch_runs = ["e2e-d-malformed/claude/with#0"]
        expected_infrastructure_blocks = [
            {"run": "e2e-e-rate/claude/with#0", "reason": "rate_limited"}
        ]
        expected_full_runs = ["e2e-a-full/claude/with#0"]
        expected_partial_runs = ["e2e-b-partial/claude/with#0"]
        expected_section_word = "Outcomes"

        # Act
        with mock.patch.dict(
            os.environ,
            {"PATH": f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}"},
        ):
            exit_code = main(
                [
                    "--eval-dir",
                    str(eval_dir),
                    "--harness",
                    "claude",
                    "--output-dir",
                    str(output_dir),
                ],
                adapter_resolver=lambda name: ClaudeAdapter(),
                judge_resolver=self._make_judge_resolver(),
                stage_fn=stage_fn,
                repo_root=root,
                stdout=stdout,
                stderr=stderr,
            )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        report = self._read_report(output_dir)
        self.assertEqual(report.total_runs, expected_total_runs)
        outcomes = report.summary.get("outcomes") or {}
        self.assertEqual(outcomes.get("agent_failures"), expected_agent_failures)
        self.assertEqual(
            self._outcome_runs(outcomes.get("harness_format_mismatches", [])),
            expected_format_mismatch_runs,
        )
        self.assertEqual(outcomes.get("infrastructure_blocks"), expected_infrastructure_blocks)
        passes = outcomes.get("passes") or {}
        self.assertEqual(passes.get("full"), expected_full_runs)
        self.assertEqual(passes.get("partial"), expected_partial_runs)
        self.assertIn(expected_section_word, stdout.getvalue())

    def test_Main_NotContainsGraderPassesOnEmptyOutput_StaysMismatchAndFailsThreshold(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        case_name = "case-empty"
        self._write_case(
            eval_dir,
            case_name,
            graders={"check-absent.md": NOT_CONTAINS_GRADER},
        )
        adapter = _FakeAdapter(
            "claude",
            run_handler=lambda case, staged, arm, opts: self._make_trace(
                case_id=case.name,
                arm=arm,
                final_message="",
            ),
        )
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_BELOW_THRESHOLD
        expected_mismatch_runs = [f"{case_name}/claude/with#0"]

        # Act
        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
            judge_resolver=self._make_judge_resolver(),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        report = self._read_report(output_dir)
        self.assertFalse(report.meets_threshold)
        outcomes = report.summary.get("outcomes") or {}
        self.assertEqual(
            self._outcome_runs(outcomes.get("harness_format_mismatches", [])),
            expected_mismatch_runs,
        )
        self.assertEqual((outcomes.get("passes") or {}).get("full"), [])

    def test_Main_JudgeRateLimitDuringLlmGrading_ListsBlockedRunAsRateLimited(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        llm_grader = {
            "check-llm.md": (
                "---\n"
                "type: llm\n"
                "arm: both\n"
                "focus: last_message\n"
                "---\n"
                "Evaluate output.\n"
            )
        }
        self._write_case(eval_dir, "case-01", graders=llm_grader)
        self._write_case(eval_dir, "case-02", graders=llm_grader)
        adapter = _FakeAdapter(
            "claude",
            run_handler=lambda case, staged, arm, opts: self._make_trace(
                case_id=case.name,
                arm=arm,
                final_message=case.name,
            ),
        )

        def _judge_vote(criteria: str, subject: str) -> JudgeVote:
            del criteria
            if subject == "case-02":
                raise RateLimitError("judge 429 rate limit")
            return JudgeVote(passed=True, raw_output="PASS")

        judge = _FakeJudge("claude", vote_handler=_judge_vote)
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_RATE_LIMITED
        expected_blocks = [{"run": "case-02/claude/with#0", "reason": "rate_limited"}]

        # Act
        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--judge",
                "claude",
                "--concurrency",
                "1",
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
            judge_resolver=self._make_judge_resolver(judge=judge),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        report = self._read_report(output_dir)
        outcomes = report.summary.get("outcomes") or {}
        self.assertEqual(outcomes.get("infrastructure_blocks"), expected_blocks)
        self.assertEqual(report.total_runs, 1)

    def test_Main_TwoInFlightRateLimitedRunsAtConcurrencyTwo_ListsBothAsRateLimited(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-01")
        self._write_case(eval_dir, "case-02")
        barrier = threading.Barrier(2, timeout=10.0)

        def _both_rate_limited(
            case: CaseSpec,
            staged: StagedWorkspace,
            arm: str,
            opts: RunOptions,
        ) -> CanonicalTrace:
            del case, staged, arm, opts
            try:
                barrier.wait()
            except threading.BrokenBarrierError:
                pass
            raise RateLimitError("concurrent 429")

        adapter = _FakeAdapter("claude", run_handler=_both_rate_limited)
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_RATE_LIMITED
        expected_blocked_runs = [
            {"run": "case-01/claude/with#0", "reason": "rate_limited"},
            {"run": "case-02/claude/with#0", "reason": "rate_limited"},
        ]
        expected_total_runs = 0

        # Act
        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--concurrency",
                "2",
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
            judge_resolver=self._make_judge_resolver(),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit)
        report = self._read_report(output_dir)
        self.assertEqual(report.total_runs, expected_total_runs)
        outcomes = report.summary.get("outcomes") or {}
        blocks = sorted(outcomes.get("infrastructure_blocks") or [], key=lambda item: item["run"])
        self.assertEqual(blocks, expected_blocked_runs)


class _LoopbackLocalJudgeServer:
    """Loopback HTTP server recording requests and serving scripted judge responses."""

    def __init__(
        self,
        *,
        models_status: int = 200,
        models_body: bytes = b'{"data": []}',
        chat_status: int = 200,
        chat_body: bytes = b'{"choices": [{"message": {"content": "PASS"}}]}',
    ) -> None:
        self._lock = threading.Lock()
        self.requests: list[dict[str, Any]] = []
        self._models_status = models_status
        self._models_body = models_body
        self._chat_status = chat_status
        self._chat_body = chat_body
        outer = self

        class _Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, format: str, *args: Any) -> None:
                del format, args

            def _handle_request(self, method: str) -> None:
                content_length = int(self.headers.get("Content-Length", "0") or "0")
                raw_body = self.rfile.read(content_length) if content_length > 0 else b""
                parsed_json: Any = None
                if raw_body:
                    try:
                        parsed_json = json.loads(raw_body.decode("utf-8"))
                    except (UnicodeDecodeError, json.JSONDecodeError):
                        parsed_json = None
                normalized_headers = {k.lower(): v for k, v in self.headers.items()}
                with outer._lock:
                    outer.requests.append(
                        {
                            "method": method,
                            "path": self.path,
                            "headers": normalized_headers,
                            "raw_body": raw_body,
                            "json": parsed_json,
                        }
                    )
                    if method == "GET" and self.path == "/v1/models":
                        status = outer._models_status
                        body = outer._models_body
                    else:
                        status = outer._chat_status
                        body = outer._chat_body
                try:
                    self.send_response(status)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError, OSError):
                    return

            def do_GET(self) -> None:
                self._handle_request("GET")

            def do_POST(self) -> None:
                self._handle_request("POST")

        class _SilentThreadingHTTPServer(ThreadingHTTPServer):
            daemon_threads = True
            allow_reuse_address = True

            def handle_error(self, request: Any, client_address: Any) -> None:
                del request, client_address
                return None

        self.server = _SilentThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self.port = self.server.server_address[1]
        self._thread = threading.Thread(
            target=lambda: self.server.serve_forever(poll_interval=0.05),
            name="loopback-local-judge-cli-test",
            daemon=True,
        )
        self._thread.start()

    def shutdown_and_close(self) -> None:
        """Stop the HTTP server and wait briefly for its serving thread."""
        self.server.shutdown()
        self.server.server_close()
        self._thread.join(timeout=2.0)


class TestCliLocalHttpJudge(_CliFixtureMixin, unittest.TestCase):
    """Verify CLI flag validation, preflight, execution, and resume for --judge local."""

    def _start_loopback_server(
        self,
        *,
        models_status: int = 200,
        models_body: bytes = b'{"data": []}',
        chat_status: int = 200,
        chat_body: bytes = b'{"choices": [{"message": {"content": "PASS"}}]}',
    ) -> _LoopbackLocalJudgeServer:
        server = _LoopbackLocalJudgeServer(
            models_status=models_status,
            models_body=models_body,
            chat_status=chat_status,
            chat_body=chat_body,
        )
        self.addCleanup(server.shutdown_and_close)
        return server

    def _reserve_closed_port(self) -> int:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(("127.0.0.1", 0))
            return int(sock.getsockname()[1])

    def _write_llm_case(self, eval_dir: Path, case_name: str = "case-llm") -> Path:
        llm_grader = {
            "check-llm.md": (
                "---\n"
                "type: llm\n"
                "arm: both\n"
                "focus: last_message\n"
                "---\n"
                "Evaluate that the output indicates success.\n"
            )
        }
        return self._write_case(eval_dir, case_name, graders=llm_grader)

    def _read_meta(self, output_dir: Path) -> dict[str, Any]:
        return json.loads((output_dir / META_FILENAME).read_text(encoding="utf-8"))

    def test_Main_ExplicitJudgeUrlWithNonLocalJudge_ExitsErrorWithDiagnosticAndZeroRuns(
        self,
    ) -> None:
        # Arrange
        expected_exit = EXIT_ERROR
        expected_url_flag = "--judge-url"
        expected_local_flag = "--judge local"
        forbidden_parser_error = "unrecognized arguments"
        expected_recorded_runs: list[Any] = []

        for judge_mode in ("none", "claude"):
            with self.subTest(judge_mode=judge_mode):
                root = self._create_temp_dir()
                eval_dir = root / "evals"
                output_dir = root / "out"
                self._write_case(eval_dir, "case-alpha")
                adapter = _FakeAdapter("claude")
                fake_judge = _FakeJudge("claude") if judge_mode == "claude" else None
                stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
                stdout = io.StringIO()
                stderr = io.StringIO()

                # Act
                exit_code = main(
                    [
                        "--eval-dir",
                        str(eval_dir),
                        "--harness",
                        "claude",
                        "--judge",
                        judge_mode,
                        "--judge-url",
                        "http://127.0.0.1:8080",
                        "--output-dir",
                        str(output_dir),
                    ],
                    adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
                    judge_resolver=self._make_judge_resolver(judge=fake_judge),
                    stage_fn=stage_fn,
                    repo_root=root,
                    stdout=stdout,
                    stderr=stderr,
                )
                stderr_text = stderr.getvalue()

                # Assert
                self.assertEqual(exit_code, expected_exit)
                self.assertNotIn(forbidden_parser_error, stderr_text)
                self.assertIn(expected_url_flag, stderr_text)
                self.assertIn(expected_local_flag, stderr_text)
                self.assertEqual(adapter.recorded_runs, expected_recorded_runs)

    def test_Main_InvalidEvalJudgeUrlEnv_IgnoredForNonLocalJudgesAndRejectedForLocalJudge(
        self,
    ) -> None:
        # Arrange
        invalid_env_url = "ftp://invalid:badport"
        expected_non_local_exit = EXIT_PASS
        expected_local_exit = EXIT_ERROR
        expected_non_local_run_count = 1
        expected_local_recorded_runs: list[Any] = []
        forbidden_choice_error = "invalid choice"
        outcomes: dict[str, tuple[int, str, _FakeAdapter]] = {}

        # Act
        with mock.patch.dict(os.environ, {"EVAL_JUDGE_URL": invalid_env_url}):
            for judge_mode in ("none", "claude", "local"):
                root = self._create_temp_dir()
                eval_dir = root / "evals"
                output_dir = root / "out"
                self._write_case(eval_dir, "case-alpha")
                adapter = _FakeAdapter("claude")
                stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
                stdout = io.StringIO()
                stderr = io.StringIO()
                resolver = (
                    self._make_judge_resolver(
                        judge=_FakeJudge("claude") if judge_mode == "claude" else None
                    )
                    if judge_mode != "local"
                    else None
                )
                exit_code = main(
                    [
                        "--eval-dir",
                        str(eval_dir),
                        "--harness",
                        "claude",
                        "--judge",
                        judge_mode,
                        "--output-dir",
                        str(output_dir),
                    ],
                    adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
                    judge_resolver=resolver,
                    stage_fn=stage_fn,
                    repo_root=root,
                    stdout=stdout,
                    stderr=stderr,
                )
                outcomes[judge_mode] = (exit_code, stderr.getvalue(), adapter)

        # Assert
        for non_local_mode in ("none", "claude"):
            exit_code, stderr_text, adapter = outcomes[non_local_mode]
            self.assertEqual(exit_code, expected_non_local_exit, msg=stderr_text)
            self.assertEqual(len(adapter.recorded_runs), expected_non_local_run_count)
        local_exit, local_stderr, local_adapter = outcomes["local"]
        self.assertEqual(local_exit, expected_local_exit)
        self.assertNotIn(forbidden_choice_error, local_stderr)
        self.assertEqual(local_adapter.recorded_runs, expected_local_recorded_runs)

    def test_Main_LocalJudgeWithEmptyExplicitJudgeUrl_ExitsErrorEvenWhenEnvSet(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_case(eval_dir, "case-alpha")
        adapter = _FakeAdapter("claude")
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()
        expected_exit = EXIT_ERROR
        expected_empty_token = "empty"
        forbidden_tokens = ("invalid choice", "unrecognized arguments")
        expected_recorded_runs: list[Any] = []

        # Act
        with mock.patch.dict(os.environ, {"EVAL_JUDGE_URL": "http://127.0.0.1:8080"}):
            exit_code = main(
                [
                    "--eval-dir",
                    str(eval_dir),
                    "--harness",
                    "claude",
                    "--judge",
                    "local",
                    "--judge-url",
                    "",
                    "--output-dir",
                    str(output_dir),
                ],
                adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
                stage_fn=stage_fn,
                repo_root=root,
                stdout=stdout,
                stderr=stderr,
            )
        stderr_text = stderr.getvalue()

        # Assert
        self.assertEqual(exit_code, expected_exit)
        for token in forbidden_tokens:
            self.assertNotIn(token, stderr_text)
        self.assertIn(expected_empty_token, stderr_text.lower())
        self.assertEqual(adapter.recorded_runs, expected_recorded_runs)

    def test_Main_LocalJudgeWithMissingOrInvalidEnvUrlAndNoFlag_ExitsErrorWithZeroRuns(
        self,
    ) -> None:
        # Arrange
        expected_exit = EXIT_ERROR
        expected_local_judge_token = "local judge"
        forbidden_tokens = ("invalid choice", "secret", "tok=1", "frag")
        expected_recorded_runs: list[Any] = []
        env_variants: list[tuple[str, str | None]] = [
            ("missing", None),
            ("invalid", "ftp://user:secret@127.0.0.1:8080?tok=1#frag"),
        ]

        for label, env_url in env_variants:
            with self.subTest(env_variant=label):
                root = self._create_temp_dir()
                eval_dir = root / "evals"
                output_dir = root / "out"
                self._write_case(eval_dir, "case-alpha")
                adapter = _FakeAdapter("claude")
                stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
                stdout = io.StringIO()
                stderr = io.StringIO()
                patched_env = dict(os.environ)
                if env_url is None:
                    patched_env.pop("EVAL_JUDGE_URL", None)
                else:
                    patched_env["EVAL_JUDGE_URL"] = env_url

                # Act
                with mock.patch.dict(os.environ, patched_env, clear=True):
                    exit_code = main(
                        [
                            "--eval-dir",
                            str(eval_dir),
                            "--harness",
                            "claude",
                            "--judge",
                            "local",
                            "--output-dir",
                            str(output_dir),
                        ],
                        adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
                        stage_fn=stage_fn,
                        repo_root=root,
                        stdout=stdout,
                        stderr=stderr,
                    )
                stderr_text = stderr.getvalue()

                # Assert
                self.assertEqual(exit_code, expected_exit)
                for token in forbidden_tokens:
                    self.assertNotIn(token, stderr_text)
                self.assertIn(expected_local_judge_token, stderr_text.lower())
                self.assertEqual(adapter.recorded_runs, expected_recorded_runs)

    def test_Main_LocalJudgePreflightHttp503_AbortsWithSanitizedUrlAndZeroRuns(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_llm_case(eval_dir)
        secret_body = "SECRET_PREFLIGHT_BODY"
        server = self._start_loopback_server(
            models_status=503,
            models_body=secret_body.encode("utf-8"),
        )
        raw_url = f"http://user:secret@127.0.0.1:{server.port}/v1?token=abc#frag"
        expected_sanitized_url = f"http://127.0.0.1:{server.port}/v1"
        forbidden_tokens = (
            "user",
            "secret",
            "token=abc",
            "frag",
            secret_body,
            "invalid choice",
            "unrecognized arguments",
        )
        expected_exit = EXIT_ERROR
        expected_preflight_method = "GET"
        expected_preflight_path = "/v1/models"
        expected_request_count = 1
        expected_recorded_runs: list[Any] = []
        adapter = _FakeAdapter("claude")
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()

        # Act
        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--judge",
                "local",
                "--judge-url",
                raw_url,
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )
        stderr_text = stderr.getvalue()

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertIn(expected_sanitized_url, stderr_text)
        for token in forbidden_tokens:
            self.assertNotIn(token, stderr_text)
        self.assertEqual(adapter.recorded_runs, expected_recorded_runs)
        self.assertEqual(len(server.requests), expected_request_count)
        self.assertEqual(server.requests[0]["method"], expected_preflight_method)
        self.assertEqual(server.requests[0]["path"], expected_preflight_path)

    def test_Main_LocalJudgePreflightUnreachablePort_AbortsWithSanitizedUrlAndZeroRuns(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_llm_case(eval_dir)
        closed_port = self._reserve_closed_port()
        raw_url = f"http://user:secret@127.0.0.1:{closed_port}/v1?token=abc#frag"
        expected_sanitized_url = f"http://127.0.0.1:{closed_port}/v1"
        forbidden_tokens = (
            "user",
            "secret",
            "token=abc",
            "frag",
            "invalid choice",
            "unrecognized arguments",
        )
        expected_exit = EXIT_ERROR
        expected_recorded_runs: list[Any] = []
        adapter = _FakeAdapter("claude")
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()

        # Act
        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--judge",
                "local",
                "--judge-url",
                raw_url,
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )
        stderr_text = stderr.getvalue()

        # Assert
        self.assertEqual(exit_code, expected_exit)
        self.assertIn(expected_sanitized_url, stderr_text)
        for token in forbidden_tokens:
            self.assertNotIn(token, stderr_text)
        self.assertEqual(adapter.recorded_runs, expected_recorded_runs)

    def test_Main_LocalJudgeExplicitUrlAndModel_RunsPreflightAndThreeVotesAndWritesReportAndMeta(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_llm_case(eval_dir)
        server = self._start_loopback_server()
        judge_url = f"http://127.0.0.1:{server.port}"
        expected_judge = "local"
        expected_judge_model = "local-qwen"
        expected_exit = EXIT_PASS
        expected_total_requests = 4
        expected_preflight_method = "GET"
        expected_preflight_path = "/v1/models"
        expected_chat_method = "POST"
        expected_chat_path = "/v1/chat/completions"
        expected_temperature = 0
        expected_total_runs = 1
        adapter = _FakeAdapter("claude")
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()

        # Act
        exit_code = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--judge",
                expected_judge,
                "--judge-url",
                judge_url,
                "--judge-model",
                expected_judge_model,
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=stdout,
            stderr=stderr,
        )

        # Assert
        self.assertEqual(exit_code, expected_exit, msg=stderr.getvalue())
        self.assertEqual(len(server.requests), expected_total_requests)
        self.assertEqual(server.requests[0]["method"], expected_preflight_method)
        self.assertEqual(server.requests[0]["path"], expected_preflight_path)
        for vote_req in server.requests[1:]:
            self.assertEqual(vote_req["method"], expected_chat_method)
            self.assertEqual(vote_req["path"], expected_chat_path)
            self.assertEqual(vote_req["json"]["model"], expected_judge_model)
            self.assertEqual(vote_req["json"]["temperature"], expected_temperature)
        report = self._read_report(output_dir)
        self.assertEqual(report.total_runs, expected_total_runs)
        self.assertTrue(report.meets_threshold)
        meta = self._read_meta(output_dir)
        global_fp = meta["fingerprint"]["global"]
        self.assertEqual(global_fp["judge"], expected_judge)
        self.assertEqual(global_fp["judge_url"], judge_url)
        self.assertEqual(global_fp["judge_model"], expected_judge_model)

    def test_Main_LocalJudgeEnvUrlFallbackAndDefaultModel_UsesDefaultModelAndSanitizesMetaUrl(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_llm_case(eval_dir)
        server = self._start_loopback_server()
        raw_env_url = f"http://user:secret@127.0.0.1:{server.port}?token=abc#frag"
        expected_sanitized_url = f"http://127.0.0.1:{server.port}"
        expected_judge = "local"
        expected_judge_model = "default"
        expected_exit = EXIT_PASS
        expected_total_requests = 4
        expected_preflight_method = "GET"
        expected_preflight_path = "/v1/models"
        expected_chat_method = "POST"
        expected_chat_path = "/v1/chat/completions"
        expected_temperature = 0
        expected_total_runs = 1
        forbidden_tokens = ("user", "secret", "token=abc", "frag")
        adapter = _FakeAdapter("claude")
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        stdout = io.StringIO()
        stderr = io.StringIO()

        # Act
        with mock.patch.dict(os.environ, {"EVAL_JUDGE_URL": raw_env_url}):
            exit_code = main(
                [
                    "--eval-dir",
                    str(eval_dir),
                    "--harness",
                    "claude",
                    "--judge",
                    expected_judge,
                    "--output-dir",
                    str(output_dir),
                ],
                adapter_resolver=self._make_adapter_resolver({"claude": adapter}),
                stage_fn=stage_fn,
                repo_root=root,
                stdout=stdout,
                stderr=stderr,
            )

        # Assert
        self.assertEqual(exit_code, expected_exit, msg=stderr.getvalue())
        self.assertEqual(len(server.requests), expected_total_requests)
        self.assertEqual(server.requests[0]["method"], expected_preflight_method)
        self.assertEqual(server.requests[0]["path"], expected_preflight_path)
        for vote_req in server.requests[1:]:
            self.assertEqual(vote_req["method"], expected_chat_method)
            self.assertEqual(vote_req["path"], expected_chat_path)
            self.assertEqual(vote_req["json"]["model"], expected_judge_model)
            self.assertEqual(vote_req["json"]["temperature"], expected_temperature)
        report = self._read_report(output_dir)
        self.assertEqual(report.total_runs, expected_total_runs)
        self.assertTrue(report.meets_threshold)
        meta = self._read_meta(output_dir)
        global_fp = meta["fingerprint"]["global"]
        self.assertEqual(global_fp["judge"], expected_judge)
        self.assertEqual(global_fp["judge_url"], expected_sanitized_url)
        self.assertEqual(global_fp["judge_model"], expected_judge_model)
        serialized_meta = json.dumps(meta)
        for token in forbidden_tokens:
            self.assertNotIn(token, serialized_meta)
            self.assertNotIn(token, stdout.getvalue())
            self.assertNotIn(token, stderr.getvalue())

    def test_Main_ChangedJudgeUrlOnResume_ExitsErrorNamingJudgeUrlWithZeroRuns(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        eval_dir = root / "evals"
        output_dir = root / "out"
        self._write_llm_case(eval_dir)
        server_a = self._start_loopback_server()
        server_b = self._start_loopback_server()
        url_a = f"http://127.0.0.1:{server_a.port}"
        url_b = f"http://127.0.0.1:{server_b.port}"
        first_adapter = _FakeAdapter("claude")
        resume_adapter = _FakeAdapter("claude")
        stage_fn, _, _ = self._make_stage_tracker(root / "tmp")
        first_stdout = io.StringIO()
        first_stderr = io.StringIO()
        resume_stdout = io.StringIO()
        resume_stderr = io.StringIO()
        expected_first_exit = EXIT_PASS
        expected_resume_exit = EXIT_ERROR
        expected_changed_field = "judge_url"
        forbidden_tokens = ("invalid choice", "unrecognized arguments")
        expected_resume_recorded_runs: list[Any] = []

        # Act
        first_exit = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--judge",
                "local",
                "--judge-url",
                url_a,
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": first_adapter}),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=first_stdout,
            stderr=first_stderr,
        )
        resume_exit = main(
            [
                "--eval-dir",
                str(eval_dir),
                "--harness",
                "claude",
                "--judge",
                "local",
                "--judge-url",
                url_b,
                "--output-dir",
                str(output_dir),
            ],
            adapter_resolver=self._make_adapter_resolver({"claude": resume_adapter}),
            stage_fn=stage_fn,
            repo_root=root,
            stdout=resume_stdout,
            stderr=resume_stderr,
        )
        resume_stderr_text = resume_stderr.getvalue()

        # Assert
        self.assertEqual(first_exit, expected_first_exit, msg=first_stderr.getvalue())
        self.assertEqual(resume_exit, expected_resume_exit)
        for token in forbidden_tokens:
            self.assertNotIn(token, resume_stderr_text)
        self.assertIn(expected_changed_field, resume_stderr_text)
        self.assertEqual(resume_adapter.recorded_runs, expected_resume_recorded_runs)


if __name__ == "__main__":
    unittest.main()
