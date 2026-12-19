"""Read-only JSONL and JSON object readers with truncation diagnosis."""

from __future__ import annotations

import json
from pathlib import Path

from tools.story_cost.schema import MalformedDiagnostic


def _to_ascii(value: object) -> str:
    """Convert any value to a plain-ASCII string."""
    return str(value).encode("ascii", "replace").decode("ascii")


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


def _has_unbalanced_delimiters(stripped: str) -> bool:
    """Return True if a line starting with { or [ has unclosed string or brackets."""
    if not stripped or stripped[0] not in "{[":
        return False
    in_string = False
    escape = False
    depth = 0
    for ch in stripped:
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
        else:
            if ch == '"':
                in_string = True
            elif ch in "{[":
                depth += 1
            elif ch in "}]":
                depth -= 1
    return in_string or depth > 0


def classify_json_error(
    raw_line: str,
    is_last_nonblank: bool,
    exc: Exception,
) -> str:
    """Classify a JSONL line error into a deterministic diagnostic kind."""
    if isinstance(exc, RecursionError):
        return "recursion_error"
    if isinstance(exc, UnicodeDecodeError):
        return "decode_error"
    if is_last_nonblank and isinstance(exc, json.JSONDecodeError):
        stripped = raw_line.strip()
        if _has_unbalanced_delimiters(stripped) or exc.pos >= len(raw_line.rstrip()):
            return "eof_truncation"
    return "syntax_error"


def _validate_readable_file(path: Path) -> str:
    """Validate path exists and is not a directory, returning str(path)."""
    path_str = str(path)
    if not path.exists():
        raise InputError(f"Input file does not exist: {_to_ascii(path_str)}")
    if path.is_dir():
        raise InputError(
            f"Input path is a directory, expected file: {_to_ascii(path_str)}"
        )
    return path_str


def _parse_jsonl_line(
    raw_bytes: bytes,
    line_no: int,
    is_last_nonblank: bool,
    path_str: str,
) -> tuple[dict[str, object] | None, MalformedDiagnostic | None]:
    """Decode and parse one non-blank JSONL line into a dict or diagnostic."""
    try:
        raw_text = raw_bytes.decode("utf-8").rstrip("\r\n")
    except UnicodeDecodeError as exc:
        kind = classify_json_error("", is_last_nonblank, exc)
        return None, MalformedDiagnostic(
            path=path_str,
            line=line_no,
            kind=kind,
            error=_to_ascii(exc),
        )

    if not raw_text.strip():
        return None, None

    try:
        value = json.loads(raw_text)
    except (json.JSONDecodeError, RecursionError) as exc:
        kind = classify_json_error(raw_text, is_last_nonblank, exc)
        return None, MalformedDiagnostic(
            path=path_str,
            line=line_no,
            kind=kind,
            error=_to_ascii(exc),
        )

    if not isinstance(value, dict):
        return None, MalformedDiagnostic(
            path=path_str,
            line=line_no,
            kind="non_object",
            error=f"Expected JSON object, got {type(value).__name__}",
        )

    return value, None


def read_jsonl(
    path: Path,
    recover: bool = False,
) -> tuple[list[dict[str, object]], list[MalformedDiagnostic]]:
    """Read a JSONL file into object dictionaries and optional diagnostics."""
    path = Path(path)
    path_str = _validate_readable_file(path)

    try:
        with path.open("rb") as handle:
            raw_lines = handle.readlines()
    except OSError as exc:
        raise InputError(
            f"Unable to read input file {_to_ascii(path_str)}: {_to_ascii(exc)}"
        ) from exc

    if not raw_lines:
        raise InputError(f"Input file is empty: {_to_ascii(path_str)}")

    last_nonblank_line = 0
    for line_no, raw_line in enumerate(raw_lines, start=1):
        if raw_line.strip():
            last_nonblank_line = line_no

    if last_nonblank_line == 0:
        raise InputError(
            f"Input file contains only whitespace: {_to_ascii(path_str)}"
        )

    records: list[dict[str, object]] = []
    diagnostics: list[MalformedDiagnostic] = []

    for line_no, raw_line in enumerate(raw_lines, start=1):
        if not raw_line.strip():
            continue
        is_last_nonblank = line_no == last_nonblank_line
        record, diag = _parse_jsonl_line(raw_line, line_no, is_last_nonblank, path_str)
        if diag is not None:
            if not recover:
                raise InputError(
                    f"Malformed JSONL in {_to_ascii(path_str)} line {line_no} "
                    f"({diag.kind}): {diag.error}",
                    diagnostic=diag,
                )
            diagnostics.append(diag)
        elif record is not None:
            records.append(record)

    if recover and not records:
        first_diag = diagnostics[0] if diagnostics else None
        raise InputError(
            f"No valid JSON objects found in {_to_ascii(path_str)} "
            f"({len(diagnostics)} malformed lines)",
            diagnostic=first_diag,
        )

    return records, diagnostics


def read_json_object(path: Path) -> dict[str, object]:
    """Read a JSON file expected to contain a single JSON object."""
    path = Path(path)
    path_str = _validate_readable_file(path)

    try:
        raw_bytes = path.read_bytes()
        text = raw_bytes.decode("utf-8")
        value = json.loads(text)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, RecursionError) as exc:
        raise InputError(
            f"Invalid JSON object file {_to_ascii(path_str)}: {_to_ascii(exc)}"
        ) from exc

    if not isinstance(value, dict):
        raise InputError(
            f"Expected JSON object in {_to_ascii(path_str)}, "
            f"got {type(value).__name__}"
        )

    return value
