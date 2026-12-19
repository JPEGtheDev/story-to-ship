"""Unit tests for tools.story_cost.schema dataclasses, helpers, and formatters."""

from __future__ import annotations

import csv
import dataclasses
import io
import json
from pathlib import Path
import sys
import unittest

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.story_cost.schema import (  # noqa: E402
    CSV_COLUMNS,
    VERDICT_KINDS,
    AgentModelStats,
    MalformedDiagnostic,
    StoryMetrics,
    VerdictEvent,
    format_csv,
    format_jsonl,
    format_table,
    parse_reasoning_effort,
    safe_pct,
    to_ascii,
)

EXPECTED_CSV_COLUMNS: tuple[str, ...] = (
    "story_id",
    "harness",
    "mode",
    "runners",
    "runner_ids",
    "child_dispatches",
    "model_calls",
    "fresh_input_tokens",
    "cache_write_tokens",
    "cache_read_tokens",
    "total_input_tokens",
    "output_tokens",
    "coordinator_share_pct",
    "fix_implementer_dispatches",
    "not_pass_verdicts",
    "verdict_request_changes",
    "verdict_gaps",
    "verdict_reject",
    "verdict_needs_work",
    "verdict_blocked",
    "rework_token_share_pct",
    "owner_turns_mentioning_story",
    "wall_clock_minutes",
    "missing_child_transcripts",
    "malformed_lines",
)


def _sample_verdict_event() -> VerdictEvent:
    return VerdictEvent(
        verdict="REQUEST CHANGES",
        agent_id="a3",
        agent_type="code-quality-reviewer",
        model="claude-opus-5-5-high",
        reasoning_effort="high",
        total_input_tokens=42000,
        output_tokens=1500,
    )


def _sample_agent_model_stats() -> AgentModelStats:
    return AgentModelStats(
        agent_type="story-coordinator",
        model="claude-sonnet-4-6",
        reasoning_effort="unknown",
        dispatches=2,
        model_calls=12,
        fresh_input_tokens=50000,
        cache_write_tokens=10000,
        cache_read_tokens=200000,
        total_input_tokens=260000,
        output_tokens=8000,
        thinking_calls=3,
    )


def _sample_malformed_diagnostic() -> MalformedDiagnostic:
    return MalformedDiagnostic(
        path="/tmp/session/agent-a9.jsonl",
        line=42,
        kind="eof_truncation",
        error="Expecting ',' delimiter",
    )


def _sample_story_metrics(
    *,
    story_id: str = "737",
    harness: str = "claude-code",
    mode: str = "running-a-sprint",
    runner_ids: list[str] | None = None,
    missing_child_transcripts: list[str] | None = None,
) -> StoryMetrics:
    resolved_runners = (
        ["a1:story-coordinator", "a2:story-coordinator"]
        if runner_ids is None
        else runner_ids
    )
    resolved_missing = (
        ["a9", "a10"] if missing_child_transcripts is None else missing_child_transcripts
    )
    return StoryMetrics(
        story_id=story_id,
        harness=harness,
        mode=mode,
        runners=len(resolved_runners),
        runner_ids=resolved_runners,
        child_dispatches=5,
        model_calls=24,
        fresh_input_tokens=1250000,
        cache_write_tokens=400000,
        cache_read_tokens=15000000,
        total_input_tokens=16650000,
        output_tokens=110000,
        coordinator_share_pct=35.5,
        fix_implementer_dispatches=2,
        not_pass_verdicts=5,
        verdict_counts={
            "REQUEST CHANGES": 1,
            "GAPS": 1,
            "REJECT": 1,
            "NEEDS WORK": 1,
            "BLOCKED": 1,
        },
        verdict_events=[_sample_verdict_event()],
        rework_token_share_pct=18.2,
        owner_turns_mentioning_story=4,
        wall_clock_minutes=12.5,
        by_agent_model=[_sample_agent_model_stats()],
        missing_child_transcripts=resolved_missing,
        malformed_lines=1,
        malformed_diagnostics=[_sample_malformed_diagnostic()],
    )


