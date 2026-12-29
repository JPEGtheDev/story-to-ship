"""Extract redacted American Standard Code for Information Interchange (ASCII) Markdown transcripts from OpenCode and canonical traces."""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .adapters import (
    _event_http_status,
    _extract_opencode_tool_input,
    _first_text,
    _http_error_text,
    _normalize_opencode_tool,
    _record_opencode_error_line,
    is_http_status,
)
from .contracts import CanonicalTrace, is_trace_error
from .redact import REDACTED, RedactingStream, install_excepthook, redact_data, redact_text

_BOUNDARY_LEFT = r"(?<![A-Za-z0-9._-])"
_BOUNDARY_RIGHT = r"(?![A-Za-z0-9._-])"
_DRIVE_ROOT_RE = re.compile(r"^[A-Za-z]:$")
_OS_USER_HOME_RE = re.compile(
    f"{_BOUNDARY_LEFT}(?:/|\\\\/)(?:home|Users)(?:/|\\\\/)[A-Za-z0-9._-]+{_BOUNDARY_RIGHT}"
)


@dataclass(frozen=True)
class TraceExtractionResult:
    """Result returned by trace-to-Markdown extraction routines."""

    markdown: str
    parsed_events: int
    skipped_truncated_lines: int
    tool_calls: int
    errors: int


def _is_invalid_home_candidate(trimmed: str) -> bool:
    """Return True for empty, relative-dot, or drive-root home candidates."""
    return not trimmed or trimmed in (".", "..") or bool(_DRIVE_ROOT_RE.fullmatch(trimmed))


def _add_home_candidate(candidates: set[str], raw_path: Path | str | None) -> None:
    """Add a normalized non-root path and its resolved form to candidates."""
    if raw_path is None:
        return
    text = os.fspath(raw_path)
    if not text or not text.strip():
        return
    trimmed = text.rstrip("/\\")
    if _is_invalid_home_candidate(trimmed):
        return
    candidates.add(trimmed)
    try:
        resolved = str(Path(text).resolve()).rstrip("/\\")
    except (OSError, RuntimeError):
        return
    if not _is_invalid_home_candidate(resolved):
        candidates.add(resolved)


def _collect_home_prefixes(
    host_home: Path | str | None,
    env: Mapping[str, str] | None,
) -> tuple[str, ...]:
    """Collect unique non-root host home prefixes ordered longest-first."""
    candidates: set[str] = set()
    _add_home_candidate(candidates, host_home)
    env_map = os.environ if env is None else env
    _add_home_candidate(candidates, env_map.get("HOME"))
    try:
        _add_home_candidate(candidates, Path.home())
    except RuntimeError:
        pass
    return tuple(sorted(candidates, key=len, reverse=True))


def _expand_home_variants(home_prefixes: Sequence[str]) -> tuple[str, ...]:
    """Expand host home prefixes with JavaScript Object Notation (JSON)-escaped slash forms, longest-first."""
    variants: set[str] = set()
    for prefix in home_prefixes:
        if not prefix:
            continue
        variants.add(prefix)
        if "/" in prefix:
            variants.add(prefix.replace("/", "\\/"))
        if "\\" in prefix:
            variants.add(prefix.replace("\\", "\\\\"))
            forward = prefix.replace("\\", "/")
            variants.add(forward)
            variants.add(forward.replace("/", "\\/"))
    return tuple(sorted(variants, key=len, reverse=True))


def _redact_home_paths(text: str, home_prefixes: Sequence[str]) -> str:
    """Replace host home prefixes and generic Operating System (OS) user paths with REDACTED."""
    if not text:
        return text
    result = text
    for prefix in _expand_home_variants(home_prefixes):
        pattern = re.compile(_BOUNDARY_LEFT + re.escape(prefix) + _BOUNDARY_RIGHT)
        result = pattern.sub(REDACTED, result)
    return _OS_USER_HOME_RE.sub(REDACTED, result)


