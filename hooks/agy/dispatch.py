#!/usr/bin/env python3
"""Antigravity lifecycle hook adapter delegating to existing Claude hook scripts."""

from __future__ import annotations

import json
import os
import sys

_TYPE_CHECKING = False
if _TYPE_CHECKING:
    from pathlib import Path
    from typing import Any, Callable, Sequence

    SubprocessRunner = Callable[
        [Sequence[str], str, dict[str, str], str, float],
        tuple[int, str, str],
    ]
else:
    SubprocessRunner = object

_SAFE_ID_CHARS = frozenset(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-"
)
_TELEMETRY_ENV = "STS_TELEMETRY_LOG"
_TELEMETRY_DETAIL_MAX = 200
_HOOK_TIMEOUT_SEC = 10.0
_GIT_TIMEOUT_SEC = 2.0
_SKILL_NOTE_TRIGGERS = ("Skill(", "Skill tool", "`Skill`")
_MANDATORY_BASE_SKILLS = frozenset(
    {"session-bootstrap", "honesty", "communication"}
)
_NON_USER_WAKEUP_AGENT_ID = "non-user-wakeup"
_AGY_SKILL_NOTE = (
    "[Antigravity runtime] Whenever a gate or instruction asks for "
    "Skill(<name>) or the `Skill` tool, call `read_file` on the exact "
    "`SKILL.md` path listed in `<skills>` (falling back to "
    "`skills/<name>/SKILL.md` only inside this repo)."
)
_SECONDARY_GUARD_MAP: dict[str, tuple[str, ...]] = {
    "run_command": ("shell-write-guard.sh", "outbound-hygiene-guard.sh"),
    "edit_file": ("inline-edit-guard.sh",),
    "write_file": ("inline-edit-guard.sh",),
    "run_workflow": ("workflow-model-guard.sh",),
}


class _EventContext:
    __slots__ = (
        "effective_cwd",
        "session_id",
        "conv_id",
        "is_subagent",
        "hooks_dir",
        "runner",
        "_payload",
        "_project_dir",
        "_state_dir",
        "_hook_env",
    )

    def __init__(
        self,
        effective_cwd: str,
        session_id: str,
        conv_id: str,
        is_subagent: bool,
        hooks_dir: str,
        runner: SubprocessRunner,
        payload: dict[str, Any],
    ) -> None:
        self.effective_cwd = effective_cwd
        self.session_id = session_id
        self.conv_id = conv_id
        self.is_subagent = is_subagent
        self.hooks_dir = hooks_dir
        self.runner = runner
        self._payload = payload
        self._project_dir: str | None = None
        self._state_dir: str | None = None
        self._hook_env: dict[str, str] | None = None

    @property
    def project_dir(self) -> str:
        if self._project_dir is None:
            self._project_dir = _resolve_project_dir(self.effective_cwd)
        return self._project_dir

    @property
    def state_dir(self) -> str:
        if self._state_dir is None:
            self._state_dir = _resolve_state_dir(self._payload, self)
        return self._state_dir

    @property
    def hook_env(self) -> dict[str, str]:
        if self._hook_env is None:
            env = os.environ.copy()
            env["BOOTSTRAP_GATE_STATE_DIR"] = self.state_dir
            env["CLAUDE_PROJECT_DIR"] = self.project_dir
            env["BOOTSTRAP_GATE_MODE"] = "deny"
            self._hook_env = env
        return self._hook_env


class _UserPromptState:
    __slots__ = ("step", "last_input", "pending_queued")

    def __init__(
        self,
        step: int = -1,
        last_input: str | None = None,
        pending_queued: bool = False,
    ) -> None:
        self.step = step
        self.last_input = last_input
        self.pending_queued = pending_queued


class _TranscriptScanState:
    __slots__ = ("inode", "offset", "checkpoint_step", "user_prompt_step")

    def __init__(
        self,
        inode: int = -1,
        offset: int = 0,
        checkpoint_step: int | None = None,
        user_prompt_step: int | None = None,
    ) -> None:
        self.inode = inode
        self.offset = offset
        self.checkpoint_step = checkpoint_step
        self.user_prompt_step = user_prompt_step


