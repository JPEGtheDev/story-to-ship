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

    def test_LoadCompleted_MissingCheckpointFile_ReturnsEmptyWithoutCreatingFileOrWarnings(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir() / "missing" / "out"
        store = CheckpointStore(output_dir)
        expected_records: dict[RunKey, CheckpointRecord] = {}
        expected_warnings: list[str] = []
        expected_exists = False

        # Act
        actual_records = store.load_completed()

        # Assert
        self.assertEqual(actual_records, expected_records)
        self.assertEqual(store.warnings, expected_warnings)
        self.assertEqual(store.checkpoint_path.exists(), expected_exists)

    def test_LoadCompleted_EmptyCheckpointFile_ReturnsEmptyWithoutWarnings(self) -> None:
        # Arrange
        output_dir = self._create_temp_dir()
        store = CheckpointStore(output_dir)
        store.checkpoint_path.write_text("", encoding="utf-8")
        expected_records: dict[RunKey, CheckpointRecord] = {}
        expected_warnings: list[str] = []

        # Act
        actual_records = store.load_completed()

        # Assert
        self.assertEqual(actual_records, expected_records)
        self.assertEqual(store.warnings, expected_warnings)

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
        expected_warnings: list[str] = []

        # Act
        actual_records = store.load_completed()

        # Assert
        self.assertEqual(actual_records, expected_records)
        self.assertEqual(store.warnings, expected_warnings)

    def test_LoadCompleted_TruncatedTrailingJsonLine_ReturnsPriorRecordsAndRecordsWarning(self) -> None:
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
        expected_records = {
            first.run_key: first,
            second.run_key: second,
        }
        expected_warning_count = 1
        expected_empty_warning = ""

        # Act
        actual_records = store.load_completed()

        # Assert
        self.assertEqual(actual_records, expected_records)
        self.assertEqual(len(store.warnings), expected_warning_count)
        self.assertNotEqual(store.warnings[0].strip(), expected_empty_warning)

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
        expected_warnings: list[str] = []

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
        self.assertEqual(store.warnings, expected_warnings)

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
        expected_warnings: list[str] = []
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
        self.assertEqual(store.warnings, expected_warnings)


if __name__ == "__main__":
    unittest.main()
