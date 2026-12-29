"""Harness adapter interfaces, registry, and canonical trace normalizers."""

from __future__ import annotations

import difflib
import json
import os
import re
import shlex
import shutil
import subprocess
import time
from abc import ABC, abstractmethod
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from types import MappingProxyType
from typing import Any

from .contracts import (
    SCHEMA_VERSION,
    CanonicalTrace,
    CaseSpec,
    ToolInvocation,
    build_isolated_child_env,
    coerce_text,
    is_rate_limited,
    resolve_cli_binary,
)
from .process_tree import run_tree
from .redact import REDACTED, redact_text
from .scaffold import StagedWorkspace, capture_snapshot

_VALID_ARMS: tuple[str, ...] = ("with", "without")
OPENCODE_STRIP_ENV_VARS: tuple[str, ...] = (
    "OPENCODE_CONFIG",
    "OPENCODE_CONFIG_DIR",
    "OPENCODE_CONFIG_CONTENT",
)
_OPENCODE_STRIP_ENV_VARS = OPENCODE_STRIP_ENV_VARS
_SKILL_MD_PATH_RE = re.compile(r"(?:^|[/\\])skills[/\\]([^/\\]+)[/\\]SKILL\.md$")
_EDIT_KEY_ORDER: tuple[str, ...] = ("file_path", "old_string", "new_string")
_MAX_SNAPSHOT_FILE_BYTES = 262144
_SKIP_SNAPSHOT_DIRS = frozenset({".git", ".agents"})
_UNSET = object()
_AGY_TOOL_MAPPINGS: MappingProxyType[str, tuple[str, tuple[tuple[str, str], ...]]] = (
    MappingProxyType(
        {
            "run_command": ("Bash", (("command", "CommandLine"),)),
            "edit_file": (
                "Edit",
                (("file_path", "Path"), ("old_string", "Target"), ("new_string", "Replacement")),
            ),
            "write_file": ("Write", (("file_path", "Path"), ("content", "Content"))),
            "read_file": ("Read", (("file_path", "Path"),)),
            "invoke_subagent": (
                "Agent",
                (
                    ("subagent_type", "TypeName"),
                    ("description", "Role"),
                    ("prompt", "Prompt"),
                    ("model", "Model"),
                ),
            ),
        }
    )
)
_AGY_SUBAGENT_FIELD_MAP: tuple[tuple[str, str], ...] = (
    ("subagent_type", "type_name"),
    ("description", "role"),
    ("prompt", "initial_prompt"),
    ("model", "model"),
)


class AdapterError(RuntimeError):
    """Base error raised for harness adapter failures."""


class UnsupportedAdapterError(AdapterError):
    """Raised when an unknown harness adapter name is requested."""


class MissingBinaryError(AdapterError):
    """Raised when a required harness CLI binary cannot be located."""


@dataclass(frozen=True)
class RunOptions:
    """Execution options passed to a harness adapter run."""

    repo_root: Path
    timeout_seconds: int = 300
    model: str | None = None
    binary_path: str | None = None
    opencode_config: str | None = None


class HarnessAdapter(ABC):
    """Abstract base class for eval harness execution adapters."""

    name: str

    @abstractmethod
    def check_available(self, binary_path: str | None = None) -> Path:
        """Return the resolved path to the harness CLI binary or raise."""
        raise NotImplementedError

    @abstractmethod
    def run(
        self,
        case: CaseSpec,
        staged: StagedWorkspace,
        arm: str,
        options: RunOptions,
    ) -> CanonicalTrace:
        """Execute an eval case arm in a staged workspace and return a trace."""
        raise NotImplementedError


def _validate_arm(arm: str) -> None:
    """Validate that arm is one of the supported eval arms."""
    if arm not in _VALID_ARMS:
        raise AdapterError(f"unsupported eval arm {arm!r}; expected one of {_VALID_ARMS}")


def snapshot_case_files(
    case: CaseSpec,
    workspace_dir: Path,
) -> dict[str, dict[str, str]] | None:
    """Capture workspace files referenced by file-target or llm file-focus graders if any."""
    rel_paths: list[str] = []
    for grader in case.graders:
        for ref in (grader.config.get("target"), grader.config.get("focus")):
            if isinstance(ref, dict) and ref.get("source") == "file":
                rel_path = ref.get("path")
                if isinstance(rel_path, str) and rel_path not in rel_paths:
                    rel_paths.append(rel_path)
    if not rel_paths:
        return None
    return capture_snapshot(workspace_dir, rel_paths)


def _normalize_tool_input(tool_name: str, raw_input: dict[str, Any]) -> dict[str, Any]:
    """Preserve Edit key order with file_path before old_string and new_string."""
    if tool_name != "Edit":
        return dict(raw_input)
    ordered: dict[str, Any] = {}
    for key in _EDIT_KEY_ORDER:
        if key in raw_input:
            ordered[key] = raw_input[key]
    for key, value in raw_input.items():
        if key not in ordered:
            ordered[key] = value
    return ordered


def _format_tool_use_line(
    invocation: ToolInvocation,
    *,
    parent_tool_use_id: Any = _UNSET,
) -> str:
    """Format a ToolInvocation as a compact single-line JSON tool_use record."""
    payload: dict[str, Any] = {
        "type": "tool_use",
        "name": invocation.tool,
        "input": invocation.input,
    }
    if parent_tool_use_id is not _UNSET:
        payload["parent_tool_use_id"] = parent_tool_use_id
    return json.dumps(payload, separators=(",", ":"))


def _extract_parent_tool_use_id(*containers: Mapping[str, Any]) -> Any:
    """Return parent_tool_use_id from the first container that defines it, or _UNSET."""
    for container in containers:
        if "parent_tool_use_id" in container:
            return container["parent_tool_use_id"]
    return _UNSET


def _parse_json_dict_line(line: str) -> dict[str, Any] | None:
    """Parse a JSON object line, returning None for non-JSON or non-dict lines."""
    if not line.startswith("{"):
        return None
    try:
        parsed = json.loads(line)
    except ValueError:
        return None
    return parsed if isinstance(parsed, dict) else None


def _extract_trace_line_parent_tool_use_id(line: str) -> Any:
    """Return parent_tool_use_id from a serialized JSON trace line, or _UNSET."""
    if '"parent_tool_use_id"' not in line:
        return _UNSET
    parsed = _parse_json_dict_line(line)
    if parsed is not None and "parent_tool_use_id" in parsed:
        return parsed["parent_tool_use_id"]
    return _UNSET


def _iter_ndjson_dicts(stdout_text: str) -> Iterator[dict[str, Any]]:
    """Yield parsed JSON dict events from Newline-Delimited JSON (NDJSON) stdout, skipping malformed lines."""
    for raw_line in stdout_text.splitlines():
        stripped = raw_line.strip()
        if not stripped:
            continue
        try:
            event = json.loads(stripped)
        except ValueError:
            continue
        if isinstance(event, dict):
            yield event


