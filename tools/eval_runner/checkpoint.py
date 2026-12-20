"""Append-only JSONL checkpoint store for the portable eval runner."""

from __future__ import annotations

import json
import os
import tempfile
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
        self.warnings: list[str] = []
        self._lock = threading.Lock()

    def load_completed(
        self, *, retry_errors: bool = False
    ) -> dict[RunKey, CheckpointRecord]:
        """Load completed checkpoint records keyed by RunKey.

        Last-record-wins decoding runs first; when ``retry_errors=True``,
        entries matching ``is_trace_error`` are filtered out afterward.
        """
        with self._lock:
            self.warnings.clear()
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
            raw_text = self.checkpoint_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise CheckpointError(
                f"Failed to read checkpoint file {self.checkpoint_path}: {exc}"
            ) from exc
        return [
            (line_no, raw_line.strip())
            for line_no, raw_line in enumerate(raw_text.splitlines(), start=1)
            if raw_line.strip()
        ]

    def _decode_records(
        self, non_empty_lines: list[tuple[int, str]]
    ) -> dict[RunKey, CheckpointRecord]:
        """Decode numbered lines, warning and repairing on a malformed trailing line."""
        completed: dict[RunKey, CheckpointRecord] = {}
        valid_lines: list[str] = []
        has_malformed_tail = False
        last_index = len(non_empty_lines) - 1
        for index, (line_no, line_text) in enumerate(non_empty_lines):
            try:
                record = _parse_record_line(line_text)
            except _LINE_PARSE_ERRORS as exc:
                if index != last_index:
                    raise CheckpointError(
                        f"Invalid checkpoint entry on line {line_no}: {exc}"
                    ) from exc
                self.warnings.append(
                    f"Ignored malformed trailing checkpoint line {line_no}: {exc}"
                )
                has_malformed_tail = True
                break
            valid_lines.append(line_text)
            if not record.trace.rate_limited:
                completed[record.run_key] = record
        if has_malformed_tail:
            self._rewrite_valid_lines(valid_lines)
        return completed

    def _rewrite_valid_lines(self, valid_lines: list[str]) -> None:
        """Atomically rewrite checkpoint_path with only valid preceding lines."""
        content = "".join(f"{line}\n" for line in valid_lines)
        tmp_path: Path | None = None
        try:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.output_dir,
                prefix=f".{CHECKPOINT_FILENAME}.",
                suffix=".tmp",
                delete=False,
            ) as handle:
                tmp_path = Path(handle.name)
                if content:
                    handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_path, self.checkpoint_path)
            tmp_path = None
        except OSError as exc:
            if tmp_path is not None:
                try:
                    tmp_path.unlink(missing_ok=True)
                except OSError:
                    pass
            raise CheckpointError(
                f"Failed to repair checkpoint file {self.checkpoint_path}: {exc}"
            ) from exc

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
            with self.checkpoint_path.open("a", encoding="utf-8") as handle:
                handle.write(payload + "\n")
                handle.flush()
                os.fsync(handle.fileno())
        except OSError as exc:
            raise CheckpointError(
                f"Failed to append checkpoint record to {self.checkpoint_path}: {exc}"
            ) from exc

    def reset(self) -> None:
        """Remove any existing checkpoint file."""
        with self._lock:
            try:
                self.checkpoint_path.unlink(missing_ok=True)
            except OSError as exc:
                raise CheckpointError(
                    f"Failed to remove checkpoint file {self.checkpoint_path}: {exc}"
                ) from exc
            self.warnings.clear()
