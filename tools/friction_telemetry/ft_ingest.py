"""The ingest subcommand (stdlib only): three sources of logs to events.

The claude source reads the session-events converter output. That output
cannot supply gate decisions or session start and end (session_start and
session_end), so the claude source never writes those kinds. Its quota
signal comes only from quota.exhausted records (rate_limit API errors).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Callable

from ft_schema import (
    SCHEMA_VERSION,
    InputError,
    error_text,
    make_event_id,
    parse_ts,
    validate_event,
)

PROG = "friction-telemetry"
SOURCES = ("opencode", "agy", "claude")
_BOM = b"\xef\xbb\xbf"
_DETAIL_MAX = 200
_OPENCODE_HARNESS = "opencode"
_OPENCODE_SOURCE = "opencode-plugin"
_CLAUDE_HARNESS = "claude"
_CLAUDE_SOURCE = "session-events"
_CLAUDE_SILENT = frozenset(
    (
        "user.message",
        "assistant.message",
        "subagent.started",
        "subagent.completed",
    )
)
_UNMAPPED_EVENTS = frozenset(
    (
        "compaction_deduped",
        "compaction_skipped_subagent",
        "prompt_skipped_subagent",
        "tool_after_skipped_subagent",
        "setup",
        "idle",
        "shutdown",
        "compaction",
        "provider_retry",
        "usage_limit",
    )
)

# A mapper returns (kind, source, detail), or None when the record
# records no event.
Mapping = tuple[str, str, str]


class _Skip(Exception):
    """A line that is skipped with a warning; str(exc) is the reason."""


def add_parser(subparsers) -> argparse.ArgumentParser:
    sub = subparsers.add_parser(
        "ingest", help="convert opencode, agy or claude logs to events"
    )
    sub.add_argument("--source", required=True, choices=SOURCES)
    sub.add_argument("--input", required=True)
    sub.add_argument("--out", default=None)
    sub.add_argument("--session-id", default=None)
    return sub


def canonical(obj: dict) -> str:
    return json.dumps(
        obj,
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
        allow_nan=False,
    )


def _str_or_unknown(value: object) -> str:
    return value if isinstance(value, str) else "unknown"


def _non_empty_str(value: object) -> str | None:
    return value if isinstance(value, str) and value != "" else None


def _labelled(label: str, value: str | None) -> str:
    """Return the label, followed by ': value' when a value is present."""
    if value is None:
        return label
    return f"{label}: {value}"


def _is_int_zero(value: object) -> bool:
    return (
        isinstance(value, int) and not isinstance(value, bool) and value == 0
    )


def _map_session_start(obj: dict) -> Mapping:
    source = obj.get("source")
    if source == "compact":
        return "compaction", _OPENCODE_SOURCE, "session_start source=compact"
    detail = f"session_start source={_str_or_unknown(source)}"
    return "session_start", _OPENCODE_SOURCE, detail


def _map_tool_denied(obj: dict) -> Mapping:
    source = _non_empty_str(obj.get("hook")) or _OPENCODE_SOURCE
    detail = f"denied tool {_str_or_unknown(obj.get('tool'))}"
    return "gate_denied", source, detail


def _map_tool_after_skill(obj: dict) -> Mapping:
    detail = f"skill loaded: {_str_or_unknown(obj.get('skill'))}"
    return "skill_load", _OPENCODE_SOURCE, detail


def _map_prompt(obj: dict) -> Mapping | None:
    if not _is_int_zero(obj.get("gateCount")):
        return None
    detail = "prompt allowed with no pending gates"
    return "gate_allowed", _OPENCODE_SOURCE, detail


def _map_session_deleted(obj: dict) -> Mapping:
    return "session_end", _OPENCODE_SOURCE, "session deleted"


def _map_tool_error(obj: dict) -> Mapping:
    tool = _non_empty_str(obj.get("tool"))
    return "tool_error", _OPENCODE_SOURCE, _labelled("tool error", tool)


_OPENCODE_MAPPERS: dict[str, Callable[[dict], Mapping | None]] = {
    "tool_error": _map_tool_error,
    "session_start": _map_session_start,
    "tool_denied": _map_tool_denied,
    "tool_after_skill": _map_tool_after_skill,
    "prompt": _map_prompt,
    "session_deleted": _map_session_deleted,
}


def _make_event(
    harness: str,
    session: str,
    ts: str,
    mapping: Mapping,
    line_no: int,
) -> dict:
    kind, source, raw_detail = mapping
    detail = error_text(raw_detail)[:_DETAIL_MAX]
    return {
        "event_id": make_event_id(
            harness, session, ts, kind, source, detail, line_no
        ),
        "harness": harness,
        "kind": kind,
        "detail": detail,
        "session_id": session,
        "source": source,
        "ts": ts,
        "schema_version": SCHEMA_VERSION,
    }


def _checked_ts(obj: dict) -> str:
    ts = obj.get("ts")
    try:
        parse_ts(ts)
    except ValueError:
        raise _Skip("invalid timestamp") from None
    return ts


def _convert_opencode(obj: dict, line_no: int) -> dict | None:
    name = obj.get("event")
    if not isinstance(name, str):
        raise _Skip("missing event name")
    if name in _UNMAPPED_EVENTS:
        return None
    mapper = _OPENCODE_MAPPERS.get(name)
    if mapper is None:
        raise _Skip(f"unrecognized event {name}")
    session = obj.get("sessionID")
    if not isinstance(session, str) or session == "":
        raise _Skip("missing session id")
    ts = _checked_ts(obj)
    mapping = mapper(obj)
    if mapping is None:
        return None
    return _make_event(_OPENCODE_HARNESS, session, ts, mapping, line_no)


def _convert_agy(obj: dict) -> dict:
    problems = validate_event(obj)
    if problems:
        raise _Skip(problems[0])
    if obj["harness"] != "agy":
        raise _Skip("harness is not agy")
    return obj


def _claude_skill(obj: dict) -> Mapping:
    skill = _non_empty_str(obj.get("skill"))
    if skill is None:
        raise _Skip("missing skill name")
    return "skill_load", _CLAUDE_SOURCE, f"skill loaded: {skill}"


def _claude_compacted(obj: dict) -> Mapping:
    trigger = _non_empty_str(obj.get("trigger"))
    detail = _labelled("context compacted", trigger)
    return "compaction", _CLAUDE_SOURCE, detail


def _claude_tool_error(obj: dict) -> Mapping:
    tool = _non_empty_str(obj.get("tool"))
    return "tool_error", _CLAUDE_SOURCE, _labelled("tool error", tool)


def _claude_usage_limit(obj: dict) -> Mapping:
    status = obj.get("status")
    detail = "usage limit reached"
    usable_int = isinstance(status, int) and not isinstance(status, bool)
    if usable_int or (isinstance(status, str) and status):
        detail = f"usage limit reached: status {status}"
    return "quota_exhausted", _CLAUDE_SOURCE, detail


def _claude_resumed(obj: dict) -> Mapping:
    return "restart", _CLAUDE_SOURCE, "session resumed"


_CLAUDE_MAPPERS: dict[str, Callable[[dict], Mapping]] = {
    "skill.invoked": _claude_skill,
    "session.compacted": _claude_compacted,
    "tool.error": _claude_tool_error,
    "quota.exhausted": _claude_usage_limit,
    "session.resumed": _claude_resumed,
}


def _convert_claude(obj: dict, line_no: int, session: str) -> dict | None:
    name = obj.get("event")
    if not isinstance(name, str):
        raise _Skip("missing event name")
    if name in _CLAUDE_SILENT:
        return None
    mapper = _CLAUDE_MAPPERS.get(name)
    if mapper is None:
        raise _Skip(f"unrecognized event {name}")
    mapping = mapper(obj)
    ts = _checked_ts(obj)
    return _make_event(_CLAUDE_HARNESS, session, ts, mapping, line_no)


def _convert(
    source: str, obj: dict, line_no: int, session_id: str | None
) -> dict | None:
    if source == "agy":
        return _convert_agy(obj)
    if source == "claude":
        return _convert_claude(obj, line_no, session_id or "")
    return _convert_opencode(obj, line_no)


def _raw_lines(path: str) -> list[tuple[int, bytes]]:
    try:
        with open(path, "rb") as handle:
            data = handle.read()
    except OSError:
        raise InputError(f"{path}: cannot read file") from None
    if data.startswith(_BOM):
        data = data[len(_BOM):]
    lines: list[tuple[int, bytes]] = []
    for line_no, raw in enumerate(data.split(b"\n"), start=1):
        if raw.endswith(b"\r"):
            raw = raw[:-1]
        lines.append((line_no, raw))
    return lines


def _reject_constant(name: str) -> None:
    """Refuse Infinity, -Infinity and NaN, which are not strict JSON."""
    raise ValueError(name)


def _parse_line(raw: bytes) -> tuple[dict | None, str | None]:
    """Return (object, None), (None, reason), or (None, None) when blank."""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return None, "not valid UTF-8"
    if not text.strip():
        return None, None
    try:
        obj = json.loads(text, parse_constant=_reject_constant)
    except (ValueError, RecursionError):
        return None, "malformed JSON"
    if not isinstance(obj, dict):
        return None, "not a JSON object"
    return obj, None


def _warn(path: str, line_no: int, reason: str) -> None:
    sys.stderr.write(
        f"{PROG}: warning: {error_text(path)}:{line_no}: "
        f"{error_text(reason)}\n"
    )


def _emit(text: str, out_path: str | None) -> None:
    """Write ASCII text to stdout, or overwrite out_path with it."""
    if out_path is None:
        sys.stdout.write(text)
        return
    try:
        with open(out_path, "wb") as handle:
            handle.write(text.encode("ascii"))
    except OSError:
        raise InputError(f"{out_path}: cannot write file") from None


def _same_file(first: str, second: str) -> bool:
    try:
        return os.path.samefile(first, second)
    except OSError:
        return os.path.realpath(first) == os.path.realpath(second)


def run(args: argparse.Namespace) -> int:
    if args.source == "claude" and not args.session_id:
        raise InputError("--session-id is required with --source claude")
    if args.out is not None and _same_file(args.out, args.input):
        raise InputError("--out must not name the same file as --input")
    texts: list[str] = []
    for line_no, raw in _raw_lines(args.input):
        obj, reason = _parse_line(raw)
        if obj is None:
            if reason is not None:
                _warn(args.input, line_no, reason)
            continue
        try:
            event = _convert(args.source, obj, line_no, args.session_id)
            if event is None:
                continue
            if args.session_id not in (None, event["session_id"]):
                continue
            texts.append(canonical(event) + "\n")
        except _Skip as exc:
            _warn(args.input, line_no, str(exc))
        except RecursionError:
            _warn(args.input, line_no, "line is nested too deeply to write")
        except ValueError:
            _warn(args.input, line_no, "line holds a number too large to write")
    _emit("".join(texts), args.out)
    return 0
