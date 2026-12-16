#!/usr/bin/env python3
"""Antigravity lifecycle hook adapter delegating to existing Claude hook scripts."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Sequence

SubprocessRunner = Callable[
    [Sequence[str], str, dict[str, str], str, float],
    tuple[int, str, str],
]

_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_SKILL_PATH_RE = re.compile(
    r"(?:^|[/\\])skills[/\\]([A-Za-z0-9._-]+)[/\\]SKILL\.md$"
)
_HOOK_TIMEOUT_SEC = 10.0
_GIT_TIMEOUT_SEC = 2.0
_SKILL_NOTE_TRIGGERS = ("Skill(", "Skill tool", "`Skill`")
_AGY_SKILL_NOTE = (
    "[Antigravity runtime] Whenever a gate or instruction asks for "
    "Skill(<name>) or the `Skill` tool, call `read_file` on the exact "
    "`SKILL.md` path listed in `<skills>` (falling back to "
    "`skills/<name>/SKILL.md` only inside this repo)."
)


@dataclass(frozen=True)
class _EventContext:
    effective_cwd: str
    session_id: str
    conv_id: str
    is_subagent: bool
    state_dir: Path
    hook_env: dict[str, str]
    hooks_dir: Path
    runner: SubprocessRunner


def _default_runner(
    cmd: Sequence[str],
    cwd: str,
    env: dict[str, str],
    stdin_text: str,
    timeout: float,
) -> tuple[int, str, str]:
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


def _resolve_cwd(payload: dict[str, Any]) -> str:
    raw_cwd = _as_str(payload.get("cwd"))
    if raw_cwd.strip() and os.path.isdir(raw_cwd):
        return raw_cwd
    return os.getcwd()


def _resolve_project_dir(effective_cwd: str) -> str:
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


def _resolve_state_dir(payload: dict[str, Any], effective_cwd: str) -> Path:
    artifact_dir = _as_str(payload.get("artifactDirectoryPath"))
    if artifact_dir.strip():
        state_dir = Path(artifact_dir) / "scratch" / "sts-hooks"
        try:
            state_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        return state_dir
    return Path(effective_cwd) / ".claude"


def _build_context(
    payload: dict[str, Any],
    hooks_dir: Path,
    runner: SubprocessRunner,
) -> _EventContext:
    effective_cwd = _resolve_cwd(payload)
    conv_id = _as_str(payload.get("conversationId"))
    root_id = _as_str(payload.get("rootConversationId"))
    is_subagent = bool(root_id and conv_id and conv_id != root_id)
    session_id = root_id or conv_id
    state_dir = _resolve_state_dir(payload, effective_cwd)
    project_dir = _resolve_project_dir(effective_cwd)

    hook_env = os.environ.copy()
    hook_env["BOOTSTRAP_GATE_STATE_DIR"] = str(state_dir)
    hook_env["CLAUDE_PROJECT_DIR"] = project_dir
    hook_env["BOOTSTRAP_GATE_MODE"] = "deny"

    return _EventContext(
        effective_cwd=effective_cwd,
        session_id=session_id,
        conv_id=conv_id,
        is_subagent=is_subagent,
        state_dir=state_dir,
        hook_env=hook_env,
        hooks_dir=hooks_dir,
        runner=runner,
    )


def _is_safe_id(value: str) -> bool:
    return bool(value and _SAFE_ID_RE.match(value))


def _extract_skill_name(raw_path: Any) -> str | None:
    if not isinstance(raw_path, str):
        return None
    match = _SKILL_PATH_RE.search(raw_path.strip())
    if not match:
        return None
    name = match.group(1)
    if name in (".", ".."):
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


def _invoke_hook_json(
    ctx: _EventContext,
    script_name: str,
    claude_payload: dict[str, Any],
) -> dict[str, Any] | None:
    script_path = ctx.hooks_dir / script_name
    if not script_path.is_file():
        return None
    try:
        returncode, stdout, _stderr = ctx.runner(
            ["bash", str(script_path)],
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


def _find_max_checkpoint_step(transcript_path: str) -> int | None:
    if not transcript_path:
        return None
    max_step: int | None = None
    try:
        with open(
            transcript_path, "r", encoding="utf-8", errors="replace"
        ) as handle:
            for raw_line in handle:
                line = raw_line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(entry, dict):
                    continue
                if (
                    entry.get("source") != "SYSTEM"
                    or entry.get("type") != "CHECKPOINT"
                    or entry.get("status") != "DONE"
                ):
                    continue
                idx = entry.get("step_index")
                if (
                    idx is not None
                    and isinstance(idx, int)
                    and not isinstance(idx, bool)
                ):
                    max_step = idx if max_step is None else max(max_step, idx)
    except OSError:
        return None
    return max_step


def _read_last_checkpoint(checkpoint_path: Path) -> int:
    try:
        raw = checkpoint_path.read_text(encoding="utf-8", errors="replace").strip()
        return int(raw)
    except (OSError, ValueError):
        return -1


def _write_last_checkpoint(checkpoint_path: Path, step_index: int) -> None:
    tmp_path: str | None = None
    try:
        checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(
            prefix=".last-checkpoint-tmp-",
            dir=str(checkpoint_path.parent),
        )
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(f"{step_index}\n")
        os.replace(tmp_path, checkpoint_path)
    except OSError:
        if tmp_path:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


def _detect_compaction(ctx: _EventContext, payload: dict[str, Any]) -> bool:
    if not _is_safe_id(ctx.session_id):
        return False
    transcript_path = _as_str(payload.get("transcriptPath"))
    max_step = _find_max_checkpoint_step(transcript_path)
    if max_step is None:
        return False
    checkpoint_path = ctx.state_dir / f".last-checkpoint-{ctx.session_id}"
    last_step = _read_last_checkpoint(checkpoint_path)
    if max_step > last_step:
        _write_last_checkpoint(checkpoint_path, max_step)
        return True
    return False


def _translate_edit_file(
    args: dict[str, Any],
    effective_cwd: str,
) -> tuple[str, dict[str, Any]]:
    resolved_path = _resolve_path(args.get("Path"), effective_cwd)
    edits = args.get("Edits")

    if isinstance(edits, list) and len(edits) >= 2:
        simulated = _read_text_safe(resolved_path)
        for entry in edits:
            if not isinstance(entry, dict):
                continue
            target = entry.get("Target")
            replacement = entry.get("Replacement")
            if isinstance(target, str) and isinstance(replacement, str):
                if target:
                    simulated = simulated.replace(target, replacement, 1)
                else:
                    simulated = simulated + replacement
        return "Write", {"file_path": resolved_path, "content": simulated}

    if isinstance(edits, list) and len(edits) == 1 and isinstance(edits[0], dict):
        target = _as_str(edits[0].get("Target"))
        replacement = _as_str(edits[0].get("Replacement"))
    else:
        target = _as_str(args.get("Target"))
        replacement = _as_str(args.get("Replacement"))

    existing_text = _read_text_safe(resolved_path)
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
    if args.get("Append"):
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


def _handle_session_start(
    ctx: _EventContext,
    payload: dict[str, Any],
) -> dict[str, Any]:
    if ctx.is_subagent:
        return {}
    claude_payload: dict[str, Any] = {
        "session_id": ctx.session_id,
        "cwd": ctx.effective_cwd,
        "source": "startup",
    }
    transcript_path = _as_str(payload.get("transcriptPath"))
    if transcript_path:
        claude_payload["transcript_path"] = transcript_path
    output = _invoke_hook_json(ctx, "session-start.sh", claude_payload)
    text = _format_injected_text([_extract_additional_context(output)])
    return _inject_response(text)


def _handle_pre_invocation(
    ctx: _EventContext,
    payload: dict[str, Any],
) -> dict[str, Any]:
    inv_num = payload.get("invocationNum")
    if ctx.is_subagent or isinstance(inv_num, bool) or inv_num != 0:
        return {}

    chunks: list[str] = []
    if _detect_compaction(ctx, payload):
        compact_payload: dict[str, Any] = {
            "session_id": ctx.session_id,
            "cwd": ctx.effective_cwd,
            "source": "compact",
        }
        transcript_path = _as_str(payload.get("transcriptPath"))
        if transcript_path:
            compact_payload["transcript_path"] = transcript_path
        compact_output = _invoke_hook_json(
            ctx, "session-start.sh", compact_payload
        )
        chunks.append(_extract_additional_context(compact_output))

    gate_payload = {
        "session_id": ctx.session_id,
        "cwd": ctx.effective_cwd,
    }
    for script_name in ("pre-message-gates.sh", "pre-message.sh"):
        output = _invoke_hook_json(ctx, script_name, gate_payload)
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
    raw_args = tool_call.get("args")
    args = raw_args if isinstance(raw_args, dict) else {}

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

    bootstrap_deny = _check_hook_deny(
        ctx, "bootstrap-gate-pre.sh", claude_payload
    )
    if bootstrap_deny is not None:
        return {"decision": "deny", "reason": bootstrap_deny}

    secondary_map = {
        "run_command": "shell-write-guard.sh",
        "edit_file": "inline-edit-guard.sh",
        "write_file": "inline-edit-guard.sh",
        "run_workflow": "workflow-model-guard.sh",
    }
    secondary_script = secondary_map.get(tool_name_raw)
    if secondary_script:
        secondary_deny = _check_hook_deny(ctx, secondary_script, claude_payload)
        if secondary_deny is not None:
            return {"decision": "deny", "reason": secondary_deny}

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
    raw_args = tool_call.get("args")
    args = raw_args if isinstance(raw_args, dict) else {}
    skill_name = _extract_skill_name(args.get("Path"))
    if not skill_name:
        return {}

    claude_payload = {
        "session_id": ctx.session_id,
        "cwd": ctx.effective_cwd,
        "tool_name": "Skill",
        "tool_input": {"skill": skill_name},
    }
    _invoke_hook_json(ctx, "bootstrap-gate-post.sh", claude_payload)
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
            hooks_dir
            if hooks_dir is not None
            else Path(__file__).resolve().parent.parent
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