def _record_error_line(event: dict[str, Any], trace_lines: list[str]) -> None:
    """Append an error event's message to trace_lines if present."""
    err = event.get("error")
    if isinstance(err, dict):
        msg = err.get("message")
        if isinstance(msg, str) and msg:
            trace_lines.append(msg)


def _record_tool_invocations(
    items: Iterable[ToolInvocation],
    invocations: list[ToolInvocation],
    trace_lines: list[str],
    *,
    parent_tool_use_id: Any = _UNSET,
) -> None:
    """Append ToolInvocation items and their formatted tool_use lines."""
    for inv in items:
        invocations.append(inv)
        trace_lines.append(
            _format_tool_use_line(inv, parent_tool_use_id=parent_tool_use_id)
        )


def _build_claude_tool_invocation(name: Any, raw_input: Any) -> ToolInvocation:
    """Construct a normalized ToolInvocation from raw Claude tool_use fields."""
    tool_name = str(name) if name is not None else ""
    input_dict = dict(raw_input) if isinstance(raw_input, dict) else {}
    return ToolInvocation(
        tool=tool_name,
        input=_normalize_tool_input(tool_name, input_dict),
    )


def _iter_claude_assistant_items(event: dict[str, Any]) -> Iterator[ToolInvocation | str]:
    """Yield ToolInvocation or non-empty text items from a Claude assistant event."""
    message = event.get("message")
    if not isinstance(message, dict):
        return
    content = message.get("content")
    if not isinstance(content, list):
        return
    for block in content:
        if not isinstance(block, dict):
            continue
        block_type = block.get("type")
        if block_type == "tool_use":
            yield _build_claude_tool_invocation(block.get("name"), block.get("input"))
        elif block_type == "text":
            text = block.get("text")
            if isinstance(text, str) and text:
                yield text


def _parse_claude_stream(stdout_text: str) -> tuple[list[ToolInvocation], str, str]:
    """Parse Anthropic Claude stream-json NDJSON into canonical trace parts."""
    invocations: list[ToolInvocation] = []
    trace_lines: list[str] = []
    assistant_texts: list[str] = []
    final_result: str | None = None

    for event in _iter_ndjson_dicts(stdout_text):
        event_type = event.get("type")
        if event_type in ("user", "tool_result"):
            trace_lines.append(json.dumps(event, separators=(",", ":")))
            continue
        if event_type == "tool_use":
            inv = _build_claude_tool_invocation(event.get("name"), event.get("input"))
            _record_tool_invocations(
                (inv,),
                invocations,
                trace_lines,
                parent_tool_use_id=_extract_parent_tool_use_id(event),
            )
            continue
        if event_type == "result":
            raw_result = event.get("result")
            if isinstance(raw_result, str) and raw_result:
                final_result = raw_result
            continue
        if event_type == "error":
            _record_error_line(event, trace_lines)
            continue
        if event_type != "assistant":
            continue
        parent_id = _extract_parent_tool_use_id(event)
        for item in _iter_claude_assistant_items(event):
            if isinstance(item, ToolInvocation):
                _record_tool_invocations(
                    (item,),
                    invocations,
                    trace_lines,
                    parent_tool_use_id=parent_id,
                )
            else:
                assistant_texts.append(item)
                trace_lines.append(item)

    fallback_text = "\n".join(assistant_texts)
    final_message = final_result if final_result is not None else fallback_text
    if final_result is not None and final_result not in assistant_texts:
        trace_lines.append(final_result)
    return invocations, final_message, "\n".join(trace_lines)


def _extract_skill_name(file_path: str) -> str | None:
    """Return the skill name if file_path targets skills/<name>/SKILL.md."""
    match = _SKILL_MD_PATH_RE.search(file_path)
    return match.group(1) if match is not None else None


def _populate_edits_list(raw_edits: Any, normalized_input: dict[str, str]) -> None:
    """Populate old_string and new_string from an Antigravity Edits list when empty."""
    if not isinstance(raw_edits, list):
        return
    targets: list[str] = []
    replacements: list[str] = []
    for entry in raw_edits:
        if not isinstance(entry, dict):
            continue
        target_val = entry.get("Target")
        if target_val is not None:
            target_text = str(target_val)
            if target_text:
                targets.append(target_text)
        repl_val = entry.get("Replacement")
        if repl_val is not None:
            repl_text = str(repl_val)
            if repl_text:
                replacements.append(repl_text)
    if targets or replacements:
        normalized_input["old_string"] = "\n".join(targets)
        normalized_input["new_string"] = "\n".join(replacements)


def _map_agy_fields(
    raw: dict[str, Any],
    field_map: tuple[tuple[str, str], ...],
) -> dict[str, str]:
    """Map Antigravity fields according to field_map, coercing None to empty string."""
    return {
        dst_key: "" if (val := raw.get(src_key)) is None else str(val)
        for dst_key, src_key in field_map
    }


def _build_agy_agent_invocation(
    raw: dict[str, Any],
    field_map: tuple[tuple[str, str], ...],
) -> ToolInvocation:
    """Normalize an Antigravity subagent payload into an Agent ToolInvocation."""
    normalized = _map_agy_fields(raw, field_map)
    if not normalized.get("model", "").strip():
        normalized.pop("model", None)
    return ToolInvocation(tool="Agent", input=normalized)


def _normalize_agy_tool(raw_name: str, params: dict[str, Any]) -> tuple[ToolInvocation, ...]:
    """Normalize an Antigravity tool call into canonical ToolInvocation entries."""
    spec = _AGY_TOOL_MAPPINGS.get(raw_name)
    if spec is None:
        return (ToolInvocation(tool=raw_name, input=dict(params)),)

    canonical_tool, field_map = spec
    if canonical_tool == "Agent":
        return (_build_agy_agent_invocation(params, field_map),)

    normalized_input = _map_agy_fields(params, field_map)
    if (
        raw_name == "edit_file"
        and not normalized_input["old_string"]
        and not normalized_input["new_string"]
    ):
        _populate_edits_list(params.get("Edits"), normalized_input)

    primary = ToolInvocation(tool=canonical_tool, input=normalized_input)
    if raw_name == "read_file":
        skill_name = _extract_skill_name(normalized_input["file_path"])
        if skill_name is not None:
            return (ToolInvocation(tool="Skill", input={"skill": skill_name}), primary)
    return (primary,)


def _extract_agy_tool_call(step_update: dict[str, Any]) -> tuple[str, dict[str, Any]] | None:
    """Extract (tool_name, parameters) from an Antigravity tool step_update."""
    tool_info = step_update.get("tool_info")
    if not isinstance(tool_info, dict):
        tool_info = {}
    raw_name = step_update.get("tool_name") or tool_info.get("name") or ""
    if not isinstance(raw_name, str) or not raw_name:
        return None
    raw_params = tool_info.get("parameters")
    params = raw_params if isinstance(raw_params, dict) else {}
    return raw_name, params


