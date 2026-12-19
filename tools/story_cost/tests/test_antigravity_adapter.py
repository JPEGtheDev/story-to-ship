"""Unit tests for tools.story_cost.antigravity_adapter."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.story_cost.antigravity_adapter import (  # noqa: E402
    MAX_HOPS,
    collect_antigravity,
)
from tools.story_cost.jsonl_io import InputError  # noqa: E402
from tools.story_cost.schema import (  # noqa: E402
    VERDICT_KINDS,
    AgentModelStats,
    MalformedDiagnostic,
    StoryMetrics,
    VerdictEvent,
)


def _child_transcript_path(brain_dir: Path, conv_id: str) -> Path:
    """Return canonical child transcript path under an Antigravity brain dir."""
    return brain_dir / conv_id / ".system_generated" / "logs" / "transcript.jsonl"


def _write_jsonl(path: Path, entries: list[dict[str, object] | str]) -> Path:
    """Write JSON dicts or raw lines to a JSONL file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    for entry in entries:
        if isinstance(entry, str):
            lines.append(entry)
        else:
            lines.append(json.dumps(entry, ensure_ascii=True))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _user_input(
    content: str,
    *,
    step_index: int | None = None,
    source: str = "USER_EXPLICIT",
    created_at: str | None = None,
) -> dict[str, object]:
    """Build an Antigravity USER_INPUT record."""
    record: dict[str, object] = {
        "source": source,
        "type": "USER_INPUT",
        "status": "DONE",
        "content": content,
    }
    if step_index is not None:
        record["step_index"] = step_index
    if created_at is not None:
        record["created_at"] = created_at
    return record


def _planner_response(
    *,
    model: str,
    input_tokens: int,
    cache_read_tokens: int,
    output_tokens: int,
    step_index: int | None = None,
    thinking: str | None = None,
    content: str | None = None,
    tool_calls: list[dict[str, object]] | None = None,
    created_at: str | None = None,
) -> dict[str, object]:
    """Build an Antigravity PLANNER_RESPONSE record."""
    record: dict[str, object] = {
        "source": "MODEL",
        "type": "PLANNER_RESPONSE",
        "status": "DONE",
        "model": model,
        "input_tokens": input_tokens,
        "cache_read_tokens": cache_read_tokens,
        "output_tokens": output_tokens,
        "tool_calls": [] if tool_calls is None else tool_calls,
    }
    if step_index is not None:
        record["step_index"] = step_index
    if thinking is not None:
        record["thinking"] = thinking
    if content is not None:
        record["content"] = content
    if created_at is not None:
        record["created_at"] = created_at
    return record


def _invoke_subagent_call(
    *,
    type_name: str,
    role: str,
    prompt: str = "Execute assigned task.",
    model: str = "flash",
) -> dict[str, object]:
    """Build an invoke_subagent tool_calls entry."""
    return {
        "name": "invoke_subagent",
        "args": {
            "TypeName": type_name,
            "Role": role,
            "Prompt": prompt,
            "Model": model,
        },
    }


def _send_message_call(*, recipient: str, message: str) -> dict[str, object]:
    """Build a send_message tool_calls entry."""
    return {
        "name": "send_message",
        "args": {
            "Recipient": recipient,
            "Message": message,
        },
    }


def _generic_subagent_result(
    conv_id: str,
    *,
    step_index: int | None = None,
    created_at: str | None = None,
) -> dict[str, object]:
    """Build a GENERIC record containing a child conversationId payload."""
    record: dict[str, object] = {
        "source": "MODEL",
        "type": "GENERIC",
        "status": "DONE",
        "content": json.dumps({"conversationId": conv_id}, ensure_ascii=True),
    }
    if step_index is not None:
        record["step_index"] = step_index
    if created_at is not None:
        record["created_at"] = created_at
    return record


class TestAntigravityConstants(unittest.TestCase):
    """Tests for antigravity_adapter module constants."""

    def test_MaxHops_Constant_EqualsTen(self) -> None:
        # Arrange
        expected_max_hops = 10

        # Act
        actual_max_hops = MAX_HOPS

        # Assert
        self.assertEqual(actual_max_hops, expected_max_hops)