class TestSchemaConstants(unittest.TestCase):
    """Tests for schema constants VERDICT_KINDS and CSV_COLUMNS."""

    def test_VerdictKinds_Constant_MatchesFiveNonPassVerdicts(self) -> None:
        # Arrange
        expected_kinds = (
            "REQUEST CHANGES",
            "GAPS",
            "REJECT",
            "NEEDS WORK",
            "BLOCKED",
        )

        # Act
        actual_kinds = VERDICT_KINDS

        # Assert
        self.assertEqual(actual_kinds, expected_kinds)

    def test_CsvColumns_Constant_MatchesStoryMetricsScalarOrderAndExcludesNested(self) -> None:
        # Arrange
        nested_fields = {"verdict_events", "by_agent_model", "malformed_diagnostics"}
        forbidden_fields = nested_fields | {"top_limiter"}
        verdict_col_map = (
            "verdict_request_changes",
            "verdict_gaps",
            "verdict_reject",
            "verdict_needs_work",
            "verdict_blocked",
        )
        derived_scalar_order: list[str] = []
        for field in dataclasses.fields(StoryMetrics):
            if field.name in nested_fields:
                continue
            if field.name == "verdict_counts":
                derived_scalar_order.extend(verdict_col_map)
            else:
                derived_scalar_order.append(field.name)
        expected_columns = EXPECTED_CSV_COLUMNS

        # Act
        actual_columns = CSV_COLUMNS

        # Assert
        self.assertEqual(tuple(derived_scalar_order), expected_columns)
        self.assertEqual(actual_columns, expected_columns)
        self.assertTrue(forbidden_fields.isdisjoint(set(actual_columns)))


class TestSchemaHelpers(unittest.TestCase):
    """Tests for parse_reasoning_effort and safe_pct helpers."""

    def test_ParseReasoningEffort_KnownSuffixesCaseInsensitive_ExtractsCanonicalEffort(self) -> None:
        # Arrange
        cases = [
            ("gpt-5.4-low", "low"),
            ("gpt-5.4-MEDIUM", "medium"),
            ("claude-opus-4-6-High", "high"),
            ("o3-XHIGH", "xhigh"),
            ("o3-mini-xhigh", "xhigh"),
            ("  gpt-5.4-HIGH  ", "high"),
            ("\tclaude-opus-4-6-low\n", "low"),
        ]

        # Act
        actual = [(model, parse_reasoning_effort(model)) for model, _ in cases]

        # Assert
        self.assertEqual(actual, cases)

    def test_ParseReasoningEffort_MissingOrEmptyModel_DefaultsToUnknown(self) -> None:
        # Arrange
        cases = [
            ("", "unknown"),
            ("   ", "unknown"),
            ("claude-sonnet-4-6", "unknown"),
            ("high-model", "unknown"),
            ("model-highest", "unknown"),
        ]

        # Act
        actual = [(model, parse_reasoning_effort(model)) for model, _ in cases]

        # Assert
        self.assertEqual(actual, cases)

    def test_SafePct_ZeroOrNegativeWhole_GuardsDivisionWithZero(self) -> None:
        # Arrange
        inputs = [(10, 0), (0, 0), (5, -10)]
        expected = [0.0, 0.0, 0.0]

        # Act
        actual = [safe_pct(part, whole) for part, whole in inputs]

        # Assert
        self.assertEqual(actual, expected)

    def test_SafePct_PositiveWhole_RoundsToOneDecimalPlace(self) -> None:
        # Arrange
        inputs = [(1, 3), (1, 4), (2, 3), (0, 100)]
        expected = [33.3, 25.0, 66.7, 0.0]

        # Act
        actual = [safe_pct(part, whole) for part, whole in inputs]

        # Assert
        self.assertEqual(actual, expected)