def _sanitize_text(
    text: str,
    *,
    host_home: Path | str | None = None,
    env: Mapping[str, str] | None = None,
) -> str:
    """Redact secrets and host home paths before converting text to pure ASCII."""
    redacted = redact_text(text, env=env)
    redacted = _redact_home_paths(redacted, _collect_home_prefixes(host_home, env))
    return redacted.encode("ascii", "replace").decode("ascii")


def _format_payload(value: Any) -> str:
    """Format an arbitrary event payload field into display text."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, indent=2)
    return str(value)


def _first_present(mapping: Mapping[str, Any], keys: Sequence[str]) -> Any:
    """Return the first value for keys that is neither None nor empty string."""
    for key in keys:
        value = mapping.get(key)
        if value is not None and value != "":
            return value
    return None


def _format_user_content_item(item: Any) -> str | None:
    """Format one item from a list-valued OpenCode user message content."""
    if isinstance(item, str):
        return item or None
    if not isinstance(item, Mapping):
        return None
    text = item.get("text") if isinstance(item.get("text"), str) else item.get("content")
    if text is None or text == "":
        return None
    return _format_payload(text)


def _extract_user_content(event: Mapping[str, Any]) -> str:
    """Extract readable user message content from an OpenCode user event."""
    message = event.get("message")
    raw_content = message.get("content") if isinstance(message, Mapping) else None
    if raw_content is None:
        raw_content = event.get("content")
    if not isinstance(raw_content, list):
        return _format_payload(raw_content)

    parts: list[str] = []
    for item in raw_content:
        formatted = _format_user_content_item(item)
        if formatted is not None:
            parts.append(formatted)
    return "\n".join(parts) if parts else _format_payload(raw_content)


def _extract_tool_result_content(event: Mapping[str, Any]) -> str:
    """Extract content or output from an OpenCode tool_result event."""
    direct = _first_present(event, ("content", "output"))
    if direct is not None:
        return _format_payload(direct)
    part = event.get("part")
    if not isinstance(part, Mapping):
        return ""
    part_value = _first_present(part, ("content", "output"))
    if part_value is not None:
        return _format_payload(part_value)
    state = part.get("state")
    if isinstance(state, Mapping):
        state_output = _first_present(state, ("output",))
        if state_output is not None:
            return _format_payload(state_output)
    return ""


def _extract_text_content(event: Mapping[str, Any]) -> str:
    """Extract assistant text content from an OpenCode text event."""
    part = event.get("part")
    text = part.get("text") if isinstance(part, Mapping) else None
    if isinstance(text, str):
        return text
    raw_text = event.get("text")
    return raw_text if isinstance(raw_text, str) else ""


def _extract_error_content(event: dict[str, Any]) -> str:
    """Extract formatted error text from an OpenCode error event."""
    error_lines: list[str] = []
    _record_opencode_error_line(event, error_lines)
    return "\n".join(error_lines) if error_lines else "Unknown error"


def _append_labeled_payload(lines: list[str], label: str, value: Any) -> bool:
    """Append a labeled payload block if value is truthy; return whether appended."""
    if not value:
        return False
    lines.extend(["", f"{label}:\n{_format_payload(value)}"])
    return True


def _extract_event_http_status(event: Mapping[str, Any]) -> int | None:
    """Return a structured Hypertext Transfer Protocol (HTTP) error status >= 400, or None."""
    status = _event_http_status(dict(event))
    if status is not None:
        return status
    if event.get("type") != "error" and event.get("event") != "error":
        return None
    data = event.get("data")
    candidates = [
        event.get("status_code"),
        event.get("statusCode"),
        event.get("status"),
        data.get("statusCode") if isinstance(data, Mapping) else None,
    ]
    return next((value for value in candidates if is_http_status(value)), None)


def _extract_opencode_http_error(
    event: Mapping[str, Any],
    *,
    env: Mapping[str, str] | None = None,
) -> dict[str, Any] | None:
    """Return a sanitized HTTP error dict for an OpenCode stream event, or None."""
    status = _extract_event_http_status(event)
    if status is None:
        return None
    raw_error = event.get("error")
    error = raw_error if isinstance(raw_error, Mapping) else {}
    nested_data = error.get("data") if isinstance(error.get("data"), Mapping) else {}
    event_data = event.get("data") if isinstance(event.get("data"), Mapping) else {}
    raw_type = _first_text(
        error.get("type"),
        error.get("name"),
        event.get("error"),
        event.get("subtype"),
    )
    raw_message = _first_text(
        error.get("message"),
        nested_data.get("message"),
        event_data.get("message"),
        event.get("message"),
        event.get("result"),
    )
    return {
        "status_code": status,
        "error_type": _http_error_text(redact_text(raw_type, env=env)),
        "message": _http_error_text(redact_text(raw_message, env=env)),
    }


def _sanitize_http_error(
    http_error: Mapping[str, Any],
    *,
    env: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Sanitize a canonical HTTP error mapping keeping only status, type, and message."""
    redacted = redact_data({"http_error": dict(http_error)}, env=env)["http_error"]
    if not isinstance(redacted, dict):
        return {}
    sanitized: dict[str, Any] = {}
    for key in ("status_code", "error_type", "message"):
        if key not in redacted:
            continue
        val = redacted[key]
        if key in ("error_type", "message") and isinstance(val, str):
            val = _http_error_text(redact_text(val, env=env))
        sanitized[key] = val
    return sanitized


