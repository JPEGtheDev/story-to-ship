"""Append-only JSONL checkpoint store for the portable eval runner."""

from __future__ import annotations

import json
import os
from pathlib import Path
import threading

from .contracts import CheckpointRecord, RunKey

CHECKPOINT_FILENAME = "checkpoint.jsonl"


class CheckpointError(Exception):
    """Raised when a checkpoint file cannot be read, written, or reset."""


class CheckpointStore:
    """Thread-safe JSONL checkpoint store keyed by RunKey."""

    def __init__(self, output_dir: Path | str) -> None:
        """Initialize checkpoint paths and lock without performing disk I/O."""
        self.output_dir = Path(output_dir)
        self.checkpoint_path = self.output_dir / CHECKPOINT_FILENAME
        self.warnings: list[str] = []
        self._lock = threading.Lock()

    def load_completed(self) -> dict[RunKey, CheckpointRecord]:
        """Load completed checkpoint records keyed by RunKey."""
        with self._lock:
            self.warnings.clear()
            if not self.checkpoint_path.exists():
                return {}

            try:
                raw_text = self.checkpoint_path.read_text(encoding="utf-8")
            except OSError as exc:
                raise CheckpointError(
                    f"Failed to read checkpoint file {self.checkpoint_path}: {exc}"
                ) from exc

            non_empty_lines = [
                (line_no, raw_line.strip())
                for line_no, raw_line in enumerate(raw_text.splitlines(), start=1)
                if raw_line.strip()
            ]
            if not non_empty_lines:
                return {}

            completed: dict[RunKey, CheckpointRecord] = {}
            last_index = len(non_empty_lines) - 1
            for index, (line_no, line_text) in enumerate(non_empty_lines):
                try:
                    data = json.loads(line_text)
                    if not isinstance(data, dict):
                        raise ValueError("checkpoint entry must be a JSON object")
                    record = CheckpointRecord.from_dict(data)
                except (
                    json.JSONDecodeError,
                    KeyError,
                    TypeError,
                    ValueError,
                    AttributeError,
                ) as exc:
                    if index == last_index:
                        self.warnings.append(
                            f"Ignored malformed trailing checkpoint line {line_no}: {exc}"
                        )
                        break
                    raise CheckpointError(
                        f"Invalid checkpoint entry on line {line_no}: {exc}"
                    ) from exc

                if record.trace.rate_limited:
                    continue
                completed[record.run_key] = record

            return completed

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
