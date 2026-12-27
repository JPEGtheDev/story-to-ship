"""Append-only JSONL checkpoint store for the portable eval runner."""

from __future__ import annotations

import contextlib
import json
import os
import threading
from collections.abc import Iterator
from pathlib import Path

from .contracts import CheckpointRecord, RunKey, is_trace_error, utc_timestamp_now
from .redact import REDACTED, redact_data

try:
    import fcntl
except ImportError:  # Non-POSIX platforms: only the thread lock applies.
    fcntl = None

CHECKPOINT_FILENAME = "checkpoint.jsonl"
LOCK_FILENAME = "checkpoint.lock"
START_STATUS = "started"
_START_RECORD_KEYS = frozenset({"run_key", "timestamp", "status"})
_LINE_PARSE_ERRORS = (
    json.JSONDecodeError,
    KeyError,
    TypeError,
    ValueError,
    AttributeError,
    OverflowError,
    RecursionError,
)


class CheckpointError(Exception):
    """Raised when a checkpoint file cannot be read, written, or reset."""


def _withhold_provider_error_body(data: dict) -> dict:
    """Return a record dict of a failed provider call with no raw body.

    The workspace snapshot is dropped, text and details are replaced by REDACTED
    when non-empty, and tool inputs are emptied; names, counts and blanks stay.
    """
    trace = dict(data["trace"])
    trace["workspace_snapshot"] = None
    for key in ("assistant_final_message", "full_trace_text"):
        if trace[key].strip():
            trace[key] = REDACTED
    trace["tool_invocations"] = [
        {"tool": invocation["tool"], "input": {}} for invocation in trace["tool_invocations"]
    ]
    grader_results = []
    for result in data["grader_results"]:
        if result["details"]:
            result = dict(result, details=REDACTED)
        grader_results.append(result)
    return dict(data, trace=trace, grader_results=grader_results)


def _validate_start_record(data: dict) -> None:
    """Raise ValueError unless a dict with a status key is an exact start record."""
    if set(data) != _START_RECORD_KEYS:
        raise ValueError(
            "start record must have exactly the keys run_key, timestamp, status"
        )
    if data["status"] != START_STATUS:
        raise ValueError(f'start record status must be "{START_STATUS}"')
    if not isinstance(data["timestamp"], str) or not data["timestamp"]:
        raise ValueError("start record timestamp must be a non-empty string")
    RunKey.from_dict(data["run_key"])


def _parse_entry(line_text: str) -> CheckpointRecord | None:
    """Parse one non-empty JSONL line; return None for a valid start record."""
    data = json.loads(line_text)
    if not isinstance(data, dict):
        raise ValueError("checkpoint entry must be a JSON object")
    if "status" not in data:
        return CheckpointRecord.from_dict(data)
    _validate_start_record(data)
    return None