def _has_nonempty_value(value: Any) -> bool:
    """Return True when value is truthy and not a whitespace-only string."""
    return bool(value) and (not isinstance(value, str) or bool(value.strip()))


def _withhold_text(text: str) -> str:
    """Return REDACTED for non-blank text and preserve blank text as empty."""
    return REDACTED if text.strip() else text


def _render_tool_use_section(
    index: int,
    event: Mapping[str, Any],
    *,
    withhold_body: bool = False,
) -> tuple[list[str], int, int]:
    """Render an OpenCode tool_use event and return (lines, tool_delta, error_delta)."""
    part = event.get("part")
    if isinstance(part, Mapping):
        raw_tool = part.get("tool")
        state = part.get("state")
    else:
        raw_tool = event.get("tool") or event.get("name")
        state = event.get("state")

    tool_delta = 0
    error_delta = 0
    if isinstance(raw_tool, str) and raw_tool:
        tool_delta = 1
        if withhold_body:
            tool_name = _normalize_opencode_tool(raw_tool, {}).tool
            input_json = "{}"
        else:
            raw_input = _extract_opencode_tool_input(state)
            if not raw_input and isinstance(event.get("input"), dict):
                raw_input = dict(event["input"])
            invocation = _normalize_opencode_tool(raw_tool, raw_input)
            tool_name = invocation.tool
            input_json = json.dumps(invocation.input, ensure_ascii=False)
    else:
        tool_name = "unknown"
        input_json = "{}"

    lines = [
        f"### Event {index}: Tool Use ({tool_name})",
        "",
        f"Input: {input_json}",
    ]
    if isinstance(state, Mapping):
        output_val = state.get("output")
        error_val = state.get("error")
        if withhold_body:
            if _has_nonempty_value(output_val):
                _append_labeled_payload(lines, "Output", REDACTED)
            if _has_nonempty_value(error_val) and _append_labeled_payload(
                lines, "Error", REDACTED
            ):
                error_delta = 1
        else:
            _append_labeled_payload(lines, "Output", output_val)
            if _has_nonempty_value(error_val) and _append_labeled_payload(
                lines, "Error", error_val
            ):
                error_delta = 1
    lines.append("")
    return lines, tool_delta, error_delta


def _format_event_block(
    index: int,
    heading: str,
    body: str,
    *,
    error_delta: int = 0,
) -> tuple[list[str], int, int]:
    """Format a non-tool event section tuple (lines, tool_delta, error_delta)."""
    return [f"### Event {index}: {heading}", "", body, ""], 0, error_delta