class TestAntigravityDirectAndHierarchy(unittest.TestCase):
    """Tests for direct mode, sprint-pilot mode, and recursive child traversal."""

    def test_CollectAntigravity_DirectModeDepthOneAndTwo_AggregatesMetricsAndAgentStats(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            brain_dir = Path(tmp_dir) / "brain"
            root_id = "root-1111"
            child_d1_id = "child-d1-2222"
            child_d2_id = "child-d2-3333"

            root_path = _write_jsonl(
                _child_transcript_path(brain_dir, root_id),
                [
                    _user_input(
                        "Implement story 101",
                        step_index=1,
                        source="USER_EXPLICIT",
                        created_at="2026-12-19T10:00:00Z",
                    ),
                    _user_input(
                        "Auto system continuation",
                        step_index=2,
                        source="USER_IMPLICIT",
                        created_at="2026-12-19T10:01:00Z",
                    ),
                    _planner_response(
                        model="gemini-4-pro-high",
                        input_tokens=1000,
                        cache_read_tokens=2000,
                        output_tokens=100,
                        step_index=3,
                        thinking="Plan depth-1 dispatch.",
                        tool_calls=[
                            _invoke_subagent_call(
                                type_name="research",
                                role="Depth One Researcher",
                            )
                        ],
                        created_at="2026-12-19T10:02:00Z",
                    ),
                    _generic_subagent_result(
                        child_d1_id,
                        step_index=4,
                        created_at="2026-12-19T10:03:00Z",
                    ),
                    _planner_response(
                        model="gemini-4-pro-high",
                        input_tokens=500,
                        cache_read_tokens=500,
                        output_tokens=50,
                        step_index=5,
                        thinking="",
                        content="All complete.",
                        created_at="2026-12-19T10:04:00Z",
                    ),
                ],
            )
            _write_jsonl(
                _child_transcript_path(brain_dir, child_d1_id),
                [
                    _planner_response(
                        model="gemini-4-flash-medium",
                        input_tokens=2000,
                        cache_read_tokens=3000,
                        output_tokens=200,
                        step_index=1,
                        thinking="Dispatch depth-2 reviewer.",
                        tool_calls=[
                            _invoke_subagent_call(
                                type_name="code-quality-reviewer",
                                role="Depth Two Reviewer",
                            )
                        ],
                        created_at="2026-12-19T10:05:00Z",
                    ),
                    _generic_subagent_result(
                        child_d2_id,
                        step_index=2,
                        created_at="2026-12-19T10:06:00Z",
                    ),
                ],
            )
            _write_jsonl(
                _child_transcript_path(brain_dir, child_d2_id),
                [
                    _planner_response(
                        model="gemini-4-flash-lite-low",
                        input_tokens=400,
                        cache_read_tokens=600,
                        output_tokens=80,
                        step_index=1,
                        tool_calls=[
                            _send_message_call(
                                recipient=child_d1_id,
                                message="VERDICT: APPROVE",
                            )
                        ],
                        created_at="2026-12-19T10:12:30Z",
                    ),
                ],
            )

            expected_story_id = "101"
            expected_harness = "antigravity"
            expected_mode = "direct"
            expected_runners = 1
            expected_child_dispatches = 2
            expected_model_calls = 4
            expected_fresh = 3900
            expected_cache_write = 0
            expected_cache_read = 6100
            expected_total_input = 10000
            expected_output = 430
            expected_coord_share = 40.0
            expected_owner_turns = 1
            expected_wall_clock = 12.5
            expected_by_agent_model = {
                ("coordinator", "gemini-4-pro-high", "high"): AgentModelStats(
                    agent_type="coordinator",
                    model="gemini-4-pro-high",
                    reasoning_effort="high",
                    dispatches=1,
                    model_calls=2,
                    fresh_input_tokens=1500,
                    cache_write_tokens=0,
                    cache_read_tokens=2500,
                    total_input_tokens=4000,
                    output_tokens=150,
                    thinking_calls=1,
                ),
                ("research", "gemini-4-flash-medium", "medium"): AgentModelStats(
                    agent_type="research",
                    model="gemini-4-flash-medium",
                    reasoning_effort="medium",
                    dispatches=1,
                    model_calls=1,
                    fresh_input_tokens=2000,
                    cache_write_tokens=0,
                    cache_read_tokens=3000,
                    total_input_tokens=5000,
                    output_tokens=200,
                    thinking_calls=1,
                ),
                (
                    "code-quality-reviewer",
                    "gemini-4-flash-lite-low",
                    "low",
                ): AgentModelStats(
                    agent_type="code-quality-reviewer",
                    model="gemini-4-flash-lite-low",
                    reasoning_effort="low",
                    dispatches=1,
                    model_calls=1,
                    fresh_input_tokens=400,
                    cache_write_tokens=0,
                    cache_read_tokens=600,
                    total_input_tokens=1000,
                    output_tokens=80,
                    thinking_calls=0,
                ),
            }

            # Act
            rows = collect_antigravity(
                root_path,
                brain_dir,
                story_id=expected_story_id,
                start_step=1,
                end_step=5,
            )

            # Assert
            self.assertEqual(len(rows), 1)
            row = rows[0]
            self.assertIsInstance(row, StoryMetrics)
            self.assertEqual(row.story_id, expected_story_id)
            self.assertEqual(row.harness, expected_harness)
            self.assertEqual(row.mode, expected_mode)
            self.assertEqual(row.runners, expected_runners)
            self.assertEqual(len(row.runner_ids), expected_runners)
            self.assertEqual(row.child_dispatches, expected_child_dispatches)
            self.assertEqual(row.model_calls, expected_model_calls)
            self.assertEqual(row.fresh_input_tokens, expected_fresh)
            self.assertEqual(row.cache_write_tokens, expected_cache_write)
            self.assertEqual(row.cache_read_tokens, expected_cache_read)
            self.assertEqual(row.total_input_tokens, expected_total_input)
            self.assertEqual(row.output_tokens, expected_output)
            self.assertEqual(row.coordinator_share_pct, expected_coord_share)
            self.assertEqual(row.owner_turns_mentioning_story, expected_owner_turns)
            self.assertEqual(row.wall_clock_minutes, expected_wall_clock)
            self.assertEqual(row.not_pass_verdicts, 0)
            self.assertEqual(row.verdict_events, [])
            self.assertEqual(row.missing_child_transcripts, [])
            self.assertEqual(row.malformed_lines, 0)
            self.assertEqual(row.malformed_diagnostics, [])
            self.assertNotIn("top_limiter", row.to_dict())
            actual_stats = {
                (s.agent_type, s.model, s.reasoning_effort): s
                for s in row.by_agent_model
            }
            self.assertEqual(actual_stats, expected_by_agent_model)

    def test_CollectAntigravity_SprintPilotModeWithStoryCoordinatorChild_ComputesCoordinatorShareFromStoryCoordinator(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            brain_dir = Path(tmp_dir) / "brain"
            root_id = "launcher-001"
            coord_id = "coord-002"
            worker_id = "worker-003"

            root_path = _write_jsonl(
                _child_transcript_path(brain_dir, root_id),
                [
                    _planner_response(
                        model="gemini-4-pro",
                        input_tokens=600,
                        cache_read_tokens=400,
                        output_tokens=50,
                        step_index=1,
                        tool_calls=[
                            _invoke_subagent_call(
                                type_name="story-coordinator",
                                role="Story 101 Coordinator",
                            )
                        ],
                    ),
                    _generic_subagent_result(coord_id, step_index=2),
                ],
            )
            _write_jsonl(
                _child_transcript_path(brain_dir, coord_id),
                [
                    _planner_response(
                        model="gemini-4-pro-high",
                        input_tokens=1500,
                        cache_read_tokens=1500,
                        output_tokens=120,
                        step_index=1,
                        tool_calls=[
                            _invoke_subagent_call(
                                type_name="implementer",
                                role="Feature Implementer",
                            )
                        ],
                    ),
                    _generic_subagent_result(worker_id, step_index=2),
                ],
            )
            _write_jsonl(
                _child_transcript_path(brain_dir, worker_id),
                [
                    _planner_response(
                        model="gemini-4-flash",
                        input_tokens=3000,
                        cache_read_tokens=3000,
                        output_tokens=200,
                        step_index=1,
                        content="STATUS: DONE",
                    ),
                ],
            )

            expected_mode = "running-a-sprint"
            expected_total_input = 10000
            expected_coord_share = 30.0
            expected_dispatches = 2

            # Act
            rows = collect_antigravity(root_path, brain_dir, story_id="101")

            # Assert
            self.assertEqual(len(rows), 1)
            row = rows[0]
            self.assertEqual(row.mode, expected_mode)
            self.assertEqual(row.total_input_tokens, expected_total_input)
            self.assertEqual(row.coordinator_share_pct, expected_coord_share)
            self.assertEqual(row.child_dispatches, expected_dispatches)


class TestAntigravitySlicingAndStoryId(unittest.TestCase):
    """Tests for step slicing, default story_id resolution, and owner turn filtering."""

    def test_CollectAntigravity_StepRangeSlicing_ExcludesOutOfRangeAndMissingStepIndexAllowsImmediateGeneric(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            brain_dir = Path(tmp_dir) / "brain"
            root_id = "root-slice"
            early_child_id = "early-child"
            in_slice_child_id = "in-slice-child"

            root_path = _write_jsonl(
                _child_transcript_path(brain_dir, root_id),
                [
                    _user_input(
                        "Earlier unrelated task",
                        step_index=4,
                        source="USER_EXPLICIT",
                    ),
                    _planner_response(
                        model="gemini-4-pro",
                        input_tokens=9000,
                        cache_read_tokens=0,
                        output_tokens=90,
                        step_index=5,
                        tool_calls=[
                            _invoke_subagent_call(
                                type_name="research",
                                role="Out of range early child",
                            )
                        ],
                    ),
                    _generic_subagent_result(early_child_id, step_index=6),
                    _planner_response(
                        model="gemini-4-pro",
                        input_tokens=8000,
                        cache_read_tokens=0,
                        output_tokens=80,
                        step_index=None,
                    ),
                    _user_input(
                        "Unstepped user turn",
                        step_index=None,
                        source="USER_EXPLICIT",
                    ),
                    _user_input(
                        "Start slice work",
                        step_index=10,
                        source="USER_EXPLICIT",
                    ),
                    _planner_response(
                        model="gemini-4-pro",
                        input_tokens=300,
                        cache_read_tokens=200,
                        output_tokens=30,
                        step_index=11,
                        tool_calls=[
                            _invoke_subagent_call(
                                type_name="implementer",
                                role="In-slice implementer",
                            )
                        ],
                    ),
                    _generic_subagent_result(in_slice_child_id, step_index=12),
                    _planner_response(
                        model="gemini-4-pro",
                        input_tokens=7000,
                        cache_read_tokens=0,
                        output_tokens=70,
                        step_index=12,
                    ),
                ],
            )
            _write_jsonl(
                _child_transcript_path(brain_dir, early_child_id),
                [
                    _planner_response(
                        model="gemini-4-flash",
                        input_tokens=5000,
                        cache_read_tokens=0,
                        output_tokens=50,
                        step_index=1,
                    )
                ],
            )
            _write_jsonl(
                _child_transcript_path(brain_dir, in_slice_child_id),
                [
                    _planner_response(
                        model="gemini-4-flash",
                        input_tokens=400,
                        cache_read_tokens=100,
                        output_tokens=40,
                        step_index=1,
                    )
                ],
            )

            expected_story_id = "102"
            expected_dispatches = 1
            expected_model_calls = 2
            expected_total_input = 1000
            expected_output = 70
            expected_owner_turns = 1

            # Act
            rows = collect_antigravity(
                root_path,
                brain_dir,
                story_id=expected_story_id,
                start_step=10,
                end_step=11,
            )

            # Assert
            self.assertEqual(len(rows), 1)
            row = rows[0]
            self.assertEqual(row.story_id, expected_story_id)
            self.assertEqual(row.child_dispatches, expected_dispatches)
            self.assertEqual(row.model_calls, expected_model_calls)
            self.assertEqual(row.total_input_tokens, expected_total_input)
            self.assertEqual(row.output_tokens, expected_output)
            self.assertEqual(row.owner_turns_mentioning_story, expected_owner_turns)

    def test_CollectAntigravity_EmptyStepSlice_RaisesInputError(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            brain_dir = Path(tmp_dir) / "brain"
            root_path = _write_jsonl(
                _child_transcript_path(brain_dir, "root-empty-slice"),
                [
                    _planner_response(
                        model="gemini-4-pro",
                        input_tokens=100,
                        cache_read_tokens=0,
                        output_tokens=10,
                        step_index=5,
                    )
                ],
            )

            # Act
            with self.assertRaises(InputError) as ctx:
                collect_antigravity(
                    root_path,
                    brain_dir,
                    story_id="102",
                    start_step=50,
                    end_step=60,
                )

            # Assert
            self.assertIn("slice", ctx.exception.message.lower())

    def test_CollectAntigravity_InvertedStepRange_RaisesInputError(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            brain_dir = Path(tmp_dir) / "brain"
            root_path = _write_jsonl(
                _child_transcript_path(brain_dir, "root-bad-bounds"),
                [
                    _planner_response(
                        model="gemini-4-pro",
                        input_tokens=100,
                        cache_read_tokens=0,
                        output_tokens=10,
                        step_index=10,
                    )
                ],
            )

            # Act
            with self.assertRaises(InputError) as ctx:
                collect_antigravity(
                    root_path,
                    brain_dir,
                    start_step=20,
                    end_step=10,
                )

            # Assert
            self.assertTrue(bool(ctx.exception.message))

    def test_CollectAntigravity_OmittedStoryIdUnderBrainUuidLogs_DefaultsToBrainUuidAndIncludesUnstepped(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            brain_dir = Path(tmp_dir) / "brain"
            root_uuid = "9b1abc3c-cb4b-46ed-aed4-88e9b3370715"
            root_path = _write_jsonl(
                _child_transcript_path(brain_dir, root_uuid),
                [
                    _user_input(
                        "Run full session analysis",
                        step_index=None,
                        source="USER_EXPLICIT",
                    ),
                    _planner_response(
                        model="gemini-4-pro",
                        input_tokens=250,
                        cache_read_tokens=50,
                        output_tokens=25,
                        step_index=None,
                    ),
                ],
            )
            expected_story_id = root_uuid
            expected_total_input = 300
            expected_owner_turns = 1

            # Act
            rows = collect_antigravity(root_path, brain_dir)

            # Assert
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0].story_id, expected_story_id)
            self.assertEqual(rows[0].total_input_tokens, expected_total_input)
            self.assertEqual(
                rows[0].owner_turns_mentioning_story, expected_owner_turns
            )

    def test_CollectAntigravity_OmittedStoryIdOutsideBrainLayout_DefaultsToSession(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            brain_dir = Path(tmp_dir) / "brain"
            brain_dir.mkdir(parents=True, exist_ok=True)
            root_path = _write_jsonl(
                Path(tmp_dir) / "custom" / "transcript.jsonl",
                [
                    _planner_response(
                        model="gemini-4-pro",
                        input_tokens=100,
                        cache_read_tokens=0,
                        output_tokens=10,
                        step_index=1,
                    ),
                ],
            )
            expected_story_id = "session"

            # Act
            rows = collect_antigravity(root_path, brain_dir)

            # Assert
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0].story_id, expected_story_id)

    def test_CollectAntigravity_ExplicitStoryIdWithoutStepBounds_CountsOnlyExplicitTurnsMentioningStory(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            brain_dir = Path(tmp_dir) / "brain"
            root_path = _write_jsonl(
                _child_transcript_path(brain_dir, "root-full-story"),
                [
                    _user_input(
                        f"Please ship {'#'}101 today.",
                        step_index=1,
                        source="USER_EXPLICIT",
                    ),
                    _user_input(
                        "Check story 101 acceptance criteria.",
                        step_index=2,
                        source="USER_EXPLICIT",
                    ),
                    _user_input(
                        "Ignore history 101 and earlier notes.",
                        step_index=3,
                        source="USER_EXPLICIT",
                    ),
                    _user_input(
                        f"Ignore foo{'#'}101 token.",
                        step_index=4,
                        source="USER_EXPLICIT",
                    ),
                    _user_input(
                        "Check story 999 instead.",
                        step_index=5,
                        source="USER_EXPLICIT",
                    ),
                    _user_input(
                        f"System message mentioning {'#'}101",
                        step_index=6,
                        source="USER_IMPLICIT",
                    ),
                    _planner_response(
                        model="gemini-4-pro",
                        input_tokens=100,
                        cache_read_tokens=0,
                        output_tokens=10,
                        step_index=7,
                    ),
                ],
            )
            expected_owner_turns = 2

            # Act
            rows = collect_antigravity(root_path, brain_dir, story_id="101")

            # Assert
            self.assertEqual(len(rows), 1)
            self.assertEqual(
                rows[0].owner_turns_mentioning_story, expected_owner_turns
            )


class TestAntigravityVerdictsAndRework(unittest.TestCase):
    """Tests for anchored verdict gating, rework share, and zero-token guard."""

    def test_CollectAntigravity_AnchoredVerdictsAndFixImplementerRework_ExtractsEventsAndComputesShares(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            brain_dir = Path(tmp_dir) / "brain"
            root_id = "root-verdicts"
            child_specs = [
                (
                    "c-req",
                    "code-quality-reviewer",
                    "Stage 2 Reviewer",
                    "gemini-4-pro-high",
                    700,
                    300,
                    50,
                    [
                        _send_message_call(
                            recipient=root_id,
                            message="VERDICT: REQUEST CHANGES\nFix logic.",
                        )
                    ],
                    None,
                ),
                (
                    "c-blocked",
                    "implementer",
                    "Feature Implementer",
                    "gemini-4-flash-medium",
                    400,
                    100,
                    25,
                    [],
                    "STATUS: BLOCKED\nMissing fixture.",
                ),
                (
                    "c-gaps",
                    "spec-reviewer",
                    "Stage 1 Reviewer",
                    "gemini-4-pro-xhigh",
                    500,
                    0,
                    30,
                    [
                        _send_message_call(
                            recipient=root_id,
                            message="VERDICT: GAPS\nMissing test.",
                        )
                    ],
                    None,
                ),
                (
                    "c-reject",
                    "architecture-reviewer",
                    "Arch Reviewer",
                    "gemini-4-pro-low",
                    300,
                    200,
                    20,
                    [
                        _send_message_call(
                            recipient=root_id,
                            message="VERDICT: REJECT\nLayer violation.",
                        )
                    ],
                    None,
                ),
                (
                    "c-needs",
                    "test-writer",
                    "Test Writer",
                    "gemini-4-flash",
                    200,
                    300,
                    15,
                    [],
                    "STATUS: NEEDS WORK\nNeeds stronger assertion.",
                ),
                (
                    "c-pass-prose",
                    "code-quality-reviewer",
                    "Final Reviewer",
                    "gemini-4-flash",
                    500,
                    500,
                    40,
                    [
                        _send_message_call(
                            recipient=root_id,
                            message=(
                                "Prose mentions REQUEST CHANGES and BLOCKED and REJECT "
                                "only as examples.\nVERDICT: APPROVE"
                            ),
                        )
                    ],
                    "STATUS: DONE",
                ),
                (
                    "c-fix-role",
                    "implementer",
                    "Fix Implementer round 1",
                    "gemini-4-flash-high",
                    1000,
                    500,
                    60,
                    [],
                    "STATUS: DONE",
                ),
                (
                    "c-fix-type",
                    "fix-implementer",
                    "Rework worker",
                    "gemini-4-flash-high",
                    1200,
                    300,
                    80,
                    [],
                    "STATUS: DONE",
                ),
            ]

            root_records: list[dict[str, object]] = []
            step = 1
            for conv_id, type_name, role, _, _, _, _, _, _ in child_specs:
                root_records.append(
                    _planner_response(
                        model="gemini-4-pro",
                        input_tokens=200,
                        cache_read_tokens=50,
                        output_tokens=10,
                        step_index=step,
                        tool_calls=[
                            _invoke_subagent_call(type_name=type_name, role=role)
                        ],
                    )
                )
                step += 1
                root_records.append(_generic_subagent_result(conv_id, step_index=step))
                step += 1
            root_path = _write_jsonl(
                _child_transcript_path(brain_dir, root_id), root_records
            )

            for (
                conv_id,
                _,
                _,
                model,
                fresh,
                cache_read,
                out_tok,
                tool_calls,
                final_content,
            ) in child_specs:
                _write_jsonl(
                    _child_transcript_path(brain_dir, conv_id),
                    [
                        _planner_response(
                            model=model,
                            input_tokens=fresh,
                            cache_read_tokens=cache_read,
                            output_tokens=out_tok,
                            step_index=1,
                            tool_calls=tool_calls,
                            content=final_content,
                        )
                    ],
                )

            expected_verdict_counts = {kind: 1 for kind in VERDICT_KINDS}
            expected_not_pass = 5
            expected_fix_dispatches = 2
            # Total input: 8 * 250 (root) + 1000 + 500 + 500 + 500 + 500 + 1000 + 1500 + 1500 = 9000
            # Rework input: 1500 + 1500 = 3000 -> 33.3%
            expected_total_input = 9000
            expected_rework_share = 33.3
            expected_events = [
                VerdictEvent(
                    verdict="REQUEST CHANGES",
                    agent_id="c-req",
                    agent_type="code-quality-reviewer",
                    model="gemini-4-pro-high",
                    reasoning_effort="high",
                    total_input_tokens=1000,
                    output_tokens=50,
                ),
                VerdictEvent(
                    verdict="BLOCKED",
                    agent_id="c-blocked",
                    agent_type="implementer",
                    model="gemini-4-flash-medium",
                    reasoning_effort="medium",
                    total_input_tokens=500,
                    output_tokens=25,
                ),
                VerdictEvent(
                    verdict="GAPS",
                    agent_id="c-gaps",
                    agent_type="spec-reviewer",
                    model="gemini-4-pro-xhigh",
                    reasoning_effort="xhigh",
                    total_input_tokens=500,
                    output_tokens=30,
                ),
                VerdictEvent(
                    verdict="REJECT",
                    agent_id="c-reject",
                    agent_type="architecture-reviewer",
                    model="gemini-4-pro-low",
                    reasoning_effort="low",
                    total_input_tokens=500,
                    output_tokens=20,
                ),
                VerdictEvent(
                    verdict="NEEDS WORK",
                    agent_id="c-needs",
                    agent_type="test-writer",
                    model="gemini-4-flash",
                    reasoning_effort="unknown",
                    total_input_tokens=500,
                    output_tokens=15,
                ),
            ]

            # Act
            rows = collect_antigravity(root_path, brain_dir, story_id="101")

            # Assert
            self.assertEqual(len(rows), 1)
            row = rows[0]
            self.assertEqual(row.total_input_tokens, expected_total_input)
            self.assertEqual(row.not_pass_verdicts, expected_not_pass)
            self.assertEqual(row.verdict_counts, expected_verdict_counts)
            self.assertEqual(row.verdict_events, expected_events)
            self.assertEqual(row.fix_implementer_dispatches, expected_fix_dispatches)
            self.assertEqual(row.rework_token_share_pct, expected_rework_share)

    def test_CollectAntigravity_NonFixReviewerWithImplementerRoleAndApproveSendMessage_ExcludesFixAndBlocksFallthrough(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            brain_dir = Path(tmp_dir) / "brain"
            root_id = "root-nonfix"
            rev_id = "rev-approve"

            root_path = _write_jsonl(
                _child_transcript_path(brain_dir, root_id),
                [
                    _planner_response(
                        model="gemini-4-pro",
                        input_tokens=200,
                        cache_read_tokens=0,
                        output_tokens=20,
                        step_index=1,
                        tool_calls=[
                            _invoke_subagent_call(
                                type_name="code-quality-reviewer",
                                role="Fix round 1 review of implementer",
                            )
                        ],
                    ),
                    _generic_subagent_result(rev_id, step_index=2),
                ],
            )
            _write_jsonl(
                _child_transcript_path(brain_dir, rev_id),
                [
                    _planner_response(
                        model="gemini-4-flash",
                        input_tokens=500,
                        cache_read_tokens=0,
                        output_tokens=30,
                        step_index=1,
                        tool_calls=[
                            _send_message_call(
                                recipient=root_id,
                                message="VERDICT: APPROVE",
                            )
                        ],
                        content="STATUS: BLOCKED\nShould not fall through after send_message VERDICT: APPROVE",
                    )
                ],
            )

            # Act
            rows = collect_antigravity(root_path, brain_dir, story_id="101")

            # Assert
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0].fix_implementer_dispatches, 0)
            self.assertEqual(rows[0].rework_token_share_pct, 0.0)
            self.assertEqual(rows[0].not_pass_verdicts, 0)
            self.assertEqual(rows[0].verdict_events, [])

    def test_CollectAntigravity_ZeroInputTokens_GuardsPercentageDivisionsWithZero(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            brain_dir = Path(tmp_dir) / "brain"
            root_path = _write_jsonl(
                _child_transcript_path(brain_dir, "root-zero"),
                [
                    _planner_response(
                        model="gemini-4-flash",
                        input_tokens=0,
                        cache_read_tokens=0,
                        output_tokens=0,
                        step_index=1,
                    )
                ],
            )
            expected_pct = 0.0

            # Act
            rows = collect_antigravity(root_path, brain_dir)

            # Assert
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0].total_input_tokens, 0)
            self.assertEqual(rows[0].coordinator_share_pct, expected_pct)
            self.assertEqual(rows[0].rework_token_share_pct, expected_pct)


class TestAntigravityCyclesAndMissingChildren(unittest.TestCase):
    """Tests for visited-set cycle guard, MAX_HOPS depth cap, and missing children."""

    def test_CollectAntigravity_CyclicChildReferences_TerminatesWithoutDoubleCounting(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            brain_dir = Path(tmp_dir) / "brain"
            root_id = "root-cycle"
            child_a = "cycle-a"
            child_b = "cycle-b"

            root_path = _write_jsonl(
                _child_transcript_path(brain_dir, root_id),
                [
                    _planner_response(
                        model="gemini-4-pro",
                        input_tokens=100,
                        cache_read_tokens=0,
                        output_tokens=10,
                        step_index=1,
                        tool_calls=[
                            _invoke_subagent_call(type_name="research", role="Child A")
                        ],
                    ),
                    _generic_subagent_result(child_a, step_index=2),
                ],
            )
            _write_jsonl(
                _child_transcript_path(brain_dir, child_a),
                [
                    _planner_response(
                        model="gemini-4-flash",
                        input_tokens=200,
                        cache_read_tokens=50,
                        output_tokens=20,
                        step_index=1,
                        tool_calls=[
                            _invoke_subagent_call(type_name="research", role="Child B")
                        ],
                    ),
                    _generic_subagent_result(child_b, step_index=2),
                ],
            )
            _write_jsonl(
                _child_transcript_path(brain_dir, child_b),
                [
                    _planner_response(
                        model="gemini-4-flash",
                        input_tokens=300,
                        cache_read_tokens=100,
                        output_tokens=30,
                        step_index=1,
                        tool_calls=[
                            _invoke_subagent_call(
                                type_name="research", role="Back to Child A"
                            )
                        ],
                    ),
                    _generic_subagent_result(child_a, step_index=2),
                ],
            )

            expected_fresh = 600
            expected_cache_read = 150
            expected_total_input = 750
            expected_output = 60
            expected_model_calls = 3

            # Act
            rows = collect_antigravity(root_path, brain_dir, story_id="101")

            # Assert
            self.assertEqual(len(rows), 1)
            row = rows[0]
            self.assertEqual(row.fresh_input_tokens, expected_fresh)
            self.assertEqual(row.cache_read_tokens, expected_cache_read)
            self.assertEqual(row.total_input_tokens, expected_total_input)
            self.assertEqual(row.output_tokens, expected_output)
            self.assertEqual(row.model_calls, expected_model_calls)

    def test_CollectAntigravity_DepthExceedingMaxHops_StopsAtMaxHopsWithoutCrash(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            brain_dir = Path(tmp_dir) / "brain"
            chain_ids = [f"hop-{idx}" for idx in range(MAX_HOPS + 3)]
            root_path = _child_transcript_path(brain_dir, chain_ids[0])

            for idx, conv_id in enumerate(chain_ids):
                tokens = 100 if idx <= MAX_HOPS else 50000
                records: list[dict[str, object]] = []
                tool_calls: list[dict[str, object]] = []
                if idx + 1 < len(chain_ids):
                    tool_calls = [
                        _invoke_subagent_call(
                            type_name="research",
                            role=f"Hop {idx + 1}",
                        )
                    ]
                content = "STATUS: BLOCKED" if idx > MAX_HOPS else None
                records.append(
                    _planner_response(
                        model="gemini-4-flash",
                        input_tokens=tokens,
                        cache_read_tokens=0,
                        output_tokens=10,
                        step_index=1,
                        tool_calls=tool_calls,
                        content=content,
                    )
                )
                if idx + 1 < len(chain_ids):
                    records.append(
                        _generic_subagent_result(chain_ids[idx + 1], step_index=2)
                    )
                _write_jsonl(_child_transcript_path(brain_dir, conv_id), records)

            expected_tokens = (MAX_HOPS + 1) * 100

            # Act
            rows = collect_antigravity(root_path, brain_dir, story_id="101")

            # Assert
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0].total_input_tokens, expected_tokens)
            self.assertEqual(rows[0].not_pass_verdicts, 0)

    def test_CollectAntigravity_MissingChildTranscriptAndUnpairedInvoke_DegradesGracefullyWithWarnings(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            brain_dir = Path(tmp_dir) / "brain"
            missing_uuid = "missing-child-uuid-404"
            root_path = _write_jsonl(
                _child_transcript_path(brain_dir, "root-missing-child"),
                [
                    _planner_response(
                        model="gemini-4-pro",
                        input_tokens=300,
                        cache_read_tokens=100,
                        output_tokens=20,
                        step_index=3,
                        tool_calls=[
                            _invoke_subagent_call(
                                type_name="implementer",
                                role="Missing Child",
                            )
                        ],
                    ),
                    _generic_subagent_result(missing_uuid, step_index=4),
                    _planner_response(
                        model="gemini-4-pro",
                        input_tokens=100,
                        cache_read_tokens=0,
                        output_tokens=10,
                        step_index=7,
                        tool_calls=[
                            _invoke_subagent_call(
                                type_name="research",
                                role="Unpaired Child",
                            )
                        ],
                    ),
                ],
            )
            warnings: list[str] = []
            expected_dispatches = 2
            expected_missing = [missing_uuid, "unpaired:7"]
            expected_total_input = 500
            expected_output = 30

            # Act
            rows = collect_antigravity(
                root_path,
                brain_dir,
                story_id="101",
                warnings=warnings,
            )

            # Assert
            self.assertEqual(len(rows), 1)
            row = rows[0]
            self.assertEqual(row.child_dispatches, expected_dispatches)
            self.assertEqual(row.missing_child_transcripts, expected_missing)
            self.assertEqual(row.total_input_tokens, expected_total_input)
            self.assertEqual(row.output_tokens, expected_output)
            combined_warnings = "\n".join(warnings)
            self.assertTrue(combined_warnings.isascii())
            self.assertIn(missing_uuid, combined_warnings)
            self.assertIn("unpaired:7", combined_warnings)

    def test_CollectAntigravity_PathTraversalConvId_RejectsWithoutOpeningOutsideFile(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            base = Path(tmp_dir)
            brain_dir = base / "brain"
            outside_tx = _child_transcript_path(base, "outside")
            _write_jsonl(
                outside_tx,
                [
                    _planner_response(
                        model="gemini-4-pro",
                        input_tokens=99999,
                        cache_read_tokens=0,
                        output_tokens=999,
                        step_index=1,
                    )
                ],
            )
            root_path = _write_jsonl(
                _child_transcript_path(brain_dir, "root-traversal"),
                [
                    _planner_response(
                        model="gemini-4-pro",
                        input_tokens=150,
                        cache_read_tokens=50,
                        output_tokens=20,
                        step_index=1,
                        tool_calls=[
                            _invoke_subagent_call(
                                type_name="research",
                                role="Traversal attempt",
                            )
                        ],
                    ),
                    _generic_subagent_result("../outside", step_index=2),
                ],
            )
            warnings: list[str] = []

            # Act
            rows = collect_antigravity(
                root_path,
                brain_dir,
                story_id="101",
                warnings=warnings,
            )

            # Assert
            self.assertEqual(len(rows), 1)
            row = rows[0]
            self.assertEqual(row.total_input_tokens, 200)
            self.assertEqual(row.missing_child_transcripts, ["../outside"])
            self.assertEqual(len(warnings), 1)
            self.assertIn("../outside", warnings[0])

    def test_CollectAntigravity_InvalidBoolOrNegativeTokenFields_RaisesInputError(
        self,
    ) -> None:
        # Arrange
        bad_records = [
            {
                "source": "MODEL",
                "type": "PLANNER_RESPONSE",
                "status": "DONE",
                "model": "gemini-4-pro",
                "input_tokens": True,
                "cache_read_tokens": 0,
                "output_tokens": 10,
                "step_index": 1,
            },
            {
                "source": "MODEL",
                "type": "PLANNER_RESPONSE",
                "status": "DONE",
                "model": "gemini-4-pro",
                "input_tokens": 10,
                "cache_read_tokens": "bad",
                "output_tokens": 10,
                "step_index": 1,
            },
            {
                "source": "MODEL",
                "type": "PLANNER_RESPONSE",
                "status": "DONE",
                "model": "gemini-4-pro",
                "input_tokens": 10,
                "cache_read_tokens": 0,
                "output_tokens": -1,
                "step_index": 1,
            },
        ]
        for idx, bad_rec in enumerate(bad_records):
            with tempfile.TemporaryDirectory() as tmp_dir:
                brain_dir = Path(tmp_dir) / "brain"
                root_path = _write_jsonl(
                    _child_transcript_path(brain_dir, f"root-bad-tok-{idx}"),
                    [bad_rec],
                )

                # Act & Assert
                with self.assertRaises(InputError) as ctx:
                    collect_antigravity(root_path, brain_dir)
                self.assertTrue(ctx.exception.message.isascii())
                self.assertIn(str(root_path), ctx.exception.message)


class TestAntigravityErrorsAndRecovery(unittest.TestCase):
    """Tests for strict InputError behavior and --recover diagnostic rollup."""

    def test_CollectAntigravity_MissingTranscriptOrBrainDir_RaisesInputError(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            brain_dir = tmp_path / "brain"
            brain_dir.mkdir(parents=True, exist_ok=True)
            valid_transcript = _write_jsonl(
                _child_transcript_path(brain_dir, "root-valid"),
                [
                    _planner_response(
                        model="gemini-4-pro",
                        input_tokens=10,
                        cache_read_tokens=0,
                        output_tokens=5,
                        step_index=1,
                    )
                ],
            )
            missing_transcript = tmp_path / "does_not_exist.jsonl"
            missing_brain_dir = tmp_path / "missing_brain"
            file_as_brain_dir = tmp_path / "not_a_dir.txt"
            file_as_brain_dir.write_text("file", encoding="utf-8")

            # Act & Assert
            with self.assertRaises(InputError):
                collect_antigravity(missing_transcript, brain_dir)
            with self.assertRaises(InputError):
                collect_antigravity(brain_dir, brain_dir)
            with self.assertRaises(InputError):
                collect_antigravity(valid_transcript, missing_brain_dir)
            with self.assertRaises(InputError):
                collect_antigravity(valid_transcript, file_as_brain_dir)

    def test_CollectAntigravity_MalformedRootOrChildStrict_RaisesInputError(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            brain_dir = Path(tmp_dir) / "brain"
            bad_root = _write_jsonl(
                _child_transcript_path(brain_dir, "bad-root"),
                [
                    _planner_response(
                        model="gemini-4-pro",
                        input_tokens=10,
                        cache_read_tokens=0,
                        output_tokens=5,
                        step_index=1,
                    ),
                    '{"truncated": ',
                ],
            )

            bad_child_id = "bad-child"
            good_root = _write_jsonl(
                _child_transcript_path(brain_dir, "good-root"),
                [
                    _planner_response(
                        model="gemini-4-pro",
                        input_tokens=100,
                        cache_read_tokens=0,
                        output_tokens=10,
                        step_index=1,
                        tool_calls=[
                            _invoke_subagent_call(
                                type_name="research", role="Bad Child"
                            )
                        ],
                    ),
                    _generic_subagent_result(bad_child_id, step_index=2),
                ],
            )
            _write_jsonl(
                _child_transcript_path(brain_dir, bad_child_id),
                [
                    _planner_response(
                        model="gemini-4-flash",
                        input_tokens=50,
                        cache_read_tokens=0,
                        output_tokens=5,
                        step_index=1,
                    ),
                    "{not valid json",
                ],
            )

            # Act & Assert
            with self.assertRaises(InputError):
                collect_antigravity(bad_root, brain_dir, recover=False)
            with self.assertRaises(InputError):
                collect_antigravity(good_root, brain_dir, recover=False)

    def test_CollectAntigravity_MalformedRootAndChildRecover_RollsUpDiagnosticsWithoutMutatingFiles(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            brain_dir = Path(tmp_dir) / "brain"
            child_id = "child-recover"
            root_path = _write_jsonl(
                _child_transcript_path(brain_dir, "root-recover"),
                [
                    _planner_response(
                        model="gemini-4-pro",
                        input_tokens=150,
                        cache_read_tokens=50,
                        output_tokens=15,
                        step_index=1,
                        tool_calls=[
                            _invoke_subagent_call(
                                type_name="implementer",
                                role="Recover Child",
                            )
                        ],
                    ),
                    "{bad root json",
                    _generic_subagent_result(child_id, step_index=2),
                ],
            )
            child_path = _write_jsonl(
                _child_transcript_path(brain_dir, child_id),
                [
                    _planner_response(
                        model="gemini-4-flash",
                        input_tokens=200,
                        cache_read_tokens=100,
                        output_tokens=25,
                        step_index=1,
                    ),
                    '{"eof_cut": ',
                ],
            )
            root_before_bytes = root_path.read_bytes()
            child_before_bytes = child_path.read_bytes()
            root_before_mtime = root_path.stat().st_mtime_ns
            child_before_mtime = child_path.stat().st_mtime_ns

            expected_malformed_lines = 2
            expected_total_input = 500
            expected_output = 40
            expected_diag_pairs = {
                (str(root_path), 2, "syntax_error"),
                (str(child_path), 2, "eof_truncation"),
            }

            # Act
            rows = collect_antigravity(root_path, brain_dir, recover=True)

            # Assert
            self.assertEqual(len(rows), 1)
            row = rows[0]
            self.assertEqual(row.total_input_tokens, expected_total_input)
            self.assertEqual(row.output_tokens, expected_output)
            self.assertEqual(row.malformed_lines, expected_malformed_lines)
            self.assertEqual(len(row.malformed_diagnostics), expected_malformed_lines)
            self.assertTrue(
                all(
                    isinstance(diag, MalformedDiagnostic)
                    for diag in row.malformed_diagnostics
                )
            )
            actual_diag_pairs = {
                (diag.path, diag.line, diag.kind) for diag in row.malformed_diagnostics
            }
            self.assertEqual(actual_diag_pairs, expected_diag_pairs)
            self.assertEqual(root_path.read_bytes(), root_before_bytes)
            self.assertEqual(child_path.read_bytes(), child_before_bytes)
            self.assertEqual(root_path.stat().st_mtime_ns, root_before_mtime)
            self.assertEqual(child_path.stat().st_mtime_ns, child_before_mtime)


if __name__ == "__main__":
    unittest.main()
