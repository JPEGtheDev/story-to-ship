#!/usr/bin/env python3
"""Unit and integration tests for hooks.agy.dispatch."""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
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
        repo_dir.mkdir(parents=True, exist_ok=True)
        initial_files = files if files is not None else {
            "tracked.py": "print('hello')\n",
            "notes.md": "# Notes\ninitial line\n",
        }
        _init_git_repo(repo_dir, initial_files)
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
            )

    @classmethod
    def _start_and_clear_bootstrap(
        cls,
        *,
        cwd: Path,
        artifact_dir: Path,
        conv_id: str = "conv-main-alpha",
    ) -> None:
        dispatch.handle_event(
            cls._base_payload(
                "SessionStart",
                cwd=cwd,
                artifact_dir=artifact_dir,
                conv_id=conv_id,
                root_id=conv_id,
            ),
            hooks_dir=HOOKS_DIR,
        )
        cls._clear_skills(["session-bootstrap"], cwd=cwd, artifact_dir=artifact_dir, conv_id=conv_id)

    @classmethod
    def _setup_compacted_session(
        cls,
        *,
        cwd: Path,
        artifact_dir: Path,
        transcript_path: Path,
        conv_id: str = "conv-main-alpha",
    ) -> None:
        dispatch.handle_event(
            cls._base_payload(
                "SessionStart",
                cwd=cwd,
                artifact_dir=artifact_dir,
                conv_id=conv_id,
                root_id=conv_id,
            ),
            hooks_dir=HOOKS_DIR,
        )
        cls._clear_skills(
            ["session-bootstrap", "honesty", "communication"],
            cwd=cwd,
            artifact_dir=artifact_dir,
            conv_id=conv_id,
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
        dispatch.handle_event(pre_inv, hooks_dir=HOOKS_DIR)
        cls._clear_skills(["session-bootstrap"], cwd=cwd, artifact_dir=artifact_dir, conv_id=conv_id)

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
        )