def _extract_agy_result_response(event: dict[str, Any]) -> str | None:
    """Return the non-empty response string from an Antigravity result event."""
    raw_result = event.get("result")
    if not isinstance(raw_result, dict):
        return None
    response = raw_result.get("response")
    return response if isinstance(response, str) and response else None


def _agy_tool_step_key(
    event: dict[str, Any],
    step_update: dict[str, Any],
) -> tuple[Any, Any] | None:
    """Return a hashable (conversation_id, step_index) key when step_index is present."""
    step_index = step_update.get("step_index")
    if step_index is None:
        return None
    conversation_id = step_update.get("conversation_id")
    if conversation_id is None:
        conversation_id = event.get("conversation_id")
    key = (conversation_id, step_index)
    try:
        hash(key)
    except TypeError:
        return None
    return key


def _shift_seen_step_indices(
    seen_steps: dict[tuple[Any, Any], tuple[list[int], list[int]]],
    inv_insert_at: int,
    trace_insert_at: int,
    shift: int,
) -> None:
    """Shift stored step indices at or after insertion points by shift."""
    for prev_inv_indices, prev_trace_indices in seen_steps.values():
        prev_inv_indices[:] = [
            idx + shift if idx >= inv_insert_at else idx for idx in prev_inv_indices
        ]
        prev_trace_indices[:] = [
            idx + shift if idx >= trace_insert_at else idx for idx in prev_trace_indices
        ]


def _update_agy_step_entry(
    normalized: tuple[ToolInvocation, ...],
    inv_indices: list[int],
    trace_indices: list[int],
    invocations: list[ToolInvocation],
    trace_lines: list[str],
    seen_steps: dict[tuple[Any, Any], tuple[list[int], list[int]]],
    *,
    parent_tool_use_id: Any = _UNSET,
) -> None:
    """Update previously recorded invocations and trace lines in place."""
    overlap = min(len(normalized), len(inv_indices))
    fallback_parent_id = (
        _extract_trace_line_parent_tool_use_id(trace_lines[trace_indices[0]])
        if parent_tool_use_id is _UNSET and trace_indices
        else _UNSET
    )
    for i in range(overlap):
        inv = normalized[i]
        invocations[inv_indices[i]] = inv
        effective_parent_id = (
            _extract_trace_line_parent_tool_use_id(trace_lines[trace_indices[i]])
            if parent_tool_use_id is _UNSET
            else parent_tool_use_id
        )
        trace_lines[trace_indices[i]] = _format_tool_use_line(
            inv, parent_tool_use_id=effective_parent_id
        )

    if len(normalized) <= len(inv_indices):
        return

    extra = normalized[overlap:]
    inv_insert_at = inv_indices[-1] + 1
    trace_insert_at = trace_indices[-1] + 1
    _shift_seen_step_indices(seen_steps, inv_insert_at, trace_insert_at, len(extra))

    extra_parent_id = (
        fallback_parent_id if parent_tool_use_id is _UNSET else parent_tool_use_id
    )
    for offset, inv in enumerate(extra):
        inv_pos = inv_insert_at + offset
        trace_pos = trace_insert_at + offset
        invocations.insert(inv_pos, inv)
        trace_lines.insert(
            trace_pos,
            _format_tool_use_line(inv, parent_tool_use_id=extra_parent_id),
        )
        inv_indices.append(inv_pos)
        trace_indices.append(trace_pos)


def _upsert_agy_step_invocations(
    normalized: tuple[ToolInvocation, ...],
    event: dict[str, Any],
    step_update: dict[str, Any],
    invocations: list[ToolInvocation],
    trace_lines: list[str],
    seen_steps: dict[tuple[Any, Any], tuple[list[int], list[int]]],
) -> None:
    """Insert or update normalized invocations for an Antigravity step_update."""
    if not normalized:
        return
    parent_id = _extract_parent_tool_use_id(step_update, event)
    step_key = _agy_tool_step_key(event, step_update)
    if step_key is not None and step_key in seen_steps:
        inv_indices, trace_indices = seen_steps[step_key]
        _update_agy_step_entry(
            normalized,
            inv_indices,
            trace_indices,
            invocations,
            trace_lines,
            seen_steps,
            parent_tool_use_id=parent_id,
        )
        return

    inv_start = len(invocations)
    trace_start = len(trace_lines)
    _record_tool_invocations(
        normalized, invocations, trace_lines, parent_tool_use_id=parent_id
    )
    if step_key is not None:
        seen_steps[step_key] = (
            list(range(inv_start, len(invocations))),
            list(range(trace_start, len(trace_lines))),
        )


def _extract_agy_tool_invocations(
    step_update: dict[str, Any],
) -> tuple[ToolInvocation, ...]:
    """Extract and normalize an Antigravity tool step_update into ToolInvocations."""
    tool_call = _extract_agy_tool_call(step_update)
    return _normalize_agy_tool(*tool_call) if tool_call is not None else ()


def _extract_agy_subagent_invocations(
    step_update: dict[str, Any],
) -> tuple[ToolInvocation, ...]:
    """Normalize an Antigravity subagent step_update into Agent ToolInvocations."""
    subagent_info = step_update.get("subagent_info")
    raw_subagents = subagent_info.get("subagents") if isinstance(subagent_info, dict) else None
    if isinstance(raw_subagents, list):
        extracted = tuple(
            _build_agy_agent_invocation(entry, _AGY_SUBAGENT_FIELD_MAP)
            for entry in raw_subagents
            if isinstance(entry, dict) and entry
        )
        if extracted:
            return extracted

    tool_info = step_update.get("tool_info")
    if (
        isinstance(tool_info, dict)
        and isinstance(tool_info.get("parameters"), dict)
        and tool_info["parameters"]
    ):
        return _extract_agy_tool_invocations(step_update)
    return ()


_AGY_STEP_EXTRACTORS: MappingProxyType[
    str, Callable[[dict[str, Any]], tuple[ToolInvocation, ...]]
] = MappingProxyType(
    {
        "tool": _extract_agy_tool_invocations,
        "subagent": _extract_agy_subagent_invocations,
    }
)


def _flush_pending_text(pending_text: list[str], trace_lines: list[str]) -> None:
    """Flush buffered streamed text deltas as a single trace line."""
    if not pending_text:
        return
    joined = "".join(pending_text)
    if joined:
        trace_lines.append(joined)
    pending_text.clear()


