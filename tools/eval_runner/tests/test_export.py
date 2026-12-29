"""Unit and round-trip tests for tools.eval_runner.export."""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

from tools.eval_runner.checkpoint import CHECKPOINT_FILENAME, CheckpointStore
from tools.eval_runner.contracts import (
    SCHEMA_VERSION,
    CanonicalTrace,
    CheckpointRecord,
    GraderResult,
    RunKey,
    ToolInvocation,
)
from tools.eval_runner.export import (
    EXIT_ERROR,
    EXIT_OK,
    EXIT_REFUSED,
    ExportError,
    ExportResult,
    export_checkpoint,
    main,
)
from tools.eval_runner.redact import REDACTED, redact_data
from tools.eval_runner.report import REPORT_FILENAME

REPO_ROOT = Path(__file__).resolve().parents[3]
EVAL_GROUPING_SCRIPT = (
    REPO_ROOT / "skills" / "writing-skills" / "scripts" / "eval_grouping.py"
)
EVAL_VERDICT_SCRIPT = (
    REPO_ROOT / "skills" / "writing-skills" / "scripts" / "eval_verdict.py"
)

DEFAULT_CASE_ID = "case-a"
DEFAULT_HARNESS = "claude"
DEFAULT_ARM = "with"
DEFAULT_TIMESTAMP = "2026-12-29T06:00:00Z"
SECRET_PATTERN = "sk-ant-testsecret1234567890"
ENV_SECRET_NAME = "MY_API_TOKEN"
ENV_SECRET_VALUE = "my_super_secret_token_987654"


class _ExportFixtureMixin:
    """Helpers for building checkpoint logs, aggregate reports, and round-trip files."""

    def _make_record(
        self,
        *,
        case_id: str = DEFAULT_CASE_ID,
        harness: str = DEFAULT_HARNESS,
        arm: str = DEFAULT_ARM,
        run_index: int = 0,
        judge: str = "none",
        exit_status: int = 0,
        timed_out: bool = False,
        rate_limited: bool = False,
        http_error: dict[str, object] | None = None,
        tool_calls: int = 1,
        final_message: str = "ok",
        full_trace_text: str | None = None,
        score: float | None = 1.0,
        passed: bool | None = True,
        unscored: bool = False,
        grader_passes: tuple[bool, ...] = (True,),
    ) -> CheckpointRecord:
        run_key = RunKey(
            case_id=case_id,
            harness=harness,
            arm=arm,
            run_index=run_index,
            judge=judge,
        )
        trace_text = final_message if full_trace_text is None else full_trace_text
        trace = CanonicalTrace(
            case_id=case_id,
            harness=harness,
            arm=arm,
            exit_status=exit_status,
            tool_invocations=tuple(
                ToolInvocation(tool="Read", input={"file_path": "README.md"})
                for _ in range(tool_calls)
            ),
            assistant_final_message=final_message,
            full_trace_text=trace_text,
            rate_limited=rate_limited,
            timed_out=timed_out,
            workspace_snapshot=None,
            duration_seconds=0.05,
            schema_version=SCHEMA_VERSION,
            http_error=http_error,
        )
        grader_results = tuple(
            GraderResult(
                name=f"check-{idx}",
                grader_type="regex",
                passed=passed_flag,
                skipped=False,
                details="",
                votes=(),
            )
            for idx, passed_flag in enumerate(grader_passes)
        )
        return CheckpointRecord(
            run_key=run_key,
            trace=trace,
            grader_results=grader_results,
            score=score,
            passed=passed,
            unscored=unscored,
            timestamp=DEFAULT_TIMESTAMP,
            schema_version=SCHEMA_VERSION,
        )

    def _make_clean_pass(self, **overrides: Any) -> CheckpointRecord:
        return self._make_record(**overrides)

    def _make_graders_failed(self, **overrides: Any) -> CheckpointRecord:
        settings: dict[str, Any] = {
            "final_message": "grader check failed",
            "score": 0.0,
            "passed": False,
            "grader_passes": (False,),
        }
        settings.update(overrides)
        return self._make_record(**settings)

    def _make_partial_clean(self, **overrides: Any) -> CheckpointRecord:
        settings: dict[str, Any] = {
            "final_message": "partial pass",
            "score": 0.5,
            "passed": False,
            "grader_passes": (True, False),
        }
        settings.update(overrides)
        return self._make_record(**settings)

    def _make_unscored_clean(self, **overrides: Any) -> CheckpointRecord:
        settings: dict[str, Any] = {
            "final_message": "unscored run",
            "score": None,
            "passed": None,
            "unscored": True,
            "grader_passes": (),
        }
        settings.update(overrides)
        return self._make_record(**settings)

    def _write_checkpoint_records(
        self,
        checkpoint_dir: Path,
        records: list[CheckpointRecord],
    ) -> None:
        store = CheckpointStore(checkpoint_dir)
        for record in records:
            store.append(record)

    def _append_raw_checkpoint_line(
        self,
        checkpoint_dir: Path,
        payload: dict[str, object],
        *,
        redact: bool = True,
    ) -> None:
        checkpoint_dir.mkdir(parents=True, exist_ok=True)
        checkpoint_path = checkpoint_dir / CHECKPOINT_FILENAME
        data = redact_data(payload) if redact else payload
        line = json.dumps(
            data,
            separators=(",", ":"),
            ensure_ascii=True,
        )
        with checkpoint_path.open("a", encoding="ascii") as handle:
            handle.write(line + "\n")

    def _write_grouping_run_file(
        self,
        path: Path,
        cases_outcomes: dict[str, list[bool]],
    ) -> None:
        doc = {
            "cases": [
                {
                    "name": case_name,
                    "arms": {
                        "with": [
                            {"passed": passed_flag, "error": None}
                            for passed_flag in outcomes
                        ]
                    },
                }
                for case_name, outcomes in cases_outcomes.items()
            ]
        }
        path.write_text(json.dumps(doc, ensure_ascii=True), encoding="ascii")

    def _run_cli(
        self,
        argv: list[str],
    ) -> tuple[int, str, str]:
        stdout = io.StringIO()
        stderr = io.StringIO()
        exit_code = main(argv, stdout=stdout, stderr=stderr)
        stdout_text = stdout.getvalue()
        stderr_text = stderr.getvalue()
        stdout_text.encode("ascii")
        stderr_text.encode("ascii")
        return exit_code, stdout_text, stderr_text

    def _read_ascii_json(self, path: Path) -> dict[str, object]:
        raw_bytes = path.read_bytes()
        text = raw_bytes.decode("ascii")
        return json.loads(text)

    def _case_records(
        self,
        doc: dict[str, object],
    ) -> dict[str, list[dict[str, object]]]:
        cases = doc["cases"]
        assert isinstance(cases, list)
        by_name: dict[str, list[dict[str, object]]] = {}
        for case in cases:
            assert isinstance(case, dict)
            by_name[str(case["name"])] = list(case["arms"]["with"])
        return by_name

    def _run_script(
        self,
        script_path: Path,
        args: list[str],
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(script_path), *args],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )


class TestExportCleanArms(_ExportFixtureMixin, unittest.TestCase):
    """Verify clean export output schema, arm mapping, and round-trip scripts."""

    def test_ExportMain_CleanWithArmMixedOutcomes_ProducesAsciiJsonPassingGroupingAndVerdict(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "exported-with.json"
            ref_path = root / "no-skill.json"
            records = [
                self._make_clean_pass(case_id="case-pass", run_index=idx)
                for idx in range(5)
            ] + [
                self._make_clean_pass(case_id="case-mixed", run_index=0),
                self._make_clean_pass(case_id="case-mixed", run_index=1),
                self._make_graders_failed(case_id="case-mixed", run_index=2),
                self._make_graders_failed(case_id="case-mixed", run_index=3),
                self._make_partial_clean(case_id="case-mixed", run_index=4),
            ]
            self._write_checkpoint_records(cp_dir, records)
            self._write_grouping_run_file(
                ref_path,
                {
                    "case-pass": [False, False, False, False, False],
                    "case-mixed": [True, False, False, False, False],
                },
            )
            expected_exit = EXIT_OK
            expected_outcomes = {
                "case-pass": [True, True, True, True, True],
                "case-mixed": [True, True, False, False, False],
            }
            expected_grouping_lines = (
                "case-pass: separating",
                "case-mixed: weak",
            )
            expected_verdict_lines = (
                "case-pass: p=1.000000 NEXT",
                "case-mixed: p=0.916667 EDIT",
            )

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["--checkpoint-dir", str(cp_dir), "--output", str(out_path), "--arm", "with"]
            )

            # Assert
            self.assertEqual(exit_code, expected_exit, stderr_text)
            self.assertTrue(out_path.is_file())
            exported = self._read_ascii_json(out_path)
            by_case = self._case_records(exported)
            self.assertEqual(set(by_case), set(expected_outcomes))
            for case_name, expected_passed in expected_outcomes.items():
                actual_records = by_case[case_name]
                self.assertEqual(len(actual_records), len(expected_passed))
                for record in actual_records:
                    self.assertIsInstance(record.get("passed"), bool)
                    self.assertIsNone(record.get("error"))
                self.assertEqual(
                    [record["passed"] for record in actual_records],
                    expected_passed,
                )

            grouping_proc = self._run_script(
                EVAL_GROUPING_SCRIPT,
                [f"no-skill={ref_path}", f"cand={out_path}"],
            )
            self.assertEqual(grouping_proc.returncode, expected_exit, grouping_proc.stderr)
            for expected_line in expected_grouping_lines:
                self.assertIn(expected_line, grouping_proc.stdout)

            verdict_proc = self._run_script(
                EVAL_VERDICT_SCRIPT,
                ["--stage", "5", f"ref={ref_path}", f"cand={out_path}"],
            )
            self.assertEqual(verdict_proc.returncode, expected_exit, verdict_proc.stderr)
            for expected_line in expected_verdict_lines:
                self.assertIn(expected_line, verdict_proc.stdout)

    def test_ExportMain_CleanWithoutArm_MapsRecordsIntoArmsWithAndPassesGrouping(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "exported-without.json"
            with_path = root / "with.json"
            records = [
                self._make_clean_pass(case_id="case-a", arm="without", run_index=0),
                self._make_graders_failed(case_id="case-a", arm="without", run_index=1),
                self._make_graders_failed(case_id="case-b", arm="without", run_index=0),
                self._make_graders_failed(case_id="case-b", arm="without", run_index=1),
            ]
            self._write_checkpoint_records(cp_dir, records)
            self._write_grouping_run_file(
                with_path,
                {
                    "case-a": [True, True],
                    "case-b": [True, True],
                },
            )
            expected_exit = EXIT_OK
            expected_outcomes = {
                "case-a": [True, False],
                "case-b": [False, False],
            }
            expected_grouping_lines = (
                "case-a: separating",
                "case-b: separating",
            )

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                [
                    "--checkpoint-dir",
                    str(cp_dir),
                    "--output",
                    str(out_path),
                    "--arm",
                    "without",
                ]
            )

            # Assert
            self.assertEqual(exit_code, expected_exit, stderr_text)
            exported = self._read_ascii_json(out_path)
            by_case = self._case_records(exported)
            self.assertEqual(set(by_case), set(expected_outcomes))
            for case_name, expected_passed in expected_outcomes.items():
                self.assertEqual(
                    [record["passed"] for record in by_case[case_name]],
                    expected_passed,
                )

            grouping_proc = self._run_script(
                EVAL_GROUPING_SCRIPT,
                [f"no-skill={out_path}", f"cand={with_path}"],
            )
            self.assertEqual(grouping_proc.returncode, expected_exit, grouping_proc.stderr)
            for expected_line in expected_grouping_lines:
                self.assertIn(expected_line, grouping_proc.stdout)

    def test_ExportMain_BothArmsPresent_ExportsOnlySelectedArm(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_with = root / "only-with.json"
            out_without = root / "only-without.json"
            records = [
                self._make_clean_pass(case_id="case-a", arm="with", run_index=0),
                self._make_clean_pass(case_id="case-a", arm="with", run_index=1),
                self._make_graders_failed(case_id="case-a", arm="without", run_index=0),
            ]
            self._write_checkpoint_records(cp_dir, records)
            expected_exit = EXIT_OK
            expected_with_passed = [True, True]
            expected_without_passed = [False]

            # Act
            with_exit, _out1, with_err = self._run_cli(
                ["--checkpoint-dir", str(cp_dir), "--output", str(out_with), "--arm", "with"]
            )
            without_exit, _out2, without_err = self._run_cli(
                [
                    "--checkpoint-dir",
                    str(cp_dir),
                    "--output",
                    str(out_without),
                    "--arm",
                    "without",
                ]
            )

            # Assert
            self.assertEqual(with_exit, expected_exit, with_err)
            self.assertEqual(without_exit, expected_exit, without_err)
            with_cases = self._case_records(self._read_ascii_json(out_with))
            without_cases = self._case_records(self._read_ascii_json(out_without))
            self.assertEqual(
                [item["passed"] for item in with_cases["case-a"]],
                expected_with_passed,
            )
            self.assertEqual(
                [item["passed"] for item in without_cases["case-a"]],
                expected_without_passed,
            )


class TestExportRefusesBlockedRuns(_ExportFixtureMixin, unittest.TestCase):
    """Verify default refusal for blocked, errored, and incomplete runs."""

    def test_ExportMain_RateLimitedRecord_RefusesWithExitOneAndNamesRun(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            self._write_checkpoint_records(cp_dir, [self._make_clean_pass(run_index=0)])
            rate_limited_record = self._make_graders_failed(
                run_index=1,
                exit_status=1,
                tool_calls=0,
                final_message="",
                rate_limited=True,
            )
            self._append_raw_checkpoint_line(cp_dir, rate_limited_record.to_dict())
            expected_exit = EXIT_REFUSED
            expected_run_label = "case-a/claude/with#1"

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["--checkpoint-dir", str(cp_dir), "--output", str(out_path), "--arm", "with"]
            )

            # Assert
            self.assertEqual(exit_code, expected_exit)
            self.assertIn(expected_run_label, stderr_text)
            self.assertFalse(out_path.exists())

    def test_ExportMain_TimedOutBlankRecord_RefusesWithExitOneAndNamesRun(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            records = [
                self._make_clean_pass(run_index=0),
                self._make_graders_failed(
                    run_index=1,
                    exit_status=-1,
                    timed_out=True,
                    tool_calls=0,
                    final_message="",
                ),
            ]
            self._write_checkpoint_records(cp_dir, records)
            expected_exit = EXIT_REFUSED
            expected_run_label = "case-a/claude/with#1"

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["--checkpoint-dir", str(cp_dir), "--output", str(out_path), "--arm", "with"]
            )

            # Assert
            self.assertEqual(exit_code, expected_exit)
            self.assertIn(expected_run_label, stderr_text)
            self.assertFalse(out_path.exists())

    def test_ExportMain_TimedOutPartialOutputRecord_RefusesWithExitOneAndNamesRun(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            records = [
                self._make_clean_pass(run_index=0),
                self._make_graders_failed(
                    run_index=1,
                    exit_status=-1,
                    timed_out=True,
                    tool_calls=1,
                    final_message="partial work before timeout",
                ),
            ]
            self._write_checkpoint_records(cp_dir, records)
            expected_exit = EXIT_REFUSED
            expected_run_label = "case-a/claude/with#1"

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["--checkpoint-dir", str(cp_dir), "--output", str(out_path), "--arm", "with"]
            )

            # Assert
            self.assertEqual(exit_code, expected_exit)
            self.assertIn(expected_run_label, stderr_text)
            self.assertFalse(out_path.exists())

    def test_ExportMain_NonZeroExitStatusRecord_RefusesWithExitOneAndNamesRun(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            records = [
                self._make_clean_pass(run_index=0),
                self._make_graders_failed(
                    run_index=1,
                    exit_status=2,
                    tool_calls=1,
                    final_message="process exited non-zero",
                ),
            ]
            self._write_checkpoint_records(cp_dir, records)
            expected_exit = EXIT_REFUSED
            expected_run_label = "case-a/claude/with#1"

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["--checkpoint-dir", str(cp_dir), "--output", str(out_path), "--arm", "with"]
            )

            # Assert
            self.assertEqual(exit_code, expected_exit)
            self.assertIn(expected_run_label, stderr_text)
            self.assertFalse(out_path.exists())

    def test_ExportMain_HttpErrorWithZeroExit_RefusesWithExitOneAndNamesRun(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            records = [
                self._make_clean_pass(run_index=0),
                self._make_graders_failed(
                    run_index=1,
                    exit_status=0,
                    tool_calls=1,
                    final_message="provider error",
                    http_error={
                        "status_code": 502,
                        "error_type": "api_error",
                        "message": "bad gateway",
                    },
                ),
            ]
            self._write_checkpoint_records(cp_dir, records)
            expected_exit = EXIT_REFUSED
            expected_run_label = "case-a/claude/with#1"

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["--checkpoint-dir", str(cp_dir), "--output", str(out_path), "--arm", "with"]
            )

            # Assert
            self.assertEqual(exit_code, expected_exit)
            self.assertIn(expected_run_label, stderr_text)
            self.assertFalse(out_path.exists())

    def test_ExportMain_BlankFormatMismatchRecord_RefusesWithExitOneAndNamesRun(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            records = [
                self._make_clean_pass(run_index=0),
                self._make_clean_pass(
                    run_index=1,
                    exit_status=0,
                    tool_calls=0,
                    final_message=" \n",
                ),
            ]
            self._write_checkpoint_records(cp_dir, records)
            expected_exit = EXIT_REFUSED
            expected_run_label = "case-a/claude/with#1"

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["--checkpoint-dir", str(cp_dir), "--output", str(out_path), "--arm", "with"]
            )

            # Assert
            self.assertEqual(exit_code, expected_exit)
            self.assertIn(expected_run_label, stderr_text)
            self.assertFalse(out_path.exists())

    def test_ExportMain_UncompletedStartedRecord_RefusesWithExitOneAndNamesRun(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            store = CheckpointStore(cp_dir)
            store.append(self._make_clean_pass(run_index=0))
            store.append_started(
                RunKey(
                    case_id="case-a",
                    harness="claude",
                    arm="with",
                    run_index=1,
                    judge="none",
                )
            )
            expected_exit = EXIT_REFUSED
            expected_run_label = "case-a/claude/with#1"

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["--checkpoint-dir", str(cp_dir), "--output", str(out_path), "--arm", "with"]
            )

            # Assert
            self.assertEqual(exit_code, expected_exit)
            self.assertIn(expected_run_label, stderr_text)
            self.assertFalse(out_path.exists())

    def test_ExportMain_AggregateReportWithRunsNotExecuted_RefusesWithExitOneAndReportsCount(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            self._write_checkpoint_records(cp_dir, [self._make_clean_pass(run_index=0)])
            report_doc = {
                "schema_version": SCHEMA_VERSION,
                "timestamp": DEFAULT_TIMESTAMP,
                "threshold": 1.0,
                "meets_threshold": False,
                "total_runs": 1,
                "cases": {},
                "summary": {"runs_not_executed": 3},
                "skipped_cases": [],
            }
            (cp_dir / REPORT_FILENAME).write_text(
                json.dumps(report_doc, ensure_ascii=True),
                encoding="ascii",
            )
            expected_exit = EXIT_REFUSED
            expected_count = "3"
            expected_field_name = "runs_not_executed"
            expected_phrase = "not executed"

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["--checkpoint-dir", str(cp_dir), "--output", str(out_path), "--arm", "with"]
            )

            # Assert
            self.assertEqual(exit_code, expected_exit)
            self.assertIn(expected_count, stderr_text)
            self.assertTrue(
                expected_field_name in stderr_text
                or expected_phrase in stderr_text.lower()
            )
            self.assertFalse(out_path.exists())

    def test_ExportMain_TimedOutUnscoredRecord_RefusesWithExitOneAndNamesRun(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            records = [
                self._make_clean_pass(run_index=0),
                self._make_unscored_clean(
                    run_index=1,
                    exit_status=-1,
                    timed_out=True,
                ),
            ]
            self._write_checkpoint_records(cp_dir, records)
            expected_exit = EXIT_REFUSED
            expected_run_label = "case-a/claude/with#1"

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["--checkpoint-dir", str(cp_dir), "--output", str(out_path), "--arm", "with"]
            )

            # Assert
            self.assertEqual(exit_code, expected_exit)
            self.assertIn(expected_run_label, stderr_text)
            self.assertFalse(out_path.exists())

    def test_ExportMain_NonZeroExitUnscoredRecord_RefusesWithExitOneAndNamesRun(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            records = [
                self._make_clean_pass(run_index=0),
                self._make_unscored_clean(
                    run_index=1,
                    exit_status=2,
                ),
            ]
            self._write_checkpoint_records(cp_dir, records)
            expected_exit = EXIT_REFUSED
            expected_run_label = "case-a/claude/with#1"

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["--checkpoint-dir", str(cp_dir), "--output", str(out_path), "--arm", "with"]
            )

            # Assert
            self.assertEqual(exit_code, expected_exit)
            self.assertIn(expected_run_label, stderr_text)
            self.assertFalse(out_path.exists())

    def test_ExportMain_FinishedRecordSupersededByUncompletedStart_RefusesWithExitOne(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            store = CheckpointStore(cp_dir)
            store.append(self._make_clean_pass(run_index=0))
            store.append(self._make_clean_pass(run_index=1))
            store.append_started(
                RunKey(
                    case_id="case-a",
                    harness="claude",
                    arm="with",
                    run_index=1,
                    judge="none",
                )
            )
            expected_exit = EXIT_REFUSED
            expected_run_label = "case-a/claude/with#1"

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["--checkpoint-dir", str(cp_dir), "--output", str(out_path), "--arm", "with"]
            )

            # Assert
            self.assertEqual(exit_code, expected_exit)
            self.assertIn(expected_run_label, stderr_text)
            self.assertFalse(out_path.exists())


class TestExportResumeAndDropBlocked(_ExportFixtureMixin, unittest.TestCase):
    """Verify resumed checkpoints, unselected harness isolation, and --drop-blocked."""

    def test_ExportMain_SupersededErrorFollowedByCleanRecord_ExportsCleanly(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            records = [
                self._make_graders_failed(
                    run_index=0,
                    exit_status=-1,
                    timed_out=True,
                    tool_calls=0,
                    final_message="",
                ),
                self._make_clean_pass(run_index=0),
            ]
            self._write_checkpoint_records(cp_dir, records)
            expected_exit = EXIT_OK
            expected_passed = [True]

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["--checkpoint-dir", str(cp_dir), "--output", str(out_path), "--arm", "with"]
            )

            # Assert
            self.assertEqual(exit_code, expected_exit, stderr_text)
            by_case = self._case_records(self._read_ascii_json(out_path))
            self.assertEqual(
                [item["passed"] for item in by_case["case-a"]],
                expected_passed,
            )

    def test_ExportMain_BlockedRunInUnselectedHarness_ExportsSelectedHarnessCleanly(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            records = [
                self._make_clean_pass(harness="claude", run_index=0),
                self._make_graders_failed(
                    harness="opencode",
                    run_index=0,
                    exit_status=1,
                    timed_out=True,
                    tool_calls=0,
                    final_message="",
                ),
            ]
            self._write_checkpoint_records(cp_dir, records)
            expected_exit = EXIT_OK
            expected_passed = [True]

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                [
                    "--checkpoint-dir",
                    str(cp_dir),
                    "--output",
                    str(out_path),
                    "--harness",
                    "claude",
                    "--arm",
                    "with",
                ]
            )

            # Assert
            self.assertEqual(exit_code, expected_exit, stderr_text)
            by_case = self._case_records(self._read_ascii_json(out_path))
            self.assertEqual(
                [item["passed"] for item in by_case["case-a"]],
                expected_passed,
            )

    def test_ExportMain_DropBlockedWithRemainingCleanRuns_ExportsRemainingAndReportsDropped(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            store = CheckpointStore(cp_dir)
            store.append(self._make_clean_pass(case_id="case-a", run_index=0))
            store.append(self._make_graders_failed(case_id="case-a", run_index=1))
            store.append(
                self._make_graders_failed(
                    case_id="case-a",
                    run_index=2,
                    exit_status=-1,
                    timed_out=True,
                )
            )
            store.append(
                self._make_clean_pass(
                    case_id="case-a",
                    run_index=3,
                    exit_status=0,
                    tool_calls=0,
                    final_message="",
                )
            )
            store.append(
                self._make_graders_failed(
                    case_id="case-a",
                    run_index=4,
                    exit_status=0,
                    http_error={"status_code": 500, "error_type": "api_error", "message": "err"},
                )
            )
            store.append(
                self._make_graders_failed(
                    case_id="case-a",
                    run_index=5,
                    exit_status=2,
                )
            )
            self._append_raw_checkpoint_line(
                cp_dir,
                self._make_graders_failed(
                    case_id="case-a",
                    run_index=6,
                    exit_status=1,
                    tool_calls=0,
                    final_message="",
                    rate_limited=True,
                ).to_dict(),
            )
            store.append_started(
                RunKey(
                    case_id="case-a",
                    harness="claude",
                    arm="with",
                    run_index=7,
                    judge="none",
                )
            )
            expected_exit = EXIT_OK
            expected_passed = [True, False]
            expected_dropped_phrase = "dropped 6"

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                [
                    "--checkpoint-dir",
                    str(cp_dir),
                    "--output",
                    str(out_path),
                    "--arm",
                    "with",
                    "--drop-blocked",
                ]
            )

            # Assert
            self.assertEqual(exit_code, expected_exit, stderr_text)
            by_case = self._case_records(self._read_ascii_json(out_path))
            self.assertEqual(
                [item["passed"] for item in by_case["case-a"]],
                expected_passed,
            )
            self.assertIn(expected_dropped_phrase, stderr_text.lower())

    def test_ExportMain_DropBlockedZeroCleanRunsRemain_ExitsNonZeroWithoutWritingOutput(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            records = [
                self._make_graders_failed(run_index=0, exit_status=1),
                self._make_graders_failed(run_index=1, exit_status=-1, timed_out=True),
            ]
            self._write_checkpoint_records(cp_dir, records)
            expected_failure_codes = (EXIT_REFUSED, EXIT_ERROR)

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                [
                    "--checkpoint-dir",
                    str(cp_dir),
                    "--output",
                    str(out_path),
                    "--arm",
                    "with",
                    "--drop-blocked",
                ]
            )

            # Assert
            self.assertIn(exit_code, expected_failure_codes)
            self.assertTrue(stderr_text.strip())
            self.assertFalse(out_path.exists())

    def test_ExportMain_DropBlockedSupersededByUncompletedStart_DropsRunAndExportsClean(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            store = CheckpointStore(cp_dir)
            store.append(self._make_clean_pass(run_index=0))
            store.append(self._make_clean_pass(run_index=1))
            store.append_started(
                RunKey(
                    case_id="case-a",
                    harness="claude",
                    arm="with",
                    run_index=1,
                    judge="none",
                )
            )
            expected_exit = EXIT_OK
            expected_passed = [True]
            expected_dropped_phrase = "dropped 1"

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                [
                    "--checkpoint-dir",
                    str(cp_dir),
                    "--output",
                    str(out_path),
                    "--arm",
                    "with",
                    "--drop-blocked",
                ]
            )

            # Assert
            self.assertEqual(exit_code, expected_exit, stderr_text)
            by_case = self._case_records(self._read_ascii_json(out_path))
            self.assertEqual(
                [item["passed"] for item in by_case["case-a"]],
                expected_passed,
            )
            self.assertIn(expected_dropped_phrase, stderr_text.lower())

    def test_ExportMain_DropBlockedWithRunsNotExecutedAndZeroDroppedRuns_EmitsWarning(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            self._write_checkpoint_records(cp_dir, [self._make_clean_pass(run_index=0)])
            report_doc = {
                "schema_version": SCHEMA_VERSION,
                "timestamp": DEFAULT_TIMESTAMP,
                "threshold": 1.0,
                "meets_threshold": False,
                "total_runs": 1,
                "cases": {},
                "summary": {"runs_not_executed": 4},
                "skipped_cases": [],
            }
            (cp_dir / REPORT_FILENAME).write_text(
                json.dumps(report_doc, ensure_ascii=True),
                encoding="ascii",
            )
            expected_exit = EXIT_OK
            expected_warning = "runs_not_executed=4"

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                [
                    "--checkpoint-dir",
                    str(cp_dir),
                    "--output",
                    str(out_path),
                    "--arm",
                    "with",
                    "--drop-blocked",
                ]
            )

            # Assert
            self.assertEqual(exit_code, expected_exit, stderr_text)
            self.assertIn(expected_warning, stderr_text)
            self.assertTrue(out_path.is_file())


class TestExportHarnessSelection(_ExportFixtureMixin, unittest.TestCase):
    """Verify multi-harness guard, single-harness auto-selection, and unknown harness."""

    def test_ExportMain_MultiHarnessWithoutFlag_ExitsNonZeroAndInstructsHarnessSelection(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            records = [
                self._make_clean_pass(harness="claude", run_index=0),
                self._make_clean_pass(harness="opencode", run_index=0),
            ]
            self._write_checkpoint_records(cp_dir, records)
            expected_failure_codes = (EXIT_REFUSED, EXIT_ERROR)
            expected_flag = "--harness"
            expected_harnesses = ("claude", "opencode")

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["--checkpoint-dir", str(cp_dir), "--output", str(out_path), "--arm", "with"]
            )

            # Assert
            self.assertIn(exit_code, expected_failure_codes)
            self.assertIn(expected_flag, stderr_text)
            for expected_harness in expected_harnesses:
                self.assertIn(expected_harness, stderr_text)
            self.assertFalse(out_path.exists())

    def test_ExportMain_SingleHarnessWithoutFlag_AutoSelectsHarnessAndExitsZero(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            records = [self._make_clean_pass(harness="opencode", run_index=0)]
            self._write_checkpoint_records(cp_dir, records)
            expected_exit = EXIT_OK
            expected_passed = [True]

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["--checkpoint-dir", str(cp_dir), "--output", str(out_path), "--arm", "with"]
            )

            # Assert
            self.assertEqual(exit_code, expected_exit, stderr_text)
            by_case = self._case_records(self._read_ascii_json(out_path))
            self.assertEqual(
                [item["passed"] for item in by_case["case-a"]],
                expected_passed,
            )

    def test_ExportMain_UnknownHarnessFilter_ExitsNonZeroNamingHarness(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            self._write_checkpoint_records(cp_dir, [self._make_clean_pass(harness="claude")])
            unknown_harness = "agy"
            expected_failure_codes = (EXIT_REFUSED, EXIT_ERROR)

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                [
                    "--checkpoint-dir",
                    str(cp_dir),
                    "--output",
                    str(out_path),
                    "--harness",
                    unknown_harness,
                    "--arm",
                    "with",
                ]
            )

            # Assert
            self.assertIn(exit_code, expected_failure_codes)
            self.assertIn(unknown_harness, stderr_text)
            self.assertFalse(out_path.exists())


class TestExportUnscoredAndRedactionAndErrors(_ExportFixtureMixin, unittest.TestCase):
    """Verify unscored handling, secret redaction, atomic writes, and CLI errors."""

    def test_ExportMain_UnscoredCleanRunIncluded_ExportsScoredFalseAndGroupingSkipsIt(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            ref_path = root / "no-skill.json"
            records = [
                self._make_clean_pass(case_id="case-a", run_index=0),
                self._make_clean_pass(case_id="case-a", run_index=1),
                self._make_unscored_clean(case_id="case-a", run_index=2),
            ]
            self._write_checkpoint_records(cp_dir, records)
            self._write_grouping_run_file(
                ref_path,
                {"case-a": [False, False]},
            )
            expected_exit = EXIT_OK
            expected_grouping_line = "case-a: separating"
            expected_record_count = 3
            expected_unscored_count = 1
            expected_unscored_passed = False
            expected_unscored_scored = False
            expected_warning_keyword = "--target verdict"
            unexpected_grouping_text = "error, no verdict"

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["--checkpoint-dir", str(cp_dir), "--output", str(out_path), "--arm", "with"]
            )

            # Assert
            self.assertEqual(exit_code, expected_exit, stderr_text)
            self.assertIn(expected_warning_keyword, stderr_text)
            by_case = self._case_records(self._read_ascii_json(out_path))
            case_records = by_case["case-a"]
            self.assertEqual(len(case_records), expected_record_count)
            unscored_items = [item for item in case_records if item.get("scored") is False]
            self.assertEqual(len(unscored_items), expected_unscored_count)
            self.assertIs(unscored_items[0]["passed"], expected_unscored_passed)
            self.assertIs(unscored_items[0]["scored"], expected_unscored_scored)

            grouping_proc = self._run_script(
                EVAL_GROUPING_SCRIPT,
                [f"no-skill={ref_path}", f"cand={out_path}"],
            )
            self.assertEqual(grouping_proc.returncode, expected_exit, grouping_proc.stderr)
            self.assertNotIn(unexpected_grouping_text, grouping_proc.stdout)
            self.assertIn(expected_grouping_line, grouping_proc.stdout)

    def test_ExportMain_TraceAndCaseContainSecrets_RedactsFromOutputAndStreams(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            record = self._make_clean_pass(
                case_id=f"case-{SECRET_PATTERN}-{ENV_SECRET_VALUE}",
                run_index=0,
                final_message=f"token={SECRET_PATTERN} env={ENV_SECRET_VALUE}",
                full_trace_text=f"trace={SECRET_PATTERN} env={ENV_SECRET_VALUE}",
            )
            self._append_raw_checkpoint_line(cp_dir, record.to_dict(), redact=False)
            expected_exit = EXIT_OK

            # Act
            with mock.patch.dict(os.environ, {ENV_SECRET_NAME: ENV_SECRET_VALUE}):
                exit_code, stdout_text, stderr_text = self._run_cli(
                    [
                        "--checkpoint-dir",
                        str(cp_dir),
                        "--output",
                        str(out_path),
                        "--arm",
                        "with",
                    ]
                )

            # Assert
            self.assertEqual(exit_code, expected_exit, stderr_text)
            raw_out = out_path.read_bytes()
            self.assertNotIn(SECRET_PATTERN.encode("ascii"), raw_out)
            self.assertNotIn(ENV_SECRET_VALUE.encode("ascii"), raw_out)
            self.assertNotIn(SECRET_PATTERN, stdout_text + stderr_text)
            self.assertNotIn(ENV_SECRET_VALUE, stdout_text + stderr_text)

    def test_ExportMain_RefusedRunWithSecretInCaseId_RedactsSecretFromStderr(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            record = self._make_graders_failed(
                case_id=f"case-{SECRET_PATTERN}-{ENV_SECRET_VALUE}",
                run_index=0,
                exit_status=1,
            )
            self._append_raw_checkpoint_line(cp_dir, record.to_dict(), redact=False)
            expected_exit = EXIT_REFUSED

            # Act
            with mock.patch.dict(os.environ, {ENV_SECRET_NAME: ENV_SECRET_VALUE}):
                exit_code, stdout_text, stderr_text = self._run_cli(
                    [
                        "--checkpoint-dir",
                        str(cp_dir),
                        "--output",
                        str(out_path),
                        "--arm",
                        "with",
                    ]
                )

            # Assert
            self.assertEqual(exit_code, expected_exit)
            self.assertNotIn(SECRET_PATTERN, stdout_text + stderr_text)
            self.assertNotIn(ENV_SECRET_VALUE, stdout_text + stderr_text)
            self.assertFalse(out_path.exists())

    def test_ExportMain_MissingCheckpointDirArg_ExitsNonZeroWithAsciiError(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = Path(tmpdir) / "out.json"
            expected_flag = "--checkpoint-dir"

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["--output", str(out_path), "--arm", "with"]
            )

            # Assert
            self.assertNotEqual(exit_code, EXIT_OK)
            self.assertIn(expected_flag, stderr_text)
            self.assertFalse(out_path.exists())

    def test_ExportMain_MissingCheckpointFile_ExitsNonZeroWithAsciiError(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "missing-cp"
            cp_dir.mkdir()
            out_path = root / "out.json"
            expected_keyword = "checkpoint"

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["--checkpoint-dir", str(cp_dir), "--output", str(out_path), "--arm", "with"]
            )

            # Assert
            self.assertNotEqual(exit_code, EXIT_OK)
            self.assertIn(expected_keyword, stderr_text.lower())
            self.assertFalse(out_path.exists())

    def test_ExportMain_EmptyCheckpointFile_ExitsNonZeroWithAsciiError(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            cp_dir.mkdir()
            (cp_dir / CHECKPOINT_FILENAME).write_text("", encoding="ascii")
            out_path = root / "out.json"
            expected_keyword = "empty"

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["--checkpoint-dir", str(cp_dir), "--output", str(out_path), "--arm", "with"]
            )

            # Assert
            self.assertNotEqual(exit_code, EXIT_OK)
            self.assertIn(expected_keyword, stderr_text.lower())
            self.assertFalse(out_path.exists())

    def test_ExportMain_CorruptCheckpointFile_ExitsNonZeroWithAsciiError(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            cp_dir.mkdir()
            (cp_dir / CHECKPOINT_FILENAME).write_text("{not-json\n", encoding="ascii")
            out_path = root / "out.json"
            expected_keyword = "checkpoint"

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["--checkpoint-dir", str(cp_dir), "--output", str(out_path), "--arm", "with"]
            )

            # Assert
            self.assertNotEqual(exit_code, EXIT_OK)
            self.assertIn(expected_keyword, stderr_text.lower())
            self.assertFalse(out_path.exists())

    def test_ExportMain_CorruptAggregateReport_ExitsNonZeroWithAsciiError(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            self._write_checkpoint_records(cp_dir, [self._make_clean_pass(run_index=0)])
            (cp_dir / REPORT_FILENAME).write_text("{corrupt", encoding="ascii")
            expected_filename = REPORT_FILENAME

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["--checkpoint-dir", str(cp_dir), "--output", str(out_path), "--arm", "with"]
            )

            # Assert
            self.assertNotEqual(exit_code, EXIT_OK)
            self.assertIn(expected_filename, stderr_text)
            self.assertFalse(out_path.exists())

    def test_ExportMain_MissingArmValue_ExitsNonZeroWithAsciiError(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            self._write_checkpoint_records(cp_dir, [self._make_clean_pass(run_index=0)])
            expected_flag = "--arm"

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["--checkpoint-dir", str(cp_dir), "--output", str(out_path), "--arm"]
            )

            # Assert
            self.assertNotEqual(exit_code, EXIT_OK)
            self.assertIn(expected_flag, stderr_text)
            self.assertFalse(out_path.exists())

    def test_ExportMain_OmittedArm_ExitsNonZeroNamingArm(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            self._write_checkpoint_records(cp_dir, [self._make_clean_pass(run_index=0)])
            expected_flag = "--arm"

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["--checkpoint-dir", str(cp_dir), "--output", str(out_path)]
            )

            # Assert
            self.assertNotEqual(exit_code, EXIT_OK)
            self.assertIn(expected_flag, stderr_text)
            self.assertFalse(out_path.exists())

    def test_ExportMain_RequestedArmAbsentFromCheckpoint_ExitsNonZeroWithAsciiError(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            self._write_checkpoint_records(
                cp_dir,
                [self._make_clean_pass(arm="with", run_index=0)],
            )
            expected_arm = "without"

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                [
                    "--checkpoint-dir",
                    str(cp_dir),
                    "--output",
                    str(out_path),
                    "--arm",
                    expected_arm,
                ]
            )

            # Assert
            self.assertNotEqual(exit_code, EXIT_OK)
            self.assertIn(expected_arm, stderr_text)
            self.assertFalse(out_path.exists())

    def test_ExportMain_OsReplaceRaisesOSError_LeavesNoTempFiles(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_dir = root / "out-parent"
            out_dir.mkdir()
            out_path = out_dir / "out.json"
            self._write_checkpoint_records(cp_dir, [self._make_clean_pass(run_index=0)])
            expected_exit = EXIT_ERROR
            expected_error_text = "simulated replace failure"
            expected_remaining_files: list[Path] = []

            # Act
            with mock.patch("os.replace", side_effect=OSError(expected_error_text)):
                exit_code, _stdout_text, stderr_text = self._run_cli(
                    [
                        "--checkpoint-dir",
                        str(cp_dir),
                        "--output",
                        str(out_path),
                        "--arm",
                        "with",
                    ]
                )

            # Assert
            self.assertEqual(exit_code, expected_exit)
            self.assertIn(expected_error_text, stderr_text)
            self.assertFalse(out_path.exists())
            self.assertEqual(list(out_dir.iterdir()), expected_remaining_files)

    def test_ExportMain_ExplicitExportSubcommand_ProducesValidExport(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            self._write_checkpoint_records(cp_dir, [self._make_clean_pass(run_index=0)])
            expected_exit = EXIT_OK
            expected_passed = [True]

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                [
                    "export",
                    "--checkpoint-dir",
                    str(cp_dir),
                    "--output",
                    str(out_path),
                    "--arm",
                    "with",
                ]
            )

            # Assert
            self.assertEqual(exit_code, expected_exit, stderr_text)
            by_case = self._case_records(self._read_ascii_json(out_path))
            self.assertEqual(
                [item["passed"] for item in by_case["case-a"]],
                expected_passed,
            )

    def test_ExportMain_ModuleCliEntrypoint_ExportsCleanCheckpoint(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            self._write_checkpoint_records(cp_dir, [self._make_clean_pass(run_index=0)])
            expected_exit = EXIT_OK

            # Act
            proc = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "tools.eval_runner.export",
                    "--checkpoint-dir",
                    str(cp_dir),
                    "--output",
                    str(out_path),
                    "--arm",
                    "with",
                ],
                cwd=REPO_ROOT,
                capture_output=True,
                timeout=30,
                check=False,
            )

            # Assert
            proc.stdout.decode("ascii")
            proc.stderr.decode("ascii")
            self.assertEqual(
                proc.returncode,
                expected_exit,
                proc.stderr.decode("ascii"),
            )
            self.assertTrue(out_path.is_file())

    def test_ExportMain_TargetVerdictWithUnscoredCleanRun_RefusesWithExitOneAndNamesRun(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            records = [
                self._make_clean_pass(case_id="case-a", run_index=0),
                self._make_unscored_clean(case_id="case-a", run_index=1),
            ]
            self._write_checkpoint_records(cp_dir, records)
            expected_exit = EXIT_REFUSED
            expected_run_label = "case-a/claude/with#1"
            expected_reason = "eval_verdict.py"

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                [
                    "--checkpoint-dir",
                    str(cp_dir),
                    "--output",
                    str(out_path),
                    "--arm",
                    "with",
                    "--target",
                    "verdict",
                ]
            )

            # Assert
            self.assertEqual(exit_code, expected_exit)
            self.assertIn(expected_run_label, stderr_text)
            self.assertIn(expected_reason, stderr_text)
            self.assertFalse(out_path.exists())

    def test_ExportMain_TargetGroupingWithUnscoredCleanRun_ExportsWithoutVerdictWarning(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            records = [
                self._make_clean_pass(case_id="case-a", run_index=0),
                self._make_unscored_clean(case_id="case-a", run_index=1),
            ]
            self._write_checkpoint_records(cp_dir, records)
            expected_exit = EXIT_OK
            unexpected_warning = "--target verdict"

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                [
                    "--checkpoint-dir",
                    str(cp_dir),
                    "--output",
                    str(out_path),
                    "--arm",
                    "with",
                    "--target",
                    "grouping",
                ]
            )

            # Assert
            self.assertEqual(exit_code, expected_exit, stderr_text)
            self.assertNotIn(unexpected_warning, stderr_text)
            self.assertTrue(out_path.is_file())

    def test_ExportMain_NonUtf8CheckpointLine_ExitsNonZeroNamingLine(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            cp_dir.mkdir()
            (cp_dir / CHECKPOINT_FILENAME).write_bytes(b"\xff\xfe\n")
            out_path = root / "out.json"
            expected_exit = EXIT_ERROR
            expected_fragment = "line 1"

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["--checkpoint-dir", str(cp_dir), "--output", str(out_path), "--arm", "with"]
            )

            # Assert
            self.assertEqual(exit_code, expected_exit)
            self.assertIn(expected_fragment, stderr_text)
            self.assertFalse(out_path.exists())

    def test_ExportMain_MissingCheckpointDirectory_ExitsNonZero(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "missing-dir"
            out_path = root / "out.json"
            expected_exit = EXIT_ERROR
            expected_keyword = "missing checkpoint directory"

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["--checkpoint-dir", str(cp_dir), "--output", str(out_path), "--arm", "with"]
            )

            # Assert
            self.assertEqual(exit_code, expected_exit)
            self.assertIn(expected_keyword, stderr_text.lower())
            self.assertFalse(out_path.exists())

    def test_ExportMain_NonDictAggregateReport_ExitsNonZero(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            self._write_checkpoint_records(cp_dir, [self._make_clean_pass(run_index=0)])
            (cp_dir / REPORT_FILENAME).write_text("[]\n", encoding="ascii")
            expected_exit = EXIT_ERROR
            expected_filename = REPORT_FILENAME

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["--checkpoint-dir", str(cp_dir), "--output", str(out_path), "--arm", "with"]
            )

            # Assert
            self.assertEqual(exit_code, expected_exit)
            self.assertIn(expected_filename, stderr_text)
            self.assertFalse(out_path.exists())

    def test_ExportMain_NonDictAggregateReportSummary_ExitsNonZero(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            self._write_checkpoint_records(cp_dir, [self._make_clean_pass(run_index=0)])
            (cp_dir / REPORT_FILENAME).write_text(
                json.dumps({"summary": "bad"}, ensure_ascii=True),
                encoding="ascii",
            )
            expected_exit = EXIT_ERROR
            expected_keyword = "summary"

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["--checkpoint-dir", str(cp_dir), "--output", str(out_path), "--arm", "with"]
            )

            # Assert
            self.assertEqual(exit_code, expected_exit)
            self.assertIn(expected_keyword, stderr_text)
            self.assertFalse(out_path.exists())

    def test_ExportMain_BoolRunsNotExecutedInReport_IgnoredCleanly(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            self._write_checkpoint_records(cp_dir, [self._make_clean_pass(run_index=0)])
            (cp_dir / REPORT_FILENAME).write_text(
                json.dumps({"summary": {"runs_not_executed": True}}, ensure_ascii=True),
                encoding="ascii",
            )
            expected_exit = EXIT_OK

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["--checkpoint-dir", str(cp_dir), "--output", str(out_path), "--arm", "with"]
            )

            # Assert
            self.assertEqual(exit_code, expected_exit, stderr_text)
            self.assertTrue(out_path.is_file())

    def test_ExportMain_NonBoolPassedOnScoredRecord_RefusesWithExitOne(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            raw_record = self._make_clean_pass(run_index=0, passed=None).to_dict()
            self._append_raw_checkpoint_line(cp_dir, raw_record, redact=False)
            expected_exit = EXIT_REFUSED
            expected_keyword = "non-boolean passed"

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["--checkpoint-dir", str(cp_dir), "--output", str(out_path), "--arm", "with"]
            )

            # Assert
            self.assertEqual(exit_code, expected_exit)
            self.assertIn(expected_keyword, stderr_text)
            self.assertFalse(out_path.exists())

    def test_ExportMain_UncaughtErrorWithSecret_ExcepthookPrintsRedactedTraceback(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            entry_stub = (
                "import argparse, os, runpy, sys\n"
                "sys.path.insert(0, sys.argv[1])\n"
                "def _fail(self, *args, **kwargs):\n"
                f"    raise RuntimeError('boom ' + os.environ[{ENV_SECRET_NAME!r}])\n"
                "argparse.ArgumentParser.parse_args = _fail\n"
                "runpy.run_module(sys.argv[2], run_name='__main__')\n"
            )
            env = {
                "PATH": "/usr/bin:/bin",
                "HOME": str(root),
                ENV_SECRET_NAME: ENV_SECRET_VALUE,
            }
            expected_error = "RuntimeError"
            expected_redacted = REDACTED

            # Act
            completed = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-c",
                    entry_stub,
                    str(REPO_ROOT),
                    "tools.eval_runner.export",
                ],
                env=env,
                cwd=root,
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )

            # Assert
            self.assertNotEqual(completed.returncode, 0)
            self.assertTrue(completed.stderr.isascii())
            self.assertIn(expected_error, completed.stderr)
            self.assertIn(expected_redacted, completed.stderr)
            self.assertNotIn(ENV_SECRET_VALUE, completed.stderr)

    def test_ExportMain_SealWithDirectoryOutputAndUnsafeHarness_RefusesBeforeScanningParent(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_dir = root / "out"
            out_dir.mkdir()
            (root / "stray.txt").write_text("do not scan parent\n", encoding="ascii")
            unsafe_harness = "../evil"
            self._write_checkpoint_records(
                cp_dir,
                [self._make_clean_pass(harness=unsafe_harness, run_index=0)],
            )
            expected_exit = EXIT_REFUSED
            expected_keyword = "invalid harness"
            expected_entries: list[Path] = []

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                [
                    "--checkpoint-dir",
                    str(cp_dir),
                    "--output",
                    str(out_dir),
                    "--harness",
                    unsafe_harness,
                    "--arm",
                    "with",
                    "--seal",
                ]
            )

            # Assert
            self.assertEqual(exit_code, expected_exit)
            self.assertIn(expected_keyword, stderr_text)
            self.assertNotIn("stray.txt", stderr_text)
            self.assertEqual(list(out_dir.iterdir()), expected_entries)


class TestExportCheckpointApi(_ExportFixtureMixin, unittest.TestCase):
    """Verify the direct export_checkpoint Python API seam."""

    def test_ExportCheckpoint_CleanWithArm_ReturnsExportResultSummary(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            self._write_checkpoint_records(
                cp_dir,
                [
                    self._make_clean_pass(case_id="case-a", run_index=0),
                    self._make_graders_failed(case_id="case-b", run_index=0),
                ],
            )
            expected_harness = "claude"
            expected_arm = "with"
            expected_exported_runs = 2
            expected_dropped_runs = 0
            expected_cases_count = 2

            # Act
            try:
                result = export_checkpoint(cp_dir, out_path, arm="with")
            except ExportError as exc:
                self.fail(f"unexpected ExportError: {exc}")

            # Assert
            self.assertIsInstance(result, ExportResult)
            self.assertEqual(result.output_path.resolve(), out_path.resolve())
            self.assertEqual(result.harness, expected_harness)
            self.assertEqual(result.arm, expected_arm)
            self.assertEqual(result.exported_runs, expected_exported_runs)
            self.assertEqual(result.dropped_runs, expected_dropped_runs)
            self.assertEqual(result.cases_count, expected_cases_count)

    def test_ExportCheckpoint_BlockedRun_RaisesExportErrorNamingRun(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            self._write_checkpoint_records(
                cp_dir,
                [self._make_graders_failed(run_index=0, exit_status=2)],
            )
            expected_run_label = "case-a/claude/with#0"

            # Act & Assert
            with self.assertRaises(ExportError) as ctx:
                export_checkpoint(cp_dir, out_path, arm="with")
            self.assertIn(expected_run_label, str(ctx.exception))

    def test_ExportCheckpoint_InvalidArm_RaisesExportError(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            self._write_checkpoint_records(cp_dir, [self._make_clean_pass(run_index=0)])
            expected_keyword = "invalid arm"

            # Act & Assert
            with self.assertRaises(ExportError) as ctx:
                export_checkpoint(cp_dir, out_path, arm="both")
            self.assertIn(expected_keyword, str(ctx.exception))

    def test_ExportCheckpoint_InvalidTarget_RaisesExportError(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_path = root / "out.json"
            self._write_checkpoint_records(cp_dir, [self._make_clean_pass(run_index=0)])
            expected_keyword = "invalid target"

            # Act & Assert
            with self.assertRaises(ExportError) as ctx:
                export_checkpoint(cp_dir, out_path, arm="with", target="unknown")
            self.assertIn(expected_keyword, str(ctx.exception))

    def test_ExportCheckpoint_UnsafeHarnessWithDirectoryOutput_RaisesExportError(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_dir = root / "out"
            out_dir.mkdir()
            unsafe_harness = "../evil"
            self._write_checkpoint_records(
                cp_dir,
                [self._make_clean_pass(harness=unsafe_harness, run_index=0)],
            )
            expected_keyword = "invalid harness"
            expected_entries: list[Path] = []

            # Act & Assert
            with self.assertRaises(ExportError) as ctx:
                export_checkpoint(cp_dir, out_dir, arm="with")
            self.assertIn(expected_keyword, str(ctx.exception))
            self.assertEqual(list(out_dir.iterdir()), expected_entries)


if __name__ == "__main__":
    unittest.main()
