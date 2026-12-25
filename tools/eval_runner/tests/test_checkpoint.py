"""Unit tests for the append-only JSONL checkpoint store."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import time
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

try:
    import fcntl
except ImportError:  # Non-POSIX platforms: only the thread lock applies.
    fcntl = None

REPO_ROOT = Path(__file__).resolve().parents[3]
LOCK_FILENAME = "checkpoint.lock"
START_STATUS = "started"
START_TIMESTAMP = "2026-12-25T10:00:00Z"
START_RECORD_KEYS = frozenset({"run_key", "timestamp", "status"})
CHILD_WAIT_SECONDS = 30.0
READY_POLL_SECONDS = 0.05
LOCK_HOLD_SECONDS = 0.5

_APPEND_CHILD_SCRIPT = """
import json
import sys

from tools.eval_runner.checkpoint import CheckpointStore
from tools.eval_runner.contracts import CheckpointRecord, RunKey

output_dir, payload_path = sys.argv[1], sys.argv[2]
with open(payload_path, encoding="utf-8") as handle:
    entries = json.load(handle)
store = CheckpointStore(output_dir)
for entry in entries:
    if entry["kind"] == "start":
        store.append_started(RunKey.from_dict(entry["run_key"]))
    else:
        store.append(CheckpointRecord.from_dict(entry["record"]))
"""

_LOCKED_APPEND_CHILD_SCRIPT = """
import sys
from pathlib import Path

from tools.eval_runner.checkpoint import CheckpointStore
from tools.eval_runner.contracts import RunKey