def _render_event_section(
    index: int,
    event: dict[str, Any],
    *,
    withhold_body: bool = False,
    env: Mapping[str, str] | None = None,
) -> tuple[list[str], int, int]:
    """Render a single parsed OpenCode dict event into Markdown lines."""
    event_type = event.get("type")
    if event_type == "tool_use":
        return _render_tool_use_section(index, event, withhold_body=withhold_body)
    if event_type == "user":
        body = _extract_user_content(event)
        return _format_event_block(
            index, "User", _withhold_text(body) if withhold_body else body
        )
    if event_type == "tool_result":
        body = _extract_tool_result_content(event)
        return _format_event_block(
            index, "Tool Result", _withhold_text(body) if withhold_body else body
        )
    if event_type == "text":
        body = _extract_text_content(event)
        return _format_event_block(
            index, "Assistant Text", _withhold_text(body) if withhold_body else body
        )
    if event_type == "error" or event.get("event") == "error":
        if withhold_body:
            http_error = _extract_opencode_http_error(event, env=env)
            body = (
                json.dumps(http_error, ensure_ascii=False)
                if http_error is not None
                else _withhold_text(_extract_error_content(event))
            )
        else:
            body = _extract_error_content(event)
        return _format_event_block(index, "Error", body, error_delta=1)

    label = str(event_type) if event_type else "event"
    body = REDACTED if withhold_body else json.dumps(event, ensure_ascii=False)
    return _format_event_block(index, label, body)


def render_opencode_jsonl_to_markdown(
    raw_jsonl: str,
    *,
    source_name: str = "session.jsonl",
    host_home: Path | str | None = None,
    env: Mapping[str, str] | None = None,
) -> TraceExtractionResult:
    """Render raw OpenCode JSON Lines (JSONL) trace lines into redacted pure-ASCII Markdown."""
    parsed_events = 0
    skipped_truncated_lines = 0
    tool_calls = 0
    errors = 0
    parsed_dicts: list[dict[str, Any]] = []
    stream_http_error: dict[str, Any] | None = None

    for raw_line in raw_jsonl.split("\n"):
        stripped = raw_line.rstrip("\r").strip()
        if not stripped:
            continue
        try:
            parsed = json.loads(stripped)
        except ValueError:
            skipped_truncated_lines += 1
            continue
        if not isinstance(parsed, dict):
            skipped_truncated_lines += 1
            continue

        parsed_dicts.append(parsed)
        if stream_http_error is None:
            stream_http_error = _extract_opencode_http_error(parsed, env=env)

    withhold_body = stream_http_error is not None
    event_sections: list[str] = []
    for parsed in parsed_dicts:
        parsed_events += 1
        section_lines, tool_delta, error_delta = _render_event_section(
            parsed_events,
            parsed,
            withhold_body=withhold_body,
            env=env,
        )
        tool_calls += tool_delta
        errors += error_delta
        event_sections.extend(section_lines)

    lines = [
        "# OpenCode Session Trace",
        "",
        f"- Source: {source_name}",
        f"- Events: {parsed_events}",
        f"- Tool calls: {tool_calls}",
        f"- Errors: {errors}",
        f"- Skipped truncated lines: {skipped_truncated_lines}",
    ]
    if stream_http_error is not None:
        lines.append(f"- HTTP error: {json.dumps(stream_http_error, ensure_ascii=False)}")
    lines.append("")
    if event_sections:
        lines.extend(["## Events", ""])
        lines.extend(event_sections)

    markdown = _sanitize_text("\n".join(lines), host_home=host_home, env=env)
    return TraceExtractionResult(
        markdown=markdown,
        parsed_events=parsed_events,
        skipped_truncated_lines=skipped_truncated_lines,
        tool_calls=tool_calls,
        errors=errors,
    )


