"""Unit tests for the append-only JSONL checkpoint store."""

from __future__ import annotations

import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from tools.eval_runner.checkpoint import (
    CHECKPOINT_FILENAME,
    CheckpointError,
    CheckpointStore,
)
from tools.eval_runner.contracts import (
    SCHEMA_VERSION,
    CanonicalTrace,
    CheckpointRecord,
    GraderResult,
    RunKey,
    ToolInvocation,
)


class _CheckpointFixtureMixin:
    """Helpers for building isolated checkpoint directories and sample records."""

    def _create_temp_dir(self) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return Path(tmp.name)

    def _make_record(
        self,
        *,
        case_id: str = "case-alpha",
        harness: str = "claude",
        arm: str = "with",
        run_index: int = 0,
        judge: str = "none",
        exit_status: int = 0,
        rate_limited: bool = False,
        timed_out: bool = False,
        score: float | None = 1.0,
        passed: bool | None = True,
        unscored: bool = False,
        timestamp: str = "2026-12-15T05:00:00Z",
    ) -> CheckpointRecord:
        run_key = RunKey(
            case_id=case_id,
            harness=harness,
            arm=arm,
            run_index=run_index,
            judge=judge,
        )
        trace = CanonicalTrace(
            case_id=case_id,
            harness=harness,
            arm=arm,
            exit_status=exit_status,
            tool_invocations=(
                ToolInvocation(tool="Read", input={"file_path": "README.md"}),
            ),
            assistant_final_message="Completed check.",
            full_trace_text="assistant: Completed check.",
            rate_limited=rate_limited,
            timed_out=timed_out,
            workspace_snapshot={"README.md": {"content": "hello"}},
            duration_seconds=1.25,
            schema_version=SCHEMA_VERSION,
        )
        grader_results = (
            GraderResult(
                name="check-output",
                grader_type="regex",
                passed=passed,
                skipped=False,
                details="matched",
                votes=(True,) if judge != "none" else (),
            ),
        )
        return CheckpointRecord(
            run_key=run_key,
            trace=trace,
            grader_results=grader_results,
            score=score,
            passed=passed,
            unscored=unscored,
            timestamp=timestamp,
            schema_version=SCHEMA_VERSION,
        )


