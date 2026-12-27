#!/usr/bin/env python3
"""Unit and integration tests for hooks.agy.dispatch."""

from __future__ import annotations

import atexit
import builtins
import contextlib
import importlib.util
import io
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import unittest
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any, Sequence
from unittest import mock

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from hooks.agy import dispatch  # noqa: E402

HOOKS_DIR = Path(__file__).resolve().parents[2]


def _init_git_repo(repo_dir: Path, files: dict[str, str]) -> None:
    """Create a committed git repository with the given relative files."""
    subprocess.run(["git", "init", "-q"], cwd=str(repo_dir), check=True)
    subprocess.run(
        ["git", "config", "user.name", "Test User"],
        cwd=str(repo_dir),
        check=True,
    )
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"],
        cwd=str(repo_dir),
        check=True,
    )
    for rel_path, content in files.items():
        full_path = repo_dir / rel_path
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_text(content, encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=str(repo_dir), check=True)
    subprocess.run(
        ["git", "-c", "commit.gpgsign=false", "commit", "-q", "-m", "initial commit"],
        cwd=str(repo_dir),
        check=True,
    )


_DEFAULT_WORKSPACE_FILES: dict[str, str] = {
    "tracked.py": "print('hello')\n",
    "notes.md": "# Notes\ninitial line\n",
}
_TEMPLATE_REPO_DIR: Path | None = None
_SAFE_HOOK_ID_RE = re.compile(r"\A[A-Za-z0-9._-]+\Z")
_RELOAD_ROLE_NAMES = frozenset({"running-a-sprint", "sprint-close-out"})
_RELOAD_ACTION_NAMES = (
    "subagent-driven-development",
    "using-git-worktrees",
    "versioning",
    "verification-before-completion",
    "writing-skills",
)
_SKILL_RELOAD_PATH_RE = re.compile(
    r"(?:^|/)(?:skills/[^/]+/(?:SKILL\.md|references/.*\.md)"
    r"|agents/(?!README\.md$)[^/]+\.md)$"
)
_BASH_START_RE = r"(?:^|[;&|(])\s*(?:[A-Za-z_][A-Za-z0-9_]*=\S*\s+)*"
_BASH_END_RE = r"(?:$|[ \t;&|)])"
_BASH_COMMIT_RE = re.compile(
    _BASH_START_RE
    + r"git\s+(?:(?:(?:-C|-c)\s+\S+|--git-dir=\S+|--work-tree=\S+|--no-pager|-P)\s+)*commit"
    + _BASH_END_RE
)
_BASH_PR_RE = re.compile(
    _BASH_START_RE + r"gh\s+(?:(?:-R|--repo)\s+\S+\s+)*pr\s+create" + _BASH_END_RE
)
_SKILL_FLAG_MAP = {
    "session-bootstrap": "bootstrap",
    "honesty": "honesty",
    "communication": "communication",
}


def _get_default_template_repo() -> Path:
    """Create and cache a committed git repo for default workspaces."""
    global _TEMPLATE_REPO_DIR
    if _TEMPLATE_REPO_DIR is None:
        tmp_dir = tempfile.mkdtemp(prefix="sts-dispatch-template-")
        atexit.register(shutil.rmtree, tmp_dir, True)
        template_repo = Path(tmp_dir) / "repo"
        template_repo.mkdir(parents=True, exist_ok=True)
        _init_git_repo(template_repo, _DEFAULT_WORKSPACE_FILES)
        _TEMPLATE_REPO_DIR = template_repo
    return _TEMPLATE_REPO_DIR


def _resolve_fake_state_dir(env: dict[str, str]) -> Path | None:
    raw_dir = env.get("BOOTSTRAP_GATE_STATE_DIR", "").strip()
    if raw_dir:
        return Path(raw_dir)
    project_dir = env.get("CLAUDE_PROJECT_DIR", "").strip()
    if project_dir:
        return Path(project_dir) / ".claude"
    return None


def _parse_hook_input(stdin_text: str) -> dict[str, Any] | None:
    if not stdin_text:
        return None
    try:
        parsed = json.loads(stdin_text)
    except ValueError:
        return None
    return parsed if isinstance(parsed, dict) else None


def _hook_context_response(event_name: str, context: str) -> tuple[int, str, str]:
    body = {
        "hookSpecificOutput": {
            "hookEventName": event_name,
            "additionalContext": context,
        }
    }
    return (0, json.dumps(body), "")


def _hook_deny_response(reason: str) -> tuple[int, str, str]:
    body = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }
    return (0, json.dumps(body), "")


def _extract_hook_session_id(data: dict[str, Any]) -> str:
    """Extract session_id matching bash $(jq -r '.session_id // empty') trailing-newline strip."""
    sid = data.get("session_id")
    if not isinstance(sid, str):
        return ""
    return sid.rstrip("\n")


def _fake_session_start(
    data: dict[str, Any],
    state_dir: Path | None,
) -> tuple[int, str, str]:
    sid = _extract_hook_session_id(data)
    agent_id = data.get("agent_id") or ""
    source = data.get("source") if isinstance(data.get("source"), str) else ""
    reload_written = False
    reload_roles: list[str] = []
    if (
        not agent_id
        and isinstance(sid, str)
        and _SAFE_HOOK_ID_RE.fullmatch(sid)
        and state_dir is not None
    ):
        state_dir.mkdir(parents=True, exist_ok=True)
        for flag_name in ("bootstrap", "honesty", "communication"):
            (state_dir / f".{flag_name}-pending-{sid}").write_text("", encoding="utf-8")
        (state_dir / f".prompt-count-{sid}").unlink(missing_ok=True)
        loaded_file = state_dir / f".skills-loaded-{sid}"
        pending_file = state_dir / f".reload-pending-{sid}"
        fresh_file = state_dir / f".reload-fresh-{sid}"
        if source in ("compact", "resume"):
            fresh_file.unlink(missing_ok=True)
            if loaded_file.is_file():
                for line in loaded_file.read_text(encoding="utf-8").splitlines():
                    if line in _RELOAD_ROLE_NAMES and line not in reload_roles:
                        reload_roles.append(line)
            reload_set = reload_roles + list(_RELOAD_ACTION_NAMES)
            pending_file.write_text("\n".join(reload_set) + "\n", encoding="utf-8")
            reload_written = True
        else:
            loaded_file.unlink(missing_ok=True)
            pending_file.write_text(
                "\n".join(_RELOAD_ACTION_NAMES) + "\n", encoding="utf-8"
            )
            fresh_file.write_text("", encoding="utf-8")
    if source in ("compact", "resume"):
        reload_note = " Reload guard active." if reload_written else ""
        context = (
            f"[CONTINUATION: source={source}] Context compacted. "
            f"Run Skill(session-bootstrap), honesty, communication.{reload_note}"
        )
    else:
        context = "Skill(session-bootstrap) startup guidance."
    return _hook_context_response("SessionStart", context)


def _fake_bootstrap_gate_post(
    data: dict[str, Any],
    state_dir: Path | None,
) -> tuple[int, str, str]:
    if data.get("agent_id") or data.get("tool_name") != "Skill":
        return (0, "", "")
    sid = _extract_hook_session_id(data)
    if (
        state_dir is None
        or not isinstance(sid, str)
        or not _SAFE_HOOK_ID_RE.fullmatch(sid)
    ):
        return (0, "", "")
    (state_dir / f".prompt-count-{sid}").unlink(missing_ok=True)
    tool_input = data.get("tool_input")
    raw_skill = tool_input.get("skill") if isinstance(tool_input, dict) else ""
    skill = raw_skill.rsplit(":", 1)[-1] if isinstance(raw_skill, str) else ""
    if skill and _SAFE_HOOK_ID_RE.fullmatch(skill):
        loaded_file = state_dir / f".skills-loaded-{sid}"
        existing = (
            loaded_file.read_text(encoding="utf-8").splitlines()
            if loaded_file.is_file()
            else []
        )
        if skill not in existing:
            loaded_file.write_text(
                "\n".join(existing + [skill]) + "\n", encoding="utf-8"
            )
        pending_file = state_dir / f".reload-pending-{sid}"
        if pending_file.is_file():
            remaining = [
                line
                for line in pending_file.read_text(encoding="utf-8").splitlines()
                if line != skill
            ]
            if remaining:
                pending_file.write_text("\n".join(remaining) + "\n", encoding="utf-8")
            else:
                pending_file.unlink(missing_ok=True)
                (state_dir / f".reload-fresh-{sid}").unlink(missing_ok=True)
    flag_name = _SKILL_FLAG_MAP.get(skill)
    if flag_name:
        (state_dir / f".{flag_name}-pending-{sid}").unlink(missing_ok=True)
    return (0, "", "")


def _fake_reload_holds_call(
    pending_name: str,
    tool_name: str,
    target_path: str,
    bash_hit: bool,
) -> bool:
    if pending_name in _RELOAD_ROLE_NAMES:
        return tool_name != "Bash"
    if pending_name in ("versioning", "verification-before-completion"):
        return tool_name == "Bash" and bash_hit
    if pending_name in ("subagent-driven-development", "using-git-worktrees"):
        return tool_name == "Agent"
    if pending_name == "writing-skills":
        return tool_name != "Agent" and bool(
            _SKILL_RELOAD_PATH_RE.search(target_path)
        )
    return False


def _fake_bootstrap_gate_pre(
    data: dict[str, Any],
    state_dir: Path | None,
) -> tuple[int, str, str]:
    if data.get("agent_id"):
        return (0, "", "")
    sid = _extract_hook_session_id(data)
    if (
        state_dir is None
        or not isinstance(sid, str)
        or not _SAFE_HOOK_ID_RE.fullmatch(sid)
    ):
        return (0, "", "")
    tool_name = data.get("tool_name") or ""
    tool_input = data.get("tool_input") if isinstance(data.get("tool_input"), dict) else {}
    raw_skill = tool_input.get("skill") or ""
    skill = raw_skill.rsplit(":", 1)[-1] if isinstance(raw_skill, str) else ""
    is_bootstrap = tool_name == "Skill" and skill == "session-bootstrap"
    if (state_dir / f".bootstrap-pending-{sid}").is_file() and not is_bootstrap:
        return _hook_deny_response(
            "bootstrap-gate: this session has not completed Skill(session-bootstrap) yet. "
            "Run Skill(session-bootstrap) before any other tool call."
        )
    if tool_name not in ("Edit", "Write", "NotebookEdit", "Agent", "Bash"):
        return (0, "", "")
    pending_file = state_dir / f".reload-pending-{sid}"
    if not pending_file.is_file():
        return (0, "", "")
    pending_names = [
        line for line in pending_file.read_text(encoding="utf-8").splitlines() if line
    ]
    if not pending_names:
        return (0, "", "")
    raw_cmd = tool_input.get("command") if isinstance(tool_input.get("command"), str) else ""
    stripped_cmd = re.sub(r'"[^"]*"|\'[^\']*\'', "Q", raw_cmd.replace("\n", ";"))
    bash_hit = tool_name == "Bash" and bool(
        _BASH_COMMIT_RE.search(stripped_cmd) or _BASH_PR_RE.search(stripped_cmd)
    )
    target_path = ""
    if tool_name not in ("Agent", "Bash"):
        for key in ("file_path", "notebook_path"):
            val = tool_input.get(key)
            if isinstance(val, str) and val:
                target_path = val
                break
    missing: list[str] = []
    has_action = False
    for name in pending_names:
        if name in missing or not _fake_reload_holds_call(
            name, tool_name, target_path, bash_hit
        ):
            continue
        missing.append(name)
        if name not in _RELOAD_ROLE_NAMES:
            has_action = True
    if not missing:
        return (0, "", "")
    noun = "skill" if len(missing) == 1 else "skills"
    verb = "is" if len(missing) == 1 else "are"
    if has_action and (state_dir / f".reload-fresh-{sid}").is_file():
        when = "required for this action in this session"
        state_word = "loaded"
    elif has_action:
        when = "needed after the last compaction or resume"
        state_word = "re-invoked"
    else:
        when = "loaded before the last compaction or resume"
        state_word = "re-invoked"
    return _hook_deny_response(
        f"reload-gate: {len(missing)} {noun} {when} {verb} not {state_word} yet: "
        f"{', '.join(missing)}. Invoke each with the Skill tool, then retry."
    )


def _fake_pre_message_gates(
    data: dict[str, Any],
    state_dir: Path | None,
) -> tuple[int, str, str]:
    sid = _extract_hook_session_id(data)
    agent_id = data.get("agent_id") or ""
    pending = True
    if (
        isinstance(sid, str)
        and _SAFE_HOOK_ID_RE.fullmatch(sid)
        and state_dir is not None
        and state_dir.is_dir()
    ):
        pending = (state_dir / f".bootstrap-pending-{sid}").is_file()
    advisory = ""
    if not pending and not agent_id and state_dir is not None:
        count_file = state_dir / f".prompt-count-{sid}"
        count = 0
        if count_file.is_file():
            raw_count = count_file.read_text(encoding="utf-8", errors="replace").splitlines()[0] if count_file.stat().st_size > 0 else ""
            if re.fullmatch(r"[0-9]{1,9}", raw_count.strip()):
                count = int(raw_count.strip())
        if not count_file.is_dir():
            new_count = count + 1
            count_file.write_text(f"{new_count}\n", encoding="utf-8")
            if new_count >= 3:
                advisory = (
                    f"[SKILL-REFRESH: {new_count} prompts since last skill load"
                    " -- reload the skill for your active task before acting.]"
                )
    content = "Bootstrap Gate: Skill(session-bootstrap) required.\n" if pending else advisory
    if not content:
        return (0, "", "")
    return _hook_context_response("UserPromptSubmit", content)


def _fake_pre_message(
    data: dict[str, Any],
    state_dir: Path | None,
) -> tuple[int, str, str]:
    sid = _extract_hook_session_id(data)
    pending = True
    if (
        isinstance(sid, str)
        and _SAFE_HOOK_ID_RE.fullmatch(sid)
        and state_dir is not None
        and state_dir.is_dir()
    ):
        pending = (
            (state_dir / f".honesty-pending-{sid}").is_file()
            or (state_dir / f".communication-pending-{sid}").is_file()
        )
    if not pending:
        return (0, "", "")
    return _hook_context_response(
        "UserPromptSubmit",
        "Honesty Gate -- Skill(honesty) and Skill(communication) required.\n",
    )


_FAKE_HOOK_HANDLERS: dict[
    str, Callable[[dict[str, Any], Path | None], tuple[int, str, str]]
] = {
    "session-start.sh": _fake_session_start,
    "bootstrap-gate-post.sh": _fake_bootstrap_gate_post,
    "bootstrap-gate-pre.sh": _fake_bootstrap_gate_pre,
    "pre-message-gates.sh": _fake_pre_message_gates,
    "pre-message.sh": _fake_pre_message,
}


def _fake_hook_runner(
    cmd: Sequence[str],
    _cwd: str,
    env: dict[str, str],
    stdin_text: str,
    _timeout: float,
) -> tuple[int, str, str]:
    """In-process stateful fake mirroring hook script state-dir side effects and JSON."""
    script_name = Path(cmd[1]).name if len(cmd) > 1 else ""
    handler = _FAKE_HOOK_HANDLERS.get(script_name)
    if handler is None:
        return (0, "", "")
    data = _parse_hook_input(stdin_text)
    if data is None:
        return (0, "", "")
    return handler(data, _resolve_fake_state_dir(env))


class _DispatchWorkspaceMixin:
    """Shared isolated git repo and artifact state setup for dispatch tests."""

    def _create_workspace(
        self,
        files: dict[str, str] | None = None,
    ) -> tuple[Path, Path, Path, Path]:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        repo_dir = root / "repo"
        if files is None:
            shutil.copytree(_get_default_template_repo(), repo_dir)
        else:
            repo_dir.mkdir(parents=True, exist_ok=True)
            _init_git_repo(repo_dir, files)
        artifact_dir = root / "artifacts"
        artifact_dir.mkdir(parents=True, exist_ok=True)
        transcript_path = root / "transcript.jsonl"
        transcript_path.write_text("", encoding="utf-8")
        state_dir = artifact_dir / "scratch" / "sts-hooks"
        return repo_dir, artifact_dir, transcript_path, state_dir

    @staticmethod
    def _base_payload(
        event_name: str,
        *,
        cwd: Path,
        artifact_dir: Path,
        conv_id: str = "conv-main-alpha",
        root_id: str = "conv-main-alpha",
    ) -> dict[str, Any]:
        return {
            "hookEventName": event_name,
            "conversationId": conv_id,
            "rootConversationId": root_id,
            "artifactDirectoryPath": str(artifact_dir),
            "cwd": str(cwd),
        }

    @classmethod
    def _read_skill_post_payload(
        cls,
        skill_name: str,
        *,
        cwd: Path,
        artifact_dir: Path,
        conv_id: str = "conv-main-alpha",
        root_id: str = "conv-main-alpha",
        error: str = "",
    ) -> dict[str, Any]:
        payload = cls._base_payload(
            "PostToolUse",
            cwd=cwd,
            artifact_dir=artifact_dir,
            conv_id=conv_id,
            root_id=root_id,
        )
        payload["toolCall"] = {
            "name": "read_file",
            "args": {"Path": f"/workspace/skills/{skill_name}/SKILL.md"},
        }
        payload["error"] = error
        return payload

    @classmethod
    def _clear_skills(
        cls,
        skills: list[str],
        *,
        cwd: Path,
        artifact_dir: Path,
        conv_id: str = "conv-main-alpha",
        runner: dispatch.SubprocessRunner | None = None,
    ) -> None:
        for skill in skills:
            dispatch.handle_event(
                cls._read_skill_post_payload(
                    skill,
                    cwd=cwd,
                    artifact_dir=artifact_dir,
                    conv_id=conv_id,
                    root_id=conv_id,
                ),
                hooks_dir=HOOKS_DIR,
                runner=runner,
            )

    @classmethod
    def _start_session(
        cls,
        *,
        cwd: Path,
        artifact_dir: Path,
        conv_id: str = "conv-main-alpha",
        root_id: str | None = None,
        runner: dispatch.SubprocessRunner | None = _fake_hook_runner,
    ) -> dict[str, Any]:
        return dispatch.handle_event(
            cls._base_payload(
                "SessionStart",
                cwd=cwd,
                artifact_dir=artifact_dir,
                conv_id=conv_id,
                root_id=conv_id if root_id is None else root_id,
            ),
            hooks_dir=HOOKS_DIR,
            runner=runner,
        )

    @classmethod
    def _start_and_clear_bootstrap(
        cls,
        *,
        cwd: Path,
        artifact_dir: Path,
        conv_id: str = "conv-main-alpha",
    ) -> None:
        cls._start_session(cwd=cwd, artifact_dir=artifact_dir, conv_id=conv_id)
        cls._clear_skills(
            ["session-bootstrap"],
            cwd=cwd,
            artifact_dir=artifact_dir,
            conv_id=conv_id,
            runner=_fake_hook_runner,
        )

    @classmethod
    def _setup_compacted_session(
        cls,
        *,
        cwd: Path,
        artifact_dir: Path,
        transcript_path: Path,
        conv_id: str = "conv-main-alpha",
    ) -> None:
        cls._start_session(cwd=cwd, artifact_dir=artifact_dir, conv_id=conv_id)
        cls._clear_skills(
            ["session-bootstrap", "honesty", "communication"],
            cwd=cwd,
            artifact_dir=artifact_dir,
            conv_id=conv_id,
            runner=_fake_hook_runner,
        )
        transcript_path.write_text(
            json.dumps({
                "step_index": 0,
                "source": "SYSTEM",
                "type": "CHECKPOINT",
                "status": "DONE",
            })
            + "\n",
            encoding="utf-8",
        )
        pre_inv = cls._base_payload(
            "PreInvocation",
            cwd=cwd,
            artifact_dir=artifact_dir,
            conv_id=conv_id,
            root_id=conv_id,
        )
        pre_inv["invocationNum"] = 0
        pre_inv["transcriptPath"] = str(transcript_path)
        dispatch.handle_event(pre_inv, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner)
        cls._clear_skills(
            ["session-bootstrap", "honesty", "communication"],
            cwd=cwd,
            artifact_dir=artifact_dir,
            conv_id=conv_id,
            runner=_fake_hook_runner,
        )

    @staticmethod
    def _transcript_checkpoint_line(step_index: Any) -> str:
        return json.dumps({
            "step_index": step_index,
            "source": "SYSTEM",
            "type": "CHECKPOINT",
            "status": "DONE",
        })

    @staticmethod
    def _transcript_skill_read_line(
        step_index: Any,
        skill_name: str,
        *,
        status: str = "DONE",
        source: str = "MODEL",
        json_quoted_path: bool = False,
    ) -> str:
        raw_path = f"/abs/repo/skills/{skill_name}/SKILL.md"
        path_value = json.dumps(raw_path) if json_quoted_path else raw_path
        return json.dumps({
            "step_index": step_index,
            "source": source,
            "type": "PLANNER_RESPONSE",
            "status": status,
            "tool_calls": [{"name": "read_file", "args": {"Path": path_value}}],
        })

    @classmethod
    def _start_and_clear_all_startup(
        cls,
        *,
        cwd: Path,
        artifact_dir: Path,
        conv_id: str = "conv-main-alpha",
    ) -> None:
        cls._start_and_clear_bootstrap(cwd=cwd, artifact_dir=artifact_dir, conv_id=conv_id)
        cls._clear_skills(
            ["honesty", "communication"],
            cwd=cwd,
            artifact_dir=artifact_dir,
            conv_id=conv_id,
            runner=_fake_hook_runner,
        )


_REAL_SUBPROCESS_RUN = subprocess.run


class _FastProjectDirMixin:
    """Skip redundant git rev-parse calls and optionally fake bash hooks via subprocess.run."""

    _fake_hooks_enabled: bool = False

    @classmethod
    def _intercept_subprocess_run(cls, *args: Any, **kwargs: Any) -> Any:
        cmd = args[0] if args else kwargs.get("args")
        if (
            isinstance(cmd, (list, tuple))
            and len(cmd) == 5
            and cmd[0] == "git"
            and cmd[1] == "-C"
            and cmd[3] == "rev-parse"
            and cmd[4] == "--show-toplevel"
        ):
            return subprocess.CompletedProcess(cmd, 0, stdout=f"{cmd[2]}\n", stderr="")
        if (
            cls._fake_hooks_enabled
            and isinstance(cmd, (list, tuple))
            and len(cmd) >= 2
            and cmd[0] == "bash"
            and Path(cmd[1]).name in _FAKE_HOOK_HANDLERS
        ):
            rc, out, err = _fake_hook_runner(
                cmd,
                str(kwargs.get("cwd", "")),
                dict(kwargs.get("env") or {}),
                str(kwargs.get("input") or ""),
                float(kwargs.get("timeout") or 0.0),
            )
            return subprocess.CompletedProcess(cmd, rc, stdout=out, stderr=err)
        return _REAL_SUBPROCESS_RUN(*args, **kwargs)

    @classmethod
    @contextlib.contextmanager
    def _fake_bash_hooks(cls) -> Iterator[None]:
        previous = cls._fake_hooks_enabled
        cls._fake_hooks_enabled = True
        try:
            yield
        finally:
            cls._fake_hooks_enabled = previous

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()  # type: ignore[misc]
        patcher = mock.patch.object(
            subprocess, "run", side_effect=cls._intercept_subprocess_run
        )
        patcher.start()
        cls.addClassCleanup(patcher.stop)  # type: ignore[attr-defined]