class TestSessionStartAndPreInvocation(_DispatchWorkspaceMixin, unittest.TestCase):
    """Tests for SessionStart, PreInvocation, compaction detection, and safety."""

    def test_HandleEvent_SessionStartMainSession_StampsPendingFlagsAndInjectsGuidance(self) -> None:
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
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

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
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(result, expected_result)
        actual_pending = list(state_dir.glob(".*-pending-*")) if state_dir.exists() else []
        self.assertEqual(actual_pending, expected_pending_files)

    def test_HandleEvent_PreInvocationTurnZeroWhilePending_InjectsBootstrapAndHonestyGuidance(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, _state_dir = self._create_workspace()
        dispatch.handle_event(
            self._base_payload("SessionStart", cwd=repo_dir, artifact_dir=artifact_dir),
            hooks_dir=HOOKS_DIR,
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
        )
        payload = self._base_payload("PreInvocation", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["invocationNum"] = 1
        payload["transcriptPath"] = str(transcript_path)
        expected_result: dict[str, Any] = {}

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(result, expected_result)

    def test_HandleEvent_PreInvocationBoolFalseInvocationNum_ReturnsEmpty(self) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, _state_dir = self._create_workspace()
        dispatch.handle_event(
            self._base_payload("SessionStart", cwd=repo_dir, artifact_dir=artifact_dir),
            hooks_dir=HOOKS_DIR,
        )
        payload = self._base_payload("PreInvocation", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["invocationNum"] = False
        payload["transcriptPath"] = str(transcript_path)
        expected_result: dict[str, Any] = {}

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(result, expected_result)

    def test_HandleEvent_PreInvocationSubagent_SuppressesInjection(self) -> None:
        # Arrange
        repo_dir, artifact_dir, transcript_path, _state_dir = self._create_workspace()
        dispatch.handle_event(
            self._base_payload("SessionStart", cwd=repo_dir, artifact_dir=artifact_dir),
            hooks_dir=HOOKS_DIR,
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
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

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
        )
        self._clear_skills(
            ["session-bootstrap", "honesty", "communication"],
            cwd=repo_dir,
            artifact_dir=artifact_dir,
        )
        payload = self._base_payload("PreInvocation", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["invocationNum"] = 0
        payload["transcriptPath"] = str(transcript_path)
        expected_result: dict[str, Any] = {}

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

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
        )
        self._clear_skills(
            ["session-bootstrap", "honesty", "communication"],
            cwd=repo_dir,
            artifact_dir=artifact_dir,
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
        self._clear_skills(["honesty", "communication"], cwd=repo_dir, artifact_dir=artifact_dir)
        payload = self._base_payload("PreInvocation", cwd=repo_dir, artifact_dir=artifact_dir)
        payload["invocationNum"] = 0
        payload["transcriptPath"] = str(transcript_path)
        expected_result: dict[str, Any] = {}
        bootstrap_flag = state_dir / f".bootstrap-pending-{conv_id}"

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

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
        )
        self._clear_skills(
            ["session-bootstrap", "honesty", "communication"],
            cwd=repo_dir,
            artifact_dir=artifact_dir,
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
        bootstrap_flag = state_dir / f".bootstrap-pending-{conv_id}"
        reload_flag = state_dir / f".reload-pending-{conv_id}"

        # Act
        result = dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(result, expected_result)
        self.assertFalse(bootstrap_flag.exists())
        self.assertFalse(reload_flag.exists())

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
        pre_inv_result = dispatch.handle_event(pre_inv, hooks_dir=HOOKS_DIR)
        run_cmd_result = dispatch.handle_event(run_cmd_call, hooks_dir=HOOKS_DIR)
        invoke_sub_result = dispatch.handle_event(invoke_sub_call, hooks_dir=HOOKS_DIR)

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
        pre_inv_result = dispatch.handle_event(pre_inv, hooks_dir=HOOKS_DIR)
        run_cmd_result = dispatch.handle_event(run_cmd_call, hooks_dir=HOOKS_DIR)
        invoke_sub_result = dispatch.handle_event(invoke_sub_call, hooks_dir=HOOKS_DIR)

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
        pre_inv_result = dispatch.handle_event(pre_inv, hooks_dir=HOOKS_DIR)
        run_cmd_result = dispatch.handle_event(run_cmd_call, hooks_dir=HOOKS_DIR)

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
        pre_inv_result = dispatch.handle_event(pre_inv, hooks_dir=HOOKS_DIR)
        run_cmd_result = dispatch.handle_event(run_cmd_call, hooks_dir=HOOKS_DIR)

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
        pre_inv_result = dispatch.handle_event(pre_inv, hooks_dir=HOOKS_DIR)
        run_cmd_result = dispatch.handle_event(run_cmd_call, hooks_dir=HOOKS_DIR)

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
        pre_inv_result = dispatch.handle_event(pre_inv, hooks_dir=HOOKS_DIR)
        run_cmd_result = dispatch.handle_event(run_cmd_call, hooks_dir=HOOKS_DIR)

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
        pre_inv_result = dispatch.handle_event(pre_inv, hooks_dir=HOOKS_DIR)
        run_cmd_result = dispatch.handle_event(run_cmd_call, hooks_dir=HOOKS_DIR)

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
        pre_inv_result = dispatch.handle_event(pre_inv, hooks_dir=HOOKS_DIR)
        run_cmd_result = dispatch.handle_event(run_cmd_call, hooks_dir=HOOKS_DIR)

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
        result = dispatch.handle_event(pre_inv, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(result, expected_result)
        self.assertFalse(checkpoint_file.exists())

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
        first_pre_inv = dispatch.handle_event(pre_inv, hooks_dir=HOOKS_DIR)
        first_run_cmd = dispatch.handle_event(run_cmd_call, hooks_dir=HOOKS_DIR)
        transcript_path.write_text(second_transcript, encoding="utf-8")
        second_pre_inv = dispatch.handle_event(pre_inv, hooks_dir=HOOKS_DIR)
        second_run_cmd = dispatch.handle_event(run_cmd_call, hooks_dir=HOOKS_DIR)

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
        dispatch.handle_event(session_start_payload, hooks_dir=HOOKS_DIR)
        pre_inv_result = dispatch.handle_event(pre_inv_payload, hooks_dir=HOOKS_DIR)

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
        dispatch.handle_event(payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertTrue(expected_flag.exists(), f"Missing flag {expected_flag}")
        self.assertFalse(unexpected_subdir_flag.exists())


class TestBootstrapAndReloadGates(_DispatchWorkspaceMixin, unittest.TestCase):
    """Tests for PreToolUse bootstrap/reload gates and PostToolUse skill clearing."""

    def test_HandleEvent_PreToolUseRunCommandWhileBootstrapPending_DeniesWithReadFileGuidance(
        self,
    ) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, _state_dir = self._create_workspace()
        dispatch.handle_event(
            self._base_payload("SessionStart", cwd=repo_dir, artifact_dir=artifact_dir),
            hooks_dir=HOOKS_DIR,
        )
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
        dispatch.handle_event(
            self._base_payload("SessionStart", cwd=repo_dir, artifact_dir=artifact_dir),
            hooks_dir=HOOKS_DIR,
        )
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
        dispatch.handle_event(
            self._base_payload("SessionStart", cwd=repo_dir, artifact_dir=artifact_dir),
            hooks_dir=HOOKS_DIR,
        )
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
        dispatch.handle_event(
            self._base_payload("SessionStart", cwd=repo_dir, artifact_dir=artifact_dir),
            hooks_dir=HOOKS_DIR,
        )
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
        dispatch.handle_event(
            self._base_payload("SessionStart", cwd=repo_dir, artifact_dir=artifact_dir),
            hooks_dir=HOOKS_DIR,
        )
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

        # Act
        post_result = dispatch.handle_event(post_payload, hooks_dir=HOOKS_DIR)
        pre_result = dispatch.handle_event(run_payload, hooks_dir=HOOKS_DIR)

        # Assert
        self.assertEqual(post_result, expected_post_result)
        self.assertFalse(bootstrap_flag.exists())
        self.assertEqual(pre_result, expected_pre_result)

    def test_HandleEvent_PostToolUseSubagentReadSkill_PreservesMainSessionFlags(self) -> None:
        # Arrange
        repo_dir, artifact_dir, _transcript, state_dir = self._create_workspace()
        root_id = "conv-main-alpha"
        dispatch.handle_event(
            self._base_payload(
                "SessionStart",
                cwd=repo_dir,
                artifact_dir=artifact_dir,
                conv_id=root_id,
                root_id=root_id,
            ),
            hooks_dir=HOOKS_DIR,
        )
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
        self.assertEqual(after_first_read["decision"], expected_decision)
        self.assertIn(expected_second_skill, after_first_read["reason"])
        self.assertEqual(after_both_read, expected_allow)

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


class TestDelegatedWriteAndWorkflowGuards(_DispatchWorkspaceMixin, unittest.TestCase):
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
        self._start_and_clear_bootstrap(cwd=repo_dir, artifact_dir=artifact_dir)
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
        self._start_and_clear_bootstrap(cwd=repo_dir, artifact_dir=artifact_dir)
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
        self._start_and_clear_bootstrap(cwd=repo_dir, artifact_dir=artifact_dir)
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
        self._start_and_clear_bootstrap(cwd=repo_dir, artifact_dir=artifact_dir)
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
        self._start_and_clear_bootstrap(cwd=repo_dir, artifact_dir=artifact_dir, conv_id=conv_id)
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
        self._start_and_clear_bootstrap(cwd=repo_dir, artifact_dir=artifact_dir, conv_id=conv_id)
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
        self._start_and_clear_bootstrap(cwd=repo_dir, artifact_dir=artifact_dir, conv_id=conv_id)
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
        self._start_and_clear_bootstrap(cwd=repo_dir, artifact_dir=artifact_dir)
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
        self._start_and_clear_bootstrap(cwd=repo_dir, artifact_dir=artifact_dir)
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
        self._start_and_clear_bootstrap(cwd=repo_dir, artifact_dir=artifact_dir)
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
        self._start_and_clear_bootstrap(cwd=repo_dir, artifact_dir=artifact_dir)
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
        self._start_and_clear_bootstrap(cwd=repo_dir, artifact_dir=artifact_dir)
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
        dispatch.handle_event(
            self._base_payload("SessionStart", cwd=repo_dir, artifact_dir=artifact_dir),
            hooks_dir=HOOKS_DIR,
        )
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
        self._start_and_clear_bootstrap(cwd=repo_dir, artifact_dir=artifact_dir)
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
        dispatch.handle_event(
            self._base_payload("SessionStart", cwd=repo_dir, artifact_dir=artifact_dir),
            hooks_dir=HOOKS_DIR,
        )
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
        self._start_and_clear_bootstrap(cwd=repo_dir, artifact_dir=artifact_dir)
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
        self._start_and_clear_bootstrap(cwd=repo_dir, artifact_dir=artifact_dir)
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
        self._start_and_clear_bootstrap(cwd=repo_dir, artifact_dir=artifact_dir)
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
        self._start_and_clear_bootstrap(cwd=repo_dir, artifact_dir=artifact_dir)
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
        self._start_and_clear_bootstrap(cwd=repo_dir, artifact_dir=artifact_dir)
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
        self._start_and_clear_bootstrap(cwd=repo_dir, artifact_dir=artifact_dir)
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
        self._start_and_clear_bootstrap(cwd=repo_dir, artifact_dir=artifact_dir)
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


if __name__ == "__main__":
    unittest.main()