class TestCheckpointStoreLoading(_CheckpointFixtureMixin, unittest.TestCase):
    """Verify CheckpointStore loading, deduplication, and corruption handling."""

    def test_LoadCompleted_MissingCheckpointFile_ReturnsEmptyWithoutCreatingFile(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir() / "missing" / "out"
        store = CheckpointStore(output_dir)
        expected_records: dict[RunKey, CheckpointRecord] = {}
        expected_exists = False

        # Act
        actual_records = store.load_completed()

        # Assert
        self.assertEqual(actual_records, expected_records)
        self.assertEqual(store.checkpoint_path.exists(), expected_exists)

    def test_LoadCompleted_EmptyCheckpointFile_ReturnsEmpty(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        store.checkpoint_path.write_text("", encoding="utf-8")
        expected_records: dict[RunKey, CheckpointRecord] = {}

        # Act
        actual_records = store.load_completed()

        # Assert
        self.assertEqual(actual_records, expected_records)

    def test_LoadCompleted_ExistingRateLimitedLine_IgnoresRateLimitedRecord(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        valid_record = self._make_record(run_index=0, rate_limited=False)
        rate_limited_record = self._make_record(
            run_index=1,
            rate_limited=True,
            exit_status=1,
            score=0.0,
            passed=False,
        )
        lines = [
            json.dumps(valid_record.to_dict()),
            json.dumps(rate_limited_record.to_dict()),
        ]
        store.checkpoint_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        expected_records = {valid_record.run_key: valid_record}

        # Act
        actual_records = store.load_completed()

        # Assert
        self.assertEqual(actual_records, expected_records)

    def test_LoadCompleted_TruncatedLastLineOfThree_RaisesWithLineNumberAndLeavesBytesUnchanged(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        first = self._make_record(run_index=0)
        second = self._make_record(run_index=1)
        payload = "\n".join(
            [
                json.dumps(first.to_dict()),
                json.dumps(second.to_dict()),
                '{"run_key": {"case_id": "partial',
                "",
            ]
        )
        store.checkpoint_path.write_text(payload, encoding="utf-8")
        original_bytes = store.checkpoint_path.read_bytes()
        expected_line_text = "line 3"
        expected_resume_text = "delete line 3 and resume"
        expected_no_resume_text = "--no-resume"
        expected_deletes_text = "deletes the finished runs"

        # Act & Assert
        with self.assertRaises(CheckpointError) as ctx:
            store.load_completed()
        message = str(ctx.exception)
        self.assertIn(expected_line_text, message)
        self.assertIn(expected_resume_text, message)
        self.assertIn(expected_no_resume_text, message)
        self.assertIn(expected_deletes_text, message)
        self.assertEqual(store.checkpoint_path.read_bytes(), original_bytes)

    def test_LoadCompleted_MidFileCorruptedJson_RaisesCheckpointErrorWithLineNumber(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        valid_record = self._make_record(run_index=1)
        payload = "\n".join(
            [
                "{corrupted-json-line",
                json.dumps(valid_record.to_dict()),
            ]
        ) + "\n"
        store.checkpoint_path.write_text(payload, encoding="utf-8")
        expected_line_pattern = r"\b1\b"

        # Act & Assert
        with self.assertRaises(CheckpointError) as ctx:
            store.load_completed()
        self.assertRegex(str(ctx.exception), expected_line_pattern)

    def test_LoadCompleted_MidFileMissingSchemaFields_RaisesCheckpointErrorWithLineNumber(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        first_record = self._make_record(run_index=0)
        third_record = self._make_record(run_index=2)
        payload = "\n".join(
            [
                json.dumps(first_record.to_dict()),
                json.dumps({"run_key": {"case_id": "missing-rest"}}),
                json.dumps(third_record.to_dict()),
            ]
        ) + "\n"
        store.checkpoint_path.write_text(payload, encoding="utf-8")
        expected_line_pattern = r"\b2\b"

        # Act & Assert
        with self.assertRaises(CheckpointError) as ctx:
            store.load_completed()
        self.assertRegex(str(ctx.exception), expected_line_pattern)

    def test_LoadCompleted_MidFileNonDictJsonLine_RaisesCheckpointErrorWithLineNumber(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        first_record = self._make_record(run_index=0)
        third_record = self._make_record(run_index=2)
        payload = "\n".join(
            [
                json.dumps(first_record.to_dict()),
                "[1, 2, 3]",
                json.dumps(third_record.to_dict()),
            ]
        ) + "\n"
        store.checkpoint_path.write_text(payload, encoding="utf-8")
        expected_line_pattern = r"\b2\b"

        # Act & Assert
        with self.assertRaises(CheckpointError) as ctx:
            store.load_completed()
        self.assertRegex(str(ctx.exception), expected_line_pattern)

    def test_LoadCompleted_TrailingNonDictJsonLine_RaisesWithLineNumberAndLeavesBytesUnchanged(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        first_record = self._make_record(run_index=0)
        payload = json.dumps(first_record.to_dict()) + "\n[1, 2, 3]\n"
        store.checkpoint_path.write_text(payload, encoding="utf-8")
        original_bytes = store.checkpoint_path.read_bytes()
        expected_line_text = "line 2"

        # Act & Assert
        with self.assertRaises(CheckpointError) as ctx:
            store.load_completed()
        self.assertIn(expected_line_text, str(ctx.exception))
        self.assertEqual(store.checkpoint_path.read_bytes(), original_bytes)

    def test_LoadCompleted_InvalidUtf8Bytes_RaisesCheckpointError(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        store.checkpoint_path.write_bytes(b"\xff\xfe\xfd\n")

        # Act & Assert
        with self.assertRaises(CheckpointError):
            store.load_completed()

    def test_LoadCompleted_InvalidUtf8OnLineTwo_RaisesWithLineNumberAndLeavesBytesUnchanged(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        first_record = self._make_record(run_index=0)
        third_record = self._make_record(run_index=2)
        first_bytes = json.dumps(first_record.to_dict()).encode("utf-8") + b"\n"
        broken_bytes = b'{"run_key": "\xff\xfe"}\n'
        third_bytes = json.dumps(third_record.to_dict()).encode("utf-8") + b"\n"
        store.checkpoint_path.write_bytes(first_bytes + broken_bytes + third_bytes)
        original_bytes = store.checkpoint_path.read_bytes()
        expected_line_text = "line 2"

        # Act & Assert
        with self.assertRaises(CheckpointError) as ctx:
            store.load_completed()
        self.assertIn(expected_line_text, str(ctx.exception))
        self.assertEqual(store.checkpoint_path.read_bytes(), original_bytes)

    def test_LoadCompleted_ReadRaisesOSError_RaisesCheckpointError(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        store.checkpoint_path.write_text("", encoding="utf-8")

        # Act & Assert
        with mock.patch.object(
            Path,
            "open",
            side_effect=OSError("permission denied"),
        ):
            with self.assertRaises(CheckpointError):
                store.load_completed()

    def test_LoadCompleted_TruncatedLastLineFailedLoad_WritesNoTempFile(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        first = self._make_record(run_index=0)
        store.checkpoint_path.write_text(
            json.dumps(first.to_dict()) + '\n{"bad\n',
            encoding="utf-8",
        )
        expected_remaining_entries = [CHECKPOINT_FILENAME]
        expected_replace_calls = 0

        # Act & Assert
        with mock.patch("os.replace", side_effect=OSError("replace failed")) as replace_mock:
            with self.assertRaises(CheckpointError):
                store.load_completed()
        remaining_entries = sorted(path.name for path in output_dir.iterdir())
        self.assertEqual(remaining_entries, expected_remaining_entries)
        self.assertEqual(replace_mock.call_count, expected_replace_calls)

    def test_LoadCompleted_TruncatedLastLineRepeatedLoad_RaisesEveryTimeAndKeepsFile(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        first = self._make_record(run_index=0)
        store.checkpoint_path.write_text(
            json.dumps(first.to_dict()) + "\n{\"bad\n",
            encoding="utf-8",
        )
        original_bytes = store.checkpoint_path.read_bytes()

        # Act
        with self.assertRaises(CheckpointError):
            store.load_completed()
        with self.assertRaises(CheckpointError):
            store.load_completed()

        # Assert
        self.assertEqual(store.checkpoint_path.read_bytes(), original_bytes)

    def test_LoadCompleted_RetryErrorsTrueAcrossHarnesses_PreservesCleanAndDropsErroredAndTimedOut(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        clean_claude = self._make_record(harness="claude", run_index=0, exit_status=0, timed_out=False)
        clean_agy = self._make_record(harness="agy", run_index=0, exit_status=0, timed_out=False)
        clean_opencode = self._make_record(harness="opencode", run_index=0, exit_status=0, timed_out=False)
        err_claude = self._make_record(
            harness="claude", run_index=1, exit_status=1, timed_out=False, score=0.0, passed=False
        )
        timeout_agy = self._make_record(
            harness="agy", run_index=1, exit_status=124, timed_out=True, score=0.0, passed=False
        )
        timeout_zero_exit = self._make_record(
            harness="opencode", run_index=1, exit_status=0, timed_out=True, score=0.0, passed=False
        )
        for rec in (clean_claude, clean_agy, clean_opencode, err_claude, timeout_agy, timeout_zero_exit):
            store.append(rec)
        expected_records = {
            clean_claude.run_key: clean_claude,
            clean_agy.run_key: clean_agy,
            clean_opencode.run_key: clean_opencode,
        }

        # Act
        actual_records = store.load_completed(retry_errors=True)

        # Assert
        self.assertEqual(actual_records, expected_records)

    def test_LoadCompleted_RetryErrorsTrueErrorThenCleanSameRunKey_PreservesLaterCleanRecord(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        err_first = self._make_record(
            run_index=0, exit_status=1, timed_out=False, score=0.0, passed=False, timestamp="2026-12-15T05:00:00Z"
        )
        clean_after_err = self._make_record(
            run_index=0, exit_status=0, timed_out=False, score=1.0, passed=True, timestamp="2026-12-15T05:01:00Z"
        )
        timeout_first = self._make_record(
            run_index=1, exit_status=124, timed_out=True, score=0.0, passed=False, timestamp="2026-12-15T05:00:00Z"
        )
        clean_after_timeout = self._make_record(
            run_index=1, exit_status=0, timed_out=False, score=1.0, passed=True, timestamp="2026-12-15T05:02:00Z"
        )
        for rec in (err_first, clean_after_err, timeout_first, clean_after_timeout):
            store.append(rec)
        expected_records = {
            clean_after_err.run_key: clean_after_err,
            clean_after_timeout.run_key: clean_after_timeout,
        }

        # Act
        actual_records = store.load_completed(retry_errors=True)

        # Assert
        self.assertEqual(actual_records, expected_records)

    def test_LoadCompleted_RetryErrorsTrueCleanThenErrorOrTimeoutSameRunKey_DropsRunKey(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        clean_then_err_a = self._make_record(
            run_index=0, exit_status=0, timed_out=False, score=1.0, passed=True, timestamp="2026-12-15T05:00:00Z"
        )
        clean_then_err_b = self._make_record(
            run_index=0, exit_status=2, timed_out=False, score=0.0, passed=False, timestamp="2026-12-15T05:01:00Z"
        )
        clean_then_to_a = self._make_record(
            run_index=1, exit_status=0, timed_out=False, score=1.0, passed=True, timestamp="2026-12-15T05:00:00Z"
        )
        clean_then_to_b = self._make_record(
            run_index=1, exit_status=124, timed_out=True, score=0.0, passed=False, timestamp="2026-12-15T05:02:00Z"
        )
        for rec in (clean_then_err_a, clean_then_err_b, clean_then_to_a, clean_then_to_b):
            store.append(rec)
        expected_records: dict[RunKey, CheckpointRecord] = {}

        # Act
        actual_records = store.load_completed(retry_errors=True)

        # Assert
        self.assertEqual(actual_records, expected_records)

    def test_LoadCompleted_RetryErrorsDefaultFalse_ReturnsErroredAndTimedOutWithClean(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        clean_record = self._make_record(harness="claude", run_index=0, exit_status=0, timed_out=False)
        errored_record = self._make_record(
            harness="agy", run_index=0, exit_status=1, timed_out=False, score=0.0, passed=False
        )
        timed_out_record = self._make_record(
            harness="opencode", run_index=0, exit_status=124, timed_out=True, score=0.0, passed=False
        )
        for rec in (clean_record, errored_record, timed_out_record):
            store.append(rec)
        expected_records = {
            clean_record.run_key: clean_record,
            errored_record.run_key: errored_record,
            timed_out_record.run_key: timed_out_record,
        }

        # Act
        actual_records = store.load_completed()

        # Assert
        self.assertEqual(actual_records, expected_records)

    def test_LoadCompleted_InfinityRunIndex_RaisesCheckpointErrorWithLineOne(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        valid_record = self._make_record(run_index=7)
        valid_line = json.dumps(valid_record.to_dict())
        infinity_line = valid_line.replace('"run_index": 7', '"run_index": Infinity', 1)
        self.assertNotEqual(infinity_line, valid_line)
        store.checkpoint_path.write_text(infinity_line + "\n", encoding="utf-8")
        expected_line_text = "line 1 of"

        # Act
        try:
            store.load_completed()
        except CheckpointError as exc:
            error_message = str(exc)
        except Exception as exc:  # other exceptions fail the test, not CheckpointError
            self.fail(f"unexpected {type(exc).__name__} escaped load_completed: {exc}")
        else:
            self.fail("load_completed accepted an Infinity run_index")

        # Assert
        self.assertIn(expected_line_text, error_message)

    def test_LoadCompleted_DeeplyNestedLine_RaisesCheckpointErrorWithLineOne(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        nesting_depth = 100000
        store.checkpoint_path.write_text("[" * nesting_depth + "\n", encoding="utf-8")
        expected_line_text = "line 1 of"

        # Act
        try:
            store.load_completed()
        except CheckpointError as exc:
            error_message = str(exc)
        except Exception as exc:  # other exceptions fail the test, not CheckpointError
            self.fail(f"unexpected {type(exc).__name__} escaped load_completed: {exc}")
        else:
            self.fail("load_completed accepted a deeply nested line")

        # Assert
        self.assertIn(expected_line_text, error_message)

    def test_LoadCompleted_FormFeedAndBlankLinesBeforeBadLine_ReportsLineCountedOnNewlinesOnly(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        store.checkpoint_path.write_bytes(b"\n\x0c\n{bad\n")
        expected_line_text = "line 3 of"
        unexpected_line_text = "line 4 of"

        # Act
        try:
            store.load_completed()
        except CheckpointError as exc:
            error_message = str(exc)
        except Exception as exc:  # other exceptions fail the test, not CheckpointError
            self.fail(f"unexpected {type(exc).__name__} escaped load_completed: {exc}")
        else:
            self.fail("load_completed accepted a malformed line")

        # Assert
        self.assertIn(expected_line_text, error_message)
        self.assertNotIn(unexpected_line_text, error_message)

    def test_LoadCompleted_LoneCarriageReturnBeforeBadLine_ReportsLineCountedOnNewlinesOnly(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        store.checkpoint_path.write_bytes(b"\n\r \n{bad\n")
        expected_line_text = "line 3 of"
        unexpected_line_text = "line 4 of"

        # Act
        try:
            store.load_completed()
        except CheckpointError as exc:
            error_message = str(exc)
        except Exception as exc:  # other exceptions fail the test, not CheckpointError
            self.fail(f"unexpected {type(exc).__name__} escaped load_completed: {exc}")
        else:
            self.fail("load_completed accepted a malformed line")

        # Assert
        self.assertIn(expected_line_text, error_message)
        self.assertNotIn(unexpected_line_text, error_message)


class TestCheckpointStorePersistence(_CheckpointFixtureMixin, unittest.TestCase):
    """Verify CheckpointStore append, fsync, scoping, reset, and thread safety."""

    def test_AppendAndLoad_MissingParentDirs_CreatesSingleLineJsonFsyncsAndReloadsRecord(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir() / "nested" / "eval_out"
        store = CheckpointStore(output_dir)
        record = self._make_record(judge="claude", score=1.0, passed=True)
        expected_path = output_dir / CHECKPOINT_FILENAME
        expected_exists = True
        expected_line_count = 1
        expected_line_ending = "\n"
        expected_fsync_calls = 1
        expected_fd_type = int
        expected_records = {record.run_key: record}

        # Act
        with mock.patch("os.fsync", wraps=os.fsync) as fsync_mock:
            store.append(record)
        raw_text = store.checkpoint_path.read_text(encoding="utf-8")
        lines = raw_text.splitlines()
        parsed_line_record = CheckpointRecord.from_dict(json.loads(lines[0]))
        actual_records = store.load_completed()

        # Assert
        self.assertEqual(store.checkpoint_path, expected_path)
        self.assertEqual(store.checkpoint_path.exists(), expected_exists)
        self.assertEqual(len(lines), expected_line_count)
        self.assertTrue(raw_text.endswith(expected_line_ending))
        self.assertEqual(parsed_line_record, record)
        self.assertEqual(fsync_mock.call_count, expected_fsync_calls)
        self.assertIsInstance(fsync_mock.call_args.args[0], expected_fd_type)
        self.assertEqual(actual_records, expected_records)

    def test_AppendAndLoad_DuplicateRunKey_KeepsLatestRecord(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        first = self._make_record(
            run_index=0,
            score=0.0,
            passed=False,
            timestamp="2026-12-15T05:00:00Z",
        )
        second = self._make_record(
            run_index=0,
            score=1.0,
            passed=True,
            timestamp="2026-12-15T05:01:00Z",
        )
        expected_records = {second.run_key: second}

        # Act
        store.append(first)
        store.append(second)
        actual_records = store.load_completed()

        # Assert
        self.assertEqual(actual_records, expected_records)

    def test_AppendAndLoad_SameRunDifferentJudge_PreservesDistinctEntries(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        none_record = self._make_record(
            case_id="case-shared",
            harness="claude",
            arm="with",
            run_index=0,
            judge="none",
            score=None,
            passed=None,
            unscored=True,
        )
        claude_record = self._make_record(
            case_id="case-shared",
            harness="claude",
            arm="with",
            run_index=0,
            judge="claude",
            score=1.0,
            passed=True,
            unscored=False,
        )
        expected_count = 2
        expected_records = {
            none_record.run_key: none_record,
            claude_record.run_key: claude_record,
        }

        # Act
        store.append(none_record)
        store.append(claude_record)
        actual_records = store.load_completed()

        # Assert
        self.assertEqual(len(actual_records), expected_count)
        self.assertEqual(actual_records, expected_records)

    def test_AppendAndLoad_TimedOutRun_PersistsAndReloadsRecord(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        record = self._make_record(
            exit_status=124,
            rate_limited=False,
            timed_out=True,
            score=0.0,
            passed=False,
        )
        expected_records = {record.run_key: record}

        # Act
        store.append(record)
        actual_records = store.load_completed()

        # Assert
        self.assertEqual(actual_records, expected_records)

    def test_AppendAndLoad_NonRateLimitErrorRun_PersistsAndReloadsRecord(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        record = self._make_record(
            exit_status=1,
            rate_limited=False,
            timed_out=False,
            score=0.0,
            passed=False,
        )
        expected_records = {record.run_key: record}

        # Act
        store.append(record)
        actual_records = store.load_completed()

        # Assert
        self.assertEqual(actual_records, expected_records)

    def test_Append_RateLimitedRecord_WritesNoLineToCheckpoint(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        rate_limited_record = self._make_record(
            run_index=0,
            exit_status=1,
            rate_limited=True,
            score=0.0,
            passed=False,
        )
        expected_lines: list[str] = []

        # Act
        store.append(rate_limited_record)
        actual_lines = (
            store.checkpoint_path.read_text(encoding="utf-8").splitlines()
            if store.checkpoint_path.exists()
            else []
        )

        # Assert
        self.assertEqual(actual_lines, expected_lines)

    def test_Reset_ExistingCheckpointFile_RemovesFile(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        record = self._make_record()
        store.checkpoint_path.write_text(
            json.dumps(record.to_dict()) + "\n",
            encoding="utf-8",
        )
        expected_exists = False

        # Act
        store.reset()

        # Assert
        self.assertEqual(store.checkpoint_path.exists(), expected_exists)

    def test_Reset_MissingCheckpointFile_IsIdempotentWithoutRaising(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir() / "absent"
        store = CheckpointStore(output_dir)
        expected_exists = False

        # Act
        store.reset()

        # Assert
        self.assertEqual(store.checkpoint_path.exists(), expected_exists)

    def test_Append_FileWithoutTrailingNewline_WritesNewlineFirstAndReloadsBothRecords(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        r0 = self._make_record(run_index=0)
        r1 = self._make_record(run_index=1)
        store.checkpoint_path.write_text(
            json.dumps(r0.to_dict(), separators=(",", ":")),
            encoding="utf-8",
        )
        expected_records = {
            r0.run_key: r0,
            r1.run_key: r1,
        }

        # Act
        store.append(r1)
        actual_records = store.load_completed()
        raw_lines = store.checkpoint_path.read_text(encoding="utf-8").splitlines()

        # Assert
        self.assertEqual(actual_records, expected_records)
        self.assertEqual(len(raw_lines), 2)

    def test_LoadCompleted_OnlyTruncatedFirstLine_RaisesWithLineOneAndLeavesBytesUnchanged(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        store.checkpoint_path.write_text('{"bad', encoding="utf-8")
        original_bytes = store.checkpoint_path.read_bytes()
        expected_line_text = "line 1"

        # Act & Assert
        with self.assertRaises(CheckpointError) as ctx:
            store.load_completed()
        self.assertIn(expected_line_text, str(ctx.exception))
        self.assertEqual(store.checkpoint_path.read_bytes(), original_bytes)

    def test_Append_WriteRaisesOSError_RaisesCheckpointError(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        record = self._make_record(run_index=0)

        # Act & Assert
        with mock.patch.object(
            Path,
            "open",
            side_effect=OSError("disk full"),
        ):
            with self.assertRaises(CheckpointError):
                store.append(record)

    def test_Reset_UnlinkRaisesOSError_RaisesCheckpointError(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        store.checkpoint_path.write_text("", encoding="utf-8")

        # Act & Assert
        with mock.patch.object(
            Path,
            "unlink",
            side_effect=OSError("read-only filesystem"),
        ):
            with self.assertRaises(CheckpointError):
                store.reset()

    def test_Reset_AfterFailedLoadOfTruncatedLine_RemovesFile(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        store.checkpoint_path.write_text('{"bad', encoding="utf-8")
        with self.assertRaises(CheckpointError):
            store.load_completed()
        expected_exists = False

        # Act
        store.reset()

        # Assert
        self.assertEqual(store.checkpoint_path.exists(), expected_exists)

    def test_AppendAndLoad_ConcurrentThreads_WritesAllValidLinesAndReloadsAllRecords(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        thread_count = 4
        records_per_thread = 5
        batches = [
            [
                self._make_record(
                    case_id=f"case-{worker_idx}",
                    run_index=item_idx,
                )
                for item_idx in range(records_per_thread)
            ]
            for worker_idx in range(thread_count)
        ]
        expected_count = thread_count * records_per_thread
        expected_records = {
            record.run_key: record
            for batch in batches
            for record in batch
        }
        barrier = threading.Barrier(thread_count)
        errors: list[BaseException] = []
        errors_lock = threading.Lock()

        def _worker(records: list[CheckpointRecord]) -> None:
            try:
                barrier.wait(timeout=5.0)
                for record in records:
                    store.append(record)
            except BaseException as exc:  # noqa: BLE001 - propagate worker failures
                with errors_lock:
                    errors.append(exc)

        threads = [
            threading.Thread(target=_worker, args=(batch,))
            for batch in batches
        ]

        # Act
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=10.0)
        if errors:
            raise errors[0]
        raw_lines = store.checkpoint_path.read_text(encoding="utf-8").splitlines()
        parsed_records = [
            CheckpointRecord.from_dict(json.loads(line))
            for line in raw_lines
        ]
        actual_records = store.load_completed()

        # Assert
        self.assertEqual(len(raw_lines), expected_count)
        self.assertEqual(len(parsed_records), expected_count)
        self.assertEqual(actual_records, expected_records)


if __name__ == "__main__":
    unittest.main()