class CheckpointStore:
    """Thread-safe, process-safe JSONL checkpoint store keyed by RunKey."""

    def __init__(self, output_dir: Path | str) -> None:
        """Initialize checkpoint paths and lock without performing disk I/O."""
        self.output_dir = Path(output_dir)
        self.checkpoint_path = self.output_dir / CHECKPOINT_FILENAME
        self.lock_path = self.output_dir / LOCK_FILENAME
        self._thread_lock = threading.RLock()
        self._lock_depth = 0
        self._lock_fd: int | None = None

    def load_completed(
        self, *, retry_errors: bool = False
    ) -> dict[RunKey, CheckpointRecord]:
        """Load completed checkpoint records keyed by RunKey.

        Last-record-wins decoding runs first; when ``retry_errors=True``,
        entries matching ``is_trace_error`` are filtered out afterward.
        Start records are skipped. Any unreadable line raises CheckpointError
        naming its line number; the file is never rewritten. A missing
        output folder is answered with an empty result and nothing is created.
        """
        if not self.checkpoint_path.exists():
            return {}
        with self.locked():
            non_empty_lines = self._read_non_empty_lines()
            if not non_empty_lines:
                return {}
            completed = {
                record.run_key: record
                for record in self._decode_finished(non_empty_lines)
            }
            if retry_errors:
                return {
                    run_key: record
                    for run_key, record in completed.items()
                    if not is_trace_error(record.trace)
                }
            return completed

    def count_finished_runs(self) -> int:
        """Return the number of finished record lines.

        Start records and rate-limited records are not counted.
        """
        if not self.checkpoint_path.exists():
            return 0
        with self.locked():
            return len(self._decode_finished(self._read_non_empty_lines()))

    def _read_non_empty_lines(self) -> list[tuple[int, str]]:
        """Read non-empty stripped lines paired with 1-based line numbers."""
        if not self.checkpoint_path.exists():
            return []
        try:
            with self.checkpoint_path.open(
                encoding="utf-8", errors="surrogateescape", newline=""
            ) as handle:
                raw_text = handle.read()
        except OSError as exc:
            raise CheckpointError(
                f"Failed to read checkpoint file {self.checkpoint_path}: {exc}"
            ) from exc
        return [
            (line_no, raw_line.strip())
            for line_no, raw_line in enumerate(raw_text.split("\n"), start=1)
            if raw_line.strip()
        ]

    def _decode_finished(
        self, non_empty_lines: list[tuple[int, str]]
    ) -> list[CheckpointRecord]:
        """Decode numbered lines into the finished records that are not rate-limited."""
        return [
            record
            for record in self._decode_entries(non_empty_lines)
            if not record.trace.rate_limited
        ]

    def _decode_entries(
        self, non_empty_lines: list[tuple[int, str]]
    ) -> list[CheckpointRecord]:
        """Decode numbered lines into finished records.

        Raises CheckpointError on the first unreadable line.
        """
        records: list[CheckpointRecord] = []
        for line_no, line_text in non_empty_lines:
            try:
                line_text.encode("utf-8")
            except UnicodeEncodeError:
                raise self._unreadable_line_error(
                    line_no, "line is not valid UTF-8"
                ) from None
            try:
                record = _parse_entry(line_text)
            except _LINE_PARSE_ERRORS as exc:
                raise self._unreadable_line_error(line_no, str(exc)) from exc
            if record is not None:
                records.append(record)
        return records

    def _unreadable_line_error(self, line_no: int, cause: str) -> CheckpointError:
        """Build the error that names an unreadable line and explains the fix."""
        return CheckpointError(
            f"Invalid checkpoint entry on line {line_no} of {self.checkpoint_path}: "
            f"{cause}. Nothing was changed. If {line_no} is the last line, an "
            "interrupted write probably cut it off: delete line "
            f"{line_no} and resume; the runs on the other lines are kept. Otherwise "
            "fix or delete that line, use a new --output-dir, or start over with "
            "--no-resume, which deletes the finished runs."
        )

    def append(self, record: CheckpointRecord) -> None:
        """Append a single CheckpointRecord to the checkpoint log."""
        if record.trace.rate_limited:
            return
        data = record.to_dict()
        if record.trace.http_error is not None:
            data = _withhold_provider_error_body(data)
        payload = json.dumps(
            redact_data(data),
            separators=(",", ":"),
            ensure_ascii=True,
        )
        self._append_line(payload)

    def append_started(self, run_key: RunKey) -> None:
        """Append a start record for a run that is about to be attempted."""
        payload = json.dumps(
            redact_data(
                {
                    "run_key": run_key.to_dict(),
                    "timestamp": utc_timestamp_now(),
                    "status": START_STATUS,
                }
            ),
            separators=(",", ":"),
            ensure_ascii=True,
        )
        self._append_line(payload)

    def _append_line(self, payload: str) -> None:
        """Create the output folder, then append one line under the store lock."""
        try:
            self.output_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise CheckpointError(
                f"Failed to create checkpoint folder {self.output_dir}: {exc}"
            ) from exc
        with self.locked():
            self._append_payload(payload)

    def _append_payload(self, payload: str) -> None:
        """Write and fsync one serialized JSONL line; the caller holds the lock."""
        try:
            prefix = "\n" if self._file_lacks_trailing_newline() else ""
            with self.checkpoint_path.open("a", encoding="utf-8") as handle:
                handle.write(prefix + payload + "\n")
                handle.flush()
                os.fsync(handle.fileno())
        except OSError as exc:
            raise CheckpointError(
                f"Failed to append checkpoint record to {self.checkpoint_path}: {exc}"
            ) from exc

    def _file_lacks_trailing_newline(self) -> bool:
        """Return True when the checkpoint is non-empty and lacks a trailing newline."""
        if not self.checkpoint_path.exists():
            return False
        with self.checkpoint_path.open("rb") as handle:
            handle.seek(0, os.SEEK_END)
            if handle.tell() == 0:
                return False
            handle.seek(-1, os.SEEK_END)
            return handle.read(1) != b"\n"

    def reset(self) -> None:
        """Remove any existing checkpoint file.

        A missing output folder is left alone.
        """
        if not self.output_dir.is_dir():
            return
        with self.locked():
            try:
                self.checkpoint_path.unlink(missing_ok=True)
            except OSError as exc:
                raise CheckpointError(
                    f"Failed to remove checkpoint file {self.checkpoint_path}: {exc}"
                ) from exc

    @contextlib.contextmanager
    def locked(self) -> Iterator[None]:
        """Hold the thread lock and, on POSIX, an exclusive flock on the lock file.

        Re-entry in the same thread only counts depth: the lock file is opened
        and locked once at depth 0 and unlocked and closed when depth returns
        to 0, so one process never flocks the same file through two descriptors.
        """
        with self._thread_lock:
            if self._lock_depth == 0:
                self._acquire_file_lock()
            self._lock_depth += 1
            try:
                yield
            finally:
                self._lock_depth -= 1
                if self._lock_depth == 0:
                    self._release_file_lock()

    def _acquire_file_lock(self) -> None:
        """Open the lock file and take LOCK_EX; raise CheckpointError on any OSError."""
        if fcntl is None:
            return
        try:
            fd = os.open(self.lock_path, os.O_RDWR | os.O_CREAT, 0o644)
        except OSError as exc:
            raise CheckpointError(
                f"Failed to open checkpoint lock file {self.lock_path}: {exc}"
            ) from exc
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
        except OSError as exc:
            os.close(fd)
            raise CheckpointError(
                f"Failed to lock checkpoint lock file {self.lock_path}: {exc}"
            ) from exc
        self._lock_fd = fd

    def _release_file_lock(self) -> None:
        """Unlock and close the lock file descriptor, if one is held."""
        fd, self._lock_fd = self._lock_fd, None
        if fd is None or fcntl is None:
            return
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        except OSError as exc:
            raise CheckpointError(
                f"Failed to unlock checkpoint lock file {self.lock_path}: {exc}"
            ) from exc
        finally:
            os.close(fd)
