"""Append-only JSONL checkpoint store for the portable eval runner."""

from __future__ import annotations

from pathlib import Path
import threading

from .contracts import CheckpointRecord, RunKey

CHECKPOINT_FILENAME = "checkpoint.jsonl"


class CheckpointError(Exception):
    """Raised when a checkpoint file cannot be written or reset."""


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
        raise NotImplementedError

    def append(self, record: CheckpointRecord) -> None:
        """Append a single CheckpointRecord to the checkpoint log."""
        raise NotImplementedError

    def reset(self) -> None:
        """Remove any existing checkpoint file."""
        raise NotImplementedError
