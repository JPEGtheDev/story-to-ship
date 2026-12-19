"""Unit tests for tools.story_cost.claude_adapter."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.story_cost.claude_adapter import MAX_HOPS, collect_claude  # noqa: E402
from tools.story_cost.jsonl_io import InputError  # noqa: E402


def _write_meta(
    directory: Path,
    agent_id: str,
    agent_type: str,
    *,
    description: str = "",
    parent_agent_id: str | None = None,
) -> Path:
    """Write an agent-<id>.meta.json file."""
    payload: dict[str, object] = {
        "agentType": agent_type,
        "description": description,
    }
    if parent_agent_id is not None:
        payload["parentAgentId"] = parent_agent_id
    path = directory / f"agent-{agent_id}.meta.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _write_jsonl(path: Path, lines: list[dict[str, object] | str]) -> Path:
    """Write dict records or raw string lines to a JSONL file."""
    rendered = [
        json.dumps(item) if isinstance(item, dict) else item for item in lines
    ]
    path.write_text("\n".join(rendered) + "\n", encoding="utf-8")
    return path


def _user_record(
    content: object,
    *,
    timestamp: str | None = None,
    uuid: str | None = None,
    is_sidechain: bool = False,
    is_meta: bool = False,
    is_compact_summary: bool = False,
    origin: dict[str, object] | None = None,
) -> dict[str, object]:
    """Build a synthetic Claude user transcript record."""
    record: dict[str, object] = {
        "type": "user",
        "message": {"role": "user", "content": content},
    }
    if timestamp is not None:
        record["timestamp"] = timestamp
    if uuid is not None:
        record["uuid"] = uuid
    if is_sidechain:
        record["isSidechain"] = True
    if is_meta:
        record["isMeta"] = True
    if is_compact_summary:
        record["isCompactSummary"] = True
    if origin is not None:
        record["origin"] = origin
    return record


def _assistant_record(
    message_id: str,
    model: str,
    *,
    usage: dict[str, int] | None = None,
    content: list[dict[str, object]] | None = None,
    timestamp: str | None = None,
) -> dict[str, object]:
    """Build a synthetic Claude assistant transcript record."""
    message: dict[str, object] = {
        "id": message_id,
        "model": model,
        "content": content if content is not None else [{"type": "text", "text": "ok"}],
    }
    if usage is not None:
        message["usage"] = usage
    record: dict[str, object] = {
        "type": "assistant",
        "message": message,
    }
    if timestamp is not None:
        record["timestamp"] = timestamp
    return record


class TestClaudeAdapterAggregation(unittest.TestCase):
    """Tests for multi-runner aggregation, deduplication, and breakdowns."""

    def test_CollectClaude_MultiRunnerSameStory_AggregatesIntoOneStoryMetrics(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            session_dir = Path(tmp_dir) / "session-42"
            subagents = session_dir / "subagents"
            subagents.mkdir(parents=True)

            _write_meta(subagents, "a1", "story-coordinator", description="Discovery")
            _write_jsonl(
                subagents / "agent-a1.jsonl",
                [
                    _user_record(
                        "Run discovery for STORY_NUMBER = 42",
                        timestamp="2026-06-01T10:00:00Z",
                    ),
                    _assistant_record(
                        "m_a1",
                        "claude-sonnet-4-6",
                        usage={
                            "input_tokens": 1000,
                            "cache_creation_input_tokens": 200,
                            "cache_read_input_tokens": 3000,
                            "output_tokens": 400,
                        },
                        timestamp="2026-06-01T10:05:00Z",
                    ),
                ],
            )

            _write_meta(
                subagents,
                "a2",
                "story-coordinator",
                description=f"Post-Discovery sprint for {'#'}42",
            )
            _write_jsonl(
                subagents / "agent-a2.jsonl",
                [
                    _user_record("Continue sprint execution"),
                    _assistant_record(
                        "m_a2",
                        "claude-sonnet-4-6",
                        usage={
                            "input_tokens": 800,
                            "cache_creation_input_tokens": 100,
                            "cache_read_input_tokens": 2100,
                            "output_tokens": 300,
                        },
                        timestamp="2026-06-01T10:15:00Z",
                    ),
                ],
            )

            _write_meta(
                subagents,
                "b1",
                "implementer",
                description="Implement todo 1",
                parent_agent_id="a1",
            )
            _write_jsonl(
                subagents / "agent-b1.jsonl",
                [
                    _assistant_record(
                        "m_b1",
                        "claude-sonnet-4-6-medium",
                        usage={
                            "input_tokens": 2000,
                            "cache_creation_input_tokens": 500,
                            "cache_read_input_tokens": 4000,
                            "output_tokens": 600,
                        },
                        timestamp="2026-06-01T10:03:00Z",
                    ),
                ],
            )

            _write_meta(
                subagents,
                "b2",
                "spec-compliance-reviewer",
                description="Review todo 1",
                parent_agent_id="a2",
            )
            _write_jsonl(
                subagents / "agent-b2.jsonl",
                [
                    _assistant_record(
                        "m_b2",
                        "claude-haiku-4-5-low",
                        usage={
                            "input_tokens": 1200,
                            "cache_creation_input_tokens": 0,
                            "cache_read_input_tokens": 1800,
                            "output_tokens": 200,
                        },
                        content=[{"type": "text", "text": "VERDICT: PASS"}],
                        timestamp="2026-06-01T10:10:00Z",
                    ),
                ],
            )

            _write_meta(
                subagents,
                "b3",
                "researcher",
                description="Check API contract",
                parent_agent_id="b1",
            )
            _write_jsonl(
                subagents / "agent-b3.jsonl",
                [
                    _assistant_record(
                        "m_b3",
                        "claude-haiku-4-5-low",
                        usage={
                            "input_tokens": 500,
                            "cache_creation_input_tokens": 100,
                            "cache_read_input_tokens": 700,
                            "output_tokens": 100,
                        },
                        timestamp="2026-06-01T10:12:00Z",
                    ),
                ],
            )

            expected_story_id = "42"
            expected_harness = "claude-code"
            expected_mode = "running-a-sprint"
            expected_runners = 2
            expected_runner_ids = ["a1:story-coordinator", "a2:story-coordinator"]
            expected_child_dispatches = 3
            expected_fresh = 5500
            expected_cache_write = 900
            expected_cache_read = 11600
            expected_total_input = 18000
            expected_output = 1600
            expected_coord_share = 40.0
            expected_wall_clock = 15.0

            # Act
            rows = collect_claude(session_dir)

            # Assert
            self.assertEqual(len(rows), 1)
            row = rows[0]
            self.assertEqual(row.story_id, expected_story_id)
            self.assertEqual(row.harness, expected_harness)
            self.assertEqual(row.mode, expected_mode)
            self.assertEqual(row.runners, expected_runners)
            self.assertEqual(row.runner_ids, expected_runner_ids)
            self.assertEqual(row.child_dispatches, expected_child_dispatches)
            self.assertEqual(row.fresh_input_tokens, expected_fresh)
            self.assertEqual(row.cache_write_tokens, expected_cache_write)
            self.assertEqual(row.cache_read_tokens, expected_cache_read)
            self.assertEqual(row.total_input_tokens, expected_total_input)
            self.assertEqual(row.output_tokens, expected_output)
            self.assertEqual(row.coordinator_share_pct, expected_coord_share)
            self.assertEqual(row.wall_clock_minutes, expected_wall_clock)

    def test_CollectClaude_StoryDescriptionFallbackWithoutHash_GroupsIntoStory(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            session_dir = Path(tmp_dir) / "direct-session"
            session_dir.mkdir()

            _write_meta(
                session_dir,
                "c1",
                "story-coordinator",
                description="Sprint coordinator for story 42",
            )
            _write_jsonl(
                session_dir / "agent-c1.jsonl",
                [
                    _user_record("Begin coordination without marker"),
                    _assistant_record(
                        "m_c1",
                        "claude-sonnet-4-6",
                        usage={
                            "input_tokens": 100,
                            "cache_creation_input_tokens": 0,
                            "cache_read_input_tokens": 0,
                            "output_tokens": 20,
                        },
                    ),
                ],
            )
            expected_story_id = "42"
            expected_runner_ids = ["c1:story-coordinator"]

            # Act
            rows = collect_claude(session_dir)

            # Assert
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0].story_id, expected_story_id)
            self.assertEqual(rows[0].runner_ids, expected_runner_ids)

    def test_CollectClaude_RunnerIdStoryFallbackAndNumericSorting_SortsNineBeforeTen(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            session_dir = Path(tmp_dir) / "session-sort"
            session_dir.mkdir()

            specs = [
                ("r10", "STORY_NUMBER = 10", "Story 10"),
                ("r9", "STORY_NUMBER = 9", "Story 9"),
                ("r_fallback", "No marker here", "General sprint work"),
            ]
            for agent_id, text, desc in specs:
                _write_meta(
                    session_dir,
                    agent_id,
                    "story-coordinator",
                    description=desc,
                )
                _write_jsonl(
                    session_dir / f"agent-{agent_id}.jsonl",
                    [_user_record(text)],
                )

            expected_order = ["9", "10", "r_fallback"]

            # Act
            rows = collect_claude(session_dir)

            # Assert
            self.assertEqual([row.story_id for row in rows], expected_order)

    def test_CollectClaude_SyntheticAndMessageIdDedup_DeduplicatesUsageCallsAndThinking(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            session_dir = Path(tmp_dir) / "session-dedup"
            subagents = session_dir / "subagents"
            subagents.mkdir(parents=True)

            _write_meta(subagents, "a1", "story-coordinator")
            _write_jsonl(
                subagents / "agent-a1.jsonl",
                [
                    _user_record("STORY_NUMBER = 42"),
                    _assistant_record(
                        "m_coord",
                        "claude-sonnet-4-6",
                        usage={
                            "input_tokens": 100,
                            "cache_creation_input_tokens": 0,
                            "cache_read_input_tokens": 0,
                            "output_tokens": 10,
                        },
                    ),
                ],
            )

            _write_meta(
                subagents,
                "c1",
                "implementer",
                description="Implement todo 1",
                parent_agent_id="a1",
            )
            _write_jsonl(
                subagents / "agent-c1.jsonl",
                [
                    _assistant_record(
                        "m_syn",
                        "<synthetic>",
                        usage={
                            "input_tokens": 99999,
                            "cache_creation_input_tokens": 99999,
                            "cache_read_input_tokens": 99999,
                            "output_tokens": 9999,
                        },
                        content=[{"type": "thinking", "thinking": "ignored synthetic"}],
                    ),
                    _assistant_record(
                        "m_1",
                        "claude-opus-4-6-high",
                        usage={
                            "input_tokens": 100,
                            "cache_creation_input_tokens": 10,
                            "cache_read_input_tokens": 200,
                            "output_tokens": 5,
                        },
                        content=[{"type": "thinking", "thinking": "plan A"}],
                    ),
                    _assistant_record(
                        "m_1",
                        "claude-opus-4-6-high",
                        usage={
                            "input_tokens": 150,
                            "cache_creation_input_tokens": 20,
                            "cache_read_input_tokens": 300,
                            "output_tokens": 50,
                        },
                        content=[
                            {"type": "thinking", "thinking": "plan A"},
                            {"type": "thinking", "thinking": "plan B"},
                        ],
                    ),
                    _assistant_record(
                        "m_2",
                        "claude-opus-4-6-high",
                        usage={
                            "input_tokens": 50,
                            "cache_creation_input_tokens": 0,
                            "cache_read_input_tokens": 100,
                            "output_tokens": 25,
                        },
                        content=[
                            {"type": "thinking", "thinking": "plan A"},
                            {"type": "text", "text": "STATUS: DONE"},
                        ],
                    ),
                ],
            )

            expected_model_calls = 3
            expected_fresh = 300
            expected_cache_write = 20
            expected_cache_read = 400
            expected_total_input = 720
            expected_output = 85
            expected_c1_thinking_calls = 3

            # Act
            rows = collect_claude(session_dir)

            # Assert
            self.assertEqual(len(rows), 1)
            row = rows[0]
            self.assertEqual(row.model_calls, expected_model_calls)
            self.assertEqual(row.fresh_input_tokens, expected_fresh)
            self.assertEqual(row.cache_write_tokens, expected_cache_write)
            self.assertEqual(row.cache_read_tokens, expected_cache_read)
            self.assertEqual(row.total_input_tokens, expected_total_input)
            self.assertEqual(row.output_tokens, expected_output)
            impl_stats = [
                item for item in row.by_agent_model if item.agent_type == "implementer"
            ]
            self.assertEqual(len(impl_stats), 1)
            self.assertEqual(impl_stats[0].model_calls, 2)
            self.assertEqual(impl_stats[0].thinking_calls, expected_c1_thinking_calls)

    def test_CollectClaude_ByAgentModelBreakdown_GroupsAndSortsDeterministically(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            session_dir = Path(tmp_dir) / "session-breakdown"
            subagents = session_dir / "subagents"
            subagents.mkdir(parents=True)

            _write_meta(subagents, "a1", "story-coordinator")
            _write_jsonl(
                subagents / "agent-a1.jsonl",
                [
                    _user_record("STORY_NUMBER = 42"),
                    _assistant_record(
                        "m_a1",
                        "claude-sonnet-4-6",
                        usage={
                            "input_tokens": 500,
                            "cache_creation_input_tokens": 50,
                            "cache_read_input_tokens": 1000,
                            "output_tokens": 80,
                        },
                    ),
                ],
            )

            _write_meta(
                subagents,
                "i1",
                "implementer",
                description="Implement todo 1",
                parent_agent_id="a1",
            )
            _write_jsonl(
                subagents / "agent-i1.jsonl",
                [
                    _assistant_record(
                        "m_i1_1",
                        "claude-sonnet-4-6-medium",
                        usage={
                            "input_tokens": 300,
                            "cache_creation_input_tokens": 10,
                            "cache_read_input_tokens": 400,
                            "output_tokens": 40,
                        },
                        content=[{"type": "thinking", "thinking": "step 1"}],
                    ),
                    _assistant_record(
                        "m_i1_2",
                        "claude-sonnet-4-6-medium",
                        usage={
                            "input_tokens": 200,
                            "cache_creation_input_tokens": 0,
                            "cache_read_input_tokens": 100,
                            "output_tokens": 20,
                        },
                    ),
                ],
            )

            _write_meta(
                subagents,
                "i2",
                "implementer",
                description="Implement todo 2",
                parent_agent_id="a1",
            )
            _write_jsonl(
                subagents / "agent-i2.jsonl",
                [
                    _assistant_record(
                        "m_i2_1",
                        "claude-sonnet-4-6-medium",
                        usage={
                            "input_tokens": 400,
                            "cache_creation_input_tokens": 20,
                            "cache_read_input_tokens": 500,
                            "output_tokens": 60,
                        },
                        content=[
                            {"type": "thinking", "thinking": "step a"},
                            {"type": "thinking", "thinking": "step b"},
                        ],
                    ),
                ],
            )

            _write_meta(
                subagents,
                "r1",
                "code-quality-reviewer",
                description="Review todo 1",
                parent_agent_id="a1",
            )
            _write_jsonl(
                subagents / "agent-r1.jsonl",
                [
                    _assistant_record(
                        "m_r1",
                        "claude-opus-4-6-high",
                        usage={
                            "input_tokens": 700,
                            "cache_creation_input_tokens": 30,
                            "cache_read_input_tokens": 900,
                            "output_tokens": 90,
                        },
                        content=[{"type": "thinking", "thinking": "review"}],
                    ),
                ],
            )

            expected_keys = [
                ("code-quality-reviewer", "claude-opus-4-6-high", "high"),
                ("implementer", "claude-sonnet-4-6-medium", "medium"),
                ("story-coordinator", "claude-sonnet-4-6", "unknown"),
            ]

            # Act
            rows = collect_claude(session_dir)

            # Assert
            self.assertEqual(len(rows), 1)
            breakdown = rows[0].by_agent_model
            self.assertEqual(
                [(b.agent_type, b.model, b.reasoning_effort) for b in breakdown],
                expected_keys,
            )
            impl = breakdown[1]
            self.assertEqual(impl.dispatches, 2)
            self.assertEqual(impl.model_calls, 3)
            self.assertEqual(impl.fresh_input_tokens, 900)
            self.assertEqual(impl.cache_write_tokens, 30)
            self.assertEqual(impl.cache_read_tokens, 1000)
            self.assertEqual(impl.total_input_tokens, 1930)
            self.assertEqual(impl.output_tokens, 120)
            self.assertEqual(impl.thinking_calls, 3)


class TestClaudeAdapterVerdictsAndRework(unittest.TestCase):
    """Tests for anchored verdicts, rework detection, and launcher turns."""

    def test_CollectClaude_AnchoredVerdictsAndHandbacks_CountsNonPassAndIgnoresProse(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            session_dir = Path(tmp_dir) / "session-verdicts"
            subagents = session_dir / "subagents"
            subagents.mkdir(parents=True)

            _write_meta(subagents, "a1", "story-coordinator")
            _write_jsonl(
                subagents / "agent-a1.jsonl",
                [
                    _user_record("STORY_NUMBER = 42"),
                    _assistant_record(
                        "m_a1",
                        "claude-sonnet-4-6",
                        usage={
                            "input_tokens": 1000,
                            "cache_creation_input_tokens": 0,
                            "cache_read_input_tokens": 0,
                            "output_tokens": 100,
                        },
                    ),
                ],
            )

            _write_meta(
                subagents, "r1", "code-quality-reviewer", parent_agent_id="a1"
            )
            _write_jsonl(
                subagents / "agent-r1.jsonl",
                [
                    _assistant_record(
                        "m_r1",
                        "claude-opus-4-6-high",
                        usage={
                            "input_tokens": 4000,
                            "cache_creation_input_tokens": 0,
                            "cache_read_input_tokens": 0,
                            "output_tokens": 300,
                        },
                        content=[
                            {
                                "type": "tool_use",
                                "name": "SubagentHandback",
                                "input": {
                                    "message": "Review notes\nVERDICT: REQUEST CHANGES\nFix X"
                                },
                            }
                        ],
                    ),
                ],
            )

            _write_meta(
                subagents, "r2", "spec-compliance-reviewer", parent_agent_id="a1"
            )
            _write_jsonl(
                subagents / "agent-r2.jsonl",
                [
                    _assistant_record(
                        "m_r2",
                        "claude-sonnet-4-6-medium",
                        usage={
                            "input_tokens": 2000,
                            "cache_creation_input_tokens": 0,
                            "cache_read_input_tokens": 0,
                            "output_tokens": 150,
                        },
                        content=[{"type": "text", "text": "Findings\nVERDICT: GAPS\nMissing test"}],
                    ),
                ],
            )

            _write_meta(subagents, "r3", "skeptic", parent_agent_id="a1")
            _write_jsonl(
                subagents / "agent-r3.jsonl",
                [
                    _assistant_record(
                        "m_r3",
                        "claude-opus-4-6-xhigh",
                        usage={
                            "input_tokens": 1500,
                            "cache_creation_input_tokens": 0,
                            "cache_read_input_tokens": 0,
                            "output_tokens": 120,
                        },
                        content=[
                            {
                                "type": "tool_use",
                                "name": "SubagentHandback",
                                "input": {"message": "VERDICT: REJECT\nBroken premise"},
                            }
                        ],
                    ),
                ],
            )

            _write_meta(subagents, "r4", "skill-reviewer", parent_agent_id="a1")
            _write_jsonl(
                subagents / "agent-r4.jsonl",
                [
                    _assistant_record(
                        "m_r4",
                        "claude-sonnet-4-6-low",
                        usage={
                            "input_tokens": 1000,
                            "cache_creation_input_tokens": 0,
                            "cache_read_input_tokens": 0,
                            "output_tokens": 80,
                        },
                        content=[{"type": "text", "text": "VERDICT: NEEDS WORK"}],
                    ),
                ],
            )

            _write_meta(subagents, "i1", "implementer", parent_agent_id="a1")
            _write_jsonl(
                subagents / "agent-i1.jsonl",
                [
                    _assistant_record(
                        "m_i1",
                        "claude-sonnet-4-6",
                        usage={
                            "input_tokens": 3000,
                            "cache_creation_input_tokens": 0,
                            "cache_read_input_tokens": 0,
                            "output_tokens": 200,
                        },
                        content=[{"type": "text", "text": "STATUS: BLOCKED\nMissing API"}],
                    ),
                ],
            )

            _write_meta(
                subagents, "r5", "code-quality-reviewer", parent_agent_id="a1"
            )
            _write_jsonl(
                subagents / "agent-r5.jsonl",
                [
                    _assistant_record(
                        "m_r5",
                        "claude-opus-4-6-high",
                        usage={
                            "input_tokens": 500,
                            "cache_creation_input_tokens": 0,
                            "cache_read_input_tokens": 0,
                            "output_tokens": 50,
                        },
                        content=[
                            {
                                "type": "text",
                                "text": (
                                    "Unanchored prose mentioning REQUEST CHANGES, GAPS, "
                                    "REJECT, NEEDS WORK, and BLOCKED.\nVERDICT: APPROVE"
                                ),
                            }
                        ],
                    ),
                ],
            )

            expected_not_pass = 5
            expected_counts = {
                "REQUEST CHANGES": 1,
                "GAPS": 1,
                "REJECT": 1,
                "NEEDS WORK": 1,
                "BLOCKED": 1,
            }
            expected_event_agents = {"r1", "r2", "r3", "r4", "i1"}

            # Act
            rows = collect_claude(session_dir)

            # Assert
            self.assertEqual(len(rows), 1)
            row = rows[0]
            self.assertEqual(row.not_pass_verdicts, expected_not_pass)
            self.assertEqual(row.verdict_counts, expected_counts)
            self.assertEqual(len(row.verdict_events), expected_not_pass)
            self.assertEqual(
                {ev.agent_id for ev in row.verdict_events},
                expected_event_agents,
            )
            by_id = {ev.agent_id: ev for ev in row.verdict_events}
            self.assertEqual(by_id["r1"].verdict, "REQUEST CHANGES")
            self.assertEqual(by_id["r1"].agent_type, "code-quality-reviewer")
            self.assertEqual(by_id["r1"].model, "claude-opus-4-6-high")
            self.assertEqual(by_id["r1"].reasoning_effort, "high")
            self.assertEqual(by_id["r1"].total_input_tokens, 4000)
            self.assertEqual(by_id["r1"].output_tokens, 300)
            self.assertEqual(by_id["i1"].verdict, "BLOCKED")
            self.assertEqual(by_id["i1"].reasoning_effort, "unknown")

    def test_CollectClaude_MostSevereTypesPrecedence_SelectsHighestSeverityForSevereTypesOnly(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            session_dir = Path(tmp_dir) / "session-severity"
            subagents = session_dir / "subagents"
            subagents.mkdir(parents=True)

            _write_meta(subagents, "a1", "story-coordinator")
            _write_jsonl(
                subagents / "agent-a1.jsonl",
                [_user_record("STORY_NUMBER = 42")],
            )

            _write_meta(
                subagents, "r_severe", "code-quality-reviewer", parent_agent_id="a1"
            )
            _write_jsonl(
                subagents / "agent-r_severe.jsonl",
                [
                    _assistant_record(
                        "m_sev",
                        "claude-opus-4-6-high",
                        content=[
                            {
                                "type": "text",
                                "text": "VERDICT: REJECT\nVERDICT: REQUEST CHANGES",
                            }
                        ],
                    )
                ],
            )

            _write_meta(
                subagents, "r_final", "spec-compliance-reviewer", parent_agent_id="a1"
            )
            _write_jsonl(
                subagents / "agent-r_final.jsonl",
                [
                    _assistant_record(
                        "m_fin",
                        "claude-sonnet-4-6-medium",
                        content=[
                            {
                                "type": "text",
                                "text": "VERDICT: BLOCKED\nVERDICT: GAPS",
                            }
                        ],
                    )
                ],
            )

            # Act
            rows = collect_claude(session_dir)

            # Assert
            self.assertEqual(len(rows), 1)
            by_id = {ev.agent_id: ev.verdict for ev in rows[0].verdict_events}
            self.assertEqual(by_id["r_severe"], "REJECT")
            self.assertEqual(by_id["r_final"], "GAPS")

    def test_CollectClaude_FixImplementerKeywords_AttributesDispatchesAndReworkShare(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            session_dir = Path(tmp_dir) / "session-rework"
            subagents = session_dir / "subagents"
            subagents.mkdir(parents=True)

            _write_meta(subagents, "a1", "story-coordinator")
            _write_jsonl(
                subagents / "agent-a1.jsonl",
                [
                    _user_record("STORY_NUMBER = 42"),
                    _assistant_record(
                        "m_a1",
                        "claude-sonnet-4-6",
                        usage={
                            "input_tokens": 2000,
                            "cache_creation_input_tokens": 0,
                            "cache_read_input_tokens": 0,
                            "output_tokens": 100,
                        },
                    ),
                ],
            )

            dispatches = [
                ("i1", "Implement todo 1", 3000),
                ("f1", "Fix round 1 for todo 1", 1000),
                ("f2", "Round 2 implementer for todo 1", 1000),
                ("f3", "Rework todo 1 after review", 1500),
                ("f4", "s2fix cleanup for todo 1", 1500),
            ]
            for agent_id, desc, tokens in dispatches:
                _write_meta(
                    subagents,
                    agent_id,
                    "implementer",
                    description=desc,
                    parent_agent_id="a1",
                )
                _write_jsonl(
                    subagents / f"agent-{agent_id}.jsonl",
                    [
                        _assistant_record(
                            f"m_{agent_id}",
                            "claude-sonnet-4-6",
                            usage={
                                "input_tokens": tokens,
                                "cache_creation_input_tokens": 0,
                                "cache_read_input_tokens": 0,
                                "output_tokens": 50,
                            },
                        ),
                    ],
                )

            expected_fix_dispatches = 4
            expected_rework_share = 50.0
            expected_coord_share = 20.0

            # Act
            rows = collect_claude(session_dir)

            # Assert
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0].fix_implementer_dispatches, expected_fix_dispatches)
            self.assertEqual(rows[0].rework_token_share_pct, expected_rework_share)
            self.assertEqual(rows[0].coordinator_share_pct, expected_coord_share)

    def test_CollectClaude_ZeroTokenStory_ReportsZeroPercentagesAndWallClock(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            session_dir = Path(tmp_dir) / "session-zero"
            subagents = session_dir / "subagents"
            subagents.mkdir(parents=True)

            _write_meta(subagents, "a1", "story-coordinator")
            _write_jsonl(subagents / "agent-a1.jsonl", [_user_record("STORY_NUMBER = 42")])

            _write_meta(
                subagents,
                "f1",
                "implementer",
                description="Fix round 1",
                parent_agent_id="a1",
            )
            _write_jsonl(subagents / "agent-f1.jsonl", [_user_record("Fix it")])

            expected_zero_pct = 0.0
            expected_zero_minutes = 0.0

            # Act
            rows = collect_claude(session_dir)

            # Assert
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0].total_input_tokens, 0)
            self.assertEqual(rows[0].coordinator_share_pct, expected_zero_pct)
            self.assertEqual(rows[0].rework_token_share_pct, expected_zero_pct)
            self.assertEqual(rows[0].wall_clock_minutes, expected_zero_minutes)

    def test_CollectClaude_LauncherHumanPrompts_AppliesIsHumanPromptExclusions(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            session_dir = Path(tmp_dir) / "session-launcher"
            subagents = session_dir / "subagents"
            subagents.mkdir(parents=True)

            _write_meta(subagents, "a1", "story-coordinator")
            _write_jsonl(
                subagents / "agent-a1.jsonl",
                [_user_record("STORY_NUMBER = 42")],
            )

            launcher_path = Path(tmp_dir) / "session-launcher.jsonl"
            _write_jsonl(
                launcher_path,
                [
                    _user_record(f"Please run {'#'}42 now"),
                    _user_record(
                        [{"type": "text", "text": "Any update on Story 42?"}],
                        origin={"kind": "human"},
                    ),
                    _user_record(f"Sidechain mention of {'#'}42", is_sidechain=True),
                    _user_record(f"Meta mention of {'#'}42", is_meta=True),
                    _user_record(
                        "Compact summary for story 42", is_compact_summary=True
                    ),
                    _user_record(
                        f"Handback from peer for {'#'}42", origin={"kind": "peer"}
                    ),
                    _user_record(
                        "Task notification for story 42",
                        origin={"kind": "task-notification"},
                    ),
                    _user_record(
                        [{"type": "tool_result", "tool_use_id": "t1", "content": "story 42"}]
                    ),
                    _user_record(f"Please run {'#'}420 and story 420 instead"),
                    _user_record(f"Please run {'#'}99"),
                ],
            )
            expected_owner_turns = 2

            # Act
            rows = collect_claude(session_dir)

            # Assert
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0].owner_turns_mentioning_story, expected_owner_turns)

    def test_CollectClaude_InDirLauncherAndSeenUuidDedup_DeduplicatesDuplicateUuids(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            session_dir = Path(tmp_dir) / "session-indir-launcher"
            subagents = session_dir / "subagents"
            subagents.mkdir(parents=True)

            _write_meta(subagents, "a1", "story-coordinator")
            _write_jsonl(
                subagents / "agent-a1.jsonl",
                [_user_record("STORY_NUMBER = 42")],
            )

            _write_jsonl(
                session_dir / "launcher.jsonl",
                [
                    _user_record(f"Start {'#'}42", uuid="dup-uuid-1"),
                    _user_record("Follow up on story 42", uuid="dup-uuid-1"),
                    _user_record("Second turn for story 42", uuid="unique-uuid-2"),
                ],
            )
            expected_owner_turns = 2

            # Act
            rows = collect_claude(session_dir)

            # Assert
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0].owner_turns_mentioning_story, expected_owner_turns)


class TestClaudeAdapterResilienceAndErrors(unittest.TestCase):
    """Tests for cycles, orphans, missing children, filtering, and strict/recover errors."""

    def test_CollectClaude_CyclicAndOrphanParents_ExcludesWithoutLooping(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            session_dir = Path(tmp_dir) / "session-cycles"
            subagents = session_dir / "subagents"
            subagents.mkdir(parents=True)

            _write_meta(subagents, "a1", "story-coordinator")
            _write_jsonl(
                subagents / "agent-a1.jsonl",
                [
                    _user_record("STORY_NUMBER = 42"),
                    _assistant_record(
                        "m_a1",
                        "claude-sonnet-4-6",
                        usage={
                            "input_tokens": 1000,
                            "cache_creation_input_tokens": 0,
                            "cache_read_input_tokens": 0,
                            "output_tokens": 50,
                        },
                    ),
                ],
            )

            _write_meta(subagents, "i1", "implementer", parent_agent_id="a1")
            _write_jsonl(
                subagents / "agent-i1.jsonl",
                [
                    _assistant_record(
                        "m_i1",
                        "claude-sonnet-4-6",
                        usage={
                            "input_tokens": 500,
                            "cache_creation_input_tokens": 0,
                            "cache_read_input_tokens": 0,
                            "output_tokens": 25,
                        },
                    ),
                ],
            )

            # 2-node cycle, self-cycle, launcher-direct non-coordinator, missing-parent orphan
            orphan_specs = [
                ("cyc1", "implementer", "cyc2"),
                ("cyc2", "implementer", "cyc1"),
                ("self1", "implementer", "self1"),
                ("ld1", "implementer", None),
                ("orph1", "researcher", "nonexistent"),
            ]
            for agent_id, agent_type, parent_id in orphan_specs:
                _write_meta(
                    subagents, agent_id, agent_type, parent_agent_id=parent_id
                )
                _write_jsonl(
                    subagents / f"agent-{agent_id}.jsonl",
                    [
                        _assistant_record(
                            f"m_{agent_id}",
                            "claude-opus-4-6",
                            usage={
                                "input_tokens": 9000,
                                "cache_creation_input_tokens": 0,
                                "cache_read_input_tokens": 0,
                                "output_tokens": 900,
                            },
                        ),
                    ],
                )

            expected_child_dispatches = 1
            expected_total_input = 1500
            expected_output = 75

            # Act
            rows = collect_claude(session_dir)

            # Assert
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0].child_dispatches, expected_child_dispatches)
            self.assertEqual(rows[0].total_input_tokens, expected_total_input)
            self.assertEqual(rows[0].output_tokens, expected_output)

    def test_CollectClaude_ParentChainExceedingMaxHops_ExcludesDeepDescendant(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            session_dir = Path(tmp_dir) / "session-max-hops"
            subagents = session_dir / "subagents"
            subagents.mkdir(parents=True)

            _write_meta(subagents, "a1", "story-coordinator")
            _write_jsonl(
                subagents / "agent-a1.jsonl",
                [
                    _user_record("STORY_NUMBER = 42"),
                    _assistant_record(
                        "m_a1",
                        "claude-sonnet-4-6",
                        usage={
                            "input_tokens": 1000,
                            "cache_creation_input_tokens": 0,
                            "cache_read_input_tokens": 0,
                            "output_tokens": 50,
                        },
                    ),
                ],
            )

            chain_len = MAX_HOPS + 4
            parent_id = "a1"
            for idx in range(1, chain_len + 1):
                node_id = f"d{idx}"
                _write_meta(
                    subagents, node_id, "researcher", parent_agent_id=parent_id
                )
                tokens = 7777 if idx > MAX_HOPS else 0
                _write_jsonl(
                    subagents / f"agent-{node_id}.jsonl",
                    [
                        _assistant_record(
                            f"m_{node_id}",
                            "claude-sonnet-4-6",
                            usage={
                                "input_tokens": tokens,
                                "cache_creation_input_tokens": 0,
                                "cache_read_input_tokens": 0,
                                "output_tokens": 0,
                            },
                        ),
                    ],
                )
                parent_id = node_id

            expected_max_hops = 10
            expected_total_input = 1000

            # Act
            rows = collect_claude(session_dir)

            # Assert
            self.assertEqual(MAX_HOPS, expected_max_hops)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0].child_dispatches, MAX_HOPS)
            self.assertEqual(rows[0].total_input_tokens, expected_total_input)

    def test_CollectClaude_MissingChildTranscript_CountsDispatchWithWarningAndZeroTokens(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            session_dir = Path(tmp_dir) / "session-missing-child"
            subagents = session_dir / "subagents"
            subagents.mkdir(parents=True)

            _write_meta(subagents, "a1", "story-coordinator")
            _write_jsonl(
                subagents / "agent-a1.jsonl",
                [
                    _user_record("STORY_NUMBER = 42"),
                    _assistant_record(
                        "m_a1",
                        "claude-sonnet-4-6",
                        usage={
                            "input_tokens": 1000,
                            "cache_creation_input_tokens": 0,
                            "cache_read_input_tokens": 0,
                            "output_tokens": 100,
                        },
                    ),
                ],
            )
            _write_meta(subagents, "c1", "implementer", parent_agent_id="a1")
            _write_jsonl(
                subagents / "agent-c1.jsonl",
                [
                    _assistant_record(
                        "m_c1",
                        "claude-sonnet-4-6",
                        usage={
                            "input_tokens": 500,
                            "cache_creation_input_tokens": 0,
                            "cache_read_input_tokens": 0,
                            "output_tokens": 50,
                        },
                    ),
                ],
            )
            _write_meta(
                subagents,
                "c_missing",
                "spec-compliance-reviewer",
                parent_agent_id="a1",
            )

            warnings: list[str] = []
            expected_dispatches = 2
            expected_total_input = 1500
            expected_missing = ["c_missing"]

            # Act
            rows = collect_claude(session_dir, warnings=warnings)

            # Assert
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0].child_dispatches, expected_dispatches)
            self.assertEqual(rows[0].total_input_tokens, expected_total_input)
            self.assertEqual(rows[0].missing_child_transcripts, expected_missing)
            self.assertEqual(len(warnings), 1)
            self.assertTrue(warnings[0].isascii())
            self.assertIn("c_missing", warnings[0])

    def test_CollectClaude_StoryFilter_ReturnsMatchingStoryOrEmptyList(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            session_dir = Path(tmp_dir) / "session-filter"
            subagents = session_dir / "subagents"
            subagents.mkdir(parents=True)

            for agent_id, story_num in (("a1", "42"), ("a2", "73")):
                _write_meta(subagents, agent_id, "story-coordinator")
                _write_jsonl(
                    subagents / f"agent-{agent_id}.jsonl",
                    [_user_record(f"STORY_NUMBER = {story_num}")],
                )

            expected_match_ids = ["42"]
            expected_no_match: list[object] = []

            # Act
            matched = collect_claude(session_dir, story_filter="42")
            unmatched = collect_claude(session_dir, story_filter="999")

            # Assert
            self.assertEqual([r.story_id for r in matched], expected_match_ids)
            self.assertEqual(unmatched, expected_no_match)

    def test_CollectClaude_MissingNonDirectoryOrNoMetaSessionDir_RaisesInputError(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            missing_dir = tmp_path / "does-not-exist"
            file_path = tmp_path / "not-a-dir.txt"
            file_path.write_text("hello", encoding="utf-8")
            empty_dir = tmp_path / "empty-session"
            empty_dir.mkdir()

            # Act & Assert
            for invalid_path in (missing_dir, file_path, empty_dir):
                with self.assertRaises(InputError):
                    collect_claude(invalid_path)

    def test_CollectClaude_MalformedMetaStrictAndRecover_HandlesMetaDiagnostics(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            session_dir = Path(tmp_dir) / "session-bad-meta"
            subagents = session_dir / "subagents"
            subagents.mkdir(parents=True)

            _write_meta(subagents, "a1", "story-coordinator")
            _write_jsonl(
                subagents / "agent-a1.jsonl",
                [_user_record("STORY_NUMBER = 42")],
            )
            bad_meta_path = subagents / "agent-badmeta.meta.json"
            bad_meta_path.write_text("{truncated", encoding="utf-8")
            warnings: list[str] = []
            expected_diag_line = 1
            expected_diag_kind = "meta_error"

            # Act & Assert strict
            with self.assertRaises(InputError):
                collect_claude(session_dir, recover=False)

            # Act recover
            rows = collect_claude(session_dir, recover=True, warnings=warnings)

            # Assert recover
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0].malformed_lines, 1)
            self.assertEqual(len(rows[0].malformed_diagnostics), 1)
            diag = rows[0].malformed_diagnostics[0]
            self.assertEqual(diag.path, str(bad_meta_path))
            self.assertEqual(diag.line, expected_diag_line)
            self.assertEqual(diag.kind, expected_diag_kind)
            self.assertTrue(len(warnings) >= 1)

    def test_CollectClaude_MalformedChildAndLauncherStrictAndRecover_RollsUpDiagnostics(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            session_dir = Path(tmp_dir) / "session-recover-rollup"
            subagents = session_dir / "subagents"
            subagents.mkdir(parents=True)

            _write_meta(subagents, "a1", "story-coordinator")
            _write_jsonl(
                subagents / "agent-a1.jsonl",
                [_user_record("STORY_NUMBER = 42")],
            )
            _write_meta(subagents, "c1", "implementer", parent_agent_id="a1")
            child_42_path = _write_jsonl(
                subagents / "agent-c1.jsonl",
                [
                    _assistant_record(
                        "m_c1",
                        "claude-sonnet-4-6",
                        usage={
                            "input_tokens": 300,
                            "cache_creation_input_tokens": 0,
                            "cache_read_input_tokens": 0,
                            "output_tokens": 30,
                        },
                    ),
                    '{"cut": ',
                ],
            )

            _write_meta(subagents, "a2", "story-coordinator")
            _write_jsonl(
                subagents / "agent-a2.jsonl",
                [_user_record("STORY_NUMBER = 73")],
            )

            launcher_path = _write_jsonl(
                Path(tmp_dir) / "session-recover-rollup.jsonl",
                [
                    _user_record(f"Start {'#'}42"),
                    "{bad_launcher_json}",
                    _user_record(f"Start {'#'}73"),
                ],
            )

            before_child_stat = child_42_path.stat()
            before_launcher_stat = launcher_path.stat()

            # Act & Assert strict
            with self.assertRaises(InputError):
                collect_claude(session_dir, recover=False)

            # Act recover
            rows = collect_claude(session_dir, recover=True)

            # Assert recover
            by_story = {row.story_id: row for row in rows}
            self.assertEqual(set(by_story.keys()), {"42", "73"})
            row_42 = by_story["42"]
            row_73 = by_story["73"]
            self.assertEqual(row_42.malformed_lines, 2)
            self.assertEqual(
                {d.path for d in row_42.malformed_diagnostics},
                {str(child_42_path), str(launcher_path)},
            )
            self.assertEqual(row_73.malformed_lines, 1)
            self.assertEqual(
                [d.path for d in row_73.malformed_diagnostics],
                [str(launcher_path)],
            )
            self.assertEqual(child_42_path.stat().st_mtime_ns, before_child_stat.st_mtime_ns)
            self.assertEqual(launcher_path.stat().st_mtime_ns, before_launcher_stat.st_mtime_ns)


if __name__ == "__main__":
    unittest.main()