def _parse_agy_stream(stdout_text: str) -> tuple[list[ToolInvocation], str, str]:
    """Parse Antigravity stream-json NDJSON into canonical trace parts."""
    invocations: list[ToolInvocation] = []
    trace_lines: list[str] = []
    text_chunks: list[str] = []
    pending_text: list[str] = []
    result_responses: list[str] = []
    seen_steps: dict[tuple[Any, Any], tuple[list[int], list[int]]] = {}

    for event in _iter_ndjson_dicts(stdout_text):
        event_kind = event.get("event")
        if event_kind in ("user", "tool_result") or event.get("type") in (
            "user",
            "tool_result",
        ):
            _flush_pending_text(pending_text, trace_lines)
            trace_lines.append(json.dumps(event, separators=(",", ":")))
            continue
        if event_kind == "result":
            _flush_pending_text(pending_text, trace_lines)
            response = _extract_agy_result_response(event)
            if response is not None:
                result_responses.append(response)
            continue
        if event_kind == "error" or event.get("type") == "error":
            _flush_pending_text(pending_text, trace_lines)
            _record_error_line(event, trace_lines)
            continue
        if event_kind != "step_update":
            continue
        step_update = event.get("step_update")
        if not isinstance(step_update, dict):
            continue
        step_type = step_update.get("step_type")
        step_extractor = _AGY_STEP_EXTRACTORS.get(step_type) if isinstance(step_type, str) else None
        if step_extractor is not None:
            _flush_pending_text(pending_text, trace_lines)
            _upsert_agy_step_invocations(
                step_extractor(step_update),
                event,
                step_update,
                invocations,
                trace_lines,
                seen_steps,
            )
        elif step_type == "agent_response":
            delta = step_update.get("text_delta")
            if isinstance(delta, str) and delta:
                text_chunks.append(delta)
                pending_text.append(delta)

    _flush_pending_text(pending_text, trace_lines)
    streamed_text = "".join(text_chunks)
    combined_result = "\n".join(result_responses)
    final_message = combined_result if combined_result.strip() else streamed_text
    if combined_result.strip() and combined_result != streamed_text:
        trace_lines.append(combined_result)
    return invocations, final_message, "\n".join(trace_lines)


def _first_non_empty_str(raw_input: dict[str, Any], *keys: str) -> str:
    """Return the first non-empty string value found across keys, or empty string."""
    for key in keys:
        val = raw_input.get(key)
        if isinstance(val, str) and val:
            return val
    return ""


def _coerce_optional_str(value: Any) -> str:
    """Convert a non-None value to str, returning empty string for None."""
    return str(value) if value is not None else ""


def _extract_opencode_path(raw_input: dict[str, Any]) -> str:
    """Extract a file path from OpenCode path/filePath/file_path variants."""
    return _first_non_empty_str(raw_input, "path", "filePath", "file_path")


def _normalize_opencode_skill(raw_input: dict[str, Any]) -> ToolInvocation:
    """Normalize an OpenCode skill tool call into a Skill ToolInvocation."""
    return ToolInvocation(
        tool="Skill",
        input={"skill": _first_non_empty_str(raw_input, "id", "name", "skill")},
    )


def _normalize_opencode_read(raw_input: dict[str, Any]) -> ToolInvocation:
    """Normalize an OpenCode read tool call into a Read ToolInvocation."""
    return ToolInvocation(
        tool="Read",
        input={"file_path": _extract_opencode_path(raw_input)},
    )


def _normalize_opencode_edit(raw_input: dict[str, Any]) -> ToolInvocation:
    """Normalize an OpenCode edit tool call into an Edit ToolInvocation."""
    normalized = _normalize_tool_input(
        "Edit",
        {
            "file_path": _extract_opencode_path(raw_input),
            "old_string": _first_non_empty_str(raw_input, "old_string", "oldString"),
            "new_string": _first_non_empty_str(raw_input, "new_string", "newString"),
        },
    )
    return ToolInvocation(tool="Edit", input=normalized)


def _normalize_opencode_write(raw_input: dict[str, Any]) -> ToolInvocation:
    """Normalize an OpenCode write tool call into a Write ToolInvocation."""
    return ToolInvocation(
        tool="Write",
        input={
            "file_path": _extract_opencode_path(raw_input),
            "content": _coerce_optional_str(raw_input.get("content")),
        },
    )


def _normalize_opencode_bash(raw_input: dict[str, Any]) -> ToolInvocation:
    """Normalize an OpenCode bash or shell tool call into a Bash ToolInvocation."""
    return ToolInvocation(
        tool="Bash",
        input={"command": _coerce_optional_str(raw_input.get("command"))},
    )


def _normalize_opencode_agent(raw_input: dict[str, Any]) -> ToolInvocation:
    """Normalize an OpenCode task/agent/subagent call into an Agent ToolInvocation."""
    normalized: dict[str, Any] = {
        "description": _coerce_optional_str(raw_input.get("description")),
        "prompt": _coerce_optional_str(raw_input.get("prompt")),
        "subagent_type": _first_non_empty_str(
            raw_input,
            "subagent_type",
            "subagentType",
            "agent",
        ),
    }
    raw_model = raw_input.get("model")
    if raw_model is not None:
        model_text = str(raw_model)
        if model_text.strip():
            normalized["model"] = model_text
    return ToolInvocation(tool="Agent", input=normalized)


_OPENCODE_TOOL_NORMALIZERS: MappingProxyType[
    str, Callable[[dict[str, Any]], ToolInvocation]
] = MappingProxyType(
    {
        "skill": _normalize_opencode_skill,
        "read": _normalize_opencode_read,
        "edit": _normalize_opencode_edit,
        "write": _normalize_opencode_write,
        "bash": _normalize_opencode_bash,
        "shell": _normalize_opencode_bash,
        "task": _normalize_opencode_agent,
        "agent": _normalize_opencode_agent,
        "subagent": _normalize_opencode_agent,
    }
)


def _normalize_opencode_tool(raw_name: str, raw_input: dict[str, Any]) -> ToolInvocation:
    """Normalize an OpenCode tool call into a canonical ToolInvocation."""
    normalizer = _OPENCODE_TOOL_NORMALIZERS.get(raw_name.strip().lower())
    if normalizer is None:
        return ToolInvocation(tool=raw_name, input=dict(raw_input))
    return normalizer(raw_input)


def _extract_opencode_tool_input(state: Any) -> dict[str, Any]:
    """Extract tool input dictionary from an OpenCode tool_use state payload."""
    if not isinstance(state, dict):
        return {}
    raw_input = state.get("input")
    if isinstance(raw_input, dict) and raw_input:
        return dict(raw_input)
    raw_json = state.get("rawInput")
    if isinstance(raw_json, str) and raw_json:
        try:
            parsed = json.loads(raw_json)
        except ValueError:
            return {}
        if isinstance(parsed, dict):
            return parsed
    return dict(raw_input) if isinstance(raw_input, dict) else {}


def _record_opencode_error_line(event: dict[str, Any], trace_lines: list[str]) -> None:
    """Append an OpenCode error event message to trace_lines if present."""
    before = len(trace_lines)
    _record_error_line(event, trace_lines)
    if len(trace_lines) > before:
        return
    err = event.get("error")
    if isinstance(err, str) and err:
        trace_lines.append(err)
        return
    msg = event.get("message")
    if isinstance(msg, str) and msg:
        trace_lines.append(msg)