output_dir, ready_path = sys.argv[1], sys.argv[2]
run_key = RunKey(
    case_id="child-case",
    harness="claude",
    arm="with",
    run_index=0,
    judge="none",
)
Path(ready_path).write_text("ready", encoding="utf-8")
CheckpointStore(output_dir).append_started(run_key)
"""


def _stop_child(child: subprocess.Popen[bytes]) -> None:
    """Kill and reap a child process object created by a test, if it is still running."""
    if child.poll() is None:
        child.kill()
        child.wait(timeout=CHILD_WAIT_SECONDS)


def _read_text_if_exists(path: Path) -> str:
    """Return the text of a file, or an empty string when the file is absent."""
    return path.read_text(encoding="utf-8") if path.exists() else ""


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
        store.checkpoint_path.mkdir()

        # Act & Assert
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
        expected_remaining_entries = sorted([CHECKPOINT_FILENAME, LOCK_FILENAME])
        expected_replace_calls = 0
        original_bytes = store.checkpoint_path.read_bytes()

        # Act & Assert
        with mock.patch("os.replace", side_effect=OSError("replace failed")) as replace_mock:
            with self.assertRaises(CheckpointError):
                store.load_completed()
        remaining_entries = sorted(path.name for path in output_dir.iterdir())
        self.assertEqual(remaining_entries, expected_remaining_entries)
        self.assertEqual(replace_mock.call_count, expected_replace_calls)
        self.assertEqual(store.checkpoint_path.read_bytes(), original_bytes)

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
        with mock.patch("os.fsync", side_effect=OSError("disk full")):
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


class TestCheckpointStoreStartRecords(_CheckpointFixtureMixin, unittest.TestCase):
    """Verify start records: appending them, skipping them on load, and rejecting malformed ones."""

    def _start_line(self, run_key: RunKey) -> str:
        """Return the JSON text of a well-formed start record for a RunKey."""
        return json.dumps(
            {
                "run_key": run_key.to_dict(),
                "timestamp": START_TIMESTAMP,
                "status": START_STATUS,
            }
        )

    def _load_or_error(
        self, store: CheckpointStore, *, retry_errors: bool = False
    ) -> tuple[dict[RunKey, CheckpointRecord], CheckpointError | None]:
        """Load completed records, returning the CheckpointError instead of raising it."""
        try:
            return store.load_completed(retry_errors=retry_errors), None
        except CheckpointError as exc:
            return {}, exc

    def test_AppendStarted_ValidRunKey_WritesOneLineWithExactlyRunTimestampAndStatus(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir() / "started folder"
        store = CheckpointStore(output_dir)
        run_key = RunKey(
            case_id="case-alpha",
            harness="claude",
            arm="with",
            run_index=2,
            judge="none",
        )
        expected_keys = START_RECORD_KEYS
        expected_status = START_STATUS
        expected_run_key = run_key.to_dict()
        expected_line_count = 1
        expected_fsync_calls = 1

        # Act
        with mock.patch("os.fsync", wraps=os.fsync) as fsync_mock:
            store.append_started(run_key)
        raw_text = _read_text_if_exists(store.checkpoint_path)
        lines = raw_text.splitlines()
        parsed_line = json.loads(lines[0]) if lines else {}

        # Assert
        self.assertEqual(len(lines), expected_line_count)
        self.assertTrue(raw_text.endswith("\n"))
        self.assertEqual(set(parsed_line), expected_keys)
        self.assertEqual(parsed_line["status"], expected_status)
        self.assertEqual(parsed_line["run_key"], expected_run_key)
        self.assertIsInstance(parsed_line["timestamp"], str)
        self.assertTrue(parsed_line["timestamp"])
        self.assertEqual(fsync_mock.call_count, expected_fsync_calls)

    def test_AppendStarted_WriteRaisesOSError_RaisesCheckpointError(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        run_key = RunKey(
            case_id="case-alpha",
            harness="claude",
            arm="with",
            run_index=0,
            judge="none",
        )

        # Act & Assert
        with mock.patch("os.fsync", side_effect=OSError("disk full")):
            with self.assertRaises(CheckpointError):
                store.append_started(run_key)

    def test_LoadCompleted_StartRecordsAmongFinished_IgnoresStartRecordsWithRetryErrorsFalse(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        clean_record = self._make_record(run_index=0)
        errored_record = self._make_record(
            run_index=1,
            exit_status=1,
            score=0.0,
            passed=False,
        )
        lines = [
            self._start_line(clean_record.run_key),
            json.dumps(clean_record.to_dict()),
            self._start_line(errored_record.run_key),
            json.dumps(errored_record.to_dict()),
            self._start_line(RunKey("case-beta", "claude", "with", 2, "none")),
        ]
        store.checkpoint_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        expected_records = {
            clean_record.run_key: clean_record,
            errored_record.run_key: errored_record,
        }

        # Act
        actual_records, load_error = self._load_or_error(store, retry_errors=False)

        # Assert
        self.assertIsNone(load_error, "start records must not make a load fail")
        self.assertEqual(actual_records, expected_records)

    def test_LoadCompleted_StartRecordsAmongFinished_IgnoresStartRecordsWithRetryErrorsTrue(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        clean_record = self._make_record(run_index=0)
        errored_record = self._make_record(
            run_index=1,
            exit_status=1,
            score=0.0,
            passed=False,
        )
        lines = [
            self._start_line(clean_record.run_key),
            json.dumps(clean_record.to_dict()),
            self._start_line(errored_record.run_key),
            json.dumps(errored_record.to_dict()),
            self._start_line(RunKey("case-beta", "claude", "with", 2, "none")),
        ]
        store.checkpoint_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        expected_records = {clean_record.run_key: clean_record}

        # Act
        actual_records, load_error = self._load_or_error(store, retry_errors=True)

        # Assert
        self.assertIsNone(load_error, "start records must not make a load fail")
        self.assertEqual(actual_records, expected_records)

    def test_LoadCompleted_StatusKeyWithOtherValue_RaisesCheckpointErrorNamingLineNumber(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        first = self._make_record(run_index=0)
        second = self._make_record(run_index=1)
        second_line = {
            "run_key": second.run_key.to_dict(),
            "timestamp": START_TIMESTAMP,
            "status": "finished",
        }
        store.checkpoint_path.write_text(
            "\n".join([json.dumps(first.to_dict()), json.dumps(second_line)]) + "\n",
            encoding="utf-8",
        )
        original_bytes = store.checkpoint_path.read_bytes()
        expected_line_text = "line 2"

        # Act
        actual_records, load_error = self._load_or_error(store)

        # Assert
        self.assertIsNotNone(load_error, "a status key with another value must be unreadable")
        self.assertIn(expected_line_text, str(load_error))
        self.assertEqual(store.checkpoint_path.read_bytes(), original_bytes)

    def test_LoadCompleted_StartStatusWithExtraKey_RaisesCheckpointErrorNamingLineNumber(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        first = self._make_record(run_index=0)
        second = self._make_record(run_index=1)
        second_line = {**second.to_dict(), "status": START_STATUS}
        store.checkpoint_path.write_text(
            "\n".join([json.dumps(first.to_dict()), json.dumps(second_line)]) + "\n",
            encoding="utf-8",
        )
        original_bytes = store.checkpoint_path.read_bytes()
        expected_line_text = "line 2"

        # Act
        actual_records, load_error = self._load_or_error(store)

        # Assert
        self.assertIsNotNone(load_error, "a start-status line with extra keys must be unreadable")
        self.assertIn(expected_line_text, str(load_error))
        self.assertEqual(store.checkpoint_path.read_bytes(), original_bytes)

    def test_LoadCompleted_StartRecordMissingTimestamp_RaisesCheckpointErrorNamingLineNumber(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        first = self._make_record(run_index=0)
        incomplete_line = json.dumps(
            {
                "run_key": RunKey("case-beta", "claude", "with", 1, "none").to_dict(),
                "status": START_STATUS,
            }
        )
        store.checkpoint_path.write_text(
            "\n".join([json.dumps(first.to_dict()), incomplete_line]) + "\n",
            encoding="utf-8",
        )
        original_bytes = store.checkpoint_path.read_bytes()
        expected_line_text = "line 2"

        # Act
        actual_records, load_error = self._load_or_error(store)

        # Assert
        self.assertIsNotNone(load_error, "a start record missing a key must be unreadable")
        self.assertIn(expected_line_text, str(load_error))
        self.assertEqual(store.checkpoint_path.read_bytes(), original_bytes)

    def test_LoadCompleted_StartRecordEmptyTimestamp_RaisesCheckpointErrorNamingLineNumber(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        first = self._make_record(run_index=0)
        empty_timestamp_line = json.dumps(
            {
                "run_key": RunKey("case-beta", "claude", "with", 1, "none").to_dict(),
                "timestamp": "",
                "status": START_STATUS,
            }
        )
        store.checkpoint_path.write_text(
            "\n".join([json.dumps(first.to_dict()), empty_timestamp_line]) + "\n",
            encoding="utf-8",
        )
        original_bytes = store.checkpoint_path.read_bytes()
        expected_line_text = "line 2"

        # Act
        actual_records, load_error = self._load_or_error(store)

        # Assert
        self.assertIsNotNone(load_error, "a start record with an empty timestamp must be unreadable")
        self.assertIn(expected_line_text, str(load_error))
        self.assertEqual(store.checkpoint_path.read_bytes(), original_bytes)

    def test_LoadCompleted_StartRecordNonStringTimestamp_RaisesCheckpointErrorNamingLineNumber(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        first = self._make_record(run_index=0)
        numeric_timestamp_line = json.dumps(
            {
                "run_key": RunKey("case-beta", "claude", "with", 1, "none").to_dict(),
                "timestamp": 1767085200,
                "status": START_STATUS,
            }
        )
        store.checkpoint_path.write_text(
            "\n".join([json.dumps(first.to_dict()), numeric_timestamp_line]) + "\n",
            encoding="utf-8",
        )
        original_bytes = store.checkpoint_path.read_bytes()
        expected_line_text = "line 2"

        # Act
        actual_records, load_error = self._load_or_error(store)

        # Assert
        self.assertIsNotNone(load_error, "a start record with a non-string timestamp must be unreadable")
        self.assertIn(expected_line_text, str(load_error))
        self.assertEqual(store.checkpoint_path.read_bytes(), original_bytes)

    def test_CountFinishedRuns_MixedLines_CountsOnlyFinishedRecordLines(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        finished_first = self._make_record(run_index=0)
        finished_second = self._make_record(run_index=1)
        rate_limited = self._make_record(
            run_index=2,
            exit_status=1,
            rate_limited=True,
            score=0.0,
            passed=False,
        )
        lines = [
            self._start_line(finished_first.run_key),
            json.dumps(finished_first.to_dict()),
            self._start_line(finished_second.run_key),
            json.dumps(finished_second.to_dict()),
            json.dumps(rate_limited.to_dict()),
            self._start_line(rate_limited.run_key),
        ]
        store.checkpoint_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        expected_count = 2

        # Act
        actual_count = store.count_finished_runs()

        # Assert
        self.assertEqual(actual_count, expected_count)


class TestCheckpointStoreLock(_CheckpointFixtureMixin, unittest.TestCase):
    """Verify the store lock: re-entry, lock-file failures, and that a missing checkpoint stays absent."""

    def test_Locked_ReenteredInSameThread_DoesNotBlockAndHoldsLockFile(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir() / "lock folder"
        output_dir.mkdir()
        store = CheckpointStore(output_dir)
        lock_path = output_dir / LOCK_FILENAME
        outcome: dict[str, object] = {}

        def _reenter() -> None:
            try:
                with store.locked():
                    with store.locked():
                        outcome["lock_file_exists"] = lock_path.exists()
                outcome["finished"] = True
            except BaseException as exc:  # noqa: BLE001 - reported by the assertions below
                outcome["error"] = exc

        worker = threading.Thread(target=_reenter, daemon=True)
        expected_finished = True
        expected_lock_file_exists = True

        # Act
        worker.start()
        worker.join(timeout=10.0)

        # Assert
        self.assertFalse(worker.is_alive(), "re-entering locked() in one thread must not block")
        self.assertIsNone(outcome.get("error"))
        self.assertEqual(outcome.get("finished"), expected_finished)
        self.assertEqual(outcome.get("lock_file_exists"), expected_lock_file_exists)

    def test_Locked_LockPathIsDirectory_RaisesCheckpointError(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir() / "lock folder"
        output_dir.mkdir()
        (output_dir / LOCK_FILENAME).mkdir()
        store = CheckpointStore(output_dir)

        # Act & Assert
        with self.assertRaises(CheckpointError):
            with store.locked():
                pass

    @unittest.skipUnless(fcntl is not None, "fcntl is POSIX-only")
    def test_Locked_FlockRaisesOSError_RaisesCheckpointError(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir() / "lock folder"
        output_dir.mkdir()
        store = CheckpointStore(output_dir)

        # Act & Assert
        with mock.patch.object(fcntl, "flock", side_effect=OSError("lock refused")):
            with self.assertRaises(CheckpointError):
                with store.locked():
                    pass

    def test_LoadCompleted_MissingCheckpointInNewFolder_CreatesNoFolderOrFile(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir() / "never created"
        store = CheckpointStore(output_dir)
        expected_folder_exists = False
        expected_records: dict[RunKey, CheckpointRecord] = {}

        # Act
        actual_records = store.load_completed()

        # Assert
        self.assertEqual(actual_records, expected_records)
        self.assertEqual(output_dir.exists(), expected_folder_exists)
        self.assertEqual(store.checkpoint_path.exists(), expected_folder_exists)

    def test_LoadCompleted_ExistingEmptyFolder_ReturnsEmptyAndCreatesNoFiles(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir() / "empty folder"
        output_dir.mkdir()
        store = CheckpointStore(output_dir)
        expected_records: dict[RunKey, CheckpointRecord] = {}
        expected_entries: list[str] = []

        # Act
        actual_records = store.load_completed()

        # Assert
        self.assertEqual(actual_records, expected_records)
        self.assertEqual(sorted(path.name for path in output_dir.iterdir()), expected_entries)

    def test_CountFinishedRuns_ExistingEmptyFolder_ReturnsZeroAndCreatesNoFiles(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir() / "empty folder"
        output_dir.mkdir()
        store = CheckpointStore(output_dir)
        expected_count = 0
        expected_entries: list[str] = []

        # Act
        actual_count = store.count_finished_runs()

        # Assert
        self.assertEqual(actual_count, expected_count)
        self.assertEqual(sorted(path.name for path in output_dir.iterdir()), expected_entries)


class TestCheckpointStoreConcurrentStartRecords(_CheckpointFixtureMixin, unittest.TestCase):
    """Verify threads appending start and finished records at once."""

    def test_AppendStartedAndAppend_ConcurrentThreads_WritesEveryLineAndReloadsFinishedRecords(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir() / "threaded folder"
        store = CheckpointStore(output_dir)
        thread_count = 4
        runs_per_thread = 5
        batches = [
            [
                self._make_record(
                    case_id=f"thread-{worker_idx}",
                    run_index=item_idx,
                )
                for item_idx in range(runs_per_thread)
            ]
            for worker_idx in range(thread_count)
        ]
        expected_line_count = thread_count * runs_per_thread * 2
        expected_start_count = thread_count * runs_per_thread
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
                    store.append_started(record.run_key)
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
        parsed_lines = [json.loads(line) for line in raw_lines]
        start_lines = [line for line in parsed_lines if "status" in line]
        actual_records = store.load_completed()

        # Assert
        self.assertEqual(len(raw_lines), expected_line_count)
        self.assertEqual(len(start_lines), expected_start_count)
        self.assertEqual(actual_records, expected_records)


class TestCheckpointStoreCrossProcess(_CheckpointFixtureMixin, unittest.TestCase):
    """Verify two processes sharing one checkpoint folder, using child interpreters."""

    def _start_child(
        self, script: str, args: list[str], log_path: Path
    ) -> subprocess.Popen[bytes]:
        """Start a child interpreter running a script from the repository root."""
        log_handle = log_path.open("w", encoding="utf-8")
        self.addCleanup(log_handle.close)
        child = subprocess.Popen(
            [sys.executable, "-B", "-c", script, *args],
            cwd=REPO_ROOT,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=log_handle,
        )
        self.addCleanup(_stop_child, child)
        return child

    def _wait_for_exit(self, child: subprocess.Popen[bytes], log_path: Path) -> int:
        """Wait for a child process to exit, failing the test if the wait times out."""
        try:
            return child.wait(timeout=CHILD_WAIT_SECONDS)
        except subprocess.TimeoutExpired:
            self.fail(
                "child did not exit within the timeout; stderr: "
                + _read_text_if_exists(log_path)
            )

    def test_AppendFromTwoProcesses_EveryLineReadableAfterwards(self) -> None:
        # Arrange
        temp_dir = self._create_temp_dir()
        output_dir = temp_dir / "shared checkpoint folder"
        store = CheckpointStore(output_dir)
        runs_per_process = 5
        process_tags = ("alpha", "beta")
        expected_records: dict[RunKey, CheckpointRecord] = {}
        children: list[tuple[subprocess.Popen[bytes], Path]] = []
        for tag in process_tags:
            entries: list[dict[str, object]] = []
            for run_index in range(runs_per_process):
                record = self._make_record(case_id=f"proc-{tag}", run_index=run_index)
                expected_records[record.run_key] = record
                entries.append({"kind": "start", "run_key": record.run_key.to_dict()})
                entries.append({"kind": "finish", "record": record.to_dict()})
            payload_path = temp_dir / f"payload-{tag}.json"
            payload_path.write_text(json.dumps(entries), encoding="utf-8")
            log_path = temp_dir / f"stderr-{tag}.log"
            child = self._start_child(
                _APPEND_CHILD_SCRIPT,
                [str(output_dir), str(payload_path)],
                log_path,
            )
            children.append((child, log_path))
        expected_line_count = len(process_tags) * runs_per_process * 2
        expected_start_count = len(process_tags) * runs_per_process

        # Act
        exit_codes = [self._wait_for_exit(child, log_path) for child, log_path in children]
        stderr_texts = [_read_text_if_exists(log_path) for _, log_path in children]
        raw_lines = store.checkpoint_path.read_text(encoding="utf-8").splitlines()
        parsed_lines = [json.loads(line) for line in raw_lines]
        start_lines = [line for line in parsed_lines if "status" in line]
        actual_records = store.load_completed()

        # Assert
        self.assertEqual(exit_codes, [0] * len(process_tags), msg="; ".join(stderr_texts))
        self.assertEqual(len(raw_lines), expected_line_count)
        self.assertEqual(len(start_lines), expected_start_count)
        self.assertEqual(actual_records, expected_records)

    @unittest.skipUnless(fcntl is not None, "the cross-process lock is POSIX-only")
    def test_AppendStarted_SecondProcessWhileLockHeld_WaitsUntilReleased(self) -> None:
        # Arrange
        temp_dir = self._create_temp_dir()
        output_dir = temp_dir / "shared checkpoint folder"
        output_dir.mkdir()
        store = CheckpointStore(output_dir)
        ready_path = temp_dir / "child-ready.flag"
        log_path = temp_dir / "child-stderr.log"
        expected_lines_while_locked = 0
        expected_lines_after_release = 1
        expected_exit_code = 0

        # Act
        with store.locked():
            child = self._start_child(
                _LOCKED_APPEND_CHILD_SCRIPT,
                [str(output_dir), str(ready_path)],
                log_path,
            )
            deadline = time.monotonic() + CHILD_WAIT_SECONDS
            while not ready_path.exists() and child.poll() is None:
                if time.monotonic() > deadline:
                    self.fail("child did not signal readiness within the timeout")
                time.sleep(READY_POLL_SECONDS)
            self.assertTrue(ready_path.exists(), "child exited before signalling readiness")
            time.sleep(LOCK_HOLD_SECONDS)
            still_running = child.poll() is None
            lines_while_locked = len(_read_text_if_exists(store.checkpoint_path).splitlines())

            # Assert while locked
            self.assertTrue(still_running, "second process must block while the lock is held")
            self.assertEqual(lines_while_locked, expected_lines_while_locked)

        exit_code = self._wait_for_exit(child, log_path)
        raw_lines = _read_text_if_exists(store.checkpoint_path).splitlines()

        # Assert after release
        self.assertEqual(exit_code, expected_exit_code, _read_text_if_exists(log_path))
        self.assertEqual(len(raw_lines), expected_lines_after_release)
        self.assertEqual(json.loads(raw_lines[0])["status"], START_STATUS)


if __name__ == "__main__":
    unittest.main()