def _default_runner(
    cmd: Sequence[str],
    cwd: str,
    env: dict[str, str],
    stdin_text: str,
    timeout: float,
) -> tuple[int, str, str]:
    import subprocess

    proc = subprocess.run(
        list(cmd),
        cwd=cwd,
        env=env,
        input=stdin_text,
        text=True,
        capture_output=True,
        timeout=timeout,
    )
    return proc.returncode, proc.stdout, proc.stderr


def _as_str(value: Any) -> str:
    return value if isinstance(value, str) else ""


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _as_args(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _resolve_cwd(payload: dict[str, Any]) -> str:
    raw_cwd = _as_str(payload.get("cwd"))
    if raw_cwd.strip() and os.path.isdir(raw_cwd):
        return raw_cwd
    return os.getcwd()


def _resolve_project_dir(effective_cwd: str) -> str:
    import subprocess

    try:
        proc = subprocess.run(
            ["git", "-C", effective_cwd, "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            timeout=_GIT_TIMEOUT_SEC,
        )
        top = proc.stdout.strip()
        if proc.returncode == 0 and top:
            return top
    except (OSError, subprocess.SubprocessError):
        pass
    return effective_cwd


def _resolve_state_dir(payload: dict[str, Any], ctx: _EventContext) -> str:
    artifact_dir = _as_str(payload.get("artifactDirectoryPath"))
    if artifact_dir.strip():
        state_dir = os.path.join(artifact_dir, "scratch", "sts-hooks")
        try:
            os.makedirs(state_dir, exist_ok=True)
        except OSError:
            pass
        return state_dir
    return os.path.join(ctx.project_dir, ".claude")


def _build_context(
    payload: dict[str, Any],
    hooks_dir: str,
    runner: SubprocessRunner,
) -> _EventContext:
    effective_cwd = _resolve_cwd(payload)
    conv_id = _as_str(payload.get("conversationId"))
    root_id = _as_str(payload.get("rootConversationId"))
    is_subagent = bool(root_id and conv_id and conv_id != root_id)
    session_id = root_id or conv_id

    return _EventContext(
        effective_cwd=effective_cwd,
        session_id=session_id,
        conv_id=conv_id,
        is_subagent=is_subagent,
        hooks_dir=hooks_dir,
        runner=runner,
        payload=payload,
    )


def _is_safe_id(value: str) -> bool:
    return bool(value) and _SAFE_ID_CHARS.issuperset(value)


def _normalize_transcript_path_arg(raw_path: Any) -> str:
    """Unwrap one JSON string encoding around a transcript tool arg path."""
    if not isinstance(raw_path, str):
        return ""
    if len(raw_path) >= 2 and raw_path.startswith('"') and raw_path.endswith('"'):
        try:
            decoded = json.loads(raw_path)
        except ValueError:
            return raw_path
        if isinstance(decoded, str):
            return decoded
    return raw_path


def _extract_skill_name(raw_path: Any) -> str | None:
    if not isinstance(raw_path, str):
        return None
    stripped = raw_path.strip()
    if not stripped.endswith(("/SKILL.md", "\\SKILL.md")):
        return None
    prefix = stripped[:-9]
    sep_idx = max(prefix.rfind("/"), prefix.rfind("\\"))
    if sep_idx < 0:
        return None
    name = prefix[sep_idx + 1 :]
    if not name or name in (".", "..") or not _SAFE_ID_CHARS.issuperset(name):
        return None
    before_name = prefix[:sep_idx]
    if before_name != "skills" and not before_name.endswith(
        ("/skills", "\\skills")
    ):
        return None
    return name


def _resolve_path(raw_path: Any, effective_cwd: str) -> str:
    if not isinstance(raw_path, str) or not raw_path:
        return ""
    if os.path.isabs(raw_path):
        return raw_path
    return os.path.normpath(os.path.join(effective_cwd, raw_path))


def _read_text_safe(path_str: str) -> str:
    if not path_str:
        return ""
    try:
        with open(path_str, "r", encoding="utf-8", errors="replace") as handle:
            return handle.read()
    except OSError:
        return ""


def _atomic_write_text(
    target_path: str,
    content: str,
    tmp_prefix: str,
) -> None:
    """Atomically write content to target_path, failing open on OSError."""
    import tempfile

    tmp_path: str | None = None
    try:
        parent_dir = os.path.dirname(target_path)
        if parent_dir:
            os.makedirs(parent_dir, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(
            prefix=tmp_prefix,
            dir=parent_dir,
        )
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
        os.replace(tmp_path, target_path)
    except OSError:
        if tmp_path:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


def _invoke_hook_json(
    ctx: _EventContext,
    script_name: str,
    claude_payload: dict[str, Any],
) -> dict[str, Any] | None:
    script_path = os.path.join(ctx.hooks_dir, script_name)
    if not os.path.isfile(script_path):
        return None
    try:
        returncode, stdout, _stderr = ctx.runner(
            ["bash", script_path],
            ctx.effective_cwd,
            ctx.hook_env,
            json.dumps(claude_payload),
            _HOOK_TIMEOUT_SEC,
        )
    except Exception:
        return None
    if returncode != 0 or not stdout.strip():
        return None
    try:
        parsed = json.loads(stdout)
    except ValueError:
        return None
    return parsed if isinstance(parsed, dict) else None


def _extract_additional_context(hook_output: dict[str, Any] | None) -> str:
    if not hook_output:
        return ""
    specific = hook_output.get("hookSpecificOutput")
    if not isinstance(specific, dict):
        return ""
    context = specific.get("additionalContext")
    return context if isinstance(context, str) and context.strip() else ""


def _format_injected_text(chunks: Sequence[str]) -> str:
    non_empty = [chunk for chunk in chunks if chunk.strip()]
    if not non_empty:
        return ""
    combined = "\n\n".join(non_empty)
    if any(trigger in combined for trigger in _SKILL_NOTE_TRIGGERS):
        combined = f"{combined}\n\n{_AGY_SKILL_NOTE}"
    return combined


def _inject_response(text: str) -> dict[str, Any]:
    if not text:
        return {}
    return {"injectSteps": [{"systemMessage": {"systemMessage": text}}]}


def _parse_transcript_entry(raw_line: str) -> dict[str, Any] | None:
    """Parse one JSONL transcript line into a dict, failing open on bad data."""
    line = raw_line.strip()
    if not line:
        return None
    try:
        entry = json.loads(line)
    except ValueError:
        return None
    return entry if isinstance(entry, dict) else None


def _parse_checkpoint_step(raw_line: str) -> int | None:
    """Return step_index from a completed SYSTEM CHECKPOINT transcript line."""
    entry = _parse_transcript_entry(raw_line)
    if entry is None:
        return None
    if (
        entry.get("source") != "SYSTEM"
        or entry.get("type") != "CHECKPOINT"
        or entry.get("status") != "DONE"
    ):
        return None
    idx = entry.get("step_index")
    if _is_int(idx):
        return idx
    return None


def _max_step(current: int | None, candidate: int | None) -> int | None:
    if candidate is None:
        return current
    return candidate if current is None else max(current, candidate)


def _read_json_dict(path: str) -> dict[str, Any] | None:
    """Read a JSON object from path, or return None on missing/invalid data."""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as handle:
            data = json.loads(handle.read())
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _read_transcript_scan_state(state_path: str) -> _TranscriptScanState | None:
    """Read persisted incremental transcript scan state, or None on invalid data."""
    data = _read_json_dict(state_path)
    if data is None:
        return None
    inode = data.get("inode")
    offset = data.get("offset")
    checkpoint_step = data.get("checkpoint_step")
    user_prompt_step = data.get("user_prompt_step")
    if not _is_int(inode) or inode < 0 or not _is_int(offset) or offset < 0:
        return None
    if checkpoint_step is not None and not _is_int(checkpoint_step):
        return None
    if user_prompt_step is not None and not _is_int(user_prompt_step):
        return None
    return _TranscriptScanState(
        inode=inode,
        offset=offset,
        checkpoint_step=checkpoint_step,
        user_prompt_step=user_prompt_step,
    )


def _write_transcript_scan_state(
    state_path: str,
    state: _TranscriptScanState,
) -> None:
    """Atomically persist incremental transcript scan state, failing open on OSError."""
    payload = json.dumps(
        {
            "inode": state.inode,
            "offset": state.offset,
            "checkpoint_step": state.checkpoint_step,
            "user_prompt_step": state.user_prompt_step,
        }
    )
    _atomic_write_text(state_path, f"{payload}\n", ".transcript-scan-tmp-")


def _scan_transcript_from_offset(
    transcript_path: str,
    start_offset: int,
    checkpoint_step: int | None,
    user_prompt_step: int | None,
) -> tuple[bool, int, int | None, int | None]:
    """Scan complete lines from start_offset; return (ok, offset, cp, up)."""
    new_offset = start_offset
    try:
        with open(transcript_path, "rb") as handle:
            if start_offset > 0:
                handle.seek(start_offset)
            while True:
                raw_bytes = handle.readline()
                if not raw_bytes or not raw_bytes.endswith(b"\n"):
                    break
                new_offset += len(raw_bytes)
                raw_line = raw_bytes.decode("utf-8", errors="replace")
                checkpoint_step = _max_step(
                    checkpoint_step, _parse_checkpoint_step(raw_line)
                )
                user_prompt_step = _max_step(
                    user_prompt_step, _parse_user_prompt_step(raw_line)
                )
    except OSError:
        return False, start_offset, None, None
    return True, new_offset, checkpoint_step, user_prompt_step


def _scan_transcript_steps(
    ctx: _EventContext,
    transcript_path: str,
) -> tuple[bool, int | None, int | None]:
    """Incrementally scan transcript_path for max checkpoint and prompt steps."""
    if not transcript_path:
        return False, None, None
    try:
        st = os.stat(transcript_path)
    except OSError:
        return False, None, None

    state_path = (
        os.path.join(ctx.state_dir, f".transcript-scan-{ctx.session_id}")
        if _is_safe_id(ctx.session_id)
        else ""
    )
    saved = _read_transcript_scan_state(state_path) if state_path else None

    start_offset = 0
    checkpoint_step: int | None = None
    user_prompt_step: int | None = None
    if saved is not None and saved.inode == st.st_ino:
        if saved.offset == st.st_size:
            return True, saved.checkpoint_step, saved.user_prompt_step
        if st.st_size > saved.offset:
            start_offset = saved.offset
            checkpoint_step = saved.checkpoint_step
            user_prompt_step = saved.user_prompt_step

    ok, new_offset, checkpoint_step, user_prompt_step = (
        _scan_transcript_from_offset(
            transcript_path, start_offset, checkpoint_step, user_prompt_step
        )
    )
    if not ok:
        return False, None, None

    if state_path and (
        saved is None
        or saved.inode != st.st_ino
        or new_offset != saved.offset
    ):
        _write_transcript_scan_state(
            state_path,
            _TranscriptScanState(
                inode=st.st_ino,
                offset=new_offset,
                checkpoint_step=checkpoint_step,
                user_prompt_step=user_prompt_step,
            ),
        )
    return True, checkpoint_step, user_prompt_step


def _read_last_checkpoint(checkpoint_path: str) -> int:
    try:
        with open(
            checkpoint_path, "r", encoding="utf-8", errors="replace"
        ) as handle:
            raw = handle.read().strip()
        return int(raw)
    except (OSError, ValueError):
        return -1


def _write_last_checkpoint(checkpoint_path: str, step_index: int) -> None:
    _atomic_write_text(
        checkpoint_path, f"{step_index}\n", ".last-checkpoint-tmp-"
    )


def _extract_post_checkpoint_line_skills(
    raw_line: str,
    min_step: int,
) -> list[str]:
    """Return skill names from completed MODEL read_file calls after min_step."""
    entry = _parse_transcript_entry(raw_line)
    if entry is None:
        return []
    if entry.get("source") != "MODEL" or entry.get("status") != "DONE":
        return []
    idx = entry.get("step_index")
    if not _is_int(idx) or idx <= min_step:
        return []
    tool_calls = entry.get("tool_calls")
    if not isinstance(tool_calls, list):
        return []
    found: list[str] = []
    for call in tool_calls:
        if not isinstance(call, dict) or call.get("name") != "read_file":
            continue
        args = call.get("args")
        if not isinstance(args, dict):
            continue
        skill_name = _extract_skill_name(
            _normalize_transcript_path_arg(args.get("Path"))
        )
        if skill_name:
            found.append(skill_name)
    return found


def _find_post_checkpoint_skills(
    transcript_path: str,
    min_step: int,
) -> list[str]:
    """Return unique skill names reloaded at step_index > min_step in order."""
    if not transcript_path:
        return []
    try:
        with open(
            transcript_path, "r", encoding="utf-8", errors="replace"
        ) as handle:
            skills = [
                skill_name
                for raw_line in handle
                for skill_name in _extract_post_checkpoint_line_skills(
                    raw_line, min_step
                )
            ]
    except OSError:
        return []
    return list(dict.fromkeys(skills))


def _detect_compaction(
    ctx: _EventContext,
    max_step: int | None,
) -> int | None:
    if not _is_safe_id(ctx.session_id) or max_step is None:
        return None
    checkpoint_path = os.path.join(
        ctx.state_dir, f".last-checkpoint-{ctx.session_id}"
    )
    last_step = _read_last_checkpoint(checkpoint_path)
    if max_step > last_step:
        _write_last_checkpoint(checkpoint_path, max_step)
        return max_step
    return None


def _parse_user_prompt_step(raw_line: str) -> int | None:
    """Return step_index from a USER_EXPLICIT USER_INPUT transcript line."""
    entry = _parse_transcript_entry(raw_line)
    if entry is None:
        return None
    if entry.get("source") != "USER_EXPLICIT" or entry.get("type") != "USER_INPUT":
        return None
    idx = entry.get("step_index")
    return idx if _is_int(idx) else None


def _read_user_prompt_state(state_path: str) -> _UserPromptState:
    """Read persisted prompt-tracking state, defaulting on missing/invalid data."""
    data = _read_json_dict(state_path)
    if data is None:
        return _UserPromptState()
    step = data.get("step")
    last_input = data.get("input")
    pending_queued = data.get("pending_queued")
    if not _is_int(step):
        return _UserPromptState()
    if last_input is not None and not isinstance(last_input, str):
        return _UserPromptState()
    if not isinstance(pending_queued, bool):
        return _UserPromptState()
    return _UserPromptState(
        step=step,
        last_input=last_input,
        pending_queued=pending_queued,
    )


def _write_user_prompt_state(
    state_path: str,
    state: _UserPromptState,
) -> None:
    """Atomically persist prompt-tracking state, failing open on OSError."""
    payload = json.dumps(
        {
            "step": state.step,
            "input": state.last_input,
            "pending_queued": state.pending_queued,
        }
    )
    _atomic_write_text(state_path, f"{payload}\n", ".last-user-prompt-tmp-")


def _read_last_user_input(payload: dict[str, Any]) -> str | None:
    """Return non-empty lastUserInput string from payload, or None."""
    raw_input = payload.get("lastUserInput")
    return raw_input if isinstance(raw_input, str) and raw_input else None


def _next_user_prompt_state(
    prev: _UserPromptState,
    max_step: int | None,
    current_input: str | None,
) -> tuple[_UserPromptState | None, bool]:
    """Compute updated prompt state and whether the turn counts."""
    if (
        max_step is None
        and current_input is None
        and prev.step == -1
        and prev.last_input is None
    ):
        return None, True
    next_step = (
        max_step if (max_step is not None and max_step > prev.step) else prev.step
    )
    step_advanced = next_step > prev.step
    if current_input is not None and current_input != prev.last_input:
        pending = (not step_advanced) or prev.pending_queued
        return _UserPromptState(next_step, current_input, pending), True
    if step_advanced:
        next_state = _UserPromptState(next_step, prev.last_input, False)
        return next_state, not prev.pending_queued
    return None, False


def _should_count_user_prompt(
    ctx: _EventContext,
    payload: dict[str, Any],
    transcript_readable: bool,
    max_step: int | None,
) -> bool:
    """Return True when this PreInvocation turn represents a new user prompt."""
    if not _is_safe_id(ctx.session_id):
        return True
    current_input = _read_last_user_input(payload)
    if not transcript_readable and current_input is None:
        return True

    state_path = os.path.join(
        ctx.state_dir, f".last-user-prompt-{ctx.session_id}"
    )
    prev = _read_user_prompt_state(state_path)
    next_state, should_count = _next_user_prompt_state(prev, max_step, current_input)
    if next_state is not None:
        _write_user_prompt_state(state_path, next_state)
    return should_count


def _apply_simulated_edits(content: str, edits: Sequence[Any]) -> str:
    """Apply multi-hunk edit_file replacements sequentially in memory."""
    simulated = content
    for entry in edits:
        if not isinstance(entry, dict):
            continue
        target = entry.get("Target")
        replacement = entry.get("Replacement")
        if not isinstance(target, str) or not isinstance(replacement, str):
            continue
        if target:
            simulated = simulated.replace(target, replacement)
        else:
            simulated = simulated + replacement
    return simulated


def _translate_edit_file(
    args: dict[str, Any],
    effective_cwd: str,
) -> tuple[str, dict[str, Any]]:
    resolved_path = _resolve_path(args.get("Path"), effective_cwd)
    existing_text = _read_text_safe(resolved_path)
    edits = args.get("Edits")

    if isinstance(edits, list) and len(edits) >= 2:
        simulated = _apply_simulated_edits(existing_text, edits)
        return "Write", {"file_path": resolved_path, "content": simulated}

    if isinstance(edits, list) and len(edits) == 1 and isinstance(edits[0], dict):
        target = _as_str(edits[0].get("Target"))
        replacement = _as_str(edits[0].get("Replacement"))
    else:
        target = _as_str(args.get("Target"))
        replacement = _as_str(args.get("Replacement"))

    replace_all = bool(target) and existing_text.count(target) > 1
    return "Edit", {
        "file_path": resolved_path,
        "old_string": target,
        "new_string": replacement,
        "replace_all": replace_all,
    }


def _translate_write_file(
    args: dict[str, Any],
    effective_cwd: str,
) -> tuple[str, dict[str, Any]]:
    resolved_path = _resolve_path(args.get("Path"), effective_cwd)
    content = _as_str(args.get("Content"))
    if args.get("Append") is True:
        content = _read_text_safe(resolved_path) + content
    return "Write", {"file_path": resolved_path, "content": content}


def _translate_tool_call(
    tool_name: str,
    args: dict[str, Any],
    effective_cwd: str,
) -> tuple[str, dict[str, Any]]:
    if tool_name == "read_file":
        raw_path = args.get("Path")
        skill_name = _extract_skill_name(raw_path)
        if skill_name:
            return "Skill", {"skill": skill_name}
        return "Read", {"file_path": _resolve_path(raw_path, effective_cwd)}
    if tool_name == "run_command":
        return "Bash", {"command": _as_str(args.get("CommandLine"))}
    if tool_name == "edit_file":
        return _translate_edit_file(args, effective_cwd)
    if tool_name == "write_file":
        return _translate_write_file(args, effective_cwd)
    if tool_name == "invoke_subagent":
        return "Agent", {
            "subagent_type": _as_str(args.get("TypeName")),
            "description": _as_str(args.get("Role")),
            "prompt": _as_str(args.get("Prompt")),
            "model": _as_str(args.get("Model")),
        }
    if tool_name == "run_workflow":
        return "Workflow", {"script": _as_str(args.get("Script"))}
    return tool_name, dict(args)


def _rewrite_deny_reason(reason: str) -> str:
    rewritten = reason.replace(
        "Run Skill(session-bootstrap) before any other tool call.",
        "Call read_file on the session-bootstrap SKILL.md path listed in "
        "<skills> (falling back to skills/session-bootstrap/SKILL.md inside "
        "this repo) before any other tool call.",
    )
    rewritten = rewritten.replace(
        "Skill(session-bootstrap)",
        "session-bootstrap (via read_file)",
    )
    for skill_name in ("honesty", "communication"):
        rewritten = rewritten.replace(
            f"required peer skill ({skill_name}) yet. "
            "Invoke it with the Skill tool, then retry.",
            f"required peer skill ({skill_name}) yet. Call read_file on the "
            f"{skill_name} SKILL.md path listed in <skills> (falling back to "
            f"skills/{skill_name}/SKILL.md inside this repo), then retry.",
        )
    rewritten = rewritten.replace(
        "Invoke each with the Skill tool, then retry.",
        "Call read_file on each skill's SKILL.md path listed in <skills> "
        "(falling back to skills/<name>/SKILL.md inside this repo), then retry.",
    )
    rewritten = rewritten.replace(
        "the Skill tool",
        "read_file on the SKILL.md path in <skills>",
    )
    return rewritten


def _check_hook_deny(
    ctx: _EventContext,
    script_name: str,
    claude_payload: dict[str, Any],
) -> str | None:
    hook_output = _invoke_hook_json(ctx, script_name, claude_payload)
    if not hook_output:
        return None
    specific = hook_output.get("hookSpecificOutput")
    if not isinstance(specific, dict):
        return None
    if specific.get("permissionDecision") != "deny":
        return None
    reason = _as_str(specific.get("permissionDecisionReason"))
    return _rewrite_deny_reason(reason)


def _run_session_start_hook(
    ctx: _EventContext,
    payload: dict[str, Any],
    source: str,
) -> str:
    """Invoke session-start.sh for startup or compact and return additionalContext."""
    claude_payload: dict[str, Any] = {
        "session_id": ctx.session_id,
        "cwd": ctx.effective_cwd,
        "source": source,
    }
    transcript_path = _as_str(payload.get("transcriptPath"))
    if transcript_path:
        claude_payload["transcript_path"] = transcript_path
    output = _invoke_hook_json(ctx, "session-start.sh", claude_payload)
    return _extract_additional_context(output)


def _build_telemetry_line(
    ctx: _EventContext,
    kind: str,
    source: str,
    detail: str,
) -> bytes:
    """Return one schema-version-1 event as an ASCII JSON line with newline."""
    import datetime
    import uuid

    event = {
        "schema_version": "1",
        "event_id": uuid.uuid4().hex[:16],
        "ts": datetime.datetime.now(datetime.timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        ),
        "harness": "agy",
        "session_id": ctx.session_id,
        "kind": kind,
        "source": source,
        "detail": detail[:_TELEMETRY_DETAIL_MAX],
    }
    text = json.dumps(
        event,
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    )
    return (text + "\n").encode("ascii")


def _append_telemetry_line(log_path: str, line: bytes) -> None:
    """Append one line to log_path, skipping non-regular existing targets."""
    import stat

    try:
        target_stat: os.stat_result | None = os.stat(log_path)
    except FileNotFoundError:
        target_stat = None
    if target_stat is not None and not stat.S_ISREG(target_stat.st_mode):
        return
    fd = os.open(
        log_path,
        os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_NONBLOCK", 0),
        0o666,
    )
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return
        os.write(fd, line)
    finally:
        os.close(fd)


def _emit_telemetry(
    ctx: _EventContext,
    kind: str,
    source: str,
    detail: str,
) -> None:
    """Append one friction telemetry event when STS_TELEMETRY_LOG is set.

    Fail-open: never raises, never prints, never changes the caller's result.
    """
    try:
        log_path = os.environ.get(_TELEMETRY_ENV, "").strip()
        if not log_path or not _is_safe_id(ctx.session_id):
            return
        line = _build_telemetry_line(ctx, kind, source, detail)
        _append_telemetry_line(log_path, line)
    except Exception:
        return


def _handle_session_start(
    ctx: _EventContext,
    payload: dict[str, Any],
) -> dict[str, Any]:
    if ctx.is_subagent:
        return {}
    context = _run_session_start_hook(ctx, payload, "startup")
    response = _inject_response(_format_injected_text([context]))
    _emit_telemetry(
        ctx, "session_start", "agy-dispatch", "SessionStart startup"
    )
    return response


def _record_loaded_skill(ctx: _EventContext, skill_name: str) -> None:
    """Invoke bootstrap-gate-post.sh for a loaded skill in the main session."""
    claude_payload = {
        "session_id": ctx.session_id,
        "cwd": ctx.effective_cwd,
        "tool_name": "Skill",
        "tool_input": {"skill": skill_name},
    }
    _invoke_hook_json(ctx, "bootstrap-gate-post.sh", claude_payload)


def _handle_pre_invocation(
    ctx: _EventContext,
    payload: dict[str, Any],
) -> dict[str, Any]:
    inv_num = payload.get("invocationNum")
    if ctx.is_subagent or isinstance(inv_num, bool) or inv_num != 0:
        return {}

    chunks: list[str] = []
    transcript_path = _as_str(payload.get("transcriptPath"))
    transcript_readable, max_checkpoint_step, max_prompt_step = (
        _scan_transcript_steps(ctx, transcript_path)
        if _is_safe_id(ctx.session_id)
        else (False, None, None)
    )
    compaction_step = _detect_compaction(ctx, max_checkpoint_step)
    if compaction_step is not None:
        _emit_telemetry(
            ctx,
            "compaction",
            "agy-dispatch",
            f"compaction detected at checkpoint step {compaction_step}",
        )
        compact_context = _run_session_start_hook(ctx, payload, "compact")
        reloaded_skills = _find_post_checkpoint_skills(
            transcript_path, compaction_step
        )
        for skill_name in reloaded_skills:
            _record_loaded_skill(ctx, skill_name)
        if not _MANDATORY_BASE_SKILLS.issubset(reloaded_skills):
            chunks.append(compact_context)

    count_prompt = _should_count_user_prompt(
        ctx, payload, transcript_readable, max_prompt_step
    )
    gate_payload = {
        "session_id": ctx.session_id,
        "cwd": ctx.effective_cwd,
    }
    gates_input = (
        gate_payload
        if count_prompt
        else dict(gate_payload, agent_id=_NON_USER_WAKEUP_AGENT_ID)
    )
    for script_name, script_payload in (
        ("pre-message-gates.sh", gates_input),
        ("pre-message.sh", gate_payload),
    ):
        output = _invoke_hook_json(ctx, script_name, script_payload)
        chunks.append(_extract_additional_context(output))

    return _inject_response(_format_injected_text(chunks))


def _handle_pre_tool_use(
    ctx: _EventContext,
    payload: dict[str, Any],
) -> dict[str, Any]:
    tool_call = payload.get("toolCall")
    if not isinstance(tool_call, dict):
        return {"decision": "allow"}
    tool_name_raw = tool_call.get("name")
    if not isinstance(tool_name_raw, str):
        return {"decision": "allow"}
    args = _as_args(tool_call.get("args"))

    claude_tool, claude_input = _translate_tool_call(
        tool_name_raw, args, ctx.effective_cwd
    )
    claude_payload: dict[str, Any] = {
        "session_id": ctx.session_id,
        "cwd": ctx.effective_cwd,
        "tool_name": claude_tool,
        "tool_input": claude_input,
    }
    if ctx.is_subagent:
        claude_payload["agent_id"] = ctx.conv_id

    guard_scripts = ["bootstrap-gate-pre.sh"]
    guard_scripts.extend(_SECONDARY_GUARD_MAP.get(tool_name_raw, ()))

    for script_name in guard_scripts:
        deny_reason = _check_hook_deny(ctx, script_name, claude_payload)
        if deny_reason is not None:
            _emit_telemetry(
                ctx, "gate_denied", script_name, f"denied tool {tool_name_raw}"
            )
            return {"decision": "deny", "reason": deny_reason}

    _emit_telemetry(
        ctx, "gate_allowed", "agy-dispatch", f"allowed tool {tool_name_raw}"
    )
    return {"decision": "allow"}


def _handle_post_tool_use(
    ctx: _EventContext,
    payload: dict[str, Any],
) -> dict[str, Any]:
    if payload.get("error") or ctx.is_subagent:
        return {}
    tool_call = payload.get("toolCall")
    if not isinstance(tool_call, dict) or tool_call.get("name") != "read_file":
        return {}
    args = _as_args(tool_call.get("args"))
    skill_name = _extract_skill_name(args.get("Path"))
    if not skill_name:
        return {}

    _record_loaded_skill(ctx, skill_name)
    _emit_telemetry(ctx, "skill_load", "agy-dispatch", f"skill loaded: {skill_name}")
    return {}


def _fail_open_result(event_name: Any) -> dict[str, Any]:
    if event_name == "PreToolUse":
        return {"decision": "allow"}
    return {}


def handle_event(
    payload: dict[str, Any],
    *,
    hooks_dir: Path | None = None,
    runner: SubprocessRunner | None = None,
) -> dict[str, Any]:
    """Translate an Antigravity hook event payload and dispatch hook scripts."""
    if not isinstance(payload, dict):
        return {}
    event_name = payload.get("hookEventName")
    try:
        resolved_hooks_dir = (
            os.path.realpath(os.fspath(hooks_dir))
            if hooks_dir is not None
            else os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
        )
        resolved_runner = runner if runner is not None else _default_runner
        ctx = _build_context(payload, resolved_hooks_dir, resolved_runner)

        if event_name == "SessionStart":
            return _handle_session_start(ctx, payload)
        if event_name == "PreInvocation":
            return _handle_pre_invocation(ctx, payload)
        if event_name == "PreToolUse":
            return _handle_pre_tool_use(ctx, payload)
        if event_name == "PostToolUse":
            return _handle_post_tool_use(ctx, payload)
        return {}
    except Exception:
        return _fail_open_result(event_name)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for the Antigravity lifecycle hook adapter."""
    _ = argv
    event_name: Any = None
    try:
        raw = sys.stdin.read()
        if not raw.strip():
            print(json.dumps({}))
            return 0
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            print(json.dumps({}))
            return 0
        event_name = payload.get("hookEventName")
        result = handle_event(payload)
    except Exception:
        result = _fail_open_result(event_name)
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
