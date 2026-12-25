"""Append-only JSONL checkpoint store for the portable eval runner."""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path

from .contracts import CheckpointRecord, RunKey, is_trace_error

CHECKPOINT_FILENAME = "checkpoint.jsonl"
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


def _parse_record_line(line_text: str) -> CheckpointRecord:
    """Parse one non-empty JSONL line into a CheckpointRecord."""
    data = json.loads(line_text)
    if not isinstance(data, dict):
        raise ValueError("checkpoint entry must be a JSON object")
    return CheckpointRecord.from_dict(data)


class CheckpointStore:
    """Thread-safe JSONL checkpoint store keyed by RunKey."""

    def __init__(self, output_dir: Path | str) -> None:
        """Initialize checkpoint paths and lock without performing disk I/O."""
        self.output_dir = Path(output_dir)
        self.checkpoint_path = self.output_dir / CHECKPOINT_FILENAME
        self._lock = threading.Lock()

    def load_completed(
        self, *, retry_errors: bool = False
    ) -> dict[RunKey, CheckpointRecord]:
        """Load completed checkpoint records keyed by RunKey.

        Last-record-wins decoding runs first; when ``retry_errors=True``,
        entries matching ``is_trace_error`` are filtered out afterward.
        Any unreadable line raises CheckpointError naming its line number;
        the file is never rewritten.
        """
        with self._lock:
            non_empty_lines = self._read_non_empty_lines()
            if not non_empty_lines:
                return {}
            completed = self._decode_records(non_empty_lines)
            if retry_errors:
                return {
                    run_key: record
                    for run_key, record in completed.items()
                    if not is_trace_error(record.trace)
                }
            return completed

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

    def _decode_records(
        self, non_empty_lines: list[tuple[int, str]]
    ) -> dict[RunKey, CheckpointRecord]:
        """Decode numbered lines, raising CheckpointError on the first unreadable line."""
        completed: dict[RunKey, CheckpointRecord] = {}
        for line_no, line_text in non_empty_lines:
            try:
                line_text.encode("utf-8")
            except UnicodeEncodeError:
                raise self._unreadable_line_error(
                    line_no, "line is not valid UTF-8"
                ) from None
            try:
                record = _parse_record_line(line_text)
            except _LINE_PARSE_ERRORS as exc:
                raise self._unreadable_line_error(line_no, str(exc)) from exc
            if not record.trace.rate_limited:
                completed[record.run_key] = record
        return completed

    def _unreadable_line_error(self, line_no: int, cause: str) -> CheckpointError:
        """Build the error that names an unreadable line and explains the fix."""
        return CheckpointError(
            f"Invalid checkpoint entry on line {line_no} of {self.checkpoint_path}: "
            f"{cause}. Nothing was changed. If {line_no} is the last line, an "
            "interrupted write cut it off: delete line "
            f"{line_no} and resume; the runs on the other lines are kept. Otherwise "
            "fix or delete that line, use a new --output-dir, or start over with "
            "--no-resume, which deletes the finished runs."
        )

    def append(self, record: CheckpointRecord) -> None:
        """Append a single CheckpointRecord to the checkpoint log."""
        if record.trace.rate_limited:
            return
        payload = json.dumps(
            record.to_dict(),
            separators=(",", ":"),
            ensure_ascii=True,
        )
        with self._lock:
            self._append_payload(payload)

    def _append_payload(self, payload: str) -> None:
        """Write and fsync one serialized JSONL line under the store lock."""
        try:
            self.output_dir.mkdir(parents=True, exist_ok=True)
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
        """Return True when the checkpoint is non-empty and its last byte is not a newline."""
        if not self.checkpoint_path.exists():
            return False
        with self.checkpoint_path.open("rb") as handle:
            handle.seek(0, os.SEEK_END)
            if handle.tell() == 0:
                return False
            handle.seek(-1, os.SEEK_END)
            return handle.read(1) != b"\n"

    def reset(self) -> None:
        """Remove any existing checkpoint file."""
        with self._lock:
            try:
                self.checkpoint_path.unlink(missing_ok=True)
            except OSError as exc:
                raise CheckpointError(
                    f"Failed to remove checkpoint file {self.checkpoint_path}: {exc}"
                ) from exc
