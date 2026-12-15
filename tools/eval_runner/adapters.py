"""Harness adapter interfaces, registry, and canonical trace normalizers."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from abc import ABC, abstractmethod
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any

from .contracts import SCHEMA_VERSION, CanonicalTrace, CaseSpec, ToolInvocation
from .scaffold import StagedWorkspace, capture_snapshot

_VALID_ARMS: tuple[str, ...] = ("with", "without")
_RATE_LIMIT_RE = re.compile(
    r"(?<!\d)429(?!\d)|rate[\s_-]?limit|quota[\s_-]?exceeded|usage[\s_-]?limit|too many requests",
    re.IGNORECASE,
)
_SKILL_MD_PATH_RE = re.compile(r"(?:^|[/\\])skills[/\\]([^/\\]+)[/\\]SKILL\.md$")
_EDIT_KEY_ORDER: tuple[str, ...] = ("file_path", "old_string", "new_string")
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


def _is_executable_file(path: Path) -> bool:
    """Return True when path is an existing executable regular file."""
    return path.is_file() and os.access(path, os.X_OK)


def _resolve_on_path(executable: str) -> Path | None:
    """Resolve an executable name on PATH, returning None if absent or non-executable."""
    located = shutil.which(executable)
    if located is None:
        return None
    located_path = Path(located)
    return located_path.resolve() if _is_executable_file(located_path) else None


def _resolve_explicit_binary(name: str, binary_path: str) -> Path:
    """Resolve an explicit binary_path as a filesystem path or PATH command."""
    if not binary_path:
        raise MissingBinaryError(f"missing {name} binary: empty path")
    if "/" in binary_path or os.sep in binary_path:
        candidate = Path(binary_path)
        if _is_executable_file(candidate):
            return candidate.resolve()
        raise MissingBinaryError(f"missing {name} binary: {binary_path}")
    resolved = _resolve_on_path(binary_path)
    if resolved is not None:
        return resolved
    raise MissingBinaryError(f"missing {name} binary: {binary_path}")


def _resolve_binary(name: str, binary_path: str | None = None) -> Path:
    """Resolve an explicit binary_path or locate name on PATH or ~/.local/bin."""
    if binary_path is not None:
        return _resolve_explicit_binary(name, binary_path)

    resolved = _resolve_on_path(name)
    if resolved is not None:
        return resolved

    fallback = Path.home() / ".local" / "bin" / name
    if _is_executable_file(fallback):
        return fallback.resolve()

    raise MissingBinaryError(f"missing {name} binary on PATH or {fallback}")


def _validate_arm(arm: str) -> None:
    """Validate that arm is one of the supported eval arms."""
    if arm not in _VALID_ARMS:
        raise AdapterError(f"unsupported eval arm {arm!r}; expected one of {_VALID_ARMS}")


def _build_run_env(staged: StagedWorkspace) -> dict[str, str]:
    """Build sanitized child environment with staged HOME and PATH."""
    env = dict(os.environ)
    env.pop("ANTHROPIC_API_KEY", None)
    env["HOME"] = str(staged.home_dir)
    existing_path = env.get("PATH", "")
    env["PATH"] = (
        f"{staged.bin_dir}{os.pathsep}{existing_path}"
        if existing_path
        else str(staged.bin_dir)
    )
    return env


def _snapshot_case_files(
    case: CaseSpec,
    workspace_dir: Path,
) -> dict[str, dict[str, str]] | None:
    """Capture workspace files referenced by file-target graders if any."""
    rel_paths: list[str] = []
    for grader in case.graders:
        target = grader.config.get("target")
        if isinstance(target, dict) and target.get("source") == "file":
            rel_path = target.get("path")
            if isinstance(rel_path, str) and rel_path not in rel_paths:
                rel_paths.append(rel_path)
    if not rel_paths:
        return None
    return capture_snapshot(workspace_dir, rel_paths)


def _coerce_text(raw: str | bytes | None) -> str:
    """Convert optional subprocess output to str using UTF-8 replacement."""
    if raw is None:
        return ""
    if isinstance(raw, bytes):
        return raw.decode("utf-8", errors="replace")
    return raw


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


def _format_tool_use_line(invocation: ToolInvocation) -> str:
    """Format a ToolInvocation as a compact single-line JSON tool_use record."""
    return json.dumps(
        {"type": "tool_use", "name": invocation.tool, "input": invocation.input},
        separators=(",", ":"),
    )


def _iter_ndjson_dicts(stdout_text: str) -> Iterator[dict[str, Any]]:
    """Yield parsed JSON dict events from NDJSON stdout, skipping malformed lines."""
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
) -> None:
    """Append ToolInvocation items and their formatted tool_use lines."""
    for inv in items:
        invocations.append(inv)
        trace_lines.append(_format_tool_use_line(inv))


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
        if event_type == "tool_use":
            inv = _build_claude_tool_invocation(event.get("name"), event.get("input"))
            _record_tool_invocations((inv,), invocations, trace_lines)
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
        for item in _iter_claude_assistant_items(event):
            if isinstance(item, ToolInvocation):
                _record_tool_invocations((item,), invocations, trace_lines)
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


def _normalize_agy_tool(raw_name: str, params: dict[str, Any]) -> tuple[ToolInvocation, ...]:
    """Normalize an Antigravity tool call into canonical ToolInvocation entries."""
    spec = _AGY_TOOL_MAPPINGS.get(raw_name)
    if spec is None:
        return (ToolInvocation(tool=raw_name, input=dict(params)),)

    canonical_tool, field_map = spec
    normalized_input = {
        dst_key: str(params.get(src_key, ""))
        for dst_key, src_key in field_map
    }
    primary = ToolInvocation(tool=canonical_tool, input=normalized_input)
    if raw_name == "read_file":
        skill_name = _extract_skill_name(normalized_input["file_path"])
        if skill_name is not None:
            return (primary, ToolInvocation(tool="Skill", input={"skill": skill_name}))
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


def _update_agy_step_entry(
    normalized: tuple[ToolInvocation, ...],
    inv_indices: list[int],
    trace_indices: list[int],
    invocations: list[ToolInvocation],
    trace_lines: list[str],
    seen_steps: dict[tuple[Any, Any], tuple[list[int], list[int]]],
) -> None:
    """Update previously recorded invocations and trace lines in place."""
    overlap = min(len(normalized), len(inv_indices))
    for i in range(overlap):
        inv = normalized[i]
        invocations[inv_indices[i]] = inv
        trace_lines[trace_indices[i]] = _format_tool_use_line(inv)

    if len(normalized) <= len(inv_indices):
        return

    extra = normalized[overlap:]
    inv_insert_at = inv_indices[-1] + 1
    trace_insert_at = trace_indices[-1] + 1
    shift = len(extra)

    for prev_inv_indices, prev_trace_indices in seen_steps.values():
        for j, idx in enumerate(prev_inv_indices):
            if idx >= inv_insert_at:
                prev_inv_indices[j] = idx + shift
        for j, idx in enumerate(prev_trace_indices):
            if idx >= trace_insert_at:
                prev_trace_indices[j] = idx + shift

    for offset, inv in enumerate(extra):
        inv_pos = inv_insert_at + offset
        trace_pos = trace_insert_at + offset
        invocations.insert(inv_pos, inv)
        trace_lines.insert(trace_pos, _format_tool_use_line(inv))
        inv_indices.append(inv_pos)
        trace_indices.append(trace_pos)


def _parse_agy_stream(stdout_text: str) -> tuple[list[ToolInvocation], str, str]:
    """Parse Antigravity stream-json NDJSON into canonical trace parts."""
    invocations: list[ToolInvocation] = []
    trace_lines: list[str] = []
    text_chunks: list[str] = []
    pending_text: list[str] = []
    result_responses: list[str] = []
    seen_steps: dict[tuple[Any, Any], tuple[list[int], list[int]]] = {}

    def _flush_pending() -> None:
        if pending_text:
            joined = "".join(pending_text)
            if joined:
                trace_lines.append(joined)
            pending_text.clear()

    for event in _iter_ndjson_dicts(stdout_text):
        event_kind = event.get("event")
        if event_kind == "result":
            _flush_pending()
            response = _extract_agy_result_response(event)
            if response is not None:
                result_responses.append(response)
            continue
        if event_kind == "error" or event.get("type") == "error":
            _flush_pending()
            _record_error_line(event, trace_lines)
            continue
        if event_kind != "step_update":
            continue
        step_update = event.get("step_update")
        if not isinstance(step_update, dict):
            continue
        step_type = step_update.get("step_type")
        if step_type == "tool":
            _flush_pending()
            tool_call = _extract_agy_tool_call(step_update)
            if tool_call is None:
                continue
            normalized = _normalize_agy_tool(*tool_call)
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
                )
            else:
                inv_start = len(invocations)
                trace_start = len(trace_lines)
                _record_tool_invocations(normalized, invocations, trace_lines)
                if step_key is not None:
                    seen_steps[step_key] = (
                        list(range(inv_start, len(invocations))),
                        list(range(trace_start, len(trace_lines))),
                    )
        elif step_type == "agent_response":
            delta = step_update.get("text_delta")
            if isinstance(delta, str) and delta:
                text_chunks.append(delta)
                pending_text.append(delta)

    _flush_pending()
    streamed_text = "".join(text_chunks)
    combined_result = "\n".join(result_responses)
    final_message = combined_result if combined_result.strip() else streamed_text
    if combined_result.strip() and combined_result != streamed_text:
        trace_lines.append(combined_result)
    return invocations, final_message, "\n".join(trace_lines)


def _run_harness_subprocess(
    harness_name: str,
    cmd: list[str],
    staged: StagedWorkspace,
    timeout_seconds: int,
) -> tuple[int, str, str, bool]:
    """Run a harness CLI command inside staged workspace and return process outputs."""
    env = _build_run_env(staged)
    try:
        completed = subprocess.run(
            cmd,
            cwd=staged.workspace_dir,
            env=env,
            stdin=subprocess.DEVNULL,
            timeout=timeout_seconds,
            capture_output=True,
            text=True,
            errors="replace",
            check=False,
        )
        return completed.returncode, completed.stdout, completed.stderr, False
    except subprocess.TimeoutExpired as exc:
        return -1, _coerce_text(exc.stdout), _coerce_text(exc.stderr), True
    except OSError as exc:
        raise AdapterError(f"failed to execute {harness_name}: {exc}") from exc


def _execute_harness(
    *,
    case: CaseSpec,
    staged: StagedWorkspace,
    arm: str,
    harness_name: str,
    cmd: list[str],
    timeout_seconds: int,
    parse_stream: Callable[[str], tuple[list[ToolInvocation], str, str]],
) -> CanonicalTrace:
    """Execute a harness subprocess and return a normalized CanonicalTrace."""
    start = time.monotonic()
    exit_status, stdout_text, stderr_text, timed_out = _run_harness_subprocess(
        harness_name,
        cmd,
        staged,
        timeout_seconds,
    )
    duration = time.monotonic() - start

    invocations, final_message, full_trace_text = parse_stream(stdout_text)
    rate_limited = _detect_stream_rate_limit(stdout_text, stderr_text)
    snapshot = _snapshot_case_files(case, staged.workspace_dir)

    return CanonicalTrace(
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
    )


def _exclude_agents_from_git(workspace_dir: Path) -> None:
    """Ensure .agents/ is listed in .git/info/exclude when workspace_dir is a git repo."""
    git_dir = workspace_dir / ".git"
    if not git_dir.is_dir():
        return
    info_dir = git_dir / "info"
    info_dir.mkdir(parents=True, exist_ok=True)
    exclude_path = info_dir / "exclude"
    existing = exclude_path.read_text(encoding="utf-8") if exclude_path.is_file() else ""
    if ".agents/" not in existing.splitlines():
        prefix = "" if not existing or existing.endswith("\n") else "\n"
        exclude_path.write_text(f"{existing}{prefix}.agents/\n", encoding="utf-8")


def _stage_agy_with_arm(workspace_dir: Path, repo_root: Path) -> None:
    """Stage .agents/skills.json, optional AGENTS.md, and git exclude for with arm."""
    agents_dir = workspace_dir / ".agents"
    agents_dir.mkdir(parents=True, exist_ok=True)
    skills_path = str((Path(repo_root) / "skills").resolve())
    skills_config = {"entries": [{"path": skills_path}]}
    (agents_dir / "skills.json").write_text(
        json.dumps(skills_config, indent=2) + "\n",
        encoding="utf-8",
    )

    rules_src = Path(repo_root) / ".agents" / "rules" / "AGENTS.md"
    if rules_src.is_file():
        rules_dst = agents_dir / "rules" / "AGENTS.md"
        rules_dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(rules_src, rules_dst)

    _exclude_agents_from_git(workspace_dir)


class ClaudeAdapter(HarnessAdapter):
    """Harness adapter for the Claude Code CLI."""

    name = "claude"

    def check_available(self, binary_path: str | None = None) -> Path:
        """Return the resolved path to the claude binary."""
        return _resolve_binary(self.name, binary_path)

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


class AgyAdapter(HarnessAdapter):
    """Harness adapter for the Antigravity CLI."""

    name = "agy"

    def check_available(self, binary_path: str | None = None) -> Path:
        """Return the resolved path to the agy binary."""
        return _resolve_binary(self.name, binary_path)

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
            _stage_agy_with_arm(staged.workspace_dir, options.repo_root)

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

        return _execute_harness(
            case=case,
            staged=staged,
            arm=arm,
            harness_name=self.name,
            cmd=cmd,
            timeout_seconds=options.timeout_seconds,
            parse_stream=_parse_agy_stream,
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


def is_rate_limited(text: str) -> bool:
    """Return whether raw harness output indicates an upstream rate limit."""
    return bool(text) and _RATE_LIMIT_RE.search(text) is not None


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
            if (
                event.get("api_error_status") == 429
                or event.get("error") == "rate_limit"
                or is_rate_limited(json.dumps(event))
            ):
                return True

    return False


register_adapter(ClaudeAdapter())
register_adapter(AgyAdapter())
