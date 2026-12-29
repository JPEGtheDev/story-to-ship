"""Extract redacted pure-ASCII Markdown transcripts from OpenCode and canonical traces."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .adapters import (
    _extract_opencode_tool_input,
    _normalize_opencode_tool,
    _record_opencode_error_line,
)
from .contracts import CanonicalTrace, is_trace_error
from .redact import REDACTED, RedactingStream, install_excepthook, redact_text

_BOUNDARY_LEFT = r"(?<![A-Za-z0-9._-])"
_BOUNDARY_RIGHT = r"(?![A-Za-z0-9._-])"
_OS_USER_HOME_RE = re.compile(
    f"{_BOUNDARY_LEFT}/(?:home|Users)/[A-Za-z0-9._-]+{_BOUNDARY_RIGHT}"
)


@dataclass(frozen=True)
class TraceExtractionResult:
    """Result returned by trace-to-Markdown extraction routines."""

    markdown: str
    parsed_events: int
    skipped_truncated_lines: int
    tool_calls: int
    errors: int


def _add_home_candidate(candidates: set[str], raw_path: Path | str | None) -> None:
    """Add a normalized non-root path and its resolved form to candidates."""
    if raw_path is None:
        return
    text = os.fspath(raw_path)
    if not text or not text.strip():
        return
    trimmed = text.rstrip("/\\")
    if not trimmed:
        return
    candidates.add(trimmed)
    try:
        resolved = str(Path(text).resolve()).rstrip("/\\")
    except (OSError, RuntimeError):
        return
    if resolved:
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


def _redact_home_paths(text: str, home_prefixes: Sequence[str]) -> str:
    """Replace host home prefixes and generic OS user paths with REDACTED."""
    if not text:
        return text
    result = text
    for prefix in home_prefixes:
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
    """Append a labeled payload block if value is present; return whether appended."""
    if value is None or value == "":
        return False
    lines.extend(["", f"{label}:\n{_format_payload(value)}"])
    return True


def _render_tool_use_section(
    index: int,
    event: Mapping[str, Any],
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
        raw_input = _extract_opencode_tool_input(state)
        if not raw_input and isinstance(event.get("input"), dict):
            raw_input = dict(event["input"])
        invocation = _normalize_opencode_tool(raw_tool, raw_input)
        tool_delta = 1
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
        _append_labeled_payload(lines, "Output", state.get("output"))
        if _append_labeled_payload(lines, "Error", state.get("error")):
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
) -> tuple[list[str], int, int]:
    """Render a single parsed OpenCode dict event into Markdown lines."""
    event_type = event.get("type")
    if event_type == "tool_use":
        return _render_tool_use_section(index, event)
    if event_type == "user":
        return _format_event_block(index, "User", _extract_user_content(event))
    if event_type == "tool_result":
        return _format_event_block(
            index, "Tool Result", _extract_tool_result_content(event)
        )
    if event_type == "text":
        return _format_event_block(
            index, "Assistant Text", _extract_text_content(event)
        )
    if event_type == "error":
        return _format_event_block(
            index, "Error", _extract_error_content(event), error_delta=1
        )

    label = str(event_type) if event_type else "event"
    return _format_event_block(index, label, json.dumps(event, ensure_ascii=False))


def render_opencode_jsonl_to_markdown(
    raw_jsonl: str,
    *,
    source_name: str = "session.jsonl",
    host_home: Path | str | None = None,
    env: Mapping[str, str] | None = None,
) -> TraceExtractionResult:
    """Render raw OpenCode JSONL trace lines into redacted pure-ASCII Markdown."""
    parsed_events = 0
    skipped_truncated_lines = 0
    tool_calls = 0
    errors = 0
    event_sections: list[str] = []

    for raw_line in raw_jsonl.splitlines():
        stripped = raw_line.strip()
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

        parsed_events += 1
        section_lines, tool_delta, error_delta = _render_event_section(
            parsed_events, parsed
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
        "",
    ]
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
    errors = 1 if (is_trace_error(trace) or trace.http_error is not None) else 0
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
        lines.append(f"- HTTP error: {json.dumps(trace.http_error, ensure_ascii=False)}")

    lines.extend(["", "## Tool Invocations", ""])
    if trace.tool_invocations:
        for idx, invocation in enumerate(trace.tool_invocations, start=1):
            serialized_input = json.dumps(invocation.input, ensure_ascii=False)
            lines.append(f"{idx}. {invocation.tool}: {serialized_input}")
    else:
        lines.append("None")

    lines.extend(["", "## Assistant Final Message", "", trace.assistant_final_message or ""])
    lines.extend(["", "## Full Trace Text", "", trace.full_trace_text or "", ""])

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
    """Construct the CLI argument parser for trace extraction."""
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