def _parse_opencode_stream(stdout_text: str) -> tuple[list[ToolInvocation], str, str]:
    """Parse OpenCode run --format json NDJSON into canonical trace parts."""
    invocations: list[ToolInvocation] = []
    trace_lines: list[str] = []
    assistant_texts: list[str] = []

    for event in _iter_ndjson_dicts(stdout_text):
        event_type = event.get("type")
        if event_type in ("user", "tool_result"):
            trace_lines.append(json.dumps(event, separators=(",", ":")))
            continue
        if event_type == "error":
            _record_opencode_error_line(event, trace_lines)
            continue
        part = event.get("part")
        if not isinstance(part, dict):
            continue
        if event_type == "tool_use":
            raw_tool = part.get("tool")
            if not isinstance(raw_tool, str) or not raw_tool:
                continue
            inv = _normalize_opencode_tool(
                raw_tool,
                _extract_opencode_tool_input(part.get("state")),
            )
            _record_tool_invocations(
                (inv,),
                invocations,
                trace_lines,
                parent_tool_use_id=_extract_parent_tool_use_id(part, event),
            )
        elif event_type == "text":
            text = part.get("text")
            if isinstance(text, str) and text:
                assistant_texts.append(text)
                trace_lines.append(text)

    return invocations, "\n".join(assistant_texts), "\n".join(trace_lines)


def run_harness_subprocess(
    harness_name: str,
    cmd: list[str],
    staged: StagedWorkspace,
    timeout_seconds: int,
    *,
    extra_env: Mapping[str, str] | None = None,
    unset_env: Iterable[str] = (),
) -> tuple[int, str, str, bool]:
    """Run a harness CLI command inside staged workspace and return process outputs.

    The name is public because the process tree tests call it directly.
    """
    env = build_isolated_child_env(staged.home_dir)
    for key in unset_env:
        env.pop(key, None)
    if extra_env is not None:
        env.update(extra_env)
    try:
        completed = run_tree(
            cmd,
            cwd=staged.workspace_dir,
            env=env,
            stdin=subprocess.DEVNULL,
            timeout=timeout_seconds,
        )
        return completed.returncode, completed.stdout, completed.stderr, False
    except subprocess.TimeoutExpired as exc:
        return -1, coerce_text(exc.stdout), coerce_text(exc.stderr), True
    except OSError as exc:
        raise AdapterError(f"failed to execute {harness_name}: {exc}") from exc


_HTTP_ERROR_TEXT_CAP = 300
# A body starts at "{", "<", or any "[" that does not begin the "[REDACTED]" marker.
# A bare "[REDACTED]" marker does not match, so it stays in the message.
_HTTP_ERROR_BODY_START = re.compile(r"[{<]|\[(?!REDACTED\])")


def is_http_status(value: Any) -> bool:
    """Return True for an integer HTTP status of 400 or more; bools and strings never qualify."""
    return isinstance(value, int) and not isinstance(value, bool) and value >= 400


_is_http_status = is_http_status


def _event_http_status(event: dict[str, Any]) -> int | None:
    """Return the structured provider HTTP status carried by one stream event, or None."""
    api_status = event.get("api_error_status")
    if is_http_status(api_status) and (
        event.get("is_error") is True or event.get("is_api_error_message") is True
    ):
        return api_status
    error = event.get("error")
    is_error_event = event.get("type") == "error" or event.get("event") == "error"
    if not is_error_event or not isinstance(error, dict):
        return None
    data = error.get("data")
    candidates = [error.get("status_code"), error.get("statusCode"), error.get("status")]
    candidates.append(data.get("statusCode") if isinstance(data, dict) else None)
    return next((value for value in candidates if is_http_status(value)), None)


def _marker_crossing_cap(text: str) -> int | None:
    """Return the start of a [REDACTED] marker that the text cap cuts through, or None.

    A marker that ends exactly at the cap, or starts at it, is whole or absent and does not count.
    """
    for match in re.finditer(re.escape(REDACTED), text):
        if match.start() < _HTTP_ERROR_TEXT_CAP < match.end():
            return match.start()
    return None


def _http_error_text(text: str) -> str:
    """Redact a provider error string, cut it before any body marker, strip it and cap it.

    When the cap cuts through a [REDACTED] marker, the marker and the space before it are dropped.
    """
    head = _HTTP_ERROR_BODY_START.split(redact_text(text), maxsplit=1)[0].strip()
    marker_start = _marker_crossing_cap(head)
    if marker_start is None:
        return head[:_HTTP_ERROR_TEXT_CAP]
    return head[:marker_start].rstrip()


def _first_text(*candidates: Any) -> str:
    """Return the first non-empty string among candidates, or an empty string."""
    return next((item for item in candidates if isinstance(item, str) and item), "")


def _extract_http_error(
    stdout_text: str, exit_status: int, timed_out: bool
) -> dict[str, Any] | None:
    """Return the sanitized provider HTTP error of a failed run, or None.

    The record keeps only status_code, error_type and message; the raw body is cut away.
    """
    events = list(_iter_ndjson_dicts(stdout_text))
    failed = exit_status != 0 or timed_out or any(
        event.get("type") == "result" and event.get("is_error") is True for event in events
    )
    if not failed:
        return None
    for event in events:
        status = _event_http_status(event)
        if status is None:
            continue
        raw_error = event.get("error")
        error = raw_error if isinstance(raw_error, dict) else {}
        data = error.get("data")
        data_message = data.get("message") if isinstance(data, dict) else None
        return {
            "status_code": status,
            "error_type": _http_error_text(
                _first_text(
                    error.get("type"),
                    error.get("name"),
                    event.get("error"),
                    event.get("subtype"),
                )
            ),
            "message": _http_error_text(
                _first_text(error.get("message"), data_message, event.get("result"))
            ),
        }
    return None


def _execute_harness_with_raw(
    *,
    case: CaseSpec,
    staged: StagedWorkspace,
    arm: str,
    harness_name: str,
    cmd: list[str],
    timeout_seconds: int,
    parse_stream: Callable[[str], tuple[list[ToolInvocation], str, str]],
    extra_env: Mapping[str, str] | None = None,
    unset_env: Iterable[str] = (),
) -> tuple[CanonicalTrace, str, str]:
    """Execute a harness subprocess and return (CanonicalTrace, stdout_text, stderr_text)."""
    start = time.monotonic()
    exit_status, stdout_text, stderr_text, timed_out = run_harness_subprocess(
        harness_name,
        cmd,
        staged,
        timeout_seconds,
        extra_env=extra_env,
        unset_env=unset_env,
    )
    duration = time.monotonic() - start

    invocations, final_message, full_trace_text = parse_stream(stdout_text)
    rate_limited = _detect_stream_rate_limit(stdout_text, stderr_text)
    snapshot = snapshot_case_files(case, staged.workspace_dir)

    trace = CanonicalTrace(
        case_id=case.name,
        harness=harness_name,
        arm=arm,
        exit_status=exit_status,
        tool_invocations=tuple(invocations),
        assistant_final_message=final_message,
        full_trace_text=full_trace_text,
        rate_limited=rate_limited,
        timed_out=timed_out,
        workspace_snapshot=snapshot,
        duration_seconds=duration,
        schema_version=SCHEMA_VERSION,
        http_error=_extract_http_error(stdout_text, exit_status, timed_out),
    )
    return trace, stdout_text, stderr_text