def render_canonical_trace_to_markdown(
    trace: CanonicalTrace,
    *,
    host_home: Path | str | None = None,
    env: Mapping[str, str] | None = None,
) -> TraceExtractionResult:
    """Render a CanonicalTrace into redacted pure-ASCII Markdown."""
    tool_calls = len(trace.tool_invocations)
    has_http_error = trace.http_error is not None
    errors = 1 if (is_trace_error(trace) or has_http_error) else 0
    parsed_events = tool_calls + (1 if trace.assistant_final_message else 0)

    lines = [
        f"# Canonical Trace: {trace.case_id}",
        "",
        f"- Case ID: {trace.case_id}",
        f"- Harness: {trace.harness}",
        f"- Arm: {trace.arm}",
        f"- Exit status: {trace.exit_status}",
        f"- Tool calls: {tool_calls}",
        f"- Errors: {errors}",
    ]
    if trace.timed_out:
        lines.append("- Timed out: true")
    if trace.rate_limited:
        lines.append("- Rate limited: true")
    if trace.http_error is not None:
        sanitized_http_error = _sanitize_http_error(trace.http_error, env=env)
        lines.append(f"- HTTP error: {json.dumps(sanitized_http_error, ensure_ascii=False)}")

    lines.extend(["", "## Tool Invocations", ""])
    if trace.tool_invocations:
        for idx, invocation in enumerate(trace.tool_invocations, start=1):
            serialized_input = (
                "{}" if has_http_error else json.dumps(invocation.input, ensure_ascii=False)
            )
            lines.append(f"{idx}. {invocation.tool}: {serialized_input}")
    else:
        lines.append("None")

    final_message = trace.assistant_final_message or ""
    full_trace = trace.full_trace_text or ""
    if has_http_error:
        final_message = _withhold_text(final_message)
        full_trace = _withhold_text(full_trace)

    lines.extend(["", "## Assistant Final Message", "", final_message])
    lines.extend(["", "## Full Trace Text", "", full_trace, ""])

    markdown = _sanitize_text("\n".join(lines), host_home=host_home, env=env)
    return TraceExtractionResult(
        markdown=markdown,
        parsed_events=parsed_events,
        skipped_truncated_lines=0,
        tool_calls=tool_calls,
        errors=errors,
    )


def extract_trace_markdown(
    jsonl_path: Path,
    *,
    output_path: Path | None = None,
    host_home: Path | str | None = None,
    env: Mapping[str, str] | None = None,
) -> TraceExtractionResult:
    """Extract an OpenCode JSONL trace file into redacted pure-ASCII Markdown."""
    source_path = Path(jsonl_path)
    raw_jsonl = source_path.read_bytes().decode("utf-8", errors="replace")
    result = render_opencode_jsonl_to_markdown(
        raw_jsonl,
        source_name=source_path.name,
        host_home=host_home,
        env=env,
    )
    if output_path is not None:
        dest_path = Path(output_path)
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        dest_path.write_text(result.markdown, encoding="utf-8")
    return result


def _build_arg_parser() -> argparse.ArgumentParser:
    """Construct the Command-Line Interface (CLI) argument parser for trace extraction."""
    parser = argparse.ArgumentParser(
        description="Extract redacted pure-ASCII Markdown from an OpenCode JSONL trace."
    )
    parser.add_argument("input", help="Path to the input OpenCode JSONL trace file.")
    parser.add_argument(
        "-o",
        "--output",
        default=None,
        help="Optional output Markdown file path; writes to stdout when omitted.",
    )
    parser.add_argument(
        "--host-home",
        default=None,
        help="Optional host home directory prefix to redact from output.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point for trace extraction."""
    out = RedactingStream(sys.stdout) if sys.stdout is not None else sys.stdout
    err = RedactingStream(sys.stderr) if sys.stderr is not None else sys.stderr
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        args = _build_arg_parser().parse_args(argv)
    input_path = Path(args.input)
    output_path = Path(args.output) if args.output is not None else None
    host_home = args.host_home

    try:
        result = extract_trace_markdown(
            input_path,
            output_path=output_path,
            host_home=host_home,
        )
    except OSError as exc:
        err_stream = RedactingStream(sys.stderr)
        err_msg = _sanitize_text(
            f"error: failed to process trace {input_path}: {exc}\n",
            host_home=host_home,
        )
        err_stream.write(err_msg)
        return 2

    if output_path is not None:
        summary = _sanitize_text(
            f"Wrote {output_path} (events={result.parsed_events}, "
            f"tool_calls={result.tool_calls}, errors={result.errors}, "
            f"skipped_truncated_lines={result.skipped_truncated_lines})\n",
            host_home=host_home,
        )
        sys.stdout.write(summary)
    else:
        sys.stdout.write(result.markdown)
        if result.markdown and not result.markdown.endswith("\n"):
            sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    install_excepthook()
    raise SystemExit(main())
