"""Shared schema for friction telemetry events and claims (stdlib only)."""

from __future__ import annotations

import datetime
import hashlib
import json
import math
import re
from collections.abc import Callable

SCHEMA_VERSION = "1"
HARNESSES = ("claude", "opencode", "agy")
EVENT_KINDS = (
    "session_start",
    "compaction",
    "restart",
    "skill_load",
    "gate_denied",
    "gate_allowed",
    "tool_error",
    "quota_exhausted",
    "session_end",
    "review",
)
POLARITIES = ("helped", "hurt", "neutral")
RESTRICTIONS = ("none", "mild", "moderate", "severe")
FRICTION_KINDS = (
    "helped_catch_defect",
    "extra_turns",
    "false_positive_gate",
    "context_bloat",
    "conflicting_rules",
    "blocked_shortcut",
    "reload_interruption",
    "unclear_rule",
    "other",
)

_BOM = b"\xef\xbb\xbf"
_TS_PATTERN = re.compile(
    r"(?P<year>[0-9]{4})-(?P<month>[0-9]{2})-(?P<day>[0-9]{2})"
    r"T(?P<hour>[0-9]{2}):(?P<minute>[0-9]{2}):(?P<second>[0-9]{2})"
    r"(?:\.(?P<frac>[0-9]{1,9}))?"
    r"(?P<zone>Z|[+-][0-9]{2}:[0-9]{2})"
)
_CONTROL_PATTERN = re.compile(r"[\x00-\x1f\x7f]")
_CONTROL_NAMES = {"\n": "\\n", "\r": "\\r", "\t": "\\t"}


class InputError(Exception):
    """A user-facing input problem; str(exc) is the diagnostic text."""


def parse_ts(text: object) -> datetime.datetime:
    """Parse an ISO-8601 timestamp with a zone into a UTC datetime."""
    if not isinstance(text, str):
        raise ValueError("timestamp must be a string")
    match = _TS_PATTERN.fullmatch(text)
    if match is None:
        raise ValueError("timestamp is not ISO-8601 with a time zone")
    zone = match.group("zone")
    if zone == "Z":
        offset = datetime.timedelta(0)
    else:
        hours = int(zone[1:3])
        minutes = int(zone[4:6])
        if hours > 23 or minutes > 59:
            raise ValueError("timestamp zone offset out of range")
        offset = datetime.timedelta(hours=hours, minutes=minutes)
        if zone[0] == "-":
            offset = -offset
    frac = match.group("frac") or ""
    micro = int(frac[:6].ljust(6, "0"))
    try:
        local = datetime.datetime(
            int(match.group("year")),
            int(match.group("month")),
            int(match.group("day")),
            int(match.group("hour")),
            int(match.group("minute")),
            int(match.group("second")),
            micro,
            tzinfo=datetime.timezone(offset),
        )
    except ValueError as exc:
        raise ValueError(f"timestamp out of range: {exc}") from None
    try:
        return local.astimezone(datetime.timezone.utc)
    except OverflowError:
        raise ValueError("timestamp out of range in UTC") from None


def make_event_id(
    harness: str,
    session_id: str,
    ts: str,
    kind: str,
    source: str,
    detail: str,
    line_index: int,
) -> str:
    """Return a deterministic 16-character lowercase hex event id."""
    payload = json.dumps(
        [harness, session_id, ts, kind, source, detail, line_index],
        ensure_ascii=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("ascii")).hexdigest()[:16]


def _problem(field: str, value: object) -> str:
    try:
        shown = repr(value)
    except RecursionError:
        shown = f"<{type(value).__name__}>"
    return f"{field}: bad value {shown}"


def _is_nonempty_str(value: object) -> bool:
    return isinstance(value, str) and value != ""


def _is_int_at_least(value: object, minimum: int) -> bool:
    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and value >= minimum
    )


def _is_count(value: object) -> bool:
    return _is_int_at_least(value, 0)


def _is_positive_int(value: object) -> bool:
    return _is_int_at_least(value, 1)


def _is_str(value: object) -> bool:
    return isinstance(value, str)


def _is_bool(value: object) -> bool:
    return isinstance(value, bool)


def _is_number(value: object) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and (isinstance(value, int) or math.isfinite(value))
        and value >= 0
    )


def _is_ts(value: object) -> bool:
    try:
        parse_ts(value)
    except ValueError:
        return False
    return True