def _execute_harness(
    *,
    case: CaseSpec,
    staged: StagedWorkspace,
    arm: str,
    harness_name: str,
    cmd: list[str],
    timeout_seconds: int,
    parse_stream: Callable[[str], tuple[list[ToolInvocation], str, str]],
    extra_env: Mapping[str, str] | None = None,
    unset_env: Iterable[str] = (),
) -> CanonicalTrace:
    """Execute a harness subprocess and return a normalized CanonicalTrace."""
    return _execute_harness_with_raw(
        case=case,
        staged=staged,
        arm=arm,
        harness_name=harness_name,
        cmd=cmd,
        timeout_seconds=timeout_seconds,
        parse_stream=parse_stream,
        extra_env=extra_env,
        unset_env=unset_env,
    )[0]


def exclude_paths_from_git(workspace_dir: Path, entries: Sequence[str]) -> None:
    """Ensure each non-empty entry is listed in .git/info/exclude for a git repo."""
    git_dir = workspace_dir / ".git"
    if not git_dir.is_dir():
        return
    info_dir = git_dir / "info"
    info_dir.mkdir(parents=True, exist_ok=True)
    exclude_path = info_dir / "exclude"
    existing = exclude_path.read_text(encoding="utf-8") if exclude_path.is_file() else ""
    existing_lines = existing.splitlines()
    to_add: list[str] = []
    for entry in entries:
        if not entry or not entry.strip():
            continue
        if entry not in existing_lines and entry not in to_add:
            to_add.append(entry)
    if not to_add:
        return
    prefix = "" if not existing or existing.endswith("\n") else "\n"
    joined = "\n".join(to_add)
    exclude_path.write_text(f"{existing}{prefix}{joined}\n", encoding="utf-8")


_exclude_paths_from_git = exclude_paths_from_git


def _exclude_agents_from_git(workspace_dir: Path) -> None:
    """Ensure .agents/ is listed in .git/info/exclude when workspace_dir is a git repo."""
    exclude_paths_from_git(workspace_dir, (".agents/",))


def build_opencode_xdg_env(home_dir: Path) -> dict[str, str]:
    """Create isolated XDG Base Directory (XDG) and story-to-ship (STS) state directories under home_dir/.xdg."""
    xdg_root = Path(home_dir) / ".xdg"
    env_dirs = {
        "XDG_CONFIG_HOME": xdg_root / "config",
        "XDG_DATA_HOME": xdg_root / "data",
        "XDG_STATE_HOME": xdg_root / "state",
        "XDG_CACHE_HOME": xdg_root / "cache",
        "STS_STATE_DIR": xdg_root / "sts-state",
    }
    for directory in env_dirs.values():
        directory.mkdir(parents=True, exist_ok=True)
    return {key: str(directory) for key, directory in env_dirs.items()}


_build_opencode_xdg_env = build_opencode_xdg_env


def resolve_opencode_config_path(opencode_config: str | None) -> Path | None:
    """Resolve an explicit opencode config file path or fall back to EVAL_OPENCODE_CONFIG."""
    if opencode_config is not None:
        raw_path = opencode_config.strip()
        if not raw_path:
            raise AdapterError("missing opencode config file: empty path")
    else:
        raw_path = os.environ.get("EVAL_OPENCODE_CONFIG", "").strip()
        if not raw_path:
            return None

    candidate = Path(raw_path)
    if not candidate.is_file():
        raise AdapterError(f"missing opencode config file: {raw_path}")
    return candidate


def _stage_opencode_workspace(
    workspace_dir: Path,
    repo_root: Path,
    arm: str,
    opencode_config: str | None = None,
    *,
    allow_env_config: bool = True,
) -> None:
    """Stage OpenCode plugin wrapper and optional opencode.json config for an arm."""
    _validate_arm(arm)
    plugin_dst = workspace_dir / ".opencode" / "plugins" / "story-to-ship.ts"
    if arm == "with":
        plugin_src = Path(repo_root) / "opencode" / "plugin.ts"
        if not plugin_src.is_file():
            raise AdapterError(f"missing opencode plugin entry point: {plugin_src}")
        plugin_dst.parent.mkdir(parents=True, exist_ok=True)
        if plugin_dst.is_symlink():
            plugin_dst.unlink()
        plugin_dst.write_text(
            f"import plugin from {json.dumps(str(plugin_src.resolve()))}\n\nexport default plugin\n",
            encoding="utf-8",
        )
        exclude_paths_from_git(workspace_dir, (".opencode/",))
    else:
        if plugin_dst.exists() or plugin_dst.is_symlink():
            plugin_dst.unlink()

    config_src = (
        resolve_opencode_config_path(opencode_config)
        if opencode_config is not None or allow_env_config
        else None
    )
    if config_src is not None:
        config_dst = workspace_dir / "opencode.json"
        existed_before = config_dst.exists() or config_dst.is_symlink()
        if config_src.resolve() != config_dst.resolve():
            if config_dst.is_symlink():
                config_dst.unlink()
            shutil.copy2(config_src, config_dst)
        if not existed_before:
            exclude_paths_from_git(workspace_dir, ("opencode.json",))


def _build_agy_hooks_config(dispatch_path: Path) -> dict[str, Any]:
    """Build the Antigravity .agents/hooks.json config for dispatch_path."""
    handler = {
        "type": "command",
        "command": f"python3 {shlex.quote(str(dispatch_path.resolve()))}",
        "timeout": 15,
    }
    return {
        "story-to-ship": {
            "SessionStart": [dict(handler)],
            "PreInvocation": [dict(handler)],
            "PreToolUse": [{"matcher": "*", "hooks": [dict(handler)]}],
            "PostToolUse": [{"matcher": "read_file", "hooks": [dict(handler)]}],
        }
    }