class TestSessionStartAndPreInvocation(
    _FastProjectDirMixin, _DispatchWorkspaceMixin, unittest.TestCase
):
    """Tests for SessionStart, PreInvocation, compaction detection, and safety."""

    def test_HandleEvent_SessionStartMainSession_StampsPendingFlagsAndInjectsGuidance(self) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace()
        conv_id = "conv-main-alpha"
        expected_top_keys = {"injectSteps"}
        expected_step_count = 1
        expected_step_keys = {"systemMessage"}
        expected_bootstrap_marker = "session-bootstrap"
        expected_read_file_marker = "read_file"
        expected_skills_tag = "<skills>"
        expected_flags = [
            state_dir / f".bootstrap-pending-{conv_id}",
            state_dir / f".honesty-pending-{conv_id}",
            state_dir / f".communication-pending-{conv_id}",
        ]

        # Act
        result = self._start_session(
            cwd=repo_dir, artifact_dir=artifact_dir, conv_id=conv_id, runner=None
        )

        # Assert
        self.assertEqual(set(result.keys()), expected_top_keys)
        self.assertIsInstance(result["injectSteps"], list)
        self.assertEqual(len(result["injectSteps"]), expected_step_count)
        step = result["injectSteps"][0]
        self.assertEqual(set(step.keys()), expected_step_keys)
        self.assertEqual(set(step["systemMessage"].keys()), expected_step_keys)
        message_text = step["systemMessage"]["systemMessage"]
        self.assertIsInstance(message_text, str)
        self.assertIn(expected_bootstrap_marker, message_text)
        self.assertIn(expected_read_file_marker, message_text)
        self.assertIn(expected_skills_tag, message_text)
        for flag_path in expected_flags:
            self.assertTrue(flag_path.exists(), f"Missing flag {flag_path}")

    def test_HandleEvent_SessionStartSubagent_EmitsEmptyAndStampsZeroFlags(self) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace()
        payload = self._base_payload(
            "SessionStart",
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            conv_id="conv-sub-beta",
            root_id="conv-main-alpha",
        )
        expected_result: dict[str, Any] = {}
        expected_pending_files: list[Path] = []

        # Act
        result = dispatch.handle_event(
            payload, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
        )

        # Assert
        self.assertEqual(result, expected_result)
        actual_pending = list(state_dir.glob(".*-pending-*")) if state_dir.exists() else []
        self.assertEqual(actual_pending, expected_pending_files)

    def test_HandleEvent_FreshSessionStartMainSession_SeedsFiveActionSkillsAndFreshMarker(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace()
        conv_id = "conv-main-alpha"
        state_dir.mkdir(parents=True, exist_ok=True)
        loaded_file = state_dir / f".skills-loaded-{conv_id}"
        loaded_file.write_text("running-a-sprint\n", encoding="utf-8")
        pending_file = state_dir / f".reload-pending-{conv_id}"
        fresh_file = state_dir / f".reload-fresh-{conv_id}"
        expected_pending_lines = list(_RELOAD_ACTION_NAMES)

        # Act
        result = self._start_session(
            cwd=repo_dir, artifact_dir=artifact_dir, conv_id=conv_id, runner=None
        )

        # Assert
        self.assertEqual(set(result.keys()), {"injectSteps"})
        message_text = result["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertNotIn("Reload guard", message_text)
        self.assertNotIn("[CONTINUATION:", message_text)
        self.assertFalse(loaded_file.exists())
        self.assertTrue(pending_file.is_file())
        self.assertEqual(
            pending_file.read_text(encoding="utf-8").splitlines(),
            expected_pending_lines,
        )
        self.assertTrue(fresh_file.is_file())
        self.assertEqual(fresh_file.read_text(encoding="utf-8"), "")

    def test_HandleEvent_FreshSessionSubagent_DoesNotSeedReloadFiles(self) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace()
        expected_result: dict[str, Any] = {}

        # Act
        result = self._start_session(
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            conv_id="conv-sub-beta",
            root_id="conv-main-alpha",
            runner=None,
        )

        # Assert
        self.assertEqual(result, expected_result)
        pending_files = list(state_dir.glob(".reload-pending-*")) if state_dir.exists() else []
        fresh_files = list(state_dir.glob(".reload-fresh-*")) if state_dir.exists() else []
        self.assertEqual(pending_files, [])
        self.assertEqual(fresh_files, [])

    def test_HandleEvent_PreInvocationTurnZeroWhilePending_InjectsBootstrapAndHonestyGuidance(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, _state_dir = self._create_workspace()
        dispatch.handle_event(
            self._base_payload("SessionStart", cwd=repo_dir, artifact_dir=artifact_dir),
            hooks_dir=HOOKS_DIR,
            runner=_fake_hook_runner,
        )
        payload = self._base_payload("PreInvocation", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["invocationNum"] = 0
        payload["transcriptPath"] = str(transcript_path)
        expected_top_keys = {"injectSteps"}
        expected_step_keys = {"systemMessage"}
        expected_read_file_marker = "read_file"
        expected_skills_tag = "<skills>"

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(set(result.keys()), expected_top_keys)
        step = result["injectSteps"][0]
        self.assertEqual(set(step.keys()), expected_step_keys)
        self.assertEqual(set(step["systemMessage"].keys()), expected_step_keys)
        message_text = step["systemMessage"]["systemMessage"]
        self.assertIn(expected_read_file_marker, message_text)
        self.assertIn(expected_skills_tag, message_text)

    def test_HandleEvent_PreInvocationNonZeroInvocationNum_DebouncesWithoutInjection(self) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, _state_dir = self._create_workspace()
        dispatch.handle_event(
            self._base_payload("SessionStart", cwd=repo_dir, artifact_dir=artifact_dir),
            hooks_dir=HOOKS_DIR,
            runner=_fake_hook_runner,
        )
        payload = self._base_payload("PreInvocation", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["invocationNum"] = 1
        payload["transcriptPath"] = str(transcript_path)
        expected_result: dict[str, Any] = {}

        # Act
        result = dispatch.handle_event(
            payload, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
        )

        # Assert
        self.assertEqual(result, expected_result)

    def test_HandleEvent_PreInvocationBoolFalseInvocationNum_ReturnsEmpty(self) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, _state_dir = self._create_workspace()
        dispatch.handle_event(
            self._base_payload("SessionStart", cwd=repo_dir, artifact_dir=artifact_dir),
            hooks_dir=HOOKS_DIR,
            runner=_fake_hook_runner,
        )
        payload = self._base_payload("PreInvocation", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["invocationNum"] = False
        payload["transcriptPath"] = str(transcript_path)
        expected_result: dict[str, Any] = {}

        # Act
        result = dispatch.handle_event(
            payload, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
        )

        # Assert
        self.assertEqual(result, expected_result)

    def test_HandleEvent_PreInvocationSubagent_SuppressesInjection(self) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, _state_dir = self._create_workspace()
        dispatch.handle_event(
            self._base_payload("SessionStart", cwd=repo_dir, artifact_dir=artifact_dir),
            hooks_dir=HOOKS_DIR,
            runner=_fake_hook_runner,
        )
        payload = self._base_payload(
            "PreInvocation",
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            conv_id="conv-sub-beta",
            root_id="conv-main-alpha",
        )
        payload["invocationNum"] = 0
        payload["transcriptPath"] = str(transcript_path)
        expected_result: dict[str, Any] = {}

        # Act
        result = dispatch.handle_event(
            payload, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
        )

        # Assert
        self.assertEqual(result, expected_result)

    def test_HandleEvent_PreInvocationAfterBootstrapClearedOnly_InjectsPreMessageWithReadFileGuidance(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, _state_dir = self._create_workspace()
        self._start_and_clear_bootstrap(cwd=repo_dir, artifact_dir=artifact_dir)
        payload = self._base_payload("PreInvocation", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["invocationNum"] = 0
        payload["transcriptPath"] = str(transcript_path)
        expected_top_keys = {"injectSteps"}
        expected_honesty_marker = "Honesty Gate"
        expected_read_file_marker = "read_file"
        expected_skills_tag = "<skills>"

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(set(result.keys()), expected_top_keys)
        message_text = result["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn(expected_honesty_marker, message_text)
        self.assertIn(expected_read_file_marker, message_text)
        self.assertIn(expected_skills_tag, message_text)

    def test_HandleEvent_PreInvocationAfterAllStartupSkillsCleared_EmitsNoInjection(self) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, _state_dir = self._create_workspace()
        dispatch.handle_event(
            self._base_payload("SessionStart", cwd=repo_dir, artifact_dir=artifact_dir),
            hooks_dir=HOOKS_DIR,
            runner=_fake_hook_runner,
        )
        self._clear_skills(
            ["session-bootstrap", "honesty", "communication"],
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            runner=_fake_hook_runner,
        )
        payload = self._base_payload("PreInvocation", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["invocationNum"] = 0
        payload["transcriptPath"] = str(transcript_path)
        expected_result: dict[str, Any] = {}

        # Act
        result = dispatch.handle_event(
            payload, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
        )

        # Assert
        self.assertEqual(result, expected_result)

    def test_HandleEvent_PreInvocationCheckpointStepZero_RearmsBootstrapAndReloadAndInjectsBanner(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, state_dir = self._create_workspace()
        conv_id = "conv-main-alpha"
        dispatch.handle_event(
            self._base_payload("SessionStart", cwd=repo_dir, artifact_dir=artifact_dir),
            hooks_dir=HOOKS_DIR,
            runner=_fake_hook_runner,
        )
        self._clear_skills(
            ["session-bootstrap", "honesty", "communication"],
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            runner=_fake_hook_runner,
        )
        transcript_path.write_text(
            json.dumps({
                "step_index": 0,
                "source": "SYSTEM",
                "type": "CHECKPOINT",
                "status": "DONE",
            })
            + "\n",
            encoding="utf-8",
        )
        payload = self._base_payload("PreInvocation", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["invocationNum"] = 0
        payload["transcriptPath"] = str(transcript_path)
        expected_top_keys = {"injectSteps"}
        expected_banner_marker = "[CONTINUATION: source=compact]"
        expected_read_file_marker = "read_file"
        bootstrap_flag = state_dir / f".bootstrap-pending-{conv_id}"
        reload_flag = state_dir / f".reload-pending-{conv_id}"

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(set(result.keys()), expected_top_keys)
        message_text = result["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn(expected_banner_marker, message_text)
        self.assertIn(expected_read_file_marker, message_text)
        self.assertTrue(bootstrap_flag.exists())
        self.assertTrue(reload_flag.exists())

    def test_HandleEvent_PreInvocationSameCheckpointStepIndex_DoesNotRetriggerCompaction(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, state_dir = self._create_workspace()
        conv_id = "conv-main-alpha"
        self._setup_compacted_session(
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            transcript_path=transcript_path,
            conv_id=conv_id,
        )
        self._clear_skills(
            ["honesty", "communication"],
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            runner=_fake_hook_runner,
        )
        payload = self._base_payload("PreInvocation", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["invocationNum"] = 0
        payload["transcriptPath"] = str(transcript_path)
        expected_result: dict[str, Any] = {}
        bootstrap_flag = state_dir / f".bootstrap-pending-{conv_id}"

        # Act
        result = dispatch.handle_event(
            payload, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
        )

        # Assert
        self.assertEqual(result, expected_result)
        self.assertFalse(bootstrap_flag.exists())

    def test_HandleEvent_PreInvocationMalformedAndBoolStepIndexLines_IgnoresSafelyWithoutCompaction(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, state_dir = self._create_workspace()
        conv_id = "conv-main-alpha"
        dispatch.handle_event(
            self._base_payload("SessionStart", cwd=repo_dir, artifact_dir=artifact_dir),
            hooks_dir=HOOKS_DIR,
            runner=_fake_hook_runner,
        )
        self._clear_skills(
            ["session-bootstrap", "honesty", "communication"],
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            runner=_fake_hook_runner,
        )
        transcript_path.write_text(
            "{not-valid-json\n"
            + json.dumps({
                "step_index": True,
                "source": "SYSTEM",
                "type": "CHECKPOINT",
                "status": "DONE",
            })
            + "\n"
            + json.dumps({
                "step_index": 5,
                "source": "USER",
                "type": "CHECKPOINT",
                "status": "DONE",
            })
            + "\n",
            encoding="utf-8",
        )
        payload = self._base_payload("PreInvocation", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["invocationNum"] = 0
        payload["transcriptPath"] = str(transcript_path)
        expected_result: dict[str, Any] = {}
        expected_pending_lines = list(_RELOAD_ACTION_NAMES)
        bootstrap_flag = state_dir / f".bootstrap-pending-{conv_id}"
        reload_flag = state_dir / f".reload-pending-{conv_id}"
        reload_fresh_flag = state_dir / f".reload-fresh-{conv_id}"

        # Act
        result = dispatch.handle_event(
            payload, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
        )

        # Assert
        self.assertEqual(result, expected_result)
        self.assertFalse(bootstrap_flag.exists())
        self.assertTrue(reload_flag.is_file())
        self.assertEqual(
            reload_flag.read_text(encoding="utf-8").splitlines(),
            expected_pending_lines,
        )
        self.assertTrue(reload_fresh_flag.is_file())

    def test_HandleEvent_PreInvocationLateCompactionCompleteReload_ClearsGatesAndSuppressesBanner(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, _state_dir = self._create_workspace()
        self._start_and_clear_all_startup(cwd=repo_dir, artifact_dir=artifact_dir)
        transcript_path.write_text(
            "\n".join([
                self._transcript_checkpoint_line(5320),
                self._transcript_skill_read_line(5321, "session-bootstrap", json_quoted_path=True),
                self._transcript_skill_read_line(5322, "honesty", json_quoted_path=False),
                self._transcript_skill_read_line(5323, "communication", json_quoted_path=True),
                self._transcript_skill_read_line(
                    5324, "subagent-driven-development", json_quoted_path=False
                ),
                self._transcript_skill_read_line(5325, "using-git-worktrees", json_quoted_path=True),
            ])
            + "\n",
            encoding="utf-8",
        )
        pre_inv = self._base_payload("PreInvocation", cwd=repo_dir, artifact_dir=artifact_dir)
        pre_inv["invocationNum"] = 0
        pre_inv["transcriptPath"] = str(transcript_path)
        run_cmd_call = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        run_cmd_call["toolCall"] = {"name": "run_command", "args": {"CommandLine": "echo ok"}}
        invoke_sub_call = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        invoke_sub_call["toolCall"] = {
            "name": "invoke_subagent",
            "args": {
                "TypeName": "research",
                "Model": "flash_lite",
                "Role": "Explore",
                "Prompt": "Inspect repo",
            },
        }
        expected_banner_marker = "[CONTINUATION: source=compact]"
        expected_allow = {"decision": "allow"}

        # Act
        pre_inv_result = dispatch.handle_event(
            pre_inv, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
        )
        run_cmd_result = dispatch.handle_event(
            run_cmd_call, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
        )
        invoke_sub_result = dispatch.handle_event(
            invoke_sub_call, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
        )

        # Assert
        self.assertNotIn(expected_banner_marker, json.dumps(pre_inv_result))
        self.assertEqual(run_cmd_result, expected_allow)
        self.assertEqual(invoke_sub_result, expected_allow)

    def test_HandleEvent_PreInvocationLateCompactionPartialReload_AllowsRunCommandAndKeepsBannerAndSubagentGate(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, _state_dir = self._create_workspace()
        self._start_and_clear_all_startup(cwd=repo_dir, artifact_dir=artifact_dir)
        transcript_path.write_text(
            "\n".join([
                self._transcript_checkpoint_line(5000),
                self._transcript_skill_read_line(5001, "session-bootstrap"),
            ])
            + "\n",
            encoding="utf-8",
        )
        pre_inv = self._base_payload("PreInvocation", cwd=repo_dir, artifact_dir=artifact_dir)
        pre_inv["invocationNum"] = 0
        pre_inv["transcriptPath"] = str(transcript_path)
        run_cmd_call = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        run_cmd_call["toolCall"] = {"name": "run_command", "args": {"CommandLine": "echo ok"}}
        invoke_sub_call = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        invoke_sub_call["toolCall"] = {
            "name": "invoke_subagent",
            "args": {
                "TypeName": "research",
                "Model": "flash_lite",
                "Role": "Explore",
                "Prompt": "Inspect repo",
            },
        }
        expected_top_keys = {"injectSteps"}
        expected_banner_marker = "[CONTINUATION: source=compact]"
        expected_allow = {"decision": "allow"}
        expected_decision = "deny"
        expected_subagent_skill_a = "subagent-driven-development"
        expected_subagent_skill_b = "using-git-worktrees"

        # Act
        pre_inv_result = dispatch.handle_event(
            pre_inv, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
        )
        run_cmd_result = dispatch.handle_event(
            run_cmd_call, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
        )
        invoke_sub_result = dispatch.handle_event(
            invoke_sub_call, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
        )

        # Assert
        self.assertEqual(set(pre_inv_result.keys()), expected_top_keys)
        message_text = pre_inv_result["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn(expected_banner_marker, message_text)
        self.assertEqual(run_cmd_result, expected_allow)
        self.assertEqual(invoke_sub_result["decision"], expected_decision)
        self.assertIn(expected_subagent_skill_a, invoke_sub_result["reason"])
        self.assertIn(expected_subagent_skill_b, invoke_sub_result["reason"])

    def test_HandleEvent_PreInvocationInvalidPostCheckpointSkillReads_IgnoresAndLeavesBootstrapGateArmed(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, _state_dir = self._create_workspace()
        self._start_and_clear_all_startup(cwd=repo_dir, artifact_dir=artifact_dir)
        transcript_path.write_text(
            "\n".join([
                self._transcript_skill_read_line(4999, "session-bootstrap"),
                self._transcript_skill_read_line(4999, "honesty"),
                self._transcript_skill_read_line(4999, "communication"),
                self._transcript_checkpoint_line(5000),
                self._transcript_skill_read_line(5001, "session-bootstrap", status="ACTIVE"),
                json.dumps({
                    "step_index": 5002,
                    "source": "MODEL",
                    "type": "PLANNER_RESPONSE",
                    "status": "DONE",
                    "tool_calls": [{"name": "read_file", "args": {"Path": "README.md"}}],
                }),
                self._transcript_skill_read_line(True, "honesty"),
            ])
            + "\n",
            encoding="utf-8",
        )
        pre_inv = self._base_payload("PreInvocation", cwd=repo_dir, artifact_dir=artifact_dir)
        pre_inv["invocationNum"] = 0
        pre_inv["transcriptPath"] = str(transcript_path)
        run_cmd_call = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        run_cmd_call["toolCall"] = {"name": "run_command", "args": {"CommandLine": "echo ok"}}
        expected_top_keys = {"injectSteps"}
        expected_banner_marker = "[CONTINUATION: source=compact]"
        expected_deny = "deny"
        expected_gate_marker = "bootstrap-gate"

        # Act
        pre_inv_result = dispatch.handle_event(
            pre_inv, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
        )
        run_cmd_result = dispatch.handle_event(
            run_cmd_call, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
        )

        # Assert
        self.assertEqual(set(pre_inv_result.keys()), expected_top_keys)
        self.assertIn(
            expected_banner_marker,
            pre_inv_result["injectSteps"][0]["systemMessage"]["systemMessage"],
        )
        self.assertEqual(run_cmd_result["decision"], expected_deny)
        self.assertIn(expected_gate_marker, run_cmd_result["reason"])

    def test_HandleEvent_PreInvocationValidPostCheckpointReadAfterInvalidReads_ClearsBootstrapGate(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, _state_dir = self._create_workspace()
        self._start_and_clear_all_startup(cwd=repo_dir, artifact_dir=artifact_dir)
        transcript_path.write_text(
            "\n".join([
                self._transcript_skill_read_line(4999, "session-bootstrap"),
                self._transcript_checkpoint_line(5000),
                self._transcript_skill_read_line(5001, "session-bootstrap", status="ACTIVE"),
                json.dumps({
                    "step_index": 5002,
                    "source": "MODEL",
                    "type": "PLANNER_RESPONSE",
                    "status": "DONE",
                    "tool_calls": [{"name": "read_file", "args": {"Path": "README.md"}}],
                }),
                self._transcript_skill_read_line(True, "honesty"),
                self._transcript_skill_read_line(5003, "session-bootstrap"),
            ])
            + "\n",
            encoding="utf-8",
        )
        pre_inv = self._base_payload("PreInvocation", cwd=repo_dir, artifact_dir=artifact_dir)
        pre_inv["invocationNum"] = 0
        pre_inv["transcriptPath"] = str(transcript_path)
        run_cmd_call = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        run_cmd_call["toolCall"] = {"name": "run_command", "args": {"CommandLine": "echo ok"}}
        expected_top_keys = {"injectSteps"}
        expected_banner_marker = "[CONTINUATION: source=compact]"
        expected_allow = {"decision": "allow"}

        # Act
        pre_inv_result = dispatch.handle_event(
            pre_inv, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
        )
        run_cmd_result = dispatch.handle_event(
            run_cmd_call, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
        )

        # Assert
        self.assertEqual(set(pre_inv_result.keys()), expected_top_keys)
        self.assertIn(
            expected_banner_marker,
            pre_inv_result["injectSteps"][0]["systemMessage"]["systemMessage"],
        )
        self.assertEqual(run_cmd_result, expected_allow)

    def test_HandleEvent_PreInvocationNonModelSkillReadSource_IgnoresReadsAndArmsBootstrapGate(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, _state_dir = self._create_workspace()
        self._start_and_clear_all_startup(cwd=repo_dir, artifact_dir=artifact_dir)
        transcript_path.write_text(
            "\n".join([
                self._transcript_checkpoint_line(5000),
                self._transcript_skill_read_line(
                    5001, "session-bootstrap", status="DONE", source="USER"
                ),
                self._transcript_skill_read_line(
                    5002, "session-bootstrap", status="DONE", source="SYSTEM"
                ),
            ])
            + "\n",
            encoding="utf-8",
        )
        pre_inv = self._base_payload("PreInvocation", cwd=repo_dir, artifact_dir=artifact_dir)
        pre_inv["invocationNum"] = 0
        pre_inv["transcriptPath"] = str(transcript_path)
        run_cmd_call = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        run_cmd_call["toolCall"] = {"name": "run_command", "args": {"CommandLine": "echo ok"}}
        expected_top_keys = {"injectSteps"}
        expected_banner_marker = "[CONTINUATION: source=compact]"
        expected_deny = "deny"
        expected_gate_marker = "bootstrap-gate"

        # Act
        pre_inv_result = dispatch.handle_event(
            pre_inv, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
        )
        run_cmd_result = dispatch.handle_event(
            run_cmd_call, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
        )

        # Assert
        self.assertEqual(set(pre_inv_result.keys()), expected_top_keys)
        self.assertIn(
            expected_banner_marker,
            pre_inv_result["injectSteps"][0]["systemMessage"]["systemMessage"],
        )
        self.assertEqual(run_cmd_result["decision"], expected_deny)
        self.assertIn(expected_gate_marker, run_cmd_result["reason"])

    def test_HandleEvent_PreInvocationLateCompactionMissingCommunicationOnly_KeepsBannerAndAllowsRunCommand(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, _state_dir = self._create_workspace()
        self._start_and_clear_all_startup(cwd=repo_dir, artifact_dir=artifact_dir)
        transcript_path.write_text(
            "\n".join([
                self._transcript_checkpoint_line(5000),
                self._transcript_skill_read_line(5001, "session-bootstrap"),
                self._transcript_skill_read_line(5002, "honesty"),
            ])
            + "\n",
            encoding="utf-8",
        )
        pre_inv = self._base_payload("PreInvocation", cwd=repo_dir, artifact_dir=artifact_dir)
        pre_inv["invocationNum"] = 0
        pre_inv["transcriptPath"] = str(transcript_path)
        run_cmd_call = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        run_cmd_call["toolCall"] = {"name": "run_command", "args": {"CommandLine": "echo ok"}}
        expected_top_keys = {"injectSteps"}
        expected_banner_marker = "[CONTINUATION: source=compact]"
        expected_allow = {"decision": "allow"}

        # Act
        pre_inv_result = dispatch.handle_event(
            pre_inv, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
        )
        run_cmd_result = dispatch.handle_event(
            run_cmd_call, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
        )

        # Assert
        self.assertEqual(set(pre_inv_result.keys()), expected_top_keys)
        self.assertIn(
            expected_banner_marker,
            pre_inv_result["injectSteps"][0]["systemMessage"]["systemMessage"],
        )
        self.assertEqual(run_cmd_result, expected_allow)

    def test_HandleEvent_PreInvocationLateCompactionMissingHonestyOnly_KeepsBannerAndAllowsRunCommand(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, _state_dir = self._create_workspace()
        self._start_and_clear_all_startup(cwd=repo_dir, artifact_dir=artifact_dir)
        transcript_path.write_text(
            "\n".join([
                self._transcript_checkpoint_line(5000),
                self._transcript_skill_read_line(5001, "session-bootstrap"),
                self._transcript_skill_read_line(5002, "communication"),
            ])
            + "\n",
            encoding="utf-8",
        )
        pre_inv = self._base_payload("PreInvocation", cwd=repo_dir, artifact_dir=artifact_dir)
        pre_inv["invocationNum"] = 0
        pre_inv["transcriptPath"] = str(transcript_path)
        run_cmd_call = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        run_cmd_call["toolCall"] = {"name": "run_command", "args": {"CommandLine": "echo ok"}}
        expected_top_keys = {"injectSteps"}
        expected_banner_marker = "[CONTINUATION: source=compact]"
        expected_allow = {"decision": "allow"}

        # Act
        pre_inv_result = dispatch.handle_event(
            pre_inv, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
        )
        run_cmd_result = dispatch.handle_event(
            run_cmd_call, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
        )

        # Assert
        self.assertEqual(set(pre_inv_result.keys()), expected_top_keys)
        self.assertIn(
            expected_banner_marker,
            pre_inv_result["injectSteps"][0]["systemMessage"]["systemMessage"],
        )
        self.assertEqual(run_cmd_result, expected_allow)

    def test_HandleEvent_PreInvocationMalformedLinesBeforeValidCompaction_ProcessesCheckpointAndReconcilesReloads(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, state_dir = self._create_workspace()
        conv_id = "conv-main-alpha"
        self._start_and_clear_all_startup(
            cwd=repo_dir, artifact_dir=artifact_dir, conv_id=conv_id
        )
        transcript_path.write_text(
            "\n".join([
                "{broken",
                "[1, 2]",
                self._transcript_checkpoint_line(5000),
                json.dumps({
                    "step_index": 5001,
                    "source": "MODEL",
                    "type": "PLANNER_RESPONSE",
                    "status": "DONE",
                    "tool_calls": "bad",
                }),
                self._transcript_skill_read_line(5002, "session-bootstrap"),
                self._transcript_skill_read_line(5003, "communication"),
            ])
            + "\n",
            encoding="utf-8",
        )
        pre_inv = self._base_payload(
            "PreInvocation", cwd=repo_dir, artifact_dir=artifact_dir, conv_id=conv_id, root_id=conv_id
        )
        pre_inv["invocationNum"] = 0
        pre_inv["transcriptPath"] = str(transcript_path)
        run_cmd_call = self._base_payload(
            "PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir, conv_id=conv_id, root_id=conv_id
        )
        run_cmd_call["toolCall"] = {"name": "run_command", "args": {"CommandLine": "echo ok"}}
        checkpoint_file = state_dir / f".last-checkpoint-{conv_id}"
        expected_top_keys = {"injectSteps"}
        expected_banner_marker = "[CONTINUATION: source=compact]"
        expected_checkpoint_step = "5000"
        expected_allow = {"decision": "allow"}

        # Act
        pre_inv_result = dispatch.handle_event(
            pre_inv, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
        )
        run_cmd_result = dispatch.handle_event(
            run_cmd_call, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
        )

        # Assert
        self.assertEqual(set(pre_inv_result.keys()), expected_top_keys)
        self.assertIn(
            expected_banner_marker,
            pre_inv_result["injectSteps"][0]["systemMessage"]["systemMessage"],
        )
        self.assertTrue(checkpoint_file.exists())
        self.assertEqual(
            checkpoint_file.read_text(encoding="utf-8").strip(),
            expected_checkpoint_step,
        )
        self.assertEqual(run_cmd_result, expected_allow)

    def test_HandleEvent_PreInvocationMissingTranscriptPath_FailsOpenWithEmptyResult(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, state_dir = self._create_workspace()
        conv_id = "conv-main-alpha"
        self._start_and_clear_all_startup(
            cwd=repo_dir, artifact_dir=artifact_dir, conv_id=conv_id
        )
        pre_inv = self._base_payload(
            "PreInvocation", cwd=repo_dir, artifact_dir=artifact_dir, conv_id=conv_id, root_id=conv_id
        )
        pre_inv["invocationNum"] = 0
        pre_inv["transcriptPath"] = str(transcript_path.parent / "nonexistent.jsonl")
        checkpoint_file = state_dir / f".last-checkpoint-{conv_id}"
        expected_result: dict[str, Any] = {}

        # Act
        result = dispatch.handle_event(
            pre_inv, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
        )

        # Assert
        self.assertEqual(result, expected_result)
        self.assertFalse(checkpoint_file.exists())

    def test_HandleEvent_PreInvocationSessionIdWithTrailingNewline_WritesNoCheckpointFile(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, state_dir = self._create_workspace()
        conv_id = "abc\n"
        self._start_and_clear_all_startup(
            cwd=repo_dir, artifact_dir=artifact_dir, conv_id=conv_id
        )
        transcript_path.write_text(
            self._transcript_checkpoint_line(5000) + "\n", encoding="utf-8",
        )
        pre_inv = self._base_payload(
            "PreInvocation", cwd=repo_dir, artifact_dir=artifact_dir, conv_id=conv_id, root_id=conv_id
        )
        pre_inv["invocationNum"] = 0
        pre_inv["transcriptPath"] = str(transcript_path)
        checkpoint_file = state_dir / f".last-checkpoint-{conv_id}"
        expected_result: dict[str, Any] = {}

        # Act
        result = dispatch.handle_event(
            pre_inv, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
        )

        # Assert
        self.assertEqual(result, expected_result)
        self.assertFalse(
            checkpoint_file.exists(),
            "a checkpoint file was written for a session id ending in a newline",
        )

    def test_HandleEvent_PreInvocationNormalCompactionThenLateCompaction_ArmsThenReconciles(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, _state_dir = self._create_workspace()
        self._start_and_clear_all_startup(cwd=repo_dir, artifact_dir=artifact_dir)
        first_transcript = self._transcript_checkpoint_line(5000) + "\n"
        second_transcript = (
            first_transcript
            + "\n".join([
                self._transcript_checkpoint_line(6000),
                self._transcript_skill_read_line(6001, "session-bootstrap"),
                self._transcript_skill_read_line(6002, "honesty"),
                self._transcript_skill_read_line(6003, "communication"),
            ])
            + "\n"
        )
        pre_inv = self._base_payload("PreInvocation", cwd=repo_dir, artifact_dir=artifact_dir)
        pre_inv["invocationNum"] = 0
        pre_inv["transcriptPath"] = str(transcript_path)
        run_cmd_call = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        run_cmd_call["toolCall"] = {"name": "run_command", "args": {"CommandLine": "echo ok"}}
        expected_top_keys = {"injectSteps"}
        expected_banner_marker = "[CONTINUATION: source=compact]"
        expected_deny = "deny"
        expected_gate_marker = "bootstrap-gate"
        expected_allow = {"decision": "allow"}

        # Act
        transcript_path.write_text(first_transcript, encoding="utf-8")
        first_pre_inv = dispatch.handle_event(
            pre_inv, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
        )
        first_run_cmd = dispatch.handle_event(
            run_cmd_call, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
        )
        transcript_path.write_text(second_transcript, encoding="utf-8")
        second_pre_inv = dispatch.handle_event(
            pre_inv, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
        )
        second_run_cmd = dispatch.handle_event(
            run_cmd_call, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
        )

        # Assert
        self.assertEqual(set(first_pre_inv.keys()), expected_top_keys)
        self.assertIn(
            expected_banner_marker,
            first_pre_inv["injectSteps"][0]["systemMessage"]["systemMessage"],
        )
        self.assertEqual(first_run_cmd["decision"], expected_deny)
        self.assertIn(expected_gate_marker, first_run_cmd["reason"])
        self.assertNotIn(expected_banner_marker, json.dumps(second_pre_inv))
        self.assertEqual(second_run_cmd, expected_allow)

    def test_HandleEvent_UnsafeSessionIdWithTraversal_CreatesNoEscapedFilesAndFailsOpen(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, _state_dir = self._create_workspace()
        unsafe_id = "../../escape"
        transcript_path.write_text(
            json.dumps({
                "step_index": 0,
                "source": "SYSTEM",
                "type": "CHECKPOINT",
                "status": "DONE",
            })
            + "\n",
            encoding="utf-8",
        )
        session_start_payload = self._base_payload(
            "SessionStart",
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            conv_id=unsafe_id,
            root_id=unsafe_id,
        )
        pre_inv_payload = self._base_payload(
            "PreInvocation",
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            conv_id=unsafe_id,
            root_id=unsafe_id,
        )
        pre_inv_payload["invocationNum"] = 0
        pre_inv_payload["transcriptPath"] = str(transcript_path)
        expected_escaped_matches: list[Path] = []
        parent_root = artifact_dir.parent

        # Act
        dispatch.handle_event(
            session_start_payload, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
        )
        pre_inv_result = dispatch.handle_event(
            pre_inv_payload, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
        )

        # Assert
        self.assertIsInstance(pre_inv_result, dict)
        escaped_files = list(parent_root.rglob("*escape*"))
        self.assertEqual(escaped_files, expected_escaped_matches)

    def test_HandleEvent_SessionStartRelativeHooksDirWithSeparateCwd_InvokesHookAndStampsFlags(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace()
        conv_id = "conv-main-alpha"
        payload = self._base_payload(
            "SessionStart",
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            conv_id=conv_id,
            root_id=conv_id,
        )
        relative_hooks_dir = Path("hooks")
        expected_top_keys = {"injectSteps"}
        expected_flags = [
            state_dir / f".bootstrap-pending-{conv_id}",
            state_dir / f".honesty-pending-{conv_id}",
            state_dir / f".communication-pending-{conv_id}",
        ]
        original_cwd = os.getcwd()
        self.addCleanup(os.chdir, original_cwd)

        # Act
        os.chdir(str(_REPO_ROOT))
        result = dispatch.handle_event(payload, hooks_dir=relative_hooks_dir)

        # Assert
        self.assertEqual(set(result.keys()), expected_top_keys)
        for flag_path in expected_flags:
            self.assertTrue(flag_path.exists(), f"Missing flag {flag_path}")

    def test_HandleEvent_SessionStartOmittedArtifactDirInRepoSubdir_FallsBackToRepoRootClaudeDir(
        self,
    ) -> None:
        # Arrange
        repo_dir, _artifact_dir, _transcript, _state_dir = self._create_workspace()
        subdir = repo_dir / "nested" / "subdir"
        subdir.mkdir(parents=True, exist_ok=True)
        conv_id = "conv-main-alpha"
        payload: dict[str, Any] = {
            "hookEventName": "SessionStart",
            "conversationId": conv_id,
            "rootConversationId": conv_id,
            "cwd": str(subdir),
        }
        expected_flag = repo_dir.resolve() / ".claude" / f".bootstrap-pending-{conv_id}"
        unexpected_subdir_flag = subdir.resolve() / ".claude" / f".bootstrap-pending-{conv_id}"

        # Act
        with mock.patch.object(subprocess, "run", _REAL_SUBPROCESS_RUN):
            dispatch.handle_event(
                payload, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
            )

        # Assert
        self.assertTrue(expected_flag.exists(), f"Missing flag {expected_flag}")
        self.assertFalse(unexpected_subdir_flag.exists())


class TestBootstrapAndReloadGates(
    _FastProjectDirMixin, _DispatchWorkspaceMixin, unittest.TestCase
):
    """Tests for PreToolUse bootstrap/reload gates and PostToolUse skill clearing."""

    def test_HandleEvent_PreToolUseRunCommandWhileBootstrapPending_DeniesWithReadFileGuidance(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        self._start_session(cwd=repo_dir, artifact_dir=artifact_dir)
        payload = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["toolCall"] = {"name": "run_command", "args": {"CommandLine": "echo hello"}}
        expected_keys = {"decision", "reason"}
        expected_decision = "deny"
        expected_skill = "session-bootstrap"
        expected_read_file_marker = "read_file"
        expected_skills_tag = "<skills>"

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(set(result.keys()), expected_keys)
        self.assertEqual(result["decision"], expected_decision)
        self.assertIn(expected_skill, result["reason"])
        self.assertIn(expected_read_file_marker, result["reason"])
        self.assertIn(expected_skills_tag, result["reason"])

    def test_HandleEvent_PreToolUseReadBootstrapSkillWhilePending_AllowsCall(self) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        self._start_session(cwd=repo_dir, artifact_dir=artifact_dir)
        payload = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["toolCall"] = {
            "name": "read_file",
            "args": {"Path": "/some/repo/skills/session-bootstrap/SKILL.md"},
        }
        expected_result = {"decision": "allow"}

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(result, expected_result)

    def test_HandleEvent_PreAndPostToolUseNonSkillAndDotDotReadFile_TreatedAsReadNotSkill(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace()
        conv_id = "conv-main-alpha"
        self._start_session(cwd=repo_dir, artifact_dir=artifact_dir, conv_id=conv_id)
        readme_pre = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        readme_pre["toolCall"] = {"name": "read_file", "args": {"Path": "README.md"}}
        dotdot_pre = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        dotdot_pre["toolCall"] = {"name": "read_file", "args": {"Path": "skills/../SKILL.md"}}
        readme_post = self._base_payload("PostToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        readme_post["toolCall"] = {"name": "read_file", "args": {"Path": "README.md"}}
        readme_post["error"] = ""
        dotdot_post = self._base_payload("PostToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        dotdot_post["toolCall"] = {"name": "read_file", "args": {"Path": "skills/../SKILL.md"}}
        dotdot_post["error"] = ""
        expected_decision = "deny"
        expected_logged_tool_names = ["Read", "Read"]
        expected_post_result: dict[str, Any] = {}
        bootstrap_flag = state_dir / f".bootstrap-pending-{conv_id}"
        gate_log_path = state_dir / ".bootstrap-gate-log.jsonl"
        skills_loaded_path = state_dir / f".skills-loaded-{conv_id}"

        # Act
        readme_pre_result = dispatch.handle_event(readme_pre, hooks_dir=HOOKS_DIR)
        dotdot_pre_result = dispatch.handle_event(dotdot_pre, hooks_dir=HOOKS_DIR)
        readme_post_result = dispatch.handle_event(readme_post, hooks_dir=HOOKS_DIR)
        dotdot_post_result = dispatch.handle_event(dotdot_post, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(readme_pre_result.get("decision"), expected_decision)
        self.assertEqual(dotdot_pre_result.get("decision"), expected_decision)
        logged_records = [
            json.loads(line)
            for line in gate_log_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        self.assertEqual(
            [record.get("tool_name") for record in logged_records],
            expected_logged_tool_names,
        )
        self.assertEqual(readme_post_result, expected_post_result)
        self.assertEqual(dotdot_post_result, expected_post_result)
        self.assertTrue(bootstrap_flag.exists())
        self.assertFalse(skills_loaded_path.exists())

    def test_HandleEvent_PostToolUseWithNonEmptyError_PreservesPendingFlag(self) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace()
        conv_id = "conv-main-alpha"
        self._start_session(cwd=repo_dir, artifact_dir=artifact_dir, conv_id=conv_id)
        post_payload = self._read_skill_post_payload(
            "session-bootstrap",
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            error="File not found",
        )
        run_payload = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        run_payload["toolCall"] = {"name": "run_command", "args": {"CommandLine": "echo hello"}}
        expected_post_result: dict[str, Any] = {}
        expected_decision = "deny"
        bootstrap_flag = state_dir / f".bootstrap-pending-{conv_id}"

        # Act
        post_result = dispatch.handle_event(post_payload, hooks_dir=HOOKS_DIR)
        pre_result = dispatch.handle_event(run_payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(post_result, expected_post_result)
        self.assertTrue(bootstrap_flag.exists())
        self.assertEqual(pre_result["decision"], expected_decision)

    def test_HandleEvent_PostToolUseReadBootstrapSkillSuccess_ClearsFlagAndUnlocksRunCommand(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace()
        conv_id = "conv-main-alpha"
        self._start_session(cwd=repo_dir, artifact_dir=artifact_dir, conv_id=conv_id)
        post_payload = self._read_skill_post_payload(
            "session-bootstrap",
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            error="",
        )
        run_payload = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        run_payload["toolCall"] = {"name": "run_command", "args": {"CommandLine": "echo hello"}}
        expected_post_result: dict[str, Any] = {}
        expected_pre_result = {"decision": "allow"}
        bootstrap_flag = state_dir / f".bootstrap-pending-{conv_id}"
        honesty_flag = state_dir / f".honesty-pending-{conv_id}"
        comm_flag = state_dir / f".communication-pending-{conv_id}"

        # Act
        post_result = dispatch.handle_event(post_payload, hooks_dir=HOOKS_DIR)
        self._clear_skills(
            ["honesty", "communication"],
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            conv_id=conv_id,
        )
        pre_result = dispatch.handle_event(run_payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(post_result, expected_post_result)
        self.assertFalse(bootstrap_flag.exists())
        self.assertFalse(honesty_flag.exists())
        self.assertFalse(comm_flag.exists())
        self.assertEqual(pre_result, expected_pre_result)

    def test_HandleEvent_PostToolUseSubagentReadSkill_PreservesMainSessionFlags(self) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace()
        root_id = "conv-main-alpha"
        self._start_session(cwd=repo_dir, artifact_dir=artifact_dir, conv_id=root_id)
        subagent_post_payload = self._read_skill_post_payload(
            "session-bootstrap",
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            conv_id="conv-sub-beta",
            root_id=root_id,
            error="",
        )
        expected_post_result: dict[str, Any] = {}
        bootstrap_flag = state_dir / f".bootstrap-pending-{root_id}"

        # Act
        post_result = dispatch.handle_event(subagent_post_payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(post_result, expected_post_result)
        self.assertTrue(bootstrap_flag.exists())

    def test_HandleEvent_PreToolUseInvokeSubagentAfterCompaction_DeniesUntilReloadSkillsRead(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, _state_dir = self._create_workspace()
        self._setup_compacted_session(
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            transcript_path=transcript_path,
        )
        subagent_call = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        subagent_call["toolCall"] = {
            "name": "invoke_subagent",
            "args": {
                "TypeName": "research",
                "Model": "flash_lite",
                "Role": "Explore",
                "Prompt": "Inspect repo",
            },
        }
        expected_decision = "deny"
        expected_allow = {"decision": "allow"}
        expected_first_skill = "subagent-driven-development"
        expected_second_skill = "using-git-worktrees"
        expected_read_file_marker = "read_file"
        expected_skills_tag = "<skills>"
        forbidden_phrase = "the Skill tool"

        # Act
        before_read = dispatch.handle_event(subagent_call, hooks_dir=HOOKS_DIR)
        self._clear_skills([expected_first_skill], cwd=repo_dir, artifact_dir=artifact_dir)
        after_first_read = dispatch.handle_event(subagent_call, hooks_dir=HOOKS_DIR)
        self._clear_skills([expected_second_skill], cwd=repo_dir, artifact_dir=artifact_dir)
        after_both_read = dispatch.handle_event(subagent_call, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(before_read["decision"], expected_decision)
        self.assertIn(expected_first_skill, before_read["reason"])
        self.assertIn(expected_second_skill, before_read["reason"])
        self.assertIn(expected_read_file_marker, before_read["reason"])
        self.assertIn(expected_skills_tag, before_read["reason"])
        self.assertNotIn(forbidden_phrase, before_read["reason"])
        self.assertNotIn("The Skill tool", before_read["reason"])
        self.assertEqual(after_first_read["decision"], expected_decision)
        self.assertIn(expected_second_skill, after_first_read["reason"])
        self.assertEqual(after_both_read, expected_allow)

    def test_HandleEvent_FreshSessionInvokeSubagentBeforeSkills_DeniesWithFreshWording(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        conv_id = "conv-main-alpha"
        self._start_session(
            cwd=repo_dir, artifact_dir=artifact_dir, conv_id=conv_id, runner=None
        )
        self._clear_skills(
            ["session-bootstrap", "honesty", "communication"],
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            conv_id=conv_id,
        )
        subagent_call = self._base_payload(
            "PreToolUse",
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            conv_id=conv_id,
            root_id=conv_id,
        )
        subagent_call["toolCall"] = {
            "name": "invoke_subagent",
            "args": {
                "TypeName": "research",
                "Model": "flash_lite",
                "Role": "Explore",
                "Prompt": "Inspect repo",
            },
        }
        expected_decision = "deny"

        # Act
        result = dispatch.handle_event(subagent_call, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(result["decision"], expected_decision)
        reason = result["reason"]
        self.assertIn("subagent-driven-development", reason)
        self.assertIn("using-git-worktrees", reason)
        self.assertIn("required for this action in this session", reason)
        self.assertIn("not loaded yet", reason)
        self.assertIn("read_file", reason)
        self.assertNotIn("compaction or resume", reason)
        self.assertNotIn("the Skill tool", reason)
        self.assertNotIn("The Skill tool", reason)

    def test_HandleEvent_FreshSessionClearLastActionSkill_ClearsPendingAndFreshMarker(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace()
        conv_id = "conv-main-alpha"
        self._start_session(
            cwd=repo_dir, artifact_dir=artifact_dir, conv_id=conv_id, runner=None
        )
        self._clear_skills(
            ["session-bootstrap", "honesty", "communication"],
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            conv_id=conv_id,
        )
        pending_file = state_dir / f".reload-pending-{conv_id}"
        fresh_file = state_dir / f".reload-fresh-{conv_id}"

        # Act
        self._clear_skills(
            list(_RELOAD_ACTION_NAMES[:-1]),
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            conv_id=conv_id,
        )
        pending_before_last = pending_file.is_file()
        fresh_before_last = fresh_file.is_file()
        self._clear_skills(
            [_RELOAD_ACTION_NAMES[-1]],
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            conv_id=conv_id,
        )

        # Assert
        self.assertTrue(pending_before_last)
        self.assertTrue(fresh_before_last)
        self.assertFalse(pending_file.exists())
        self.assertFalse(fresh_file.exists())

    def test_HandleEvent_PreToolUseEditUnderSkillsAfterCompaction_DeniesUntilWritingSkillsRead(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, _state_dir = self._create_workspace(
            files={"skills/demo/SKILL.md": "# Demo\nold line\n"}
        )
        self._setup_compacted_session(
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            transcript_path=transcript_path,
        )
        edit_call = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        edit_call["toolCall"] = {
            "name": "edit_file",
            "args": {
                "Path": "skills/demo/SKILL.md",
                "Target": "old line",
                "Replacement": "new line",
            },
        }
        expected_decision = "deny"
        expected_allow = {"decision": "allow"}
        expected_skill = "writing-skills"
        expected_read_file_marker = "read_file"

        # Act
        before_read = dispatch.handle_event(edit_call, hooks_dir=HOOKS_DIR)
        self._clear_skills([expected_skill], cwd=repo_dir, artifact_dir=artifact_dir)
        after_read = dispatch.handle_event(edit_call, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(before_read["decision"], expected_decision)
        self.assertIn(expected_skill, before_read["reason"])
        self.assertIn(expected_read_file_marker, before_read["reason"])
        self.assertEqual(after_read, expected_allow)

    def test_HandleEvent_PreToolUseGitCommitAfterCompaction_DeniesUntilVersioningAndVerificationRead(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, _state_dir = self._create_workspace()
        self._setup_compacted_session(
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            transcript_path=transcript_path,
        )
        commit_call = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        commit_call["toolCall"] = {
            "name": "run_command",
            "args": {"CommandLine": 'git commit -m "test"'},
        }
        expected_decision = "deny"
        expected_allow = {"decision": "allow"}
        expected_first_skill = "versioning"
        expected_second_skill = "verification-before-completion"
        expected_read_file_marker = "read_file"

        # Act
        before_read = dispatch.handle_event(commit_call, hooks_dir=HOOKS_DIR)
        self._clear_skills([expected_first_skill], cwd=repo_dir, artifact_dir=artifact_dir)
        after_first_read = dispatch.handle_event(commit_call, hooks_dir=HOOKS_DIR)
        self._clear_skills([expected_second_skill], cwd=repo_dir, artifact_dir=artifact_dir)
        after_both_read = dispatch.handle_event(commit_call, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(before_read["decision"], expected_decision)
        self.assertIn(expected_first_skill, before_read["reason"])
        self.assertIn(expected_second_skill, before_read["reason"])
        self.assertIn(expected_read_file_marker, before_read["reason"])
        self.assertEqual(after_first_read["decision"], expected_decision)
        self.assertIn(expected_second_skill, after_first_read["reason"])
        self.assertEqual(after_both_read, expected_allow)

    def _assert_single_peer_deny(
        self,
        *,
        missing_skill: str,
        cleared_skill: str,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        self._start_and_clear_bootstrap(cwd=repo_dir, artifact_dir=artifact_dir)
        self._clear_skills(
            [cleared_skill],
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            runner=_fake_hook_runner,
        )
        payload = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["toolCall"] = {"name": "read_file", "args": {"Path": "notes.md"}}
        expected_decision = "deny"
        expected_path = f"skills/{missing_skill}/SKILL.md"

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(result["decision"], expected_decision)
        reason = result["reason"]
        self.assertIn(missing_skill, reason)
        self.assertIn("read_file", reason)
        self.assertIn(expected_path, reason)
        self.assertNotIn(cleared_skill, reason)
        self.assertNotIn("Skill tool", reason)
        self.assertNotIn("Skill(", reason)
        self.assertNotIn("Invoke it", reason)

    def test_HandleEvent_PreToolUseReadNonSkillWhileHonestyPending_DeniesWithExactSkillGuidance(
        self,
    ) -> None:
        self._assert_single_peer_deny(
            missing_skill="honesty",
            cleared_skill="communication",
        )

    def test_HandleEvent_PreToolUseReadNonSkillWhileCommunicationPending_DeniesWithExactSkillGuidance(
        self,
    ) -> None:
        self._assert_single_peer_deny(
            missing_skill="communication",
            cleared_skill="honesty",
        )

    def test_HandleEvent_PreToolUseReadNonSkillWhileBothPeerSkillsPending_DeniesWithReadFileGuidance(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        self._start_and_clear_bootstrap(cwd=repo_dir, artifact_dir=artifact_dir)
        payload = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["toolCall"] = {"name": "read_file", "args": {"Path": "notes.md"}}
        expected_decision = "deny"

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(result["decision"], expected_decision)
        reason = result["reason"]
        self.assertIn("honesty", reason)
        self.assertIn("communication", reason)
        self.assertIn("read_file", reason)
        self.assertIn("SKILL.md", reason)
        has_fallback_path = (
            "skills/<name>/SKILL.md" in reason
            or (
                "skills/honesty/SKILL.md" in reason
                and "skills/communication/SKILL.md" in reason
            )
        )
        self.assertTrue(has_fallback_path, f"Missing fallback path guidance in: {reason}")
        self.assertNotIn("Skill tool", reason)
        self.assertNotIn("Skill(", reason)
        self.assertNotIn("Invoke each", reason)

    def test_HandleEvent_PreToolUsePeerSkillReadsWhileBootstrapCleared_AllowsBothOrders(
        self,
    ) -> None:
        expected_allow = {"decision": "allow"}
        for order in (
            ("honesty", "communication"),
            ("communication", "honesty"),
        ):
            with self.subTest(order=order):
                # Arrange
                repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
                self._start_and_clear_bootstrap(cwd=repo_dir, artifact_dir=artifact_dir)
                non_skill_pre = self._base_payload(
                    "PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir
                )
                non_skill_pre["toolCall"] = {
                    "name": "read_file",
                    "args": {"Path": "notes.md"},
                }

                # Act & Assert
                for skill in order:
                    skill_path = f"skills/{skill}/SKILL.md"
                    pre_call = self._base_payload(
                        "PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir
                    )
                    pre_call["toolCall"] = {
                        "name": "read_file",
                        "args": {"Path": skill_path},
                    }
                    pre_result = dispatch.handle_event(pre_call, hooks_dir=HOOKS_DIR)
                    self.assertEqual(pre_result, expected_allow)

                    post_call = self._base_payload(
                        "PostToolUse", cwd=repo_dir, artifact_dir=artifact_dir
                    )
                    post_call["toolCall"] = {
                        "name": "read_file",
                        "args": {"Path": skill_path},
                    }
                    post_call["error"] = ""
                    dispatch.handle_event(post_call, hooks_dir=HOOKS_DIR)

                after_result = dispatch.handle_event(non_skill_pre, hooks_dir=HOOKS_DIR)
                self.assertEqual(after_result, expected_allow)

    def test_HandleEvent_PreToolUseSubagentReadNonSkillWhilePeerPending_AllowsCall(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace()
        root_id = "conv-main-alpha"
        self._start_and_clear_bootstrap(
            cwd=repo_dir, artifact_dir=artifact_dir, conv_id=root_id
        )
        honesty_flag = state_dir / f".honesty-pending-{root_id}"
        comm_flag = state_dir / f".communication-pending-{root_id}"
        payload = self._base_payload(
            "PreToolUse",
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            conv_id="conv-sub-beta",
            root_id=root_id,
        )
        payload["toolCall"] = {"name": "read_file", "args": {"Path": "notes.md"}}
        expected_result = {"decision": "allow"}

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(result, expected_result)
        self.assertTrue(honesty_flag.exists())
        self.assertTrue(comm_flag.exists())

    @staticmethod
    def _write_writing_skills_pending_only(
        state_dir: Path,
        conv_id: str = "conv-main-alpha",
    ) -> None:
        state_dir.mkdir(parents=True, exist_ok=True)
        (state_dir / f".reload-pending-{conv_id}").write_text(
            "writing-skills\n", encoding="utf-8"
        )

    def _dispatch_file_tool(
        self,
        *,
        cwd: Path,
        artifact_dir: Path,
        tool_name: str,
        path: str,
    ) -> Any:
        payload = self._base_payload("PreToolUse", cwd=cwd, artifact_dir=artifact_dir)
        if tool_name == "edit_file":
            args = {"Path": path, "Target": "old line", "Replacement": "new line"}
        else:
            args = {"Path": path, "Content": "new line\n"}
        payload["toolCall"] = {"name": tool_name, "args": args}
        # The adapter also runs inline-edit-guard.sh, which denies code files
        # unless their extension is listed here.
        with mock.patch.dict(
            os.environ, {"INLINE_EDIT_PROSE_EXTENSIONS": "md txt py sh"}
        ):
            return dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

    def test_HandleEvent_PreToolUseSkillOrAgentMarkdownWithOnlyWritingSkillsPending_DeniesNamingWritingSkills(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace(
            files={
                "skills/demo/SKILL.md": "old line\n",
                "skills/demo/references/guide.md": "old line\n",
                "agents/reviewer.md": "old line\n",
            }
        )
        self._write_writing_skills_pending_only(state_dir)
        target_paths = [
            "skills/demo/SKILL.md",
            "skills/demo/references/guide.md",
            "agents/reviewer.md",
        ]
        tool_names = ["edit_file", "write_file"]
        expected_decision = "deny"
        expected_skill = "writing-skills"

        # Act and Assert
        for tool_name in tool_names:
            for path in target_paths:
                with self.subTest(tool=tool_name, path=path):
                    result = self._dispatch_file_tool(
                        cwd=repo_dir,
                        artifact_dir=artifact_dir,
                        tool_name=tool_name,
                        path=path,
                    )
                    self.assertEqual(result["decision"], expected_decision)
                    self.assertIn(expected_skill, result["reason"])

    def test_HandleEvent_PreToolUseSourceFileAndSkillScriptWithOnlyWritingSkillsPending_AllowsExactly(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace(
            files={
                "src/agents/billing.py": "old line\n",
                "skills/demo/scripts/run.sh": "old line\n",
            }
        )
        self._write_writing_skills_pending_only(state_dir)
        allowed_paths = [
            "src/agents/billing.py",
            "skills/demo/scripts/run.sh",
        ]
        tool_names = ["edit_file", "write_file"]
        expected_result = {"decision": "allow"}

        # Act and Assert
        for tool_name in tool_names:
            for path in allowed_paths:
                with self.subTest(tool=tool_name, path=path):
                    result = self._dispatch_file_tool(
                        cwd=repo_dir,
                        artifact_dir=artifact_dir,
                        tool_name=tool_name,
                        path=path,
                    )
                    self.assertEqual(result, expected_result)

    def test_HandleEvent_PreToolUseAgentsReadmeWithOnlyWritingSkillsPending_AllowsEditAndWrite(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace(
            files={"agents/README.md": "old line\n"}
        )
        self._write_writing_skills_pending_only(state_dir)
        tool_names = ["edit_file", "write_file"]
        expected_result = {"decision": "allow"}

        # Act and Assert
        for tool_name in tool_names:
            with self.subTest(tool=tool_name):
                result = self._dispatch_file_tool(
                    cwd=repo_dir,
                    artifact_dir=artifact_dir,
                    tool_name=tool_name,
                    path="agents/README.md",
                )
                self.assertEqual(result, expected_result)

    def test_HandleEvent_FreshSessionWritingSkillsEdit_DeniesWithFreshWording(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace(
            files={
                "skills/demo/SKILL.md": "old line\n",
                "agents/reviewer.md": "old line\n",
            }
        )
        conv_id = "conv-main-alpha"
        self._start_session(
            cwd=repo_dir, artifact_dir=artifact_dir, conv_id=conv_id, runner=None
        )
        self._clear_skills(
            ["session-bootstrap", "honesty", "communication"],
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            conv_id=conv_id,
        )
        target_paths = ["skills/demo/SKILL.md", "agents/reviewer.md"]
        tool_names = ["edit_file", "write_file"]
        expected_decision = "deny"

        # Act and Assert
        for tool_name in tool_names:
            for path in target_paths:
                with self.subTest(tool=tool_name, path=path):
                    result = self._dispatch_file_tool(
                        cwd=repo_dir,
                        artifact_dir=artifact_dir,
                        tool_name=tool_name,
                        path=path,
                    )
                    self.assertEqual(result["decision"], expected_decision)
                    reason = result["reason"]
                    self.assertIn("writing-skills", reason)
                    self.assertIn("required for this action in this session", reason)
                    self.assertIn("not loaded yet", reason)
                    self.assertIn("read_file", reason)
                    self.assertNotIn("compaction or resume", reason)
                    self.assertNotIn("the Skill tool", reason)
                    self.assertNotIn("The Skill tool", reason)


class TestDelegatedWriteAndWorkflowGuards(
    _FastProjectDirMixin, _DispatchWorkspaceMixin, unittest.TestCase
):
    """Tests for inline-edit-guard, shell-write-guard, and workflow-model-guard delegation."""

    def test_HandleEvent_PreToolUseEditFileRelativePathUnderMismatchedCwd_ResolvesAgainstPayloadCwdAndDenies(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace(
            files={
                ".gitignore": ".agents/\n",
                "app.py": "value = 1\n",
            }
        )
        agents_dir = repo_dir / ".agents"
        agents_dir.mkdir(parents=True, exist_ok=True)
        self._start_and_clear_all_startup(cwd=repo_dir, artifact_dir=artifact_dir)
        payload = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["toolCall"] = {
            "name": "edit_file",
            "args": {"Path": "app.py", "Target": "value = 1", "Replacement": "value = 2"},
        }
        expected_decision = "deny"
        expected_guard = "inline-edit guard"
        original_cwd = os.getcwd()

        # Act
        try:
            os.chdir(str(agents_dir))
            result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)
        finally:
            os.chdir(original_cwd)

        # Assert
        self.assertEqual(result["decision"], expected_decision)
        self.assertIn(expected_guard, result["reason"])

    def test_HandleEvent_PreToolUseEditFileSmallMarkdown_AllowsEdit(self) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace(
            files={"notes.md": "# Title\nold line\n"}
        )
        self._start_and_clear_all_startup(cwd=repo_dir, artifact_dir=artifact_dir)
        payload = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["toolCall"] = {
            "name": "edit_file",
            "args": {"Path": "notes.md", "Target": "old line", "Replacement": "new line"},
        }
        expected_result = {"decision": "allow"}

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(result, expected_result)

    def test_HandleEvent_PreToolUseEditFileEmptyTargetOnMultiLineMarkdown_DoesNotInflateLineCount(
        self,
    ) -> None:
        # Arrange
        many_lines = "\n".join(
            [
                "alpha",
                "beta",
                "gamma",
                "delta",
                "epsilon",
                "zeta",
                "eta",
                "theta",
                "iota",
                "kappa",
                "lambda",
                "mu",
            ]
        ) + "\n"
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace(
            files={"notes.md": many_lines}
        )
        self._start_and_clear_all_startup(cwd=repo_dir, artifact_dir=artifact_dir)
        payload = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["toolCall"] = {
            "name": "edit_file",
            "args": {"Path": "notes.md", "Target": "", "Replacement": "added one\nadded two\n"},
        }
        expected_result = {"decision": "allow"}

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(result, expected_result)

    def test_HandleEvent_PreToolUseEditFileSingleEntryEditsGitignoreWorktrees_PreservesExemption(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace(
            files={".gitignore": "*.pyc\n"}
        )
        self._start_and_clear_all_startup(cwd=repo_dir, artifact_dir=artifact_dir)
        payload = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["toolCall"] = {
            "name": "edit_file",
            "args": {
                "Path": ".gitignore",
                "Edits": [{"Target": "*.pyc", "Replacement": "*.pyc\n.worktrees/"}],
            },
        }
        expected_result = {"decision": "allow"}

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(result, expected_result)

    def test_HandleEvent_PreToolUseEditFileMultiEntryEditsExceedingCap_DeniesAtomicallyWithoutLedgerWrite(
        self,
    ) -> None:
        # Arrange
        content = "\n".join(
            [
                "line a",
                "line b",
                "line c",
                "line d",
                "line e",
                "line f",
                "line g",
                "line h",
                "line i",
                "line j",
                "line k",
                "line l",
            ]
        ) + "\n"
        conv_id = "conv-main-alpha"
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace(
            files={"notes.md": content}
        )
        self._start_and_clear_all_startup(cwd=repo_dir, artifact_dir=artifact_dir, conv_id=conv_id)
        payload = self._base_payload(
            "PreToolUse",
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            conv_id=conv_id,
            root_id=conv_id,
        )
        payload["toolCall"] = {
            "name": "edit_file",
            "args": {
                "Path": "notes.md",
                "Edits": [
                    {
                        "Target": "line a\nline b\nline c",
                        "Replacement": "updated a\nupdated b\nupdated c",
                    },
                    {
                        "Target": "line g\nline h\nline i",
                        "Replacement": "updated g\nupdated h\nupdated i",
                    },
                ],
            },
        }
        expected_decision = "deny"
        expected_guard = "inline-edit guard"
        ledger_path = state_dir / f".inline-edit-ledger-{conv_id}.jsonl"

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(result["decision"], expected_decision)
        self.assertIn(expected_guard, result["reason"])
        self.assertFalse(ledger_path.exists())

    def test_HandleEvent_PreToolUseMultiEditsRepeatedTargetExceedingCap_DeniesAtomicallyWithoutLedgerWrite(
        self,
    ) -> None:
        # Arrange
        repeated_block = "\n".join(
            f"section {idx}\nplaceholder line" for idx in range(1, 7)
        )
        content = f"{repeated_block}\ntail line\n"
        conv_id = "conv-main-alpha"
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace(
            files={"notes.md": content}
        )
        self._start_and_clear_all_startup(cwd=repo_dir, artifact_dir=artifact_dir, conv_id=conv_id)
        payload = self._base_payload(
            "PreToolUse",
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            conv_id=conv_id,
            root_id=conv_id,
        )
        payload["toolCall"] = {
            "name": "edit_file",
            "args": {
                "Path": "notes.md",
                "Edits": [
                    {"Target": "placeholder line", "Replacement": "updated line"},
                    {"Target": "tail line", "Replacement": "updated tail"},
                ],
            },
        }
        expected_decision = "deny"
        expected_guard = "inline-edit guard"
        ledger_path = state_dir / f".inline-edit-ledger-{conv_id}.jsonl"

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(result["decision"], expected_decision)
        self.assertIn(expected_guard, result["reason"])
        self.assertFalse(ledger_path.exists())

    def test_HandleEvent_PreToolUseSingleEditRepeatedTargetExceedingCap_DeniesWithoutLedgerWrite(
        self,
    ) -> None:
        # Arrange
        content = "\n".join(f"section {idx}\nplaceholder line" for idx in range(1, 7)) + "\n"
        conv_id = "conv-main-alpha"
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace(
            files={"notes.md": content}
        )
        self._start_and_clear_all_startup(cwd=repo_dir, artifact_dir=artifact_dir, conv_id=conv_id)
        payload = self._base_payload(
            "PreToolUse",
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            conv_id=conv_id,
            root_id=conv_id,
        )
        payload["toolCall"] = {
            "name": "edit_file",
            "args": {
                "Path": "notes.md",
                "Target": "placeholder line",
                "Replacement": "updated line",
            },
        }
        expected_decision = "deny"
        expected_guard = "inline-edit guard"
        ledger_path = state_dir / f".inline-edit-ledger-{conv_id}.jsonl"

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(result["decision"], expected_decision)
        self.assertIn(expected_guard, result["reason"])
        self.assertFalse(ledger_path.exists())

    def test_HandleEvent_PreToolUseWriteFileAppendSmallOnLargeMarkdown_CountsOnlyAppendedLines(
        self,
    ) -> None:
        # Arrange
        existing_lines = "\n".join(["existing line"] * 15) + "\n"
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace(
            files={"notes.md": existing_lines}
        )
        self._start_and_clear_all_startup(cwd=repo_dir, artifact_dir=artifact_dir)
        payload = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["toolCall"] = {
            "name": "write_file",
            "args": {
                "Path": "notes.md",
                "Content": "appended one\nappended two\n",
                "Append": True,
            },
        }
        expected_result = {"decision": "allow"}

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(result, expected_result)

    def test_HandleEvent_PreToolUseWriteFileAppendExceedingCap_DeniesEdit(self) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace(
            files={"notes.md": "first line\nsecond line\n"}
        )
        self._start_and_clear_all_startup(cwd=repo_dir, artifact_dir=artifact_dir)
        appended = "\n".join(
            [
                "extra a",
                "extra b",
                "extra c",
                "extra d",
                "extra e",
                "extra f",
                "extra g",
                "extra h",
                "extra i",
                "extra j",
                "extra k",
                "extra l",
            ]
        ) + "\n"
        payload = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["toolCall"] = {
            "name": "write_file",
            "args": {
                "Path": "notes.md",
                "Content": appended,
                "Append": True,
            },
        }
        expected_decision = "deny"
        expected_guard = "inline-edit guard"

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(result["decision"], expected_decision)
        self.assertIn(expected_guard, result["reason"])

    def test_HandleEvent_PreToolUseWriteFileStringFalseAppend_DoesNotAppendAndDeniesOverwrite(
        self,
    ) -> None:
        # Arrange
        existing_lines = "\n".join(f"existing line {idx}" for idx in range(1, 13)) + "\n"
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace(
            files={"notes.md": existing_lines}
        )
        self._start_and_clear_all_startup(cwd=repo_dir, artifact_dir=artifact_dir)
        payload = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["toolCall"] = {
            "name": "write_file",
            "args": {
                "Path": "notes.md",
                "Content": "replacement only\n",
                "Append": "false",
            },
        }
        expected_decision = "deny"
        expected_guard = "inline-edit guard"

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(result["decision"], expected_decision)
        self.assertIn(expected_guard, result["reason"])

    def test_HandleEvent_PreToolUseMultiEditsOnMissingTarget_HandlesCleanlyWithoutCrash(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        self._start_and_clear_all_startup(cwd=repo_dir, artifact_dir=artifact_dir)
        payload = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["toolCall"] = {
            "name": "edit_file",
            "args": {
                "Path": "missing_notes.md",
                "Edits": [
                    {"Target": "absent a", "Replacement": "added a"},
                    {"Target": "absent b", "Replacement": "added b"},
                ],
            },
        }
        expected_result = {"decision": "allow"}

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(result, expected_result)

    def test_HandleEvent_PreToolUseWriteFileAppendOnMissingTarget_HandlesCleanlyWithoutCrash(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        self._start_and_clear_all_startup(cwd=repo_dir, artifact_dir=artifact_dir)
        payload = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["toolCall"] = {
            "name": "write_file",
            "args": {
                "Path": "missing_append.md",
                "Content": "one line\ntwo line\n",
                "Append": True,
            },
        }
        expected_result = {"decision": "allow"}

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(result, expected_result)

    def test_HandleEvent_PreToolUseSubagentEditPythonFile_AllowsCall(self) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        self._start_session(cwd=repo_dir, artifact_dir=artifact_dir)
        payload = self._base_payload(
            "PreToolUse",
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            conv_id="conv-sub-beta",
            root_id="conv-main-alpha",
        )
        payload["toolCall"] = {
            "name": "edit_file",
            "args": {
                "Path": "tracked.py",
                "Target": "print('hello')",
                "Replacement": "print('updated')",
            },
        }
        expected_result = {"decision": "allow"}

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(result, expected_result)

    def test_HandleEvent_PreToolUseRunCommandOverwriteTrackedMainSession_DeniesOverwrite(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        self._start_and_clear_all_startup(cwd=repo_dir, artifact_dir=artifact_dir)
        payload = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["toolCall"] = {
            "name": "run_command",
            "args": {"CommandLine": "echo x > tracked.py"},
        }
        expected_decision = "deny"
        expected_guard = "shell-write-guard"

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(result["decision"], expected_decision)
        self.assertIn(expected_guard, result["reason"])

    def test_HandleEvent_PreToolUseRunCommandOverwriteTrackedSubagent_DeniesOverwrite(self) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        self._start_session(cwd=repo_dir, artifact_dir=artifact_dir)
        payload = self._base_payload(
            "PreToolUse",
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            conv_id="conv-sub-beta",
            root_id="conv-main-alpha",
        )
        payload["toolCall"] = {
            "name": "run_command",
            "args": {"CommandLine": "echo x > tracked.py"},
        }
        expected_decision = "deny"
        expected_guard = "shell-write-guard"

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(result["decision"], expected_decision)
        self.assertIn(expected_guard, result["reason"])

    def test_HandleEvent_PreToolUseRunWorkflowUnpinnedAgent_DeniesCall(self) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        self._start_and_clear_all_startup(cwd=repo_dir, artifact_dir=artifact_dir)
        payload = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["toolCall"] = {
            "name": "run_workflow",
            "args": {"Script": 'agent("task")'},
        }
        expected_decision = "deny"
        expected_guard = "workflow-model-guard"

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(result["decision"], expected_decision)
        self.assertIn(expected_guard, result["reason"])

    def test_HandleEvent_PreToolUseRunWorkflowPinnedAgent_AllowsCall(self) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        self._start_and_clear_all_startup(cwd=repo_dir, artifact_dir=artifact_dir)
        payload = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["toolCall"] = {
            "name": "run_workflow",
            "args": {"Script": 'agent("task", model: "flash")'},
        }
        expected_result = {"decision": "allow"}

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(result, expected_result)

    def test_HandleEvent_PreToolUseRunWorkflowInheritOkMarker_AllowsCall(self) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        self._start_and_clear_all_startup(cwd=repo_dir, artifact_dir=artifact_dir)
        payload = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["toolCall"] = {
            "name": "run_workflow",
            "args": {"Script": '// WORKFLOW-MODEL-INHERIT-OK\nagent("task")'},
        }
        expected_result = {"decision": "allow"}

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(result, expected_result)

    def test_HandleEvent_PreToolUseRunCommandCleanGitCommit_AllowsCall(self) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        self._start_and_clear_all_startup(cwd=repo_dir, artifact_dir=artifact_dir)
        self._clear_skills(
            ["versioning", "verification-before-completion"],
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            runner=_fake_hook_runner,
        )
        payload = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["toolCall"] = {
            "name": "run_command",
            "args": {"CommandLine": 'git commit -m "Add clean message"'},
        }
        expected_result = {"decision": "allow"}

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(result, expected_result)

    def test_HandleEvent_PreToolUseRunCommandNonAsciiCommitMessage_DeniesWithNonAsciiReason(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        self._start_and_clear_all_startup(cwd=repo_dir, artifact_dir=artifact_dir)
        self._clear_skills(
            ["versioning", "verification-before-completion"],
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            runner=_fake_hook_runner,
        )
        payload = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        non_ascii_word = b"caf\xc3\xa9".decode("utf-8")
        payload["toolCall"] = {
            "name": "run_command",
            "args": {"CommandLine": f'git commit -m "Add {non_ascii_word} note"'},
        }
        expected_decision = "deny"
        expected_class = "non-ASCII"

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(result["decision"], expected_decision)
        self.assertIn(expected_class, result["reason"])

    def test_HandleEvent_PreToolUseRunCommandShellWriteAndNonAsciiCommit_ReturnsShellWriteReason(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        self._start_and_clear_all_startup(cwd=repo_dir, artifact_dir=artifact_dir)
        self._clear_skills(
            ["versioning", "verification-before-completion"],
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            runner=_fake_hook_runner,
        )
        payload = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        non_ascii_word = b"caf\xc3\xa9".decode("utf-8")
        payload["toolCall"] = {
            "name": "run_command",
            "args": {
                "CommandLine": (
                    f'echo x > tracked.py && git commit -m "Add {non_ascii_word} note"'
                ),
            },
        }
        expected_decision = "deny"
        expected_guard = "shell-write-guard"
        unexpected_guard = "non-ASCII"

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(result["decision"], expected_decision)
        self.assertIn(expected_guard, result["reason"])
        self.assertNotIn(unexpected_guard, result["reason"])

    def test_HandleEvent_PreToolUseEditWriteAndWorkflowCalls_RunOnlyTheirOneSecondaryGuard(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        self._start_and_clear_all_startup(cwd=repo_dir, artifact_dir=artifact_dir)
        cases = [
            (
                "edit_file",
                {"Path": "notes.md", "Target": "initial line", "Replacement": "changed line"},
                "inline-edit-guard.sh",
            ),
            (
                "write_file",
                {"Path": "notes.md", "Content": "appended\n", "Append": True},
                "inline-edit-guard.sh",
            ),
            (
                "run_workflow",
                {"Script": 'agent("task", model: "flash")'},
                "workflow-model-guard.sh",
            ),
        ]
        expected_result = {"decision": "allow"}

        for tool_name, args, expected_script in cases:
            with self.subTest(tool=tool_name):
                payload = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
                payload["toolCall"] = {"name": tool_name, "args": args}
                called_scripts: list[str] = []

                def recording_runner(
                    cmd: Sequence[str],
                    _cwd: str,
                    _env: dict[str, str],
                    _stdin: str,
                    _timeout: float,
                ) -> tuple[int, str, str]:
                    called_scripts.append(Path(cmd[1]).name)
                    return (0, "", "")

                # Act
                result = dispatch.handle_event(
                    payload, hooks_dir=HOOKS_DIR, runner=recording_runner
                )

                # Assert
                self.assertEqual(result, expected_result)
                self.assertEqual(called_scripts, ["bootstrap-gate-pre.sh", expected_script])


class TestFailOpenAndCliMain(_DispatchWorkspaceMixin, unittest.TestCase):
    """Tests for fail-open error handling and CLI main() stdin/stdout contract."""

    def test_Main_MalformedJsonStdin_ExitsZeroWithEmptyJsonObject(self) -> None:
        # Arrange
        stdin_stream = io.StringIO("{malformed json")
        stdout_stream = io.StringIO()
        expected_exit_code = 0
        expected_output: dict[str, Any] = {}

        # Act
        with mock.patch("sys.stdin", stdin_stream), mock.patch("sys.stdout", stdout_stream):
            exit_code = dispatch.main([])

        # Assert
        self.assertEqual(exit_code, expected_exit_code)
        self.assertEqual(json.loads(stdout_stream.getvalue()), expected_output)

    def test_Main_EmptyStdin_ExitsZeroWithEmptyJsonObject(self) -> None:
        # Arrange
        stdin_stream = io.StringIO("")
        stdout_stream = io.StringIO()
        expected_exit_code = 0
        expected_output: dict[str, Any] = {}

        # Act
        with mock.patch("sys.stdin", stdin_stream), mock.patch("sys.stdout", stdout_stream):
            exit_code = dispatch.main([])

        # Assert
        self.assertEqual(exit_code, expected_exit_code)
        self.assertEqual(json.loads(stdout_stream.getvalue()), expected_output)

    def test_Main_NonObjectJsonStdin_ExitsZeroWithEmptyJsonObject(self) -> None:
        # Arrange
        stdin_stream = io.StringIO('["not", "an", "object"]')
        stdout_stream = io.StringIO()
        expected_exit_code = 0
        expected_output: dict[str, Any] = {}

        # Act
        with mock.patch("sys.stdin", stdin_stream), mock.patch("sys.stdout", stdout_stream):
            exit_code = dispatch.main([])

        # Assert
        self.assertEqual(exit_code, expected_exit_code)
        self.assertEqual(json.loads(stdout_stream.getvalue()), expected_output)

    def test_HandleEvent_UnknownHookEventName_FailsOpenWithEmptyDict(self) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        payload = self._base_payload("UnknownFutureEvent", cwd=repo_dir, artifact_dir=artifact_dir)
        expected_result: dict[str, Any] = {}

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(result, expected_result)

    def test_HandleEvent_MissingDelegatedScriptOnSessionStart_FailsOpenWithEmptyDict(self) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        empty_hooks = tempfile.TemporaryDirectory()
        self.addCleanup(empty_hooks.cleanup)
        payload = self._base_payload("SessionStart", cwd=repo_dir, artifact_dir=artifact_dir)
        expected_result: dict[str, Any] = {}

        # Act
        result = dispatch.handle_event(payload, hooks_dir=Path(empty_hooks.name))

        # Assert
        self.assertEqual(result, expected_result)

    def test_HandleEvent_MissingDelegatedScriptOnPreToolUse_FailsOpenWithAllow(self) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        empty_hooks = tempfile.TemporaryDirectory()
        self.addCleanup(empty_hooks.cleanup)
        payload = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["toolCall"] = {"name": "run_command", "args": {"CommandLine": "echo hi"}}
        expected_result = {"decision": "allow"}

        # Act
        result = dispatch.handle_event(payload, hooks_dir=Path(empty_hooks.name))

        # Assert
        self.assertEqual(result, expected_result)

    def test_HandleEvent_RunnerTimeoutExpiredOnPreToolUse_FailsOpenWithAllow(self) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        payload = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["toolCall"] = {"name": "run_command", "args": {"CommandLine": "echo hi"}}
        expected_result = {"decision": "allow"}

        def timeout_runner(*_args: Any) -> tuple[int, str, str]:
            raise subprocess.TimeoutExpired(cmd="hook.sh", timeout=1)

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR, runner=timeout_runner)

        # Assert
        self.assertEqual(result, expected_result)

    def test_HandleEvent_RunnerOsErrorOnSessionStart_FailsOpenWithEmptyDict(self) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        payload = self._base_payload("SessionStart", cwd=repo_dir, artifact_dir=artifact_dir)
        expected_result: dict[str, Any] = {}

        def failing_runner(*_args: Any) -> tuple[int, str, str]:
            raise OSError("exec failed")

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR, runner=failing_runner)

        # Assert
        self.assertEqual(result, expected_result)

    def test_HandleEvent_UnhandledExceptionOnPreToolUse_FailOpenWithAllow(self) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        payload = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["toolCall"] = {"name": "run_command", "args": {"CommandLine": "echo hi"}}

        class _FailingHooksDir(type(Path())):
            def resolve(self, strict: bool = False) -> Path:
                raise RuntimeError("boom")

            def __fspath__(self) -> str:
                raise RuntimeError("boom")

        failing_hooks_dir = _FailingHooksDir(HOOKS_DIR)
        expected_result = {"decision": "allow"}

        # Act
        result = dispatch.handle_event(payload, hooks_dir=failing_hooks_dir)

        # Assert
        self.assertEqual(result, expected_result)

    def test_Main_UnhandledExceptionOnPreToolUse_ExitsZeroWithAllow(self) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        payload = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["toolCall"] = {"name": "run_command", "args": {"CommandLine": "echo hi"}}
        stdin_stream = io.StringIO(json.dumps(payload))
        stdout_stream = io.StringIO()
        expected_result = {"decision": "allow"}
        expected_exit_code = 0

        # Act
        with (
            mock.patch("sys.stdin", stdin_stream),
            mock.patch("sys.stdout", stdout_stream),
            mock.patch.object(dispatch, "handle_event", side_effect=RuntimeError("boom")),
        ):
            exit_code = dispatch.main([])

        # Assert
        self.assertEqual(exit_code, expected_exit_code)
        self.assertEqual(json.loads(stdout_stream.getvalue()), expected_result)

    def test_Main_ValidSessionStartStdin_ExitsZeroWithStrictProtojsonStdout(self) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        payload = self._base_payload("SessionStart", cwd=repo_dir, artifact_dir=artifact_dir)
        stdin_stream = io.StringIO(json.dumps(payload))
        stdout_stream = io.StringIO()
        expected_exit_code = 0
        expected_top_keys = {"injectSteps"}
        expected_step_count = 1
        expected_step_keys = {"systemMessage"}
        expected_read_file_marker = "read_file"

        # Act
        with mock.patch("sys.stdin", stdin_stream), mock.patch("sys.stdout", stdout_stream):
            exit_code = dispatch.main([])

        # Assert
        self.assertEqual(exit_code, expected_exit_code)
        parsed = json.loads(stdout_stream.getvalue())
        self.assertEqual(set(parsed.keys()), expected_top_keys)
        self.assertIsInstance(parsed["injectSteps"], list)
        self.assertEqual(len(parsed["injectSteps"]), expected_step_count)
        step = parsed["injectSteps"][0]
        self.assertIsInstance(step, dict)
        self.assertEqual(set(step.keys()), expected_step_keys)
        self.assertIsInstance(step["systemMessage"], dict)
        self.assertEqual(set(step["systemMessage"].keys()), expected_step_keys)
        message_text = step["systemMessage"]["systemMessage"]
        self.assertIsInstance(message_text, str)
        self.assertIn(expected_read_file_marker, message_text)


_TELEMETRY_ENV = "STS_TELEMETRY_LOG"
_TELEMETRY_REQUIRED_KEYS = frozenset({
    "schema_version",
    "event_id",
    "ts",
    "harness",
    "session_id",
    "kind",
    "source",
    "detail",
})
_TELEMETRY_EVENT_ID_RE = re.compile(r"^[0-9a-f]{16}$")
_TELEMETRY_TS_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")
_FT_SCHEMA_PATH = _REPO_ROOT / "tools" / "friction_telemetry" / "ft_schema.py"


_SAVED_TELEMETRY_VALUE: str | None = None


def setUpModule() -> None:
    """Remove an inherited telemetry target so no existing test writes a log."""
    global _SAVED_TELEMETRY_VALUE
    _SAVED_TELEMETRY_VALUE = os.environ.get(_TELEMETRY_ENV)
    os.environ.pop(_TELEMETRY_ENV, None)


def tearDownModule() -> None:
    """Restore the telemetry target the process had before this module ran."""
    if _SAVED_TELEMETRY_VALUE is None:
        os.environ.pop(_TELEMETRY_ENV, None)
    else:
        os.environ[_TELEMETRY_ENV] = _SAVED_TELEMETRY_VALUE


def _check_telemetry_event(
    event: dict[str, Any],
    expected_kind: str = "session_start",
    expected_source: str | None = "agy-dispatch",
) -> list[str]:
    """Return the problems found in one telemetry event.

    A None expected_source accepts any non-empty string source.
    """
    problems: list[str] = []
    if set(event.keys()) != _TELEMETRY_REQUIRED_KEYS:
        problems.append(f"keys are {sorted(event.keys())}")
    if event.get("schema_version") != "1":
        problems.append("schema_version is not '1'")
    if event.get("harness") != "agy":
        problems.append("harness is not 'agy'")
    if event.get("kind") != expected_kind:
        problems.append(f"kind is not {expected_kind!r}")
    source = event.get("source")
    if expected_source is not None:
        if source != expected_source:
            problems.append(f"source is not {expected_source!r}")
    elif not isinstance(source, str) or not source:
        problems.append("source is empty or not a string")
    session_id = event.get("session_id")
    if not isinstance(session_id, str) or not session_id:
        problems.append("session_id is empty or not a string")
    event_id = event.get("event_id")
    if not isinstance(event_id, str) or not _TELEMETRY_EVENT_ID_RE.match(event_id):
        problems.append("event_id is not 16 lowercase hex characters")
    ts = event.get("ts")
    if not isinstance(ts, str) or not _TELEMETRY_TS_RE.match(ts):
        problems.append("ts does not match %Y-%m-%dT%H:%M:%SZ")
    detail = event.get("detail")
    if not isinstance(detail, str) or len(detail) > 200:
        problems.append("detail is not a string of at most 200 characters")
    return problems


class TestTelemetryEmitterSessionStart(
    _FastProjectDirMixin, _DispatchWorkspaceMixin, unittest.TestCase
):
    """Opt-in fail-open telemetry emitter, driven through the SessionStart event."""

    @staticmethod
    @contextlib.contextmanager
    def _telemetry_env(value: str | None) -> Iterator[None]:
        with mock.patch.dict(os.environ):
            os.environ.pop(_TELEMETRY_ENV, None)
            if value is not None:
                os.environ[_TELEMETRY_ENV] = value
            yield

    @staticmethod
    def _run_session_start(
        repo_dir: Path,
        artifact_dir: Path,
        state_dir: Path,
        *,
        conv_id: str = "conv-main-alpha",
        root_id: str = "conv-main-alpha",
    ) -> dict[str, Any]:
        shutil.rmtree(state_dir, ignore_errors=True)
        payload = _DispatchWorkspaceMixin._base_payload(
            "SessionStart",
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            conv_id=conv_id,
            root_id=root_id,
        )
        return dispatch.handle_event(
            payload, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
        )

    @staticmethod
    def _snapshot_files(*roots: Path) -> set[str]:
        found: set[str] = set()
        for root in roots:
            for dirpath, _dirnames, filenames in os.walk(root):
                for name in filenames:
                    found.add(os.path.join(dirpath, name))
        return found

    def _enter_scratch_cwd(self) -> Path:
        """Make a fresh temp directory the process cwd, so a relative target lands there."""
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        old_cwd = os.getcwd()
        os.chdir(scratch.name)
        self.addCleanup(os.chdir, old_cwd)
        return Path(scratch.name)

    def _assert_emitter_writes_good_path(self) -> None:
        """Control: a writable target must get one line; a failure means the emitter is missing."""
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace()
        log_path = repo_dir.parent / "control.jsonl"
        with self._telemetry_env(str(log_path)):
            self._run_session_start(repo_dir, artifact_dir, state_dir)
        self.assertTrue(log_path.exists(), "emitter wrote no line to a writable path")

    def _run_fail_open(
        self,
        repo_dir: Path,
        artifact_dir: Path,
        state_dir: Path,
        telemetry_value: str,
        injected: Any = None,
    ) -> tuple[dict[str, Any], dict[str, Any], str, str]:
        """Return (normal result, actual result, captured stdout, captured stderr)."""
        with self._telemetry_env(None):
            expected = self._run_session_start(repo_dir, artifact_dir, state_dir)
        injected_ctx = injected if injected is not None else contextlib.nullcontext()
        stdout_buf = io.StringIO()
        stderr_buf = io.StringIO()
        with self._telemetry_env(telemetry_value):
            with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
                with injected_ctx:
                    actual = self._run_session_start(repo_dir, artifact_dir, state_dir)
        return expected, actual, stdout_buf.getvalue(), stderr_buf.getvalue()

    def test_HandleEvent_SessionStartUnsetTelemetryTarget_CreatesNoFileAndMatchesGoodPath(
        self,
    ) -> None:
        # Arrange
        self._assert_emitter_writes_good_path()
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace()
        tree_root = repo_dir.parent
        scratch_dir = self._enter_scratch_cwd()
        files_before = self._snapshot_files(tree_root, scratch_dir)
        good_log = tree_root / "telemetry.jsonl"
        expected_extra_root = str(state_dir) + os.sep

        # Act
        with self._telemetry_env(None):
            unset_result = self._run_session_start(repo_dir, artifact_dir, state_dir)
        files_created = self._snapshot_files(tree_root, scratch_dir) - files_before
        with self._telemetry_env(str(good_log)):
            good_result = self._run_session_start(repo_dir, artifact_dir, state_dir)

        # Assert
        for path in files_created:
            self.assertTrue(path.startswith(expected_extra_root), f"unexpected file {path}")
        self.assertEqual(unset_result, good_result)

    def test_HandleEvent_SessionStartEmptyTelemetryTarget_CreatesNoFileAndMatchesGoodPath(
        self,
    ) -> None:
        # Arrange
        self._assert_emitter_writes_good_path()
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace()
        tree_root = repo_dir.parent
        scratch_dir = self._enter_scratch_cwd()
        files_before = self._snapshot_files(tree_root, scratch_dir)
        blank_values = ("", "   \t ")
        expected_extra_root = str(state_dir) + os.sep

        # Act
        results: list[dict[str, Any]] = []
        for value in blank_values:
            with self._telemetry_env(value):
                results.append(self._run_session_start(repo_dir, artifact_dir, state_dir))
        files_created = self._snapshot_files(tree_root, scratch_dir) - files_before
        with self._telemetry_env(str(tree_root / "telemetry.jsonl")):
            good_result = self._run_session_start(repo_dir, artifact_dir, state_dir)

        # Assert
        for path in files_created:
            self.assertTrue(path.startswith(expected_extra_root), f"unexpected file {path}")
        for result in results:
            self.assertEqual(result, good_result)

    def test_HandleEvent_SessionStartWritableLog_AppendsOneSchemaLine(self) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace()
        log_path = repo_dir.parent / "telemetry.jsonl"
        expected_line_count = 1
        expected_session_id = "conv-main-alpha"
        expected_kind = "session_start"

        # Act
        with self._telemetry_env(str(log_path)):
            self._run_session_start(repo_dir, artifact_dir, state_dir)

        # Assert
        self.assertTrue(log_path.exists(), "emitter wrote no line to the log path")
        raw = log_path.read_bytes()
        self.assertTrue(all(byte < 0x80 for byte in raw), "telemetry line is not ASCII")
        lines = raw.decode("ascii").splitlines()
        self.assertEqual(len(lines), expected_line_count)
        event = json.loads(lines[0])
        self.assertEqual(set(event.keys()), _TELEMETRY_REQUIRED_KEYS)
        self.assertEqual(event["schema_version"], "1")
        self.assertEqual(event["harness"], "agy")
        self.assertEqual(event["kind"], expected_kind)
        self.assertEqual(event["source"], "agy-dispatch")
        self.assertEqual(event["session_id"], expected_session_id)
        self.assertRegex(event["event_id"], r"^[0-9a-f]{16}$")
        self.assertRegex(event["ts"], r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")
        self.assertEqual(_check_telemetry_event(event), [])

    def test_HandleEvent_SessionStartSecondCall_AppendsSecondLineAndKeepsFirst(self) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace()
        log_path = repo_dir.parent / "telemetry.jsonl"
        expected_line_count = 2
        with self._telemetry_env(str(log_path)):
            self._run_session_start(repo_dir, artifact_dir, state_dir)
            self.assertTrue(log_path.exists(), "emitter wrote no line on the first call")
            first_bytes = log_path.read_bytes()

            # Act
            self._run_session_start(repo_dir, artifact_dir, state_dir)

        # Assert
        raw = log_path.read_bytes()
        self.assertTrue(raw.startswith(first_bytes), "first line was changed")
        lines = raw.decode("ascii").splitlines()
        self.assertEqual(len(lines), expected_line_count)
        first_event = json.loads(lines[0])
        second_event = json.loads(lines[1])
        self.assertNotEqual(first_event["event_id"], second_event["event_id"])
        self.assertEqual(_check_telemetry_event(second_event), [])

    def test_HandleEvent_SessionStartMissingLogInSpacedNonAsciiDir_CreatesFile(self) -> None:
        # Arrange
        self._assert_emitter_writes_good_path()
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace()
        target_dir = repo_dir.parent / "ft sp\u00e4ce"
        target_dir.mkdir()
        log_path = target_dir / "telemetry.jsonl"
        expected_line_count = 1

        # Act
        with self._telemetry_env(str(log_path)):
            self._run_session_start(repo_dir, artifact_dir, state_dir)

        # Assert
        self.assertTrue(log_path.exists(), "log file was not created")
        lines = log_path.read_bytes().decode("ascii").splitlines()
        self.assertEqual(len(lines), expected_line_count)
        self.assertEqual(_check_telemetry_event(json.loads(lines[0])), [])

    def test_HandleEvent_SessionStartSubagent_WritesNothing(self) -> None:
        # Arrange
        self._assert_emitter_writes_good_path()
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace()
        log_path = repo_dir.parent / "telemetry.jsonl"
        expected_line_count = 1
        with self._telemetry_env(str(log_path)):
            self._run_session_start(repo_dir, artifact_dir, state_dir)
            self.assertEqual(len(log_path.read_bytes().splitlines()), expected_line_count)

            # Act
            self._run_session_start(
                repo_dir,
                artifact_dir,
                state_dir,
                conv_id="conv-sub-beta",
                root_id="conv-main-alpha",
            )

        # Assert
        self.assertEqual(len(log_path.read_bytes().splitlines()), expected_line_count)

    def test_HandleEvent_SessionStartEmptySessionId_WritesNothingAndMatchesUnset(self) -> None:
        # Arrange
        self._assert_emitter_writes_good_path()
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace()
        log_path = repo_dir.parent / "telemetry.jsonl"
        payload = self._base_payload(
            "SessionStart",
            cwd=repo_dir,
            artifact_dir=artifact_dir,
        )
        payload.pop("conversationId")
        payload.pop("rootConversationId")

        # Act
        shutil.rmtree(state_dir, ignore_errors=True)
        with self._telemetry_env(None):
            unset_result = dispatch.handle_event(
                dict(payload), hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
            )
        shutil.rmtree(state_dir, ignore_errors=True)
        with self._telemetry_env(str(log_path)):
            good_result = dispatch.handle_event(
                dict(payload), hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
            )

        # Assert
        self.assertFalse(log_path.exists(), "an event was written without a session id")
        self.assertEqual(good_result, unset_result)

    def _assert_unsafe_session_id_writes_nothing(self, conv_id: str) -> None:
        """Shared body: an unsafe session id logs nothing and leaves the hook result unchanged."""
        self._assert_emitter_writes_good_path()
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace()
        log_path = repo_dir.parent / "telemetry.jsonl"

        # Act
        with self._telemetry_env(None):
            unset_result = self._run_session_start(
                repo_dir, artifact_dir, state_dir, conv_id=conv_id, root_id=conv_id,
            )
        with self._telemetry_env(str(log_path)):
            set_result = self._run_session_start(
                repo_dir, artifact_dir, state_dir, conv_id=conv_id, root_id=conv_id,
            )

        # Assert
        self.assertFalse(log_path.exists(), f"an event was written for session id {conv_id!r}")
        self.assertEqual(set_result, unset_result)

    def test_HandleEvent_SessionStartSlashInSessionId_WritesNothingAndMatchesUnset(self) -> None:
        # Arrange
        conv_id = "a/b"

        # Act & Assert
        self._assert_unsafe_session_id_writes_nothing(conv_id)

    def test_HandleEvent_SessionStartParentPathInSessionId_WritesNothingAndMatchesUnset(
        self,
    ) -> None:
        # Arrange
        conv_id = "../../escape"

        # Act & Assert
        self._assert_unsafe_session_id_writes_nothing(conv_id)

    def test_HandleEvent_SessionStartTrailingNewlineInSessionId_WritesNothingAndMatchesUnset(
        self,
    ) -> None:
        # Arrange
        conv_id = "abc\n"

        # Act & Assert
        self._assert_unsafe_session_id_writes_nothing(conv_id)

    def test_HandleEvent_SessionStartBadAndGoodTargets_ReturnValueUnchanged(self) -> None:
        # Arrange
        self._assert_emitter_writes_good_path()
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace()
        blocker = repo_dir.parent / "blocker"
        blocker.write_text("not a directory\n", encoding="utf-8")
        good_log = repo_dir.parent / "telemetry.jsonl"
        bad_log = blocker / "telemetry.jsonl"

        # Act
        with self._telemetry_env(None):
            unset_result = self._run_session_start(repo_dir, artifact_dir, state_dir)
        with self._telemetry_env(str(good_log)):
            good_result = self._run_session_start(repo_dir, artifact_dir, state_dir)
        with self._telemetry_env(str(bad_log)):
            bad_result = self._run_session_start(repo_dir, artifact_dir, state_dir)

        # Assert
        self.assertEqual(good_result, unset_result)
        self.assertEqual(bad_result, unset_result)

    def test_Main_SessionStartTelemetryTargets_StdoutByteIdenticalAndExitZero(self) -> None:
        # Arrange
        self._assert_emitter_writes_good_path()
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace()
        blocker = repo_dir.parent / "blocker"
        blocker.write_text("not a directory\n", encoding="utf-8")
        targets = (
            None,
            str(repo_dir.parent / "telemetry.jsonl"),
            str(blocker / "telemetry.jsonl"),
        )
        payload_text = json.dumps(self._base_payload(
            "SessionStart",
            cwd=repo_dir,
            artifact_dir=artifact_dir,
        ))
        expected_exit_code = 0
        outputs: list[tuple[int, str]] = []

        # Act
        for target in targets:
            shutil.rmtree(state_dir, ignore_errors=True)
            stdout_stream = io.StringIO()
            with self._telemetry_env(target), \
                    self._fake_bash_hooks(), \
                    mock.patch("sys.stdin", io.StringIO(payload_text)), \
                    mock.patch("sys.stdout", stdout_stream):
                exit_code = dispatch.main([])
            outputs.append((exit_code, stdout_stream.getvalue()))

        # Assert
        for exit_code, text in outputs:
            self.assertEqual(exit_code, expected_exit_code)
            self.assertEqual(text, outputs[0][1])

    def test_HandleEvent_SessionStartParentIsRegularFile_ReturnsNormalResultSilently(
        self,
    ) -> None:
        # Arrange
        self._assert_emitter_writes_good_path()
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace()
        blocker = repo_dir.parent / "blocker"
        blocker.write_text("not a directory\n", encoding="utf-8")

        # Act
        expected, actual, stdout_text, stderr_text = self._run_fail_open(
            repo_dir, artifact_dir, state_dir, str(blocker / "telemetry.jsonl"),
        )
        # Assert
        self.assertEqual(actual, expected)
        self.assertEqual(stdout_text, "")
        self.assertEqual(stderr_text, "")

    def test_HandleEvent_SessionStartPathIsDirectory_ReturnsNormalResultSilently(self) -> None:
        # Arrange
        self._assert_emitter_writes_good_path()
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace()
        directory_target = repo_dir.parent / "as-dir"
        directory_target.mkdir()

        # Act
        expected, actual, stdout_text, stderr_text = self._run_fail_open(
            repo_dir, artifact_dir, state_dir, str(directory_target),
        )
        # Assert
        self.assertEqual(actual, expected)
        self.assertEqual(stdout_text, "")
        self.assertEqual(stderr_text, "")

    @unittest.skipUnless(hasattr(os, "mkfifo"), "os.mkfifo is not available")
    def test_HandleEvent_SessionStartPathIsFifo_ReturnsPromptlyAndSilently(self) -> None:
        # Arrange
        self._assert_emitter_writes_good_path()
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace()
        fifo_path = repo_dir.parent / "telemetry.fifo"
        os.mkfifo(fifo_path)
        expected_join_seconds = 5
        with self._telemetry_env(None):
            expected = self._run_session_start(repo_dir, artifact_dir, state_dir)
        outcome: dict[str, Any] = {}

        def _worker() -> None:
            outcome["result"] = self._run_session_start(repo_dir, artifact_dir, state_dir)

        stdout_buf = io.StringIO()
        stderr_buf = io.StringIO()

        # Act
        with self._telemetry_env(str(fifo_path)):
            with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
                worker = threading.Thread(target=_worker, daemon=True)
                worker.start()
                worker.join(expected_join_seconds)

        # Assert
        self.assertFalse(worker.is_alive(), "emitter blocked on a FIFO")
        self.assertEqual(outcome.get("result"), expected)
        self.assertEqual(stdout_buf.getvalue(), "")
        self.assertEqual(stderr_buf.getvalue(), "")

    @unittest.skipUnless(hasattr(os, "mkfifo"), "os.mkfifo is not available")
    def test_HandleEvent_SessionStartFifoStatFails_ReturnsPromptlyAndSilently(self) -> None:
        # Arrange
        self._assert_emitter_writes_good_path()
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace()
        fifo_path = repo_dir.parent / "telemetry.fifo"
        os.mkfifo(fifo_path)
        expected_join_seconds = 5
        real_stat = os.stat

        def _stat_hiding_fifo(path: Any, *args: Any, **kwargs: Any) -> os.stat_result:
            if os.fspath(path) == str(fifo_path):
                raise FileNotFoundError(path)
            return real_stat(path, *args, **kwargs)

        with self._telemetry_env(None):
            expected = self._run_session_start(repo_dir, artifact_dir, state_dir)
        outcome: dict[str, Any] = {}

        def _worker() -> None:
            outcome["result"] = self._run_session_start(repo_dir, artifact_dir, state_dir)

        stdout_buf = io.StringIO()
        stderr_buf = io.StringIO()

        # Act
        with self._telemetry_env(str(fifo_path)):
            with mock.patch.object(dispatch.os, "stat", side_effect=_stat_hiding_fifo):
                with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
                    worker = threading.Thread(target=_worker, daemon=True)
                    worker.start()
                    worker.join(expected_join_seconds)

        # Assert
        self.assertFalse(worker.is_alive(), "emitter blocked on a FIFO")
        self.assertEqual(outcome.get("result"), expected)
        self.assertEqual(stdout_buf.getvalue(), "")
        self.assertEqual(stderr_buf.getvalue(), "")

    @unittest.skipUnless(hasattr(os, "mkfifo"), "os.mkfifo is not available")
    def test_HandleEvent_SessionStartFifoHasReader_WritesNoBytes(self) -> None:
        # Arrange
        self._assert_emitter_writes_good_path()
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace()
        fifo_path = repo_dir.parent / "telemetry.fifo"
        os.mkfifo(fifo_path)
        reader_fd = os.open(fifo_path, os.O_RDONLY | os.O_NONBLOCK)
        self.addCleanup(os.close, reader_fd)

        # Act
        with self._telemetry_env(str(fifo_path)):
            self._run_session_start(repo_dir, artifact_dir, state_dir)

        # Assert
        try:
            received = os.read(reader_fd, 4096)
        except BlockingIOError:
            received = b""
        self.assertEqual(received, b"")

    @unittest.skipUnless(hasattr(os, "mkfifo"), "os.mkfifo is not available")
    def test_HandleEvent_SessionStartFifoSwappedInAfterStat_WritesNoBytesAndMatchesUnset(
        self,
    ) -> None:
        # Arrange
        self._assert_emitter_writes_good_path()
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace()
        log_path = repo_dir.parent / "telemetry.log"
        os.mkfifo(log_path)
        reader_fd = os.open(log_path, os.O_RDONLY | os.O_NONBLOCK)
        self.addCleanup(os.close, reader_fd)
        real_stat = os.stat

        def _stat_reporting_fifo_as_regular(path: Any, *args: Any, **kwargs: Any) -> os.stat_result:
            # Only the log path lies: the emitter's check sees a regular file,
            # but the open that follows reaches the named pipe.
            if os.fspath(path) == str(log_path):
                real = real_stat(path, *args, **kwargs)
                fields = list(tuple(real)[:10])
                fields[0] = stat.S_IFREG | 0o666
                return os.stat_result(tuple(fields))
            return real_stat(path, *args, **kwargs)

        with self._telemetry_env(None):
            expected = self._run_session_start(repo_dir, artifact_dir, state_dir)

        # Act
        with self._telemetry_env(str(log_path)):
            with mock.patch.object(
                dispatch.os, "stat", side_effect=_stat_reporting_fifo_as_regular
            ):
                actual = self._run_session_start(repo_dir, artifact_dir, state_dir)

        # Assert
        try:
            received = os.read(reader_fd, 4096)
        except BlockingIOError:
            received = b""
        self.assertEqual(
            received, b"", "telemetry line reached a named pipe swapped in after the check"
        )
        self.assertEqual(actual, expected)

    def test_HandleEvent_SessionStartParentMissing_ReturnsNormalResultSilently(self) -> None:
        # Arrange
        self._assert_emitter_writes_good_path()
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace()
        missing_parent_log = repo_dir.parent / "missing-dir" / "telemetry.jsonl"

        # Act
        expected, actual, stdout_text, stderr_text = self._run_fail_open(
            repo_dir, artifact_dir, state_dir, str(missing_parent_log),
        )
        # Assert
        self.assertEqual(actual, expected)
        self.assertEqual(stdout_text, "")
        self.assertEqual(stderr_text, "")

    def test_HandleEvent_SessionStartJsonDumpsRaisesValueError_ReturnsNormalResultSilently(
        self,
    ) -> None:
        # Arrange
        self._assert_emitter_writes_good_path()
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace()
        log_path = repo_dir.parent / "telemetry.jsonl"
        real_dumps = json.dumps
        reached: list[str] = []

        def _failing_dumps(obj: Any, *args: Any, **kwargs: Any) -> str:
            if isinstance(obj, dict) and "schema_version" in obj:
                reached.append("schema_version")
                raise ValueError("injected json failure")
            return real_dumps(obj, *args, **kwargs)

        injected = mock.patch.object(dispatch.json, "dumps", side_effect=_failing_dumps)

        # Act
        expected, actual, stdout_text, stderr_text = self._run_fail_open(
            repo_dir, artifact_dir, state_dir, str(log_path), injected,
        )
        # Assert
        self.assertTrue(reached, "the emitter never reached the injected json failure")
        self.assertEqual(actual, expected)
        self.assertEqual(stdout_text, "")
        self.assertEqual(stderr_text, "")

    def test_HandleEvent_SessionStartOsWriteRaisesOSError_ReturnsNormalResultSilently(
        self,
    ) -> None:
        # Arrange
        self._assert_emitter_writes_good_path()
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace()
        log_path = repo_dir.parent / "telemetry.jsonl"
        real_write = os.write
        reached: list[bytes] = []

        def _fail_only_emitter_write(fd: int, data: bytes) -> int:
            # The emitter's line is compact sorted JSON with schema_version "1".
            if b'"schema_version":"1"' in data:
                reached.append(data)
                raise OSError("injected write failure")
            return real_write(fd, data)

        injected = mock.patch.object(
            dispatch.os, "write", side_effect=_fail_only_emitter_write,
        )

        # Act
        expected, actual, stdout_text, stderr_text = self._run_fail_open(
            repo_dir, artifact_dir, state_dir, str(log_path), injected,
        )
        # Assert
        self.assertTrue(reached, "the emitter never reached the injected write failure")
        self.assertEqual(actual, expected)
        self.assertEqual(stdout_text, "")
        self.assertEqual(stderr_text, "")

    def test_HandleEvent_SessionStartSymlinkToRegularFile_AppendsToTarget(self) -> None:
        # Arrange
        self._assert_emitter_writes_good_path()
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace()
        target = repo_dir.parent / "target.jsonl"
        target.write_text("keep line\n", encoding="utf-8")
        link = repo_dir.parent / "link.jsonl"
        os.symlink(target, link)
        expected_line_count = 2

        # Act
        with self._telemetry_env(str(link)):
            self._run_session_start(repo_dir, artifact_dir, state_dir)

        # Assert
        lines = target.read_bytes().decode("ascii").splitlines()
        self.assertEqual(len(lines), expected_line_count)
        self.assertEqual(lines[0], "keep line")
        self.assertEqual(_check_telemetry_event(json.loads(lines[1])), [])

    def test_HandleEvent_SessionStartWrittenEvent_PassesSchemaChecks(self) -> None:
        # Arrange
        self._assert_emitter_writes_good_path()
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace()
        log_path = repo_dir.parent / "telemetry.jsonl"

        # Act
        with self._telemetry_env(str(log_path)):
            self._run_session_start(repo_dir, artifact_dir, state_dir)

        # Assert
        self.assertTrue(log_path.exists(), "emitter wrote no line to the log path")
        event = json.loads(log_path.read_bytes().decode("ascii").splitlines()[0])
        self.assertEqual(_check_telemetry_event(event), [])
        self.assertTrue(
            os.path.isfile(_FT_SCHEMA_PATH),
            f"schema module missing at {_FT_SCHEMA_PATH}",
        )
        spec = importlib.util.spec_from_file_location("ft_schema_checked", _FT_SCHEMA_PATH)
        self.assertIsNotNone(spec)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertEqual(module.validate_event(event), [])


_CALL_SITE_SCENARIOS = ("compaction", "skill_load", "gate_denied", "gate_allowed")


def _allow_runner(
    _cmd: Sequence[str],
    _cwd: str,
    _env: dict[str, str],
    _stdin: str,
    _timeout: float,
) -> tuple[int, str, str]:
    """Hook runner fake: every guard script allows."""
    return (0, "", "")


def _deny_runner_for(deny_script: str, reason: str) -> Callable[..., tuple[int, str, str]]:
    """Hook runner fake: the named guard script denies, every other script allows."""

    def _runner(
        cmd: Sequence[str],
        _cwd: str,
        _env: dict[str, str],
        _stdin: str,
        _timeout: float,
    ) -> tuple[int, str, str]:
        if Path(cmd[1]).name != deny_script:
            return (0, "", "")
        body = {
            "hookSpecificOutput": {
                "permissionDecision": "deny",
                "permissionDecisionReason": reason,
            },
        }
        return (0, json.dumps(body), "")

    return _runner


def _replay_recording_runner(replayed_skills: list[str]) -> Callable[..., tuple[int, str, str]]:
    """Hook runner fake: records skills sent to bootstrap-gate-post.sh; allows every script."""

    def _runner(
        cmd: Sequence[str],
        _cwd: str,
        _env: dict[str, str],
        stdin_text: str,
        _timeout: float,
    ) -> tuple[int, str, str]:
        if Path(cmd[1]).name == "bootstrap-gate-post.sh":
            replayed_skills.append(json.loads(stdin_text)["tool_input"]["skill"])
        return (0, "", "")

    return _runner


def _read_telemetry_events(log_path: Path) -> list[dict[str, Any]]:
    """Return the parsed lines of a telemetry log; a missing log has no events."""
    if not log_path.exists():
        return []
    raw = log_path.read_bytes()
    return [json.loads(line) for line in raw.decode("ascii").splitlines()]


def _check_call_site_event(event: dict[str, Any], expected_kind: str) -> list[str]:
    """Return the problems found in one call-site telemetry event."""
    return _check_telemetry_event(event, expected_kind=expected_kind, expected_source=None)


class TestTelemetryEmitterCallSites(
    _FastProjectDirMixin, _DispatchWorkspaceMixin, unittest.TestCase
):
    """Emitter call sites for compaction, skill load and gate decisions."""

    _telemetry_env = staticmethod(TestTelemetryEmitterSessionStart._telemetry_env)
    _snapshot_files = staticmethod(TestTelemetryEmitterSessionStart._snapshot_files)
    _enter_scratch_cwd = TestTelemetryEmitterSessionStart._enter_scratch_cwd

    def _scenario_payload(
        self,
        scenario: str,
        repo_dir: Path,
        artifact_dir: Path,
        transcript_path: Path,
        state_dir: Path,
    ) -> dict[str, Any]:
        """Build the event payload for one call-site scenario, arming the state it needs."""
        shutil.rmtree(state_dir, ignore_errors=True)
        if scenario == "compaction":
            with self._telemetry_env(None):
                self._start_and_clear_all_startup(cwd=repo_dir, artifact_dir=artifact_dir)
            transcript_path.write_text(
                "\n".join([
                    self._transcript_checkpoint_line(5320),
                    self._transcript_skill_read_line(5321, "honesty"),
                    self._transcript_skill_read_line(5322, "communication"),
                ])
                + "\n",
                encoding="utf-8",
            )
            payload = self._base_payload("PreInvocation", cwd=repo_dir, artifact_dir=artifact_dir)
            payload["invocationNum"] = 0
            payload["transcriptPath"] = str(transcript_path)
            return payload
        if scenario == "skill_load":
            return self._read_skill_post_payload(
                "honesty", cwd=repo_dir, artifact_dir=artifact_dir
            )
        if scenario == "gate_denied":
            with self._telemetry_env(None):
                self._setup_compacted_session(
                    cwd=repo_dir,
                    artifact_dir=artifact_dir,
                    transcript_path=transcript_path,
                )
            payload = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
            payload["toolCall"] = {
                "name": "invoke_subagent",
                "args": {
                    "TypeName": "research",
                    "Model": "flash_lite",
                    "Role": "Explore",
                    "Prompt": "Inspect repo",
                },
            }
            return payload
        if scenario == "gate_allowed":
            with self._telemetry_env(None):
                self._start_and_clear_all_startup(cwd=repo_dir, artifact_dir=artifact_dir)
            payload = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
            payload["toolCall"] = {"name": "run_command", "args": {"CommandLine": "echo ok"}}
            return payload
        raise ValueError(f"unknown scenario {scenario!r}")

    def test_HandleEvent_PreInvocationCompactionWithTwoReloads_AppendsOneCompactionLine(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, state_dir = self._create_workspace()
        log_path = repo_dir.parent / "telemetry.jsonl"
        payload = self._scenario_payload(
            "compaction", repo_dir, artifact_dir, transcript_path, state_dir
        )
        expected_count = 1
        expected_kind = "compaction"
        expected_source = "agy-dispatch"
        expected_step = "5320"
        expected_replayed_skills = ["honesty", "communication"]
        replayed_skills: list[str] = []

        # Act
        with self._telemetry_env(str(log_path)):
            dispatch.handle_event(
                payload,
                hooks_dir=HOOKS_DIR,
                runner=_replay_recording_runner(replayed_skills),
            )

        # Assert
        self.assertCountEqual(replayed_skills, expected_replayed_skills)
        events = _read_telemetry_events(log_path)
        self.assertEqual(len(events), expected_count)
        self.assertEqual(events[0]["kind"], expected_kind)
        self.assertEqual(events[0]["source"], expected_source)
        self.assertIn(expected_step, events[0]["detail"])

    def test_HandleEvent_PreInvocationSameCheckpointAgain_AppendsNoSecondLine(self) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, state_dir = self._create_workspace()
        log_path = repo_dir.parent / "telemetry.jsonl"
        payload = self._scenario_payload(
            "compaction", repo_dir, artifact_dir, transcript_path, state_dir
        )
        expected_count = 1

        # Act
        with self._telemetry_env(str(log_path)):
            dispatch.handle_event(
                payload, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
            )
            self.assertEqual(len(_read_telemetry_events(log_path)), expected_count)
            dispatch.handle_event(
                payload, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
            )

        # Assert
        self.assertEqual(len(_read_telemetry_events(log_path)), expected_count)

    def test_HandleEvent_PreInvocationSubagent_AppendsNothingWhileMainCompactionAppendsOne(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, state_dir = self._create_workspace()
        log_path = repo_dir.parent / "telemetry.jsonl"
        payload = self._scenario_payload(
            "compaction", repo_dir, artifact_dir, transcript_path, state_dir
        )
        subagent_payload = dict(
            payload, conversationId="conv-sub-beta", rootConversationId="conv-main-alpha"
        )
        expected_count = 1

        # Act
        with self._telemetry_env(str(log_path)):
            dispatch.handle_event(
                subagent_payload, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
            )
        self.assertEqual(_read_telemetry_events(log_path), [])
        with self._telemetry_env(str(log_path)):
            dispatch.handle_event(
                payload, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
            )

        # Assert
        self.assertEqual(len(_read_telemetry_events(log_path)), expected_count)

    def test_HandleEvent_PostToolUseSkillRead_AppendsOneSkillLoadLineNamingSkill(self) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        log_path = repo_dir.parent / "telemetry.jsonl"
        payload = self._read_skill_post_payload("honesty", cwd=repo_dir, artifact_dir=artifact_dir)
        expected_count = 1
        expected_kind = "skill_load"
        expected_source = "agy-dispatch"

        # Act
        with self._telemetry_env(str(log_path)):
            dispatch.handle_event(
                payload, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
            )

        # Assert
        events = _read_telemetry_events(log_path)
        self.assertEqual(len(events), expected_count)
        self.assertEqual(events[0]["kind"], expected_kind)
        self.assertEqual(events[0]["source"], expected_source)
        self.assertIn("honesty", events[0]["detail"])

    def test_HandleEvent_PostToolUseErrorNonSkillOrSubagent_AppendsNothing(self) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        log_path = repo_dir.parent / "telemetry.jsonl"
        main_payload = self._read_skill_post_payload(
            "honesty", cwd=repo_dir, artifact_dir=artifact_dir
        )
        error_payload = self._read_skill_post_payload(
            "communication", cwd=repo_dir, artifact_dir=artifact_dir, error="tool failed"
        )
        non_skill_payload = self._read_skill_post_payload(
            "honesty", cwd=repo_dir, artifact_dir=artifact_dir
        )
        non_skill_payload["toolCall"]["args"]["Path"] = "/workspace/notes.md"
        subagent_payload = self._read_skill_post_payload(
            "communication",
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            conv_id="conv-sub-beta",
            root_id="conv-main-alpha",
        )
        expected_count = 1
        expected_growth = 0

        # Act
        with self._telemetry_env(str(log_path)):
            dispatch.handle_event(
                main_payload, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
            )
            self.assertEqual(len(_read_telemetry_events(log_path)), expected_count)
            for case, payload in (
                ("error_payload", error_payload),
                ("non_skill_path", non_skill_payload),
                ("subagent", subagent_payload),
            ):
                with self.subTest(case=case):
                    lines_before = len(_read_telemetry_events(log_path))
                    dispatch.handle_event(
                        payload, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
                    )
                    growth = len(_read_telemetry_events(log_path)) - lines_before
                    self.assertEqual(growth, expected_growth)

        # Assert
        self.assertEqual(len(_read_telemetry_events(log_path)), expected_count)

    def test_HandleEvent_PreToolUseDeniedByGuard_AppendsOneGateDeniedLineKeepsDenyResult(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        log_path = repo_dir.parent / "telemetry.jsonl"
        payload = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["toolCall"] = {"name": "run_command", "args": {"CommandLine": "echo ok"}}
        deny_reason = "blocked by test fake"
        runner = _deny_runner_for("bootstrap-gate-pre.sh", deny_reason)
        expected_result = {"decision": "deny", "reason": deny_reason}
        expected_count = 1
        expected_kind = "gate_denied"
        expected_source = "bootstrap-gate-pre.sh"
        expected_detail = "denied tool run_command"

        # Act
        with self._telemetry_env(str(log_path)):
            result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR, runner=runner)

        # Assert
        self.assertEqual(result, expected_result)
        events = _read_telemetry_events(log_path)
        self.assertEqual(len(events), expected_count)
        self.assertEqual(events[0]["kind"], expected_kind)
        self.assertEqual(events[0]["source"], expected_source)
        self.assertEqual(events[0]["detail"], expected_detail)

    def test_HandleEvent_PreToolUseDeniedByLaterGuard_AppendsGateDeniedNamingThatGuard(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        log_path = repo_dir.parent / "telemetry.jsonl"
        payload = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["toolCall"] = {"name": "run_command", "args": {"CommandLine": "echo ok"}}
        deny_reason = "blocked by later guard fake"
        runner = _deny_runner_for("shell-write-guard.sh", deny_reason)
        expected_result = {"decision": "deny", "reason": deny_reason}
        expected_count = 1
        expected_kind = "gate_denied"
        expected_source = "shell-write-guard.sh"
        expected_detail = "denied tool run_command"

        # Act
        with self._telemetry_env(str(log_path)):
            result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR, runner=runner)

        # Assert
        self.assertEqual(result, expected_result)
        events = _read_telemetry_events(log_path)
        self.assertEqual(len(events), expected_count)
        self.assertEqual(events[0]["kind"], expected_kind)
        self.assertEqual(events[0]["source"], expected_source)
        self.assertEqual(events[0]["detail"], expected_detail)

    def test_HandleEvent_PreToolUseSubagentDeniedByGuard_AppendsGateDeniedWithRootSessionId(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        log_path = repo_dir.parent / "telemetry.jsonl"
        payload = self._base_payload(
            "PreToolUse",
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            conv_id="conv-sub-beta",
            root_id="conv-main-alpha",
        )
        payload["toolCall"] = {"name": "run_command", "args": {"CommandLine": "echo ok"}}
        deny_reason = "blocked by subagent fake"
        runner = _deny_runner_for("bootstrap-gate-pre.sh", deny_reason)
        expected_result = {"decision": "deny", "reason": deny_reason}
        expected_count = 1
        expected_kind = "gate_denied"
        expected_source = "bootstrap-gate-pre.sh"
        expected_session_id = "conv-main-alpha"

        # Act
        with self._telemetry_env(str(log_path)):
            result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR, runner=runner)

        # Assert
        self.assertEqual(result, expected_result)
        events = _read_telemetry_events(log_path)
        self.assertEqual(len(events), expected_count)
        self.assertEqual(events[0]["kind"], expected_kind)
        self.assertEqual(events[0]["source"], expected_source)
        self.assertEqual(events[0]["session_id"], expected_session_id)

    def test_HandleEvent_PreToolUseAllowedByAllGuards_AppendsOneGateAllowedLine(self) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        log_path = repo_dir.parent / "telemetry.jsonl"
        payload = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["toolCall"] = {"name": "run_command", "args": {"CommandLine": "echo ok"}}
        expected_result = {"decision": "allow"}
        expected_count = 1
        expected_kind = "gate_allowed"
        expected_source = "agy-dispatch"
        expected_detail = "allowed tool run_command"

        # Act
        with self._telemetry_env(str(log_path)):
            result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR, runner=_allow_runner)

        # Assert
        self.assertEqual(result, expected_result)
        events = _read_telemetry_events(log_path)
        self.assertEqual(len(events), expected_count)
        self.assertEqual(events[0]["kind"], expected_kind)
        self.assertEqual(events[0]["source"], expected_source)
        self.assertEqual(events[0]["detail"], expected_detail)

    def test_HandleEvent_PreToolUseMalformedToolCall_AppendsNothing(self) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        log_path = repo_dir.parent / "telemetry.jsonl"
        allowed_payload = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        allowed_payload["toolCall"] = {"name": "run_command", "args": {"CommandLine": "echo ok"}}
        non_dict_payload = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        non_dict_payload["toolCall"] = "run_command"
        non_string_payload = self._base_payload(
            "PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir
        )
        non_string_payload["toolCall"] = {"name": 7, "args": {}}
        expected_count = 1
        expected_growth = 0

        # Act
        with self._telemetry_env(str(log_path)):
            dispatch.handle_event(allowed_payload, hooks_dir=HOOKS_DIR, runner=_allow_runner)
            self.assertEqual(len(_read_telemetry_events(log_path)), expected_count)
            for case, payload in (
                ("non_dict_tool_call", non_dict_payload),
                ("non_string_name", non_string_payload),
            ):
                with self.subTest(case=case):
                    lines_before = len(_read_telemetry_events(log_path))
                    dispatch.handle_event(payload, hooks_dir=HOOKS_DIR, runner=_allow_runner)
                    growth = len(_read_telemetry_events(log_path)) - lines_before
                    self.assertEqual(growth, expected_growth)

        # Assert
        self.assertEqual(len(_read_telemetry_events(log_path)), expected_count)

    def test_HandleEvent_PreToolUseAllowedSubagent_AppendsGateAllowedWithRootSessionId(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        log_path = repo_dir.parent / "telemetry.jsonl"
        payload = self._base_payload(
            "PreToolUse",
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            conv_id="conv-sub-beta",
            root_id="conv-main-alpha",
        )
        payload["toolCall"] = {"name": "run_command", "args": {"CommandLine": "echo ok"}}
        expected_count = 1
        expected_kind = "gate_allowed"
        expected_source = "agy-dispatch"
        expected_session_id = "conv-main-alpha"

        # Act
        with self._telemetry_env(str(log_path)):
            dispatch.handle_event(payload, hooks_dir=HOOKS_DIR, runner=_allow_runner)

        # Assert
        events = _read_telemetry_events(log_path)
        self.assertEqual(len(events), expected_count)
        self.assertEqual(events[0]["kind"], expected_kind)
        self.assertEqual(events[0]["source"], expected_source)
        self.assertEqual(events[0]["session_id"], expected_session_id)

    def test_HandleEvent_PreToolUseLongToolName_CutsGateAllowedDetailToTwoHundredCharacters(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        log_path = repo_dir.parent / "telemetry.jsonl"
        payload = self._base_payload("PreToolUse", cwd=repo_dir, artifact_dir=artifact_dir)
        long_tool_name = "t" * 500
        payload["toolCall"] = {"name": long_tool_name, "args": {"CommandLine": "echo ok"}}
        expected_count = 1
        expected_kind = "gate_allowed"
        expected_detail = ("allowed tool " + long_tool_name)[:200]
        expected_detail_length = 200

        # Act
        with self._telemetry_env(str(log_path)):
            dispatch.handle_event(payload, hooks_dir=HOOKS_DIR, runner=_allow_runner)

        # Assert
        events = _read_telemetry_events(log_path)
        self.assertEqual(len(events), expected_count)
        self.assertEqual(events[0]["kind"], expected_kind)
        self.assertEqual(events[0]["detail"], expected_detail)
        self.assertEqual(len(events[0]["detail"]), expected_detail_length)

    def test_HandleEvent_FourEventPaths_ResultAndMainStdoutIgnoreTelemetryTarget(self) -> None:
        # Arrange
        expected_exit_code = 0
        for scenario in _CALL_SITE_SCENARIOS:
            with self.subTest(scenario=scenario):
                repo_dir, artifact_dir, transcript_path, state_dir = self._create_workspace()
                good_log = repo_dir.parent / "telemetry.jsonl"
                blocker = repo_dir.parent / "blocker.txt"
                blocker.write_text("regular file\n", encoding="utf-8")
                bad_log = blocker / "telemetry.jsonl"
                targets = (("unset", None), ("good", str(good_log)), ("bad", str(bad_log)))
                results: dict[str, Any] = {}
                stdouts: dict[str, str] = {}
                stderrs: dict[str, str] = {}
                exit_codes: dict[str, int] = {}
                expected_main_good_lines = 1

                # Act
                for label, target in targets:
                    payload = self._scenario_payload(
                        scenario, repo_dir, artifact_dir, transcript_path, state_dir
                    )
                    with self._telemetry_env(target):
                        results[label] = dispatch.handle_event(
                            payload, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
                        )
                self.assertEqual(len(_read_telemetry_events(good_log)), 1)
                for label, target in targets:
                    payload = self._scenario_payload(
                        scenario, repo_dir, artifact_dir, transcript_path, state_dir
                    )
                    stdin_buf = io.StringIO(json.dumps(payload))
                    stdout_buf = io.StringIO()
                    stderr_buf = io.StringIO()
                    good_lines_before = len(_read_telemetry_events(good_log))
                    with self._telemetry_env(target), \
                            self._fake_bash_hooks(), \
                            mock.patch.object(sys, "stdin", stdin_buf), \
                            contextlib.redirect_stdout(stdout_buf), \
                            contextlib.redirect_stderr(stderr_buf):
                        exit_codes[label] = dispatch.main()
                    stdouts[label] = stdout_buf.getvalue()
                    stderrs[label] = stderr_buf.getvalue()
                    if label == "good":
                        good_lines_added = (
                            len(_read_telemetry_events(good_log)) - good_lines_before
                        )
                        self.assertEqual(good_lines_added, expected_main_good_lines)

                # Assert
                self.assertEqual(results["good"], results["unset"])
                self.assertEqual(results["bad"], results["unset"])
                self.assertEqual(stdouts["good"], stdouts["unset"])
                self.assertEqual(stdouts["bad"], stdouts["unset"])
                for label in ("unset", "good", "bad"):
                    self.assertEqual(exit_codes[label], expected_exit_code)
                    self.assertEqual(stderrs[label], "", f"stderr written for {label}")

    def test_HandleEvent_FourEventPaths_EachLineIsAsciiSchemaEventAndValidates(self) -> None:
        # Arrange
        self.assertTrue(
            os.path.isfile(_FT_SCHEMA_PATH),
            f"schema module missing at {_FT_SCHEMA_PATH}",
        )
        spec = importlib.util.spec_from_file_location("ft_schema_call_sites", _FT_SCHEMA_PATH)
        self.assertIsNotNone(spec)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        expected_count = 1
        expected_source = "agy-dispatch"

        for scenario in _CALL_SITE_SCENARIOS:
            with self.subTest(scenario=scenario):
                repo_dir, artifact_dir, transcript_path, state_dir = self._create_workspace()
                log_path = repo_dir.parent / "telemetry.jsonl"
                payload = self._scenario_payload(
                    scenario, repo_dir, artifact_dir, transcript_path, state_dir
                )

                # Act
                with self._telemetry_env(str(log_path)):
                    dispatch.handle_event(
                        payload, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
                    )

                # Assert
                self.assertTrue(log_path.exists(), "emitter wrote no line to the log path")
                raw = log_path.read_bytes()
                self.assertTrue(all(byte < 0x80 for byte in raw), "telemetry line is not ASCII")
                lines = raw.decode("ascii").splitlines()
                self.assertEqual(len(lines), expected_count)
                event = json.loads(lines[0])
                self.assertEqual(_check_call_site_event(event, scenario), [])
                if scenario != "gate_denied":
                    self.assertEqual(event["source"], expected_source)
                self.assertEqual(module.validate_event(event), [])

    def test_HandleEvent_FourEventPathsUnsetTarget_CreatesNoFileAndWritesWhenSet(self) -> None:
        # Arrange
        scratch_dir = self._enter_scratch_cwd()
        for scenario in _CALL_SITE_SCENARIOS:
            with self.subTest(scenario=scenario):
                repo_dir, artifact_dir, transcript_path, state_dir = self._create_workspace()
                tree_root = repo_dir.parent
                payload = self._scenario_payload(
                    scenario, repo_dir, artifact_dir, transcript_path, state_dir
                )
                files_before = self._snapshot_files(tree_root, scratch_dir)
                expected_extra_root = str(state_dir) + os.sep

                # Act
                with self._telemetry_env(None):
                    dispatch.handle_event(
                        payload, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
                    )
                files_created = self._snapshot_files(tree_root, scratch_dir) - files_before
                good_log = tree_root / "telemetry.jsonl"
                good_payload = self._scenario_payload(
                    scenario, repo_dir, artifact_dir, transcript_path, state_dir
                )
                with self._telemetry_env(str(good_log)):
                    dispatch.handle_event(
                        good_payload, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
                    )

                # Assert
                for path in files_created:
                    self.assertTrue(path.startswith(expected_extra_root), f"unexpected file {path}")
                self.assertTrue(good_log.exists(), "emitter wrote no line to a writable target")


class TestUserPromptWakeupCounter(
    _FastProjectDirMixin, _DispatchWorkspaceMixin, unittest.TestCase
):
    """Tests for wakeup exclusion from the 3-prompt skill-refresh counter."""

    _REFRESH_PREFIX = "[SKILL-REFRESH:"
    _REFRESH_THREE_LINE = (
        "[SKILL-REFRESH: 3 prompts since last skill load"
        " -- reload the skill for your active task before acting.]"
    )
    _COMPACT_BANNER = "[CONTINUATION: source=compact]"

    @staticmethod
    def _transcript_user_input_line(step_index: int) -> str:
        return json.dumps({
            "step_index": step_index,
            "source": "USER_EXPLICIT",
            "type": "USER_INPUT",
        })

    @staticmethod
    def _append_transcript_lines(transcript_path: Path, lines: Sequence[str]) -> None:
        with transcript_path.open("a", encoding="utf-8") as handle:
            for line in lines:
                handle.write(line + "\n")

    @classmethod
    def _pre_invocation_payload(
        cls,
        *,
        cwd: Path,
        artifact_dir: Path,
        transcript_path: Path,
        conv_id: str = "conv-main-alpha",
        last_user_input: str | None = None,
    ) -> dict[str, Any]:
        payload = cls._base_payload(
            "PreInvocation",
            cwd=cwd,
            artifact_dir=artifact_dir,
            conv_id=conv_id,
            root_id=conv_id,
        )
        payload["invocationNum"] = 0
        payload["transcriptPath"] = str(transcript_path)
        if last_user_input is not None:
            payload["lastUserInput"] = last_user_input
        return payload

    @staticmethod
    def _read_prompt_count(state_dir: Path, conv_id: str = "conv-main-alpha") -> str:
        count_path = state_dir / f".prompt-count-{conv_id}"
        if not count_path.exists():
            return ""
        return count_path.read_text(encoding="utf-8").strip()

    @staticmethod
    def _injected_text(result: dict[str, Any]) -> str:
        steps = result.get("injectSteps")
        if not isinstance(steps, list) or not steps:
            return ""
        msg = steps[0].get("systemMessage")
        if not isinstance(msg, dict):
            return ""
        text = msg.get("systemMessage")
        return text if isinstance(text, str) else ""

    @staticmethod
    def _recording_gates_runner(
        delegate: dispatch.SubprocessRunner = _fake_hook_runner,
    ) -> tuple[
        dict[str, Any],
        Callable[
            [Sequence[str], str, dict[str, str], str, float],
            tuple[int, str, str],
        ],
    ]:
        recorded_gates_payload: dict[str, Any] = {}

        def runner(
            cmd: Sequence[str],
            cwd: str,
            env: dict[str, str],
            stdin_text: str,
            timeout: float,
        ) -> tuple[int, str, str]:
            if len(cmd) > 1 and Path(cmd[1]).name == "pre-message-gates.sh":
                recorded_gates_payload.clear()
                recorded_gates_payload.update(json.loads(stdin_text))
            return delegate(cmd, cwd, env, stdin_text, timeout)

        return recorded_gates_payload, runner

    def test_HandleEvent_PreInvocationThreeDirectHumanPrompts_IncrementsAndEmitsRefreshOnThird(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, state_dir = self._create_workspace()
        conv_id = "conv-main-alpha"
        self._start_and_clear_all_startup(
            cwd=repo_dir, artifact_dir=artifact_dir, conv_id=conv_id
        )
        step_indices = (1, 5, 9)
        last_user_input = "continue"
        expected_counts = ["1", "2", "3"]
        expected_refresh_prefix = self._REFRESH_PREFIX
        expected_refresh_line = self._REFRESH_THREE_LINE
        observed_counts: list[str] = []
        results: list[dict[str, Any]] = []

        # Act
        for step_index in step_indices:
            self._append_transcript_lines(
                transcript_path, [self._transcript_user_input_line(step_index)]
            )
            payload = self._pre_invocation_payload(
                cwd=repo_dir,
                artifact_dir=artifact_dir,
                transcript_path=transcript_path,
                conv_id=conv_id,
                last_user_input=last_user_input,
            )
            results.append(dispatch.handle_event(payload, hooks_dir=HOOKS_DIR))
            observed_counts.append(self._read_prompt_count(state_dir, conv_id))

        # Assert
        self.assertEqual(observed_counts, expected_counts)
        self.assertNotIn(expected_refresh_prefix, self._injected_text(results[0]))
        self.assertNotIn(expected_refresh_prefix, self._injected_text(results[1]))
        self.assertIn(expected_refresh_line, self._injected_text(results[2]))

    def test_HandleEvent_PreInvocationReactiveWakeupBetweenHumanPrompts_SkipsCounterIncrement(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, state_dir = self._create_workspace()
        conv_id = "conv-main-alpha"
        self._start_and_clear_all_startup(
            cwd=repo_dir, artifact_dir=artifact_dir, conv_id=conv_id
        )
        expected_counts = ["1", "1", "2"]
        expected_refresh_prefix = self._REFRESH_PREFIX
        observed_counts: list[str] = []
        results: list[dict[str, Any]] = []

        # Act
        self._append_transcript_lines(
            transcript_path, [self._transcript_user_input_line(1)]
        )
        results.append(
            dispatch.handle_event(
                self._pre_invocation_payload(
                    cwd=repo_dir,
                    artifact_dir=artifact_dir,
                    transcript_path=transcript_path,
                    conv_id=conv_id,
                    last_user_input="first",
                ),
                hooks_dir=HOOKS_DIR,
            )
        )
        observed_counts.append(self._read_prompt_count(state_dir, conv_id))

        results.append(
            dispatch.handle_event(
                self._pre_invocation_payload(
                    cwd=repo_dir,
                    artifact_dir=artifact_dir,
                    transcript_path=transcript_path,
                    conv_id=conv_id,
                    last_user_input="first",
                ),
                hooks_dir=HOOKS_DIR,
            )
        )
        observed_counts.append(self._read_prompt_count(state_dir, conv_id))

        self._append_transcript_lines(
            transcript_path, [self._transcript_user_input_line(5)]
        )
        results.append(
            dispatch.handle_event(
                self._pre_invocation_payload(
                    cwd=repo_dir,
                    artifact_dir=artifact_dir,
                    transcript_path=transcript_path,
                    conv_id=conv_id,
                    last_user_input="second",
                ),
                hooks_dir=HOOKS_DIR,
            )
        )
        observed_counts.append(self._read_prompt_count(state_dir, conv_id))

        # Assert
        self.assertEqual(observed_counts, expected_counts)
        for result in results:
            self.assertNotIn(expected_refresh_prefix, self._injected_text(result))

    def test_HandleEvent_PreInvocationCompactionAndWakeupPending_DetectsCompactionWithoutCountingPrompt(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, state_dir = self._create_workspace()
        conv_id = "conv-main-alpha"
        self._start_and_clear_all_startup(
            cwd=repo_dir, artifact_dir=artifact_dir, conv_id=conv_id
        )
        self._append_transcript_lines(
            transcript_path, [self._transcript_user_input_line(1)]
        )
        dispatch.handle_event(
            self._pre_invocation_payload(
                cwd=repo_dir,
                artifact_dir=artifact_dir,
                transcript_path=transcript_path,
                conv_id=conv_id,
                last_user_input="first",
            ),
            hooks_dir=HOOKS_DIR,
            runner=_fake_hook_runner,
        )
        self._append_transcript_lines(
            transcript_path, [self._transcript_checkpoint_line(2)]
        )
        expected_initial_count = "1"
        expected_banner = self._COMPACT_BANNER
        expected_reset_count = ""
        bootstrap_flag = state_dir / f".bootstrap-pending-{conv_id}"

        # Act
        recorded_gates_payload, recording_runner = self._recording_gates_runner()
        count_before = self._read_prompt_count(state_dir, conv_id)
        result = dispatch.handle_event(
            self._pre_invocation_payload(
                cwd=repo_dir,
                artifact_dir=artifact_dir,
                transcript_path=transcript_path,
                conv_id=conv_id,
                last_user_input="first",
            ),
            hooks_dir=HOOKS_DIR,
            runner=recording_runner,
        )
        count_after = self._read_prompt_count(state_dir, conv_id)

        # Assert
        self.assertEqual(count_before, expected_initial_count)
        agent_id = recorded_gates_payload.get("agent_id")
        self.assertIsInstance(agent_id, str)
        self.assertTrue(agent_id)
        self.assertIn(expected_banner, self._injected_text(result))
        self.assertTrue(bootstrap_flag.exists())
        self.assertEqual(count_after, expected_reset_count)

    def test_HandleEvent_PreInvocationCompactionAndWakeupReloaded_DetectsCompactionWithoutCountingPrompt(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, state_dir = self._create_workspace()
        conv_id = "conv-main-alpha"
        self._start_and_clear_all_startup(
            cwd=repo_dir, artifact_dir=artifact_dir, conv_id=conv_id
        )
        self._append_transcript_lines(
            transcript_path, [self._transcript_user_input_line(1)]
        )
        dispatch.handle_event(
            self._pre_invocation_payload(
                cwd=repo_dir,
                artifact_dir=artifact_dir,
                transcript_path=transcript_path,
                conv_id=conv_id,
                last_user_input="first",
            ),
            hooks_dir=HOOKS_DIR,
            runner=_fake_hook_runner,
        )
        self._append_transcript_lines(
            transcript_path,
            [
                self._transcript_checkpoint_line(2),
                self._transcript_skill_read_line(3, "session-bootstrap"),
                self._transcript_skill_read_line(4, "honesty"),
                self._transcript_skill_read_line(5, "communication"),
            ],
        )
        expected_initial_count = "1"
        expected_banner = self._COMPACT_BANNER
        expected_reset_count = ""
        expected_refresh_prefix = self._REFRESH_PREFIX
        bootstrap_flag = state_dir / f".bootstrap-pending-{conv_id}"

        # Act
        count_before = self._read_prompt_count(state_dir, conv_id)
        result = dispatch.handle_event(
            self._pre_invocation_payload(
                cwd=repo_dir,
                artifact_dir=artifact_dir,
                transcript_path=transcript_path,
                conv_id=conv_id,
                last_user_input="first",
            ),
            hooks_dir=HOOKS_DIR,
            runner=_fake_hook_runner,
        )
        count_after = self._read_prompt_count(state_dir, conv_id)

        # Assert
        self.assertEqual(count_before, expected_initial_count)
        self.assertFalse(bootstrap_flag.exists())
        self.assertNotIn(expected_banner, self._injected_text(result))
        self.assertNotIn(expected_refresh_prefix, self._injected_text(result))
        self.assertEqual(count_after, expected_reset_count)

    def test_HandleEvent_PreInvocationQueuedPromptFollowedByDelayedStep_DoesNotDoubleCount(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, state_dir = self._create_workspace()
        conv_id = "conv-main-alpha"
        self._start_and_clear_all_startup(
            cwd=repo_dir, artifact_dir=artifact_dir, conv_id=conv_id
        )
        expected_counts = ["1", "2", "2", "3"]
        expected_refresh_prefix = self._REFRESH_PREFIX
        expected_refresh_line = self._REFRESH_THREE_LINE
        observed_counts: list[str] = []
        results: list[dict[str, Any]] = []

        # Act
        self._append_transcript_lines(
            transcript_path, [self._transcript_user_input_line(1)]
        )
        results.append(
            dispatch.handle_event(
                self._pre_invocation_payload(
                    cwd=repo_dir,
                    artifact_dir=artifact_dir,
                    transcript_path=transcript_path,
                    conv_id=conv_id,
                    last_user_input="first",
                ),
                hooks_dir=HOOKS_DIR,
                runner=_fake_hook_runner,
            )
        )
        observed_counts.append(self._read_prompt_count(state_dir, conv_id))

        results.append(
            dispatch.handle_event(
                self._pre_invocation_payload(
                    cwd=repo_dir,
                    artifact_dir=artifact_dir,
                    transcript_path=transcript_path,
                    conv_id=conv_id,
                    last_user_input="second",
                ),
                hooks_dir=HOOKS_DIR,
                runner=_fake_hook_runner,
            )
        )
        observed_counts.append(self._read_prompt_count(state_dir, conv_id))

        self._append_transcript_lines(
            transcript_path, [self._transcript_user_input_line(6)]
        )
        results.append(
            dispatch.handle_event(
                self._pre_invocation_payload(
                    cwd=repo_dir,
                    artifact_dir=artifact_dir,
                    transcript_path=transcript_path,
                    conv_id=conv_id,
                    last_user_input="second",
                ),
                hooks_dir=HOOKS_DIR,
                runner=_fake_hook_runner,
            )
        )
        observed_counts.append(self._read_prompt_count(state_dir, conv_id))

        self._append_transcript_lines(
            transcript_path, [self._transcript_user_input_line(10)]
        )
        results.append(
            dispatch.handle_event(
                self._pre_invocation_payload(
                    cwd=repo_dir,
                    artifact_dir=artifact_dir,
                    transcript_path=transcript_path,
                    conv_id=conv_id,
                    last_user_input="second",
                ),
                hooks_dir=HOOKS_DIR,
                runner=_fake_hook_runner,
            )
        )
        observed_counts.append(self._read_prompt_count(state_dir, conv_id))

        # Assert
        self.assertEqual(observed_counts, expected_counts)
        self.assertNotIn(expected_refresh_prefix, self._injected_text(results[0]))
        self.assertNotIn(expected_refresh_prefix, self._injected_text(results[1]))
        self.assertNotIn(expected_refresh_prefix, self._injected_text(results[2]))
        self.assertIn(expected_refresh_line, self._injected_text(results[3]))

    def test_HandleEvent_PreInvocationUnreadableTranscriptWithoutLastUserInput_FailsSafeToNormalCounting(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript_path, state_dir = self._create_workspace()
        conv_id = "conv-main-alpha"
        self._start_and_clear_all_startup(
            cwd=repo_dir, artifact_dir=artifact_dir, conv_id=conv_id
        )
        missing_transcript = repo_dir.parent / "nonexistent-transcript.jsonl"
        turn_count = 3
        expected_counts = ["1", "2", "3"]
        expected_refresh_prefix = self._REFRESH_PREFIX
        expected_refresh_line = self._REFRESH_THREE_LINE
        observed_counts: list[str] = []
        results: list[dict[str, Any]] = []

        # Act
        for _ in range(turn_count):
            payload = self._pre_invocation_payload(
                cwd=repo_dir,
                artifact_dir=artifact_dir,
                transcript_path=missing_transcript,
                conv_id=conv_id,
            )
            results.append(
                dispatch.handle_event(
                    payload, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
                )
            )
            observed_counts.append(self._read_prompt_count(state_dir, conv_id))

        # Assert
        self.assertEqual(observed_counts, expected_counts)
        self.assertNotIn(expected_refresh_prefix, self._injected_text(results[0]))
        self.assertNotIn(expected_refresh_prefix, self._injected_text(results[1]))
        self.assertIn(expected_refresh_line, self._injected_text(results[2]))

    def test_HandleEvent_PreInvocationEmptyReadableTranscriptWithoutLastUserInput_FailsSafeToNormalCounting(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, state_dir = self._create_workspace()
        conv_id = "conv-main-alpha"
        self._start_and_clear_all_startup(
            cwd=repo_dir, artifact_dir=artifact_dir, conv_id=conv_id
        )
        turn_count = 2
        expected_counts = ["1", "2"]
        expected_refresh_prefix = self._REFRESH_PREFIX
        observed_counts: list[str] = []
        results: list[dict[str, Any]] = []

        # Act
        for _ in range(turn_count):
            payload = self._pre_invocation_payload(
                cwd=repo_dir,
                artifact_dir=artifact_dir,
                transcript_path=transcript_path,
                conv_id=conv_id,
            )
            results.append(
                dispatch.handle_event(
                    payload, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
                )
            )
            observed_counts.append(self._read_prompt_count(state_dir, conv_id))

        # Assert
        self.assertEqual(observed_counts, expected_counts)
        for result in results:
            self.assertNotIn(expected_refresh_prefix, self._injected_text(result))

    def test_HandleEvent_PreInvocationUnreadableTranscriptWithLastUserInput_TracksInputChangesOnly(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript_path, state_dir = self._create_workspace()
        conv_id = "conv-main-alpha"
        self._start_and_clear_all_startup(
            cwd=repo_dir, artifact_dir=artifact_dir, conv_id=conv_id
        )
        missing_transcript = repo_dir.parent / "nonexistent-transcript.jsonl"
        inputs = ("first", "first", "second")
        expected_counts = ["1", "1", "2"]
        expected_refresh_prefix = self._REFRESH_PREFIX
        observed_counts: list[str] = []
        results: list[dict[str, Any]] = []

        # Act
        for user_input in inputs:
            payload = self._pre_invocation_payload(
                cwd=repo_dir,
                artifact_dir=artifact_dir,
                transcript_path=missing_transcript,
                conv_id=conv_id,
                last_user_input=user_input,
            )
            results.append(
                dispatch.handle_event(
                    payload, hooks_dir=HOOKS_DIR, runner=_fake_hook_runner
                )
            )
            observed_counts.append(self._read_prompt_count(state_dir, conv_id))

        # Assert
        self.assertEqual(observed_counts, expected_counts)
        for result in results:
            self.assertNotIn(expected_refresh_prefix, self._injected_text(result))

    def test_HandleEvent_PreInvocationCorruptPromptStateJson_RecoversAndCountsPrompt(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, state_dir = self._create_workspace()
        conv_id = "conv-main-alpha"
        self._start_and_clear_all_startup(
            cwd=repo_dir, artifact_dir=artifact_dir, conv_id=conv_id
        )
        state_path = state_dir / f".last-user-prompt-{conv_id}"
        state_path.write_text("{not-json", encoding="utf-8")
        self._append_transcript_lines(
            transcript_path, [self._transcript_user_input_line(1)]
        )
        expected_counts = ["1", "1"]
        expected_refresh_prefix = self._REFRESH_PREFIX

        # Act
        first_result = dispatch.handle_event(
            self._pre_invocation_payload(
                cwd=repo_dir,
                artifact_dir=artifact_dir,
                transcript_path=transcript_path,
                conv_id=conv_id,
                last_user_input="first",
            ),
            hooks_dir=HOOKS_DIR,
            runner=_fake_hook_runner,
        )
        first_count = self._read_prompt_count(state_dir, conv_id)
        wakeup_result = dispatch.handle_event(
            self._pre_invocation_payload(
                cwd=repo_dir,
                artifact_dir=artifact_dir,
                transcript_path=transcript_path,
                conv_id=conv_id,
                last_user_input="first",
            ),
            hooks_dir=HOOKS_DIR,
            runner=_fake_hook_runner,
        )
        wakeup_count = self._read_prompt_count(state_dir, conv_id)

        # Assert
        self.assertEqual([first_count, wakeup_count], expected_counts)
        self.assertNotIn(expected_refresh_prefix, self._injected_text(first_result))
        self.assertNotIn(expected_refresh_prefix, self._injected_text(wakeup_result))

    def test_HandleEvent_PreInvocationUnsafeSessionId_FailsSafeWithoutWritingState(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, state_dir = self._create_workspace()
        unsafe_id = "../bad"
        self._append_transcript_lines(
            transcript_path, [self._transcript_user_input_line(1)]
        )
        payload = self._pre_invocation_payload(
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            transcript_path=transcript_path,
            conv_id=unsafe_id,
            last_user_input="first",
        )
        recorded_gates_payload, recording_runner = self._recording_gates_runner()
        scratch_root = artifact_dir / "scratch"
        expected_state_files: list[Path] = []

        # Act
        dispatch.handle_event(
            payload, hooks_dir=HOOKS_DIR, runner=recording_runner
        )
        state_files = list(scratch_root.rglob(".last-user-prompt-*"))
        outside_files = [p for p in scratch_root.rglob("*") if "bad" in p.name]

        # Assert
        self.assertEqual(recorded_gates_payload.get("session_id"), unsafe_id)
        self.assertNotIn("agent_id", recorded_gates_payload)
        self.assertEqual(state_files, expected_state_files)
        self.assertEqual(outside_files, expected_state_files)
        self.assertEqual(list(state_dir.glob(".last-user-prompt-*")), expected_state_files)

    def test_HandleEvent_PreInvocationQueuedPromptFollowedByNewQueuedPromptOnDelayedStep_AbsorbsNextStep(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, state_dir = self._create_workspace()
        conv_id = "conv-main-alpha"
        self._start_and_clear_all_startup(
            cwd=repo_dir, artifact_dir=artifact_dir, conv_id=conv_id
        )
        expected_counts = ["1", "2", "3", "3"]
        expected_refresh_prefix = self._REFRESH_PREFIX
        expected_refresh_line = self._REFRESH_THREE_LINE
        observed_counts: list[str] = []
        results: list[dict[str, Any]] = []

        # Act
        self._append_transcript_lines(
            transcript_path, [self._transcript_user_input_line(1)]
        )
        results.append(
            dispatch.handle_event(
                self._pre_invocation_payload(
                    cwd=repo_dir,
                    artifact_dir=artifact_dir,
                    transcript_path=transcript_path,
                    conv_id=conv_id,
                    last_user_input="first",
                ),
                hooks_dir=HOOKS_DIR,
                runner=_fake_hook_runner,
            )
        )
        observed_counts.append(self._read_prompt_count(state_dir, conv_id))

        results.append(
            dispatch.handle_event(
                self._pre_invocation_payload(
                    cwd=repo_dir,
                    artifact_dir=artifact_dir,
                    transcript_path=transcript_path,
                    conv_id=conv_id,
                    last_user_input="second",
                ),
                hooks_dir=HOOKS_DIR,
                runner=_fake_hook_runner,
            )
        )
        observed_counts.append(self._read_prompt_count(state_dir, conv_id))

        self._append_transcript_lines(
            transcript_path, [self._transcript_user_input_line(6)]
        )
        results.append(
            dispatch.handle_event(
                self._pre_invocation_payload(
                    cwd=repo_dir,
                    artifact_dir=artifact_dir,
                    transcript_path=transcript_path,
                    conv_id=conv_id,
                    last_user_input="third",
                ),
                hooks_dir=HOOKS_DIR,
                runner=_fake_hook_runner,
            )
        )
        observed_counts.append(self._read_prompt_count(state_dir, conv_id))

        self._append_transcript_lines(
            transcript_path, [self._transcript_user_input_line(11)]
        )
        results.append(
            dispatch.handle_event(
                self._pre_invocation_payload(
                    cwd=repo_dir,
                    artifact_dir=artifact_dir,
                    transcript_path=transcript_path,
                    conv_id=conv_id,
                    last_user_input="third",
                ),
                hooks_dir=HOOKS_DIR,
                runner=_fake_hook_runner,
            )
        )
        observed_counts.append(self._read_prompt_count(state_dir, conv_id))

        # Assert
        self.assertEqual(observed_counts, expected_counts)
        self.assertNotIn(expected_refresh_prefix, self._injected_text(results[0]))
        self.assertNotIn(expected_refresh_prefix, self._injected_text(results[1]))
        self.assertIn(expected_refresh_line, self._injected_text(results[2]))
        self.assertNotIn(expected_refresh_prefix, self._injected_text(results[3]))


class TestDispatchStartupAndLazyResolution(
    _DispatchWorkspaceMixin, unittest.TestCase
):
    """Tests for lazy startup imports and on-demand git root resolution."""

    def test_HandleEvent_NonSkillPostToolUseReadFile_DoesNotInvokeGitRevParse(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        payload = self._base_payload(
            "PostToolUse",
            cwd=repo_dir,
            artifact_dir=artifact_dir,
        )
        payload["toolCall"] = {
            "name": "read_file",
            "args": {"Path": str(repo_dir / "tracked.py")},
        }
        payload["error"] = ""
        expected_result: dict[str, Any] = {}

        # Act
        with mock.patch.object(subprocess, "run") as mock_run:
            result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(result, expected_result)
        mock_run.assert_not_called()

    def test_HandleEvent_NoOpEvents_DoNotInvokeGitRevParse(self) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, _state_dir = self._create_workspace()
        pre_inv_nonzero = self._base_payload(
            "PreInvocation", cwd=repo_dir, artifact_dir=artifact_dir
        )
        pre_inv_nonzero["invocationNum"] = 1
        pre_inv_nonzero["transcriptPath"] = str(transcript_path)
        subagent_start = self._base_payload(
            "SessionStart",
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            conv_id="conv-sub-beta",
            root_id="conv-main-alpha",
        )
        unknown_event = self._base_payload(
            "UnknownLifecycleEvent", cwd=repo_dir, artifact_dir=artifact_dir
        )
        expected_results: list[dict[str, Any]] = [{}, {}, {}]

        # Act
        with mock.patch.object(subprocess, "run") as mock_run:
            results = [
                dispatch.handle_event(pre_inv_nonzero, hooks_dir=HOOKS_DIR),
                dispatch.handle_event(subagent_start, hooks_dir=HOOKS_DIR),
                dispatch.handle_event(unknown_event, hooks_dir=HOOKS_DIR),
            ]

        # Assert
        self.assertEqual(results, expected_results)
        mock_run.assert_not_called()

    def test_HandleEvent_PreInvocationZero_ResolvesGitRevParseOnceAndCaches(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, _state_dir = self._create_workspace()
        payload = self._base_payload(
            "PreInvocation", cwd=repo_dir, artifact_dir=artifact_dir
        )
        payload.pop("artifactDirectoryPath", None)
        payload["invocationNum"] = 0
        payload["transcriptPath"] = str(transcript_path)
        git_calls: list[list[str]] = []
        seen_envs: list[dict[str, str]] = []
        expected_call_count = 1
        expected_min_hook_calls = 2
        expected_git_cmd = [
            "git",
            "-C",
            str(repo_dir),
            "rev-parse",
            "--show-toplevel",
        ]

        def _count_git_run(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
            cmd = list(args[0] if args else kwargs["args"])
            if cmd[:1] == ["git"]:
                git_calls.append(cmd)
                return subprocess.CompletedProcess(
                    cmd, 0, stdout=f"{repo_dir}\n", stderr=""
                )
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        def _recording_runner(
            cmd: Sequence[str],
            cwd: str,
            env: dict[str, str],
            stdin_text: str,
            timeout: float,
        ) -> tuple[int, str, str]:
            seen_envs.append(env)
            return _fake_hook_runner(cmd, cwd, env, stdin_text, timeout)

        # Act
        with mock.patch.object(subprocess, "run", side_effect=_count_git_run):
            dispatch.handle_event(
                payload, hooks_dir=HOOKS_DIR, runner=_recording_runner
            )

        # Assert
        self.assertEqual(len(git_calls), expected_call_count)
        self.assertEqual(git_calls[0], expected_git_cmd)
        self.assertGreaterEqual(len(seen_envs), expected_min_hook_calls)
        self.assertTrue(
            seen_envs[0] is seen_envs[1], "hook_env dict was not reused"
        )

    def test_ImportDispatch_FreshSubprocess_DoesNotLoadColdModules(self) -> None:
        # Arrange
        script = (
            "import sys, hooks.agy.dispatch; "
            "cold = ('dataclasses', 'tempfile', 'pathlib', 'subprocess', 'typing', 'uuid', 'datetime'); "
            "loaded = [m for m in cold if m in sys.modules]; "
            "assert not loaded, f'unexpectedly loaded: {loaded}'"
        )
        expected_returncode = 0

        # Act
        proc = _REAL_SUBPROCESS_RUN(
            [sys.executable, "-S", "-c", script],
            cwd=str(_REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )

        # Assert
        self.assertEqual(proc.returncode, expected_returncode, proc.stderr)


class TestDispatchIncrementalTranscriptScan(
    _FastProjectDirMixin, _DispatchWorkspaceMixin, unittest.TestCase
):
    """Tests for incremental byte-offset JSONL transcript scanning on PreInvocation."""

    _COMPACT_BANNER = TestUserPromptWakeupCounter._COMPACT_BANNER
    _PADDING_LINE = json.dumps({
        "step_index": 1,
        "source": "MODEL",
        "type": "PLANNER_RESPONSE",
        "status": "DONE",
    })

    @staticmethod
    @contextlib.contextmanager
    def _capture_transcript_reads(transcript_path: Path) -> Iterator[list[int]]:
        """Wrap builtins.open and Path.open to count bytes read from transcript_path."""
        real_open = builtins.open
        real_path_open = Path.open
        target_real = os.path.realpath(transcript_path)
        read_byte_counts: list[int] = []

        class _CountingFileProxy:
            def __init__(self, inner: Any, counts: list[int], idx: int) -> None:
                self._inner = inner
                self._counts = counts
                self._idx = idx

            def _record_bytes(self, data: Any) -> None:
                if not data:
                    return
                if isinstance(data, str):
                    self._counts[self._idx] += len(data.encode("utf-8"))
                else:
                    self._counts[self._idx] += len(data)

            def __enter__(self) -> "_CountingFileProxy":
                self._inner.__enter__()
                return self

            def __exit__(self, *exc: Any) -> Any:
                return self._inner.__exit__(*exc)

            def __iter__(self) -> "_CountingFileProxy":
                return self

            def __next__(self) -> Any:
                item = next(self._inner)
                self._record_bytes(item)
                return item

            def read(self, size: int = -1) -> Any:
                data = self._inner.read(size)
                self._record_bytes(data)
                return data

            def read1(self, size: int = -1) -> Any:
                data = self._inner.read1(size)
                self._record_bytes(data)
                return data

            def readinto(self, buffer: Any) -> int:
                count = self._inner.readinto(buffer)
                if count:
                    self._counts[self._idx] += count
                return count

            def readline(self, size: int = -1) -> Any:
                data = self._inner.readline(size)
                self._record_bytes(data)
                return data

            def readlines(self, hint: int = -1) -> list[Any]:
                lines = self._inner.readlines(hint)
                for line in lines:
                    self._record_bytes(line)
                return lines

            def close(self) -> None:
                self._inner.close()

            def __getattr__(self, name: str) -> Any:
                return getattr(self._inner, name)

        def _maybe_wrap(file: Any, handle: Any) -> Any:
            if isinstance(handle, _CountingFileProxy):
                return handle
            if isinstance(file, (str, os.PathLike)):
                try:
                    if os.path.realpath(os.fspath(file)) == target_real:
                        idx = len(read_byte_counts)
                        read_byte_counts.append(0)
                        return _CountingFileProxy(handle, read_byte_counts, idx)
                except OSError:
                    pass
            return handle

        def _spy_open(file: Any, *args: Any, **kwargs: Any) -> Any:
            handle = real_open(file, *args, **kwargs)
            return _maybe_wrap(file, handle)

        def _spy_path_open(self_path: Path, *args: Any, **kwargs: Any) -> Any:
            handle = real_path_open(self_path, *args, **kwargs)
            return _maybe_wrap(self_path, handle)

        with (
            mock.patch.object(builtins, "open", side_effect=_spy_open),
            mock.patch.object(Path, "open", _spy_path_open),
        ):
            yield read_byte_counts

    @staticmethod
    def _run_pre_invocation(
        *,
        cwd: Path,
        artifact_dir: Path,
        transcript_path: Path,
        runner: dispatch.SubprocessRunner,
        conv_id: str = "conv-main-alpha",
        last_user_input: str = "continue",
    ) -> dict[str, Any]:
        return dispatch.handle_event(
            TestUserPromptWakeupCounter._pre_invocation_payload(
                cwd=cwd,
                artifact_dir=artifact_dir,
                transcript_path=transcript_path,
                conv_id=conv_id,
                last_user_input=last_user_input,
            ),
            hooks_dir=HOOKS_DIR,
            runner=runner,
        )

    def _seed_settled_transcript(
        self,
        *,
        conv_id: str = "conv-main-alpha",
        last_user_input: str = "continue",
        padding_count: int = 40,
    ) -> tuple[
        Path,
        Path,
        Path,
        Path,
        dict[str, Any],
        Callable[
            [Sequence[str], str, dict[str, str], str, float],
            tuple[int, str, str],
        ],
    ]:
        """Create workspace, run initial scan at checkpoint 10 / prompt 11, and clear startup skills."""
        repo_dir, artifact_dir, transcript_path, state_dir = (
            self._create_workspace()
        )
        self._start_and_clear_all_startup(
            cwd=repo_dir, artifact_dir=artifact_dir, conv_id=conv_id
        )
        initial_lines = [self._PADDING_LINE] * padding_count + [
            self._transcript_checkpoint_line(10),
            TestUserPromptWakeupCounter._transcript_user_input_line(11),
        ]
        TestUserPromptWakeupCounter._append_transcript_lines(
            transcript_path, initial_lines
        )
        recorded_gates_payload, recording_runner = (
            TestUserPromptWakeupCounter._recording_gates_runner()
        )
        self._run_pre_invocation(
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            transcript_path=transcript_path,
            runner=recording_runner,
            conv_id=conv_id,
            last_user_input=last_user_input,
        )
        self._clear_skills(
            ["session-bootstrap", "honesty", "communication"],
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            conv_id=conv_id,
            runner=_fake_hook_runner,
        )
        return (
            repo_dir,
            artifact_dir,
            transcript_path,
            state_dir,
            recorded_gates_payload,
            recording_runner,
        )

    def test_HandleEvent_PreInvocationGrowingTranscript_ReadsOnlyAppendedBytes(
        self,
    ) -> None:
        # Arrange
        (
            repo_dir,
            artifact_dir,
            transcript_path,
            state_dir,
            recorded_gates_payload,
            recording_runner,
        ) = self._seed_settled_transcript()
        appended_line = TestUserPromptWakeupCounter._transcript_user_input_line(12)
        TestUserPromptWakeupCounter._append_transcript_lines(
            transcript_path, [appended_line]
        )
        appended_byte_len = len((appended_line + "\n").encode("utf-8"))
        total_file_size = transcript_path.stat().st_size
        expected_count = "1"

        # Act
        with self._capture_transcript_reads(transcript_path) as read_counts:
            result = self._run_pre_invocation(
                cwd=repo_dir,
                artifact_dir=artifact_dir,
                transcript_path=transcript_path,
                runner=recording_runner,
            )
        gates = dict(recorded_gates_payload)
        prompt_count = TestUserPromptWakeupCounter._read_prompt_count(state_dir)

        # Assert
        self.assertEqual(sum(read_counts), appended_byte_len)
        self.assertLess(sum(read_counts), total_file_size)
        self.assertEqual(prompt_count, expected_count)
        self.assertNotIn("agent_id", gates)
        self.assertNotIn(
            self._COMPACT_BANNER,
            TestUserPromptWakeupCounter._injected_text(result),
        )

    def test_HandleEvent_PreInvocationUnchangedTranscript_SkipsFileRead(
        self,
    ) -> None:
        # Arrange
        (
            repo_dir,
            artifact_dir,
            transcript_path,
            state_dir,
            recorded_gates_payload,
            recording_runner,
        ) = self._seed_settled_transcript()
        expected_read_counts: list[int] = []
        expected_count = ""

        # Act
        with self._capture_transcript_reads(transcript_path) as read_counts:
            result = self._run_pre_invocation(
                cwd=repo_dir,
                artifact_dir=artifact_dir,
                transcript_path=transcript_path,
                runner=recording_runner,
            )
        gates = dict(recorded_gates_payload)
        prompt_count = TestUserPromptWakeupCounter._read_prompt_count(state_dir)

        # Assert
        self.assertEqual(read_counts, expected_read_counts)
        self.assertEqual(prompt_count, expected_count)
        self.assertIn("agent_id", gates)
        self.assertNotIn(
            self._COMPACT_BANNER,
            TestUserPromptWakeupCounter._injected_text(result),
        )

    def test_HandleEvent_PreInvocationPartialTrailingLine_DefersUntilNewline(
        self,
    ) -> None:
        # Arrange
        (
            repo_dir,
            artifact_dir,
            transcript_path,
            state_dir,
            recorded_gates_payload,
            recording_runner,
        ) = self._seed_settled_transcript()
        with transcript_path.open("a", encoding="utf-8") as handle:
            handle.write('{"step_index": 13, "source": "USER_EXPLICIT"')
        expected_partial_count = ""
        expected_completed_count = "1"

        # Act
        partial_result = self._run_pre_invocation(
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            transcript_path=transcript_path,
            runner=recording_runner,
        )
        partial_gates = dict(recorded_gates_payload)
        partial_count = TestUserPromptWakeupCounter._read_prompt_count(state_dir)

        with transcript_path.open("a", encoding="utf-8") as handle:
            handle.write(', "type": "USER_INPUT"}\n')
        completed_result = self._run_pre_invocation(
            cwd=repo_dir,
            artifact_dir=artifact_dir,
            transcript_path=transcript_path,
            runner=recording_runner,
        )
        completed_gates = dict(recorded_gates_payload)
        completed_count = TestUserPromptWakeupCounter._read_prompt_count(
            state_dir
        )

        # Assert
        self.assertIn("agent_id", partial_gates)
        self.assertEqual(partial_count, expected_partial_count)
        self.assertNotIn(
            self._COMPACT_BANNER,
            TestUserPromptWakeupCounter._injected_text(partial_result),
        )
        self.assertNotIn("agent_id", completed_gates)
        self.assertEqual(completed_count, expected_completed_count)
        self.assertNotIn(
            self._COMPACT_BANNER,
            TestUserPromptWakeupCounter._injected_text(completed_result),
        )

    def test_HandleEvent_PreInvocationTruncatedTranscript_RescansFromByteZero(
        self,
    ) -> None:
        # Arrange
        (
            repo_dir,
            artifact_dir,
            transcript_path,
            _state_dir,
            recorded_gates_payload,
            recording_runner,
        ) = self._seed_settled_transcript()
        before_stat = transcript_path.stat()
        with transcript_path.open("w", encoding="utf-8") as handle:
            handle.write(self._transcript_checkpoint_line(20) + "\n")
            handle.write(
                TestUserPromptWakeupCounter._transcript_user_input_line(21) + "\n"
            )
        after_stat = transcript_path.stat()

        # Act
        with self._capture_transcript_reads(transcript_path) as read_counts:
            result = self._run_pre_invocation(
                cwd=repo_dir,
                artifact_dir=artifact_dir,
                transcript_path=transcript_path,
                runner=recording_runner,
            )
        gates = dict(recorded_gates_payload)

        # Assert
        self.assertEqual(after_stat.st_ino, before_stat.st_ino)
        self.assertLess(after_stat.st_size, before_stat.st_size)
        self.assertGreaterEqual(len(read_counts), 1)
        self.assertEqual(read_counts[0], after_stat.st_size)
        self.assertIn(
            self._COMPACT_BANNER,
            TestUserPromptWakeupCounter._injected_text(result),
        )
        self.assertNotIn("agent_id", gates)

    def test_HandleEvent_PreInvocationReplacedInode_RescansFromByteZero(
        self,
    ) -> None:
        # Arrange
        padding_count = 10
        (
            repo_dir,
            artifact_dir,
            transcript_path,
            _state_dir,
            recorded_gates_payload,
            recording_runner,
        ) = self._seed_settled_transcript(padding_count=padding_count)
        before_stat = transcript_path.stat()
        replacement_path = transcript_path.with_name("transcript-replaced.jsonl")
        replacement_lines = [self._PADDING_LINE] * padding_count + [
            self._transcript_checkpoint_line(30),
            TestUserPromptWakeupCounter._transcript_user_input_line(31),
        ]
        replacement_path.write_text(
            "\n".join(replacement_lines) + "\n", encoding="utf-8"
        )
        replacement_stat = replacement_path.stat()
        os.replace(replacement_path, transcript_path)

        # Act
        with self._capture_transcript_reads(transcript_path) as read_counts:
            result = self._run_pre_invocation(
                cwd=repo_dir,
                artifact_dir=artifact_dir,
                transcript_path=transcript_path,
                runner=recording_runner,
            )
        gates = dict(recorded_gates_payload)

        # Assert
        self.assertNotEqual(replacement_stat.st_ino, before_stat.st_ino)
        self.assertEqual(replacement_stat.st_size, before_stat.st_size)
        self.assertGreaterEqual(len(read_counts), 1)
        self.assertEqual(read_counts[0], replacement_stat.st_size)
        self.assertIn(
            self._COMPACT_BANNER,
            TestUserPromptWakeupCounter._injected_text(result),
        )
        self.assertNotIn("agent_id", gates)

    def test_HandleEvent_PreInvocationCorruptScanState_RecoversFromByteZero(
        self,
    ) -> None:
        # Arrange
        conv_id = "conv-main-alpha"
        (
            repo_dir,
            artifact_dir,
            transcript_path,
            state_dir,
            recorded_gates_payload,
            recording_runner,
        ) = self._seed_settled_transcript(conv_id=conv_id)
        TestUserPromptWakeupCounter._append_transcript_lines(
            transcript_path,
            [
                self._transcript_checkpoint_line(20),
                TestUserPromptWakeupCounter._transcript_user_input_line(21),
            ],
        )
        scan_state_path = state_dir / f".transcript-scan-{conv_id}"
        scan_state_path.write_text("{corrupt-json", encoding="utf-8")
        expected_stat = transcript_path.stat()

        # Act
        with self._capture_transcript_reads(transcript_path) as read_counts:
            result = self._run_pre_invocation(
                cwd=repo_dir,
                artifact_dir=artifact_dir,
                transcript_path=transcript_path,
                runner=recording_runner,
                conv_id=conv_id,
            )
        gates = dict(recorded_gates_payload)
        repaired_state = json.loads(scan_state_path.read_text(encoding="utf-8"))

        # Assert
        self.assertGreaterEqual(len(read_counts), 1)
        self.assertEqual(read_counts[0], expected_stat.st_size)
        self.assertIn(
            self._COMPACT_BANNER,
            TestUserPromptWakeupCounter._injected_text(result),
        )
        self.assertNotIn("agent_id", gates)
        self.assertEqual(repaired_state["inode"], expected_stat.st_ino)
        self.assertEqual(repaired_state["offset"], expected_stat.st_size)
        self.assertEqual(repaired_state["checkpoint_step"], 20)
        self.assertEqual(repaired_state["user_prompt_step"], 21)


if __name__ == "__main__":
    unittest.main()