class TestSchemaDataclasses(unittest.TestCase):
    """Tests for dataclass to_dict serialization."""

    def test_VerdictEvent_ToDict_EmitsExactSchemaKeys(self) -> None:
        # Arrange
        event = _sample_verdict_event()
        expected_dict = {
            "verdict": "REQUEST CHANGES",
            "agent_id": "a3",
            "agent_type": "code-quality-reviewer",
            "model": "claude-opus-5-5-high",
            "reasoning_effort": "high",
            "total_input_tokens": 42000,
            "output_tokens": 1500,
        }

        # Act
        actual = event.to_dict()

        # Assert
        self.assertEqual(list(actual.keys()), list(expected_dict.keys()))
        self.assertEqual(actual, expected_dict)

    def test_AgentModelStats_ToDict_EmitsExactSchemaKeys(self) -> None:
        # Arrange
        stats = _sample_agent_model_stats()
        expected_dict = {
            "agent_type": "story-coordinator",
            "model": "claude-sonnet-4-6",
            "reasoning_effort": "unknown",
            "dispatches": 2,
            "model_calls": 12,
            "fresh_input_tokens": 50000,
            "cache_write_tokens": 10000,
            "cache_read_tokens": 200000,
            "total_input_tokens": 260000,
            "output_tokens": 8000,
            "thinking_calls": 3,
        }

        # Act
        actual = stats.to_dict()

        # Assert
        self.assertEqual(list(actual.keys()), list(expected_dict.keys()))
        self.assertEqual(actual, expected_dict)

    def test_MalformedDiagnostic_ToDict_EmitsExactSchemaKeys(self) -> None:
        # Arrange
        diag = _sample_malformed_diagnostic()
        expected_dict = {
            "path": "/tmp/session/agent-a9.jsonl",
            "line": 42,
            "kind": "eof_truncation",
            "error": "Expecting ',' delimiter",
        }

        # Act
        actual = diag.to_dict()

        # Assert
        self.assertEqual(list(actual.keys()), list(expected_dict.keys()))
        self.assertEqual(actual, expected_dict)

    def test_StoryMetrics_ToDict_EmitsExactKeysWithNestedDictsAndNoTopLimiter(self) -> None:
        # Arrange
        metrics = _sample_story_metrics()
        forbidden_key = "top_limiter"
        expected_dict = {
            "story_id": "737",
            "harness": "claude-code",
            "mode": "running-a-sprint",
            "runners": 2,
            "runner_ids": ["a1:story-coordinator", "a2:story-coordinator"],
            "child_dispatches": 5,
            "model_calls": 24,
            "fresh_input_tokens": 1250000,
            "cache_write_tokens": 400000,
            "cache_read_tokens": 15000000,
            "total_input_tokens": 16650000,
            "output_tokens": 110000,
            "coordinator_share_pct": 35.5,
            "fix_implementer_dispatches": 2,
            "not_pass_verdicts": 5,
            "verdict_counts": {
                "REQUEST CHANGES": 1,
                "GAPS": 1,
                "REJECT": 1,
                "NEEDS WORK": 1,
                "BLOCKED": 1,
            },
            "verdict_events": [
                {
                    "verdict": "REQUEST CHANGES",
                    "agent_id": "a3",
                    "agent_type": "code-quality-reviewer",
                    "model": "claude-opus-5-5-high",
                    "reasoning_effort": "high",
                    "total_input_tokens": 42000,
                    "output_tokens": 1500,
                }
            ],
            "rework_token_share_pct": 18.2,
            "owner_turns_mentioning_story": 4,
            "wall_clock_minutes": 12.5,
            "by_agent_model": [
                {
                    "agent_type": "story-coordinator",
                    "model": "claude-sonnet-4-6",
                    "reasoning_effort": "unknown",
                    "dispatches": 2,
                    "model_calls": 12,
                    "fresh_input_tokens": 50000,
                    "cache_write_tokens": 10000,
                    "cache_read_tokens": 200000,
                    "total_input_tokens": 260000,
                    "output_tokens": 8000,
                    "thinking_calls": 3,
                }
            ],
            "missing_child_transcripts": ["a9", "a10"],
            "malformed_lines": 1,
            "malformed_diagnostics": [
                {
                    "path": "/tmp/session/agent-a9.jsonl",
                    "line": 42,
                    "kind": "eof_truncation",
                    "error": "Expecting ',' delimiter",
                }
            ],
        }

        # Act
        actual = metrics.to_dict()

        # Assert
        self.assertEqual(list(actual.keys()), list(expected_dict.keys()))
        self.assertEqual(actual, expected_dict)
        self.assertNotIn(forbidden_key, actual)

    def test_StoryMetrics_PartialUnorderedVerdictCounts_NormalizesToCanonicalOrder(
        self,
    ) -> None:
        # Arrange
        metrics = _sample_story_metrics()
        partial = StoryMetrics(
            story_id=metrics.story_id,
            harness=metrics.harness,
            mode=metrics.mode,
            runners=metrics.runners,
            runner_ids=metrics.runner_ids,
            child_dispatches=metrics.child_dispatches,
            model_calls=metrics.model_calls,
            fresh_input_tokens=metrics.fresh_input_tokens,
            cache_write_tokens=metrics.cache_write_tokens,
            cache_read_tokens=metrics.cache_read_tokens,
            total_input_tokens=metrics.total_input_tokens,
            output_tokens=metrics.output_tokens,
            coordinator_share_pct=metrics.coordinator_share_pct,
            fix_implementer_dispatches=metrics.fix_implementer_dispatches,
            not_pass_verdicts=4,
            verdict_counts={"BLOCKED": 3, "GAPS": 1},
            verdict_events=metrics.verdict_events,
            rework_token_share_pct=metrics.rework_token_share_pct,
            owner_turns_mentioning_story=metrics.owner_turns_mentioning_story,
            wall_clock_minutes=metrics.wall_clock_minutes,
            by_agent_model=metrics.by_agent_model,
            missing_child_transcripts=metrics.missing_child_transcripts,
            malformed_lines=metrics.malformed_lines,
            malformed_diagnostics=metrics.malformed_diagnostics,
        )
        expected_counts = {
            "REQUEST CHANGES": 0,
            "GAPS": 1,
            "REJECT": 0,
            "NEEDS WORK": 0,
            "BLOCKED": 3,
        }

        # Act
        actual_counts = partial.verdict_counts

        # Assert
        self.assertEqual(list(actual_counts.keys()), list(VERDICT_KINDS))
        self.assertEqual(actual_counts, expected_counts)

    def test_ToAscii_NonAsciiInput_ReplacesWithQuestionMark(self) -> None:
        # Arrange & Act
        actual = to_ascii("caf\u00e9-\u2603")

        # Assert
        self.assertTrue(actual.isascii())
        self.assertEqual(actual, "caf?-?")