def _stage_agy_with_arm(
    workspace_dir: Path,
    repo_root: Path,
    home_dir: Path | None = None,
) -> None:
    """Stage .agents/skills.json, home config skills.json, optional AGENTS.md and hooks.json, and git exclude for with arm."""
    agents_dir = workspace_dir / ".agents"
    agents_dir.mkdir(parents=True, exist_ok=True)
    skills_path = str((Path(repo_root) / "skills").resolve())
    skills_config = {"entries": [{"path": skills_path}]}
    skills_json_text = json.dumps(skills_config, indent=2) + "\n"
    (agents_dir / "skills.json").write_text(
        skills_json_text,
        encoding="utf-8",
    )
    if home_dir is not None:
        home_config_dir = home_dir / ".gemini" / "config"
        home_config_dir.mkdir(parents=True, exist_ok=True)
        (home_config_dir / "skills.json").write_text(
            skills_json_text,
            encoding="utf-8",
        )

    rules_src = Path(repo_root) / ".agents" / "rules" / "AGENTS.md"
    if rules_src.is_file():
        rules_dst = agents_dir / "rules" / "AGENTS.md"
        rules_dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(rules_src, rules_dst)

    dispatch_src = Path(repo_root) / "hooks" / "agy" / "dispatch.py"
    if dispatch_src.is_file():
        hooks_config = _build_agy_hooks_config(dispatch_src)
        (agents_dir / "hooks.json").write_text(
            json.dumps(hooks_config, indent=2, ensure_ascii=True) + "\n",
            encoding="utf-8",
        )

    _exclude_agents_from_git(workspace_dir)


class ClaudeAdapter(HarnessAdapter):
    """Harness adapter for the Claude Code CLI."""

    name = "claude"

    def check_available(self, binary_path: str | None = None) -> Path:
        """Return the resolved path to the claude binary."""
        return resolve_cli_binary(self.name, binary_path, MissingBinaryError)

    def run(
        self,
        case: CaseSpec,
        staged: StagedWorkspace,
        arm: str,
        options: RunOptions,
    ) -> CanonicalTrace:
        """Execute an eval case arm using the Claude Code CLI."""
        _validate_arm(arm)
        binary = self.check_available(options.binary_path)
        cmd = [
            str(binary),
            "-p",
            case.prompt,
            "--output-format",
            "stream-json",
            "--verbose",
            "--no-session-persistence",
            "--max-turns",
            str(case.max_turns),
        ]
        if case.allowed_tools:
            cmd.extend(["--allowedTools", ",".join(case.allowed_tools)])
        if options.model:
            cmd.extend(["--model", options.model])
        if arm == "with":
            cmd.extend(["--plugin-dir", str(options.repo_root)])
        else:
            cmd.extend(["--setting-sources", ""])

        return _execute_harness(
            case=case,
            staged=staged,
            arm=arm,
            harness_name=self.name,
            cmd=cmd,
            timeout_seconds=options.timeout_seconds,
            parse_stream=_parse_claude_stream,
        )


def _snapshot_workspace_text_files(workspace_dir: Path) -> dict[str, str]:
    """Capture readable UTF-8 text files under workspace_dir before a run."""
    workspace_root = workspace_dir.resolve()
    if not workspace_root.is_dir():
        return {}
    snapshot: dict[str, str] = {}
    for dirpath, dirnames, filenames in os.walk(workspace_root, followlinks=False):
        dirnames[:] = [name for name in dirnames if name not in _SKIP_SNAPSHOT_DIRS]
        current_dir = Path(dirpath)
        for filename in filenames:
            candidate = current_dir / filename
            try:
                resolved = candidate.resolve()
                if not resolved.is_relative_to(workspace_root) or not resolved.is_file():
                    continue
                if resolved.stat().st_size > _MAX_SNAPSHOT_FILE_BYTES:
                    continue
                rel_path = resolved.relative_to(workspace_root).as_posix()
                snapshot[rel_path] = resolved.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
    return snapshot


def _reconstruct_line_diff(old_text: str, new_text: str) -> tuple[str, str]:
    """Return (old_string, new_string) for the changed line span via SequenceMatcher."""
    old_lines = old_text.splitlines(keepends=True)
    new_lines = new_text.splitlines(keepends=True)
    matcher = difflib.SequenceMatcher(None, old_lines, new_lines)
    changed_ops = [op for op in matcher.get_opcodes() if op[0] != "equal"]
    if not changed_ops:
        return "", ""
    old_start, old_end = changed_ops[0][1], changed_ops[-1][2]
    new_start, new_end = changed_ops[0][3], changed_ops[-1][4]
    return "".join(old_lines[old_start:old_end]), "".join(new_lines[new_start:new_end])


def _resolve_workspace_file(workspace_root: Path, raw_path: Any) -> tuple[str, Path] | None:
    """Resolve raw_path inside workspace_root to (rel_posix_path, resolved_path)."""
    if not isinstance(raw_path, str) or not raw_path:
        return None
    candidate = Path(raw_path)
    if not candidate.is_absolute():
        candidate = workspace_root / candidate
    try:
        resolved = candidate.resolve()
    except OSError:
        return None
    if not resolved.is_relative_to(workspace_root) or not resolved.is_file():
        return None
    return resolved.relative_to(workspace_root).as_posix(), resolved


def _match_agy_tool_use_line(
    line: str,
    old_line: str,
    invocation: ToolInvocation,
) -> tuple[bool, Any]:
    """Return (matched, parent_tool_use_id_or_UNSET) for a formatted tool_use line."""
    if line == old_line:
        return True, _UNSET
    if '"parent_tool_use_id"' not in line:
        return False, _UNSET
    parsed = _parse_json_dict_line(line)
    if (
        parsed is not None
        and "parent_tool_use_id" in parsed
        and parsed.get("type") == "tool_use"
        and parsed.get("name") == invocation.tool
        and parsed.get("input") == invocation.input
    ):
        return True, parsed["parent_tool_use_id"]
    return False, _UNSET


def _reconstruct_agy_edit_diffs(
    trace: CanonicalTrace,
    workspace_dir: Path,
    pre_snapshot: dict[str, str],
) -> CanonicalTrace:
    """Reconstruct empty Agy Edit diffs from pre-run vs post-run file contents."""
    workspace_root = workspace_dir.resolve()
    invocations = list(trace.tool_invocations)
    trace_lines = trace.full_trace_text.splitlines()
    line_cursor = 0
    diff_cache: dict[str, tuple[str, str] | None] = {}
    changed = False

    for idx, inv in enumerate(invocations):
        if inv.tool != "Edit":
            continue
        if inv.input.get("old_string", "") != "" or inv.input.get("new_string", "") != "":
            continue
        resolved_info = _resolve_workspace_file(workspace_root, inv.input.get("file_path", ""))
        if resolved_info is None:
            continue
        rel_path, resolved_path = resolved_info
        if rel_path not in diff_cache:
            old_text = pre_snapshot.get(rel_path)
            if old_text is None:
                diff_cache[rel_path] = None
            else:
                try:
                    new_text = resolved_path.read_text(encoding="utf-8")
                except (OSError, UnicodeDecodeError):
                    diff_cache[rel_path] = None
                else:
                    diff_cache[rel_path] = (
                        _reconstruct_line_diff(old_text, new_text)
                        if new_text != old_text
                        else None
                    )
        diff_pair = diff_cache[rel_path]
        if diff_pair is None:
            continue

        old_span, new_span = diff_pair
        updated_input = _normalize_tool_input(
            "Edit",
            {**inv.input, "old_string": old_span, "new_string": new_span},
        )
        updated_inv = ToolInvocation(tool="Edit", input=updated_input)
        old_line = _format_tool_use_line(inv)
        invocations[idx] = updated_inv
        for line_idx in range(line_cursor, len(trace_lines)):
            matched, parent_id = _match_agy_tool_use_line(
                trace_lines[line_idx], old_line, inv
            )
            if matched:
                trace_lines[line_idx] = _format_tool_use_line(
                    updated_inv, parent_tool_use_id=parent_id
                )
                line_cursor = line_idx + 1
                break
        changed = True

    if not changed:
        return trace
    return replace(
        trace,
        tool_invocations=tuple(invocations),
        full_trace_text="\n".join(trace_lines),
    )