def _header_problems(
    obj: dict, string_fields: tuple[str, ...]
) -> list[str]:
    """Check schema_version, then each named field as a non-empty string."""
    problems: list[str] = []
    if obj.get("schema_version") != SCHEMA_VERSION:
        problems.append(_problem("schema_version", obj.get("schema_version")))
    for field in string_fields:
        if not _is_nonempty_str(obj.get(field)):
            problems.append(_problem(field, obj.get(field)))
    return problems


_OPTIONAL_EVENT_FIELDS: tuple[tuple[str, Callable[[object], bool]], ...] = (
    ("duration_ms", _is_number),
    ("tokens_in", _is_count),
    ("tokens_out", _is_count),
    ("model_tier", _is_str),
    ("skill", _is_str),
    ("review_round", _is_positive_int),
    ("review_passed", _is_bool),
)


def validate_event(obj: object) -> list[str]:
    """Return the problems with an event object; an empty list is valid."""
    if not isinstance(obj, dict):
        return ["event is not an object"]
    problems = _header_problems(obj, ("event_id", "session_id", "source"))
    if not _is_ts(obj.get("ts")):
        problems.append(_problem("ts", obj.get("ts")))
    if obj.get("harness") not in HARNESSES:
        problems.append(_problem("harness", obj.get("harness")))
    if obj.get("kind") not in EVENT_KINDS:
        problems.append(_problem("kind", obj.get("kind")))
    if not isinstance(obj.get("detail"), str):
        problems.append(_problem("detail", obj.get("detail")))
    for field, predicate in _OPTIONAL_EVENT_FIELDS:
        value = obj.get(field)
        if value is not None and not predicate(value):
            problems.append(_problem(field, value))
    return problems


def validate_claim(obj: object) -> list[str]:
    """Return the problems with a claim object; an empty list is valid."""
    if not isinstance(obj, dict):
        return ["claim is not an object"]
    problems = _header_problems(
        obj, ("claim_id", "session_id", "skill", "summary")
    )
    if obj.get("polarity") not in POLARITIES:
        problems.append(_problem("polarity", obj.get("polarity")))
    if obj.get("restriction_level") not in RESTRICTIONS:
        problems.append(
            _problem("restriction_level", obj.get("restriction_level"))
        )
    if obj.get("friction_kind") not in FRICTION_KINDS:
        problems.append(_problem("friction_kind", obj.get("friction_kind")))
    evidence = obj.get("evidence_ids")
    if not isinstance(evidence, list):
        problems.append(_problem("evidence_ids", evidence))
    else:
        for item in evidence:
            if not _is_nonempty_str(item):
                problems.append(_problem("evidence_ids", item))
    change = obj.get("suggested_change")
    if change is not None and not isinstance(change, str):
        problems.append(_problem("suggested_change", change))
    return problems


def _reject_constant(value: str) -> object:
    raise ValueError(f"invalid JSON constant: {value}")


def read_jsonl(
    path: str, validator: Callable[[dict], list[str]]
) -> list[tuple[int, dict]]:
    """Read a JSONL file into (physical line number, object) pairs."""
    try:
        with open(path, "rb") as handle:
            data = handle.read()
    except OSError:
        raise InputError(f"{path}: cannot read file") from None
    if data.startswith(_BOM):
        data = data[len(_BOM):]
    rows: list[tuple[int, dict]] = []
    for line_no, raw in enumerate(data.split(b"\n"), start=1):
        if raw.endswith(b"\r"):
            raw = raw[:-1]
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            raise InputError(f"{path}:{line_no}: not valid UTF-8") from None
        if not text.strip():
            continue
        try:
            obj = json.loads(text, parse_constant=_reject_constant)
        except (ValueError, RecursionError):
            raise InputError(f"{path}:{line_no}: malformed JSON") from None
        if not isinstance(obj, dict):
            raise InputError(f"{path}:{line_no}: not a JSON object")
        problems = validator(obj)
        if problems:
            raise InputError(f"{path}:{line_no}: {problems[0]}")
        rows.append((line_no, obj))
    return rows


def error_text(message: str) -> str:
    """Return the message with non-ASCII and control characters escaped."""
    ascii_text = str(message).encode("ascii", "backslashreplace").decode(
        "ascii"
    )
    return _CONTROL_PATTERN.sub(_escape_control, ascii_text)


def _escape_control(match: re.Match[str]) -> str:
    char = match.group(0)
    return _CONTROL_NAMES.get(char) or f"\\x{ord(char):02x}"