class TestSchemaFormatters(unittest.TestCase):
    """Tests for format_jsonl, format_csv, and format_table."""

    def test_FormatJsonl_MultipleRows_EmitsLosslessJsonLinesWithoutTopLimiter(self) -> None:
        # Arrange
        row_one = _sample_story_metrics(story_id="737")
        row_two = _sample_story_metrics(
            story_id="731",
            harness="antigravity",
            mode="direct",
            runner_ids=[],
            missing_child_transcripts=[],
        )
        rows = [row_one, row_two]
        expected_line_count = 2
        expected_story_ids = ["737", "731"]
        expected_nested_keys = {"verdict_events", "by_agent_model", "malformed_diagnostics"}
        forbidden_key = "top_limiter"

        # Act
        output = format_jsonl(rows)
        lines = output.splitlines()
        parsed = [json.loads(line) for line in lines]

        # Assert
        self.assertEqual(len(lines), expected_line_count)
        self.assertEqual([item["story_id"] for item in parsed], expected_story_ids)
        self.assertTrue(all(expected_nested_keys.issubset(item.keys()) for item in parsed))
        self.assertTrue(all(forbidden_key not in item for item in parsed))
        self.assertEqual(parsed[0]["verdict_events"][0]["agent_id"], "a3")
        self.assertEqual(parsed[0]["by_agent_model"][0]["thinking_calls"], 3)

    def test_FormatJsonl_EmptyRows_EmitsEmptyString(self) -> None:
        # Arrange
        rows: list[StoryMetrics] = []
        expected_output = ""

        # Act
        actual_output = format_jsonl(rows)

        # Assert
        self.assertEqual(actual_output, expected_output)

    def test_FormatCsv_PopulatedRows_EmitsAlignedHeaderSemicolonListsAndFlattenedVerdicts(self) -> None:
        # Arrange
        row_one = _sample_story_metrics()
        row_two = _sample_story_metrics(
            story_id="731",
            harness="antigravity",
            mode="direct",
            runner_ids=[],
            missing_child_transcripts=[],
        )
        rows = [row_one, row_two]
        expected_header = list(EXPECTED_CSV_COLUMNS)
        expected_row_one = {
            "story_id": "737",
            "harness": "claude-code",
            "mode": "running-a-sprint",
            "runners": "2",
            "runner_ids": "a1:story-coordinator;a2:story-coordinator",
            "child_dispatches": "5",
            "model_calls": "24",
            "fresh_input_tokens": "1250000",
            "cache_write_tokens": "400000",
            "cache_read_tokens": "15000000",
            "total_input_tokens": "16650000",
            "output_tokens": "110000",
            "coordinator_share_pct": "35.5",
            "fix_implementer_dispatches": "2",
            "not_pass_verdicts": "5",
            "verdict_request_changes": "1",
            "verdict_gaps": "1",
            "verdict_reject": "1",
            "verdict_needs_work": "1",
            "verdict_blocked": "1",
            "rework_token_share_pct": "18.2",
            "owner_turns_mentioning_story": "4",
            "wall_clock_minutes": "12.5",
            "missing_child_transcripts": "a9;a10",
            "malformed_lines": "1",
        }
        expected_row_two_runners = ""
        expected_row_two_missing = ""

        # Act
        output = format_csv(rows)
        parsed_rows = list(csv.reader(io.StringIO(output)))

        # Assert
        self.assertTrue(output.endswith("\n"))
        self.assertEqual(len(parsed_rows), 3)
        self.assertEqual(parsed_rows[0], expected_header)
        self.assertEqual(dict(zip(parsed_rows[0], parsed_rows[1])), expected_row_one)
        row_two_map = dict(zip(parsed_rows[0], parsed_rows[2]))
        self.assertEqual(row_two_map["runner_ids"], expected_row_two_runners)
        self.assertEqual(row_two_map["missing_child_transcripts"], expected_row_two_missing)

    def test_FormatCsv_EmptyRows_EmitsHeaderOnlyWithNewline(self) -> None:
        # Arrange
        rows: list[StoryMetrics] = []
        expected_header = list(EXPECTED_CSV_COLUMNS)

        # Act
        output = format_csv(rows)
        parsed_rows = list(csv.reader(io.StringIO(output)))

        # Assert
        self.assertTrue(output.endswith("\n"))
        self.assertEqual(parsed_rows, [expected_header])

    def test_FormatCsv_DistinctVerdictCounts_MapsEachVerdictToItsOwnColumn(
        self,
    ) -> None:
        # Arrange
        row = _sample_story_metrics()
        row.verdict_counts = {
            "REQUEST CHANGES": 1,
            "GAPS": 2,
            "REJECT": 3,
            "NEEDS WORK": 4,
            "BLOCKED": 5,
        }

        # Act
        parsed_rows = list(csv.reader(io.StringIO(format_csv([row]))))
        row_map = dict(zip(parsed_rows[0], parsed_rows[1]))

        # Assert
        self.assertEqual(row_map["verdict_request_changes"], "1")
        self.assertEqual(row_map["verdict_gaps"], "2")
        self.assertEqual(row_map["verdict_reject"], "3")
        self.assertEqual(row_map["verdict_needs_work"], "4")
        self.assertEqual(row_map["verdict_blocked"], "5")

    def test_FormatTable_PopulatedRows_EmitsPlainAsciiSummaryContainingStoryRows(self) -> None:
        # Arrange
        row_one = _sample_story_metrics(story_id="737", harness="claude-code")
        row_two = _sample_story_metrics(story_id="731", harness="antigravity", mode="direct")
        rows = [row_one, row_two]
        expected_tokens = ["737", "731", "claude-code", "antigravity"]
        expected_min_lines = 3

        # Act
        output = format_table(rows)
        lines = output.splitlines()

        # Assert
        self.assertTrue(output.isascii())
        self.assertGreaterEqual(len(lines), expected_min_lines)
        for token in expected_tokens:
            self.assertIn(token, output)

    def test_FormatTable_NonAsciiStoryId_EmitsPlainAsciiEscapedText(self) -> None:
        # Arrange
        row = _sample_story_metrics(story_id="story-\u00e9")

        # Act
        output = format_table([row])

        # Assert
        self.assertTrue(output.isascii())
        self.assertIn("story-?", output)

    def test_FormatTable_EmptyRows_EmitsHeaderAndNoRowsMarkerInPlainAscii(self) -> None:
        # Arrange
        rows: list[StoryMetrics] = []
        expected_suffix = "(no rows)\n"
        expected_min_lines = 2

        # Act
        output = format_table(rows)
        lines = output.splitlines()

        # Assert
        self.assertTrue(output.isascii())
        self.assertTrue(output.endswith(expected_suffix))
        self.assertGreaterEqual(len(lines), expected_min_lines)
        self.assertTrue(bool(lines[0].strip()))


if __name__ == "__main__":
    unittest.main()