class AgyAdapter(HarnessAdapter):
    """Harness adapter for the Antigravity CLI."""

    name = "agy"

    def check_available(self, binary_path: str | None = None) -> Path:
        """Return the resolved path to the agy binary."""
        return resolve_cli_binary(self.name, binary_path, MissingBinaryError)

    def run(
        self,
        case: CaseSpec,
        staged: StagedWorkspace,
        arm: str,
        options: RunOptions,
    ) -> CanonicalTrace:
        """Execute an eval case arm using the Antigravity CLI."""
        _validate_arm(arm)
        binary = self.check_available(options.binary_path)
        if arm == "with":
            _stage_agy_with_arm(
                staged.workspace_dir,
                options.repo_root,
                home_dir=staged.home_dir,
            )

        pre_snapshot = _snapshot_workspace_text_files(staged.workspace_dir)

        cmd = [
            str(binary),
            "--output-format",
            "stream-json",
            "--mode",
            "auto",
            "--dangerously-skip-permissions",
            "--print-timeout",
            f"{options.timeout_seconds}s",
        ]
        if options.model:
            cmd.extend(["--model", options.model])
        cmd.append(f"-p={case.prompt}")

        trace = _execute_harness(
            case=case,
            staged=staged,
            arm=arm,
            harness_name=self.name,
            cmd=cmd,
            timeout_seconds=options.timeout_seconds,
            parse_stream=_parse_agy_stream,
        )
        return _reconstruct_agy_edit_diffs(trace, staged.workspace_dir, pre_snapshot)


class OpenCodeAdapter(HarnessAdapter):
    """Harness adapter for the OpenCode CLI."""

    name = "opencode"

    def check_available(self, binary_path: str | None = None) -> Path:
        """Return the resolved path to the opencode binary."""
        try:
            return resolve_cli_binary(self.name, binary_path, MissingBinaryError)
        except MissingBinaryError:
            if binary_path is None:
                fallback = Path.home() / ".opencode" / "bin" / self.name
                if fallback.is_file() and os.access(fallback, os.X_OK):
                    return fallback.resolve()
            raise

    def run(
        self,
        case: CaseSpec,
        staged: StagedWorkspace,
        arm: str,
        options: RunOptions,
    ) -> CanonicalTrace:
        """Execute an eval case arm using the OpenCode CLI."""
        return self.run_with_raw(case, staged, arm, options)[0]

    def run_with_raw(
        self,
        case: CaseSpec,
        staged: StagedWorkspace,
        arm: str,
        options: RunOptions,
        *,
        extra_unset_env: Iterable[str] = (),
        allow_env_config: bool = True,
    ) -> tuple[CanonicalTrace, str, str]:
        """Execute an eval case arm using the OpenCode CLI and return (trace, stdout, stderr)."""
        _validate_arm(arm)
        binary = self.check_available(options.binary_path)
        _stage_opencode_workspace(
            staged.workspace_dir,
            options.repo_root,
            arm,
            options.opencode_config,
            allow_env_config=allow_env_config,
        )

        cmd = [str(binary), "run", "--standalone", "--auto", "--format", "json"]
        if options.model:
            cmd.extend(["--model", options.model])
        cmd.extend(["--", case.prompt])

        unset_env = (*OPENCODE_STRIP_ENV_VARS, *extra_unset_env)
        return _execute_harness_with_raw(
            case=case,
            staged=staged,
            arm=arm,
            harness_name=self.name,
            cmd=cmd,
            timeout_seconds=options.timeout_seconds,
            parse_stream=_parse_opencode_stream,
            extra_env=build_opencode_xdg_env(staged.home_dir),
            unset_env=unset_env,
        )


_ADAPTERS: dict[str, HarnessAdapter] = {}


def register_adapter(adapter: HarnessAdapter) -> None:
    """Register a harness adapter instance by name."""
    if not isinstance(adapter.name, str) or not adapter.name.strip():
        raise AdapterError("adapter name must be a non-empty string")
    _ADAPTERS[adapter.name] = adapter


def get_adapter(name: str) -> HarnessAdapter:
    """Return the registered harness adapter for name."""
    adapter = _ADAPTERS.get(name)
    if adapter is None:
        raise UnsupportedAdapterError(f"unsupported adapter: {name}")
    return adapter


def list_adapters() -> tuple[str, ...]:
    """Return the sorted names of registered harness adapters."""
    return tuple(sorted(_ADAPTERS))


def _is_error_stream_event(event: dict[str, Any]) -> bool:
    """Return True when a parsed stream-json event represents an error condition."""
    if event.get("is_error") is True or event.get("is_api_error_message") is True:
        return True
    if event.get("type") == "error" or event.get("event") == "error":
        return True
    if str(event.get("status", "")).upper() == "ERROR":
        return True
    result = event.get("result")
    if isinstance(result, dict) and str(result.get("status", "")).upper() == "ERROR":
        return True
    step_update = event.get("step_update")
    if isinstance(step_update, dict) and str(step_update.get("state", "")).upper() == "ERROR":
        return True
    return False


def _detect_stream_rate_limit(stdout_text: str, stderr_text: str) -> bool:
    """Inspect stderr and structured stdout NDJSON events for upstream rate limits."""
    if is_rate_limited(stderr_text):
        return True

    for raw_line in stdout_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            if is_rate_limited(line):
                return True
            continue
        if not isinstance(event, dict):
            if is_rate_limited(line):
                return True
            continue

        if event.get("type") == "rate_limit_event":
            info = event.get("rate_limit_info")
            if isinstance(info, dict) and str(info.get("status", "")).lower() == "rejected":
                return True
            continue

        if _is_error_stream_event(event):
            if event.get("api_error_status") == 429 or is_rate_limited(json.dumps(event)):
                return True

    return False


register_adapter(ClaudeAdapter())
register_adapter(AgyAdapter())
register_adapter(OpenCodeAdapter())
