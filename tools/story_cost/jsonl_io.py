"""Read-only JSONL and JSON object readers with truncation diagnosis (stub)."""

from __future__ import annotations

from pathlib import Path

from tools.story_cost.schema import MalformedDiagnostic


class InputError(Exception):
    """Raised when input files are missing, unreadable, empty, or malformed."""

    def __init__(
        self,
        message: str,
        diagnostic: MalformedDiagnostic | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.diagnostic = diagnostic


def classify_json_error(
    raw_line: str,
    is_last_nonblank: bool,
    exc: Exception,
) -> str:
    """Classify a JSONL line error into a deterministic diagnostic kind."""
    raise NotImplementedError("stub")


def read_jsonl(
    path: Path,
    recover: bool = False,
) -> tuple[list[dict[str, object]], list[MalformedDiagnostic]]:
    """Read a JSONL file into object dictionaries and optional diagnostics."""
    raise NotImplementedError("stub")


def read_json_object(path: Path) -> dict[str, object]:
    """Read a JSON file expected to contain a single JSON object."""
    raise NotImplementedError("stub")
