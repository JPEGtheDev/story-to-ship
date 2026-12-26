"""Unit tests for summarize_outcomes: sorting eval runs into the four report categories."""

from __future__ import annotations

import unittest

from tools.eval_runner.contracts import (
    SCHEMA_VERSION,
    CanonicalTrace,
    CheckpointRecord,
    GraderResult,
    RunKey,
    ToolInvocation,
)
from tools.eval_runner.outcomes import summarize_outcomes

CASE_ID = "case-a"
HARNESS = "claude"
ARM = "with"
TIMESTAMP = "2026-12-25T06:00:00Z"
REASON_RATE_LIMITED = "rate_limited"
REASON_TIMED_OUT = "timed_out"
REASON_EXIT_STATUS = "exit_status"
REASON_GRADERS_FAILED = "graders_failed"
KEY_AGENT_FAILURES = "agent_failures"
KEY_INFRASTRUCTURE_BLOCKS = "infrastructure_blocks"
KEY_FORMAT_MISMATCHES = "harness_format_mismatches"
KEY_PASSES = "passes"
KEY_FULL = "full"
KEY_PARTIAL = "partial"
EXPECTED_TOP_LEVEL_KEYS = {
    KEY_AGENT_FAILURES,
    KEY_INFRASTRUCTURE_BLOCKS,
    KEY_FORMAT_MISMATCHES,
    KEY_PASSES,
}


class _OutcomeFixtureMixin:
    """Builders for checkpoint records and run labels used by the outcome tests."""

    def _make_record(
        self,
        *,
        case_id: str = CASE_ID,
        harness: str = HARNESS,
        arm: str = ARM,
        run_index: int = 0,
        judge: str = "none",
        exit_status: int = 0,
        timed_out: bool = False,
        rate_limited: bool = False,
        tool_calls: int = 1,
        final_message: str = "ok",
        score: float | None = 1.0,
        passed: bool | None = True,
        unscored: bool = False,
        grader_passes: tuple[bool, ...] = (True,),
    ) -> CheckpointRecord:
        run_key = RunKey(
            case_id=case_id,
            harness=harness,
            arm=arm,
            run_index=run_index,
            judge=judge,
        )
        trace = CanonicalTrace(
            case_id=case_id,
            harness=harness,
            arm=arm,
            exit_status=exit_status,
            tool_invocations=tuple(
                ToolInvocation(tool="Read", input={"file_path": "README.md"})
                for _ in range(tool_calls)
            ),
            assistant_final_message=final_message,
            full_trace_text=final_message,
            rate_limited=rate_limited,
            timed_out=timed_out,
            workspace_snapshot=None,
            duration_seconds=0.01,
            schema_version=SCHEMA_VERSION,
        )
        grader_results = tuple(
            GraderResult(
                name=f"check-{idx}",
                grader_type="regex",
                passed=passed_flag,
                skipped=False,
                details="",
                votes=(),
            )
            for idx, passed_flag in enumerate(grader_passes)
        )
        return CheckpointRecord(
            run_key=run_key,
            trace=trace,
            grader_results=grader_results,
            score=score,
            passed=passed,
            unscored=unscored,
            timestamp=TIMESTAMP,
            schema_version=SCHEMA_VERSION,
        )

    def _make_full_pass(self, **overrides: object) -> CheckpointRecord:
        return self._make_record(**overrides)  # type: ignore[arg-type]

    def _make_graders_failed(self, **overrides: object) -> CheckpointRecord:
        settings: dict[str, object] = {
            "final_message": "nope",
            "score": 0.0,
            "passed": False,
            "grader_passes": (False,),
        }
        settings.update(overrides)
        return self._make_record(**settings)  # type: ignore[arg-type]

    def _run_label(
        self,
        run_index: int = 0,
        *,
        case_id: str = CASE_ID,
        harness: str = HARNESS,
        arm: str = ARM,
    ) -> str:
        return f"{case_id}/{harness}/{arm}#{run_index}"

    def _runs_of(self, items: object) -> list[str]:
        """Return the run label of each dict item in a category list."""
        return [item["run"] for item in items]  # type: ignore[index, union-attr]


class TestSummarizeOutcomesCategories(_OutcomeFixtureMixin, unittest.TestCase):
    """Verify each outcome category receives the runs it defines."""

    def test_SummarizeOutcomes_NoRecordsNoBlocks_ReturnsEmptyCategoriesAndPasses(self) -> None:
        # Arrange
        records: list[CheckpointRecord] = []
        blocked: tuple[RunKey, ...] = ()
        expected_passes = {KEY_FULL: [], KEY_PARTIAL: []}

        # Act
        result = summarize_outcomes(records, blocked)

        # Assert
        self.assertEqual(set(result), EXPECTED_TOP_LEVEL_KEYS)
        self.assertEqual(result.get(KEY_AGENT_FAILURES), [])
        self.assertEqual(result.get(KEY_INFRASTRUCTURE_BLOCKS), [])
        self.assertEqual(result.get(KEY_FORMAT_MISMATCHES), [])
        self.assertEqual(result.get(KEY_PASSES), expected_passes)

    def test_SummarizeOutcomes_FullPass_ListsRunUnderPassesFull(self) -> None:
        # Arrange
        record = self._make_full_pass(run_index=2)
        expected_run = self._run_label(2)

        # Act
        result = summarize_outcomes([record])

        # Assert
        passes = result.get(KEY_PASSES, {})
        self.assertEqual(passes.get(KEY_FULL), [expected_run])
        self.assertEqual(passes.get(KEY_PARTIAL), [])
        self.assertEqual(result.get(KEY_AGENT_FAILURES), [])

    def test_SummarizeOutcomes_PartialScoreAboveZeroBelowOne_ListsRunUnderPassesPartial(
        self,
    ) -> None:
        # Arrange
        record = self._make_record(
            score=0.5,
            passed=False,
            grader_passes=(True, False),
        )
        expected_run = self._run_label()

        # Act
        result = summarize_outcomes([record])

        # Assert
        passes = result.get(KEY_PASSES, {})
        self.assertEqual(passes.get(KEY_PARTIAL), [expected_run])
        self.assertEqual(passes.get(KEY_FULL), [])
        self.assertEqual(result.get(KEY_AGENT_FAILURES), [])

    def test_SummarizeOutcomes_RateLimitedTrace_ListsInfrastructureBlockReasonRateLimited(
        self,
    ) -> None:
        # Arrange
        record = self._make_graders_failed(
            exit_status=1,
            tool_calls=0,
            final_message="",
            rate_limited=True,
        )
        expected_blocks = [{"run": self._run_label(), "reason": REASON_RATE_LIMITED}]

        # Act
        result = summarize_outcomes([record])

        # Assert
        self.assertEqual(result.get(KEY_INFRASTRUCTURE_BLOCKS), expected_blocks)
        self.assertEqual(result.get(KEY_AGENT_FAILURES), [])

    def test_SummarizeOutcomes_TimedOutNoToolCallBlankMessage_ListsInfrastructureBlock(
        self,
    ) -> None:
        # Arrange
        record = self._make_graders_failed(
            exit_status=-1,
            timed_out=True,
            tool_calls=0,
            final_message="",
        )
        expected_run = self._run_label()
        expected_reason = REASON_TIMED_OUT

        # Act
        result = summarize_outcomes([record])

        # Assert
        blocks = result.get(KEY_INFRASTRUCTURE_BLOCKS, [])
        self.assertEqual(self._runs_of(blocks), [expected_run])
        self.assertEqual(blocks[0].get("reason"), expected_reason)
        self.assertEqual(result.get(KEY_AGENT_FAILURES), [])

    def test_SummarizeOutcomes_NonZeroExitNoToolCallBlankMessage_ListsInfrastructureBlock(
        self,
    ) -> None:
        # Arrange
        record = self._make_graders_failed(
            exit_status=2,
            tool_calls=0,
            final_message="",
        )
        expected_run = self._run_label()
        expected_reason = REASON_EXIT_STATUS

        # Act
        result = summarize_outcomes([record])

        # Assert
        blocks = result.get(KEY_INFRASTRUCTURE_BLOCKS, [])
        self.assertEqual(self._runs_of(blocks), [expected_run])
        self.assertEqual(blocks[0].get("reason"), expected_reason)
        self.assertEqual(result.get(KEY_AGENT_FAILURES), [])

    def test_SummarizeOutcomes_ZeroExitWhitespaceOnlyMessageNoToolCall_ListsHarnessFormatMismatch(
        self,
    ) -> None:
        # Arrange
        record = self._make_record(
            exit_status=0,
            tool_calls=0,
            final_message=" \n",
            score=1.0,
            passed=True,
            grader_passes=(True,),
        )
        expected_run = self._run_label()

        # Act
        result = summarize_outcomes([record])

        # Assert
        self.assertEqual(self._runs_of(result.get(KEY_FORMAT_MISMATCHES, [])), [expected_run])
        self.assertEqual(result.get(KEY_INFRASTRUCTURE_BLOCKS), [])
        self.assertEqual(result.get(KEY_PASSES, {}).get(KEY_FULL), [])

    def test_SummarizeOutcomes_ZeroExitNoToolCallBlankMessage_ListsHarnessFormatMismatch(
        self,
    ) -> None:
        # Arrange
        record = self._make_record(
            exit_status=0,
            tool_calls=0,
            final_message="",
            score=1.0,
            passed=True,
            grader_passes=(True,),
        )
        expected_run = self._run_label()

        # Act
        result = summarize_outcomes([record])

        # Assert
        self.assertEqual(self._runs_of(result.get(KEY_FORMAT_MISMATCHES, [])), [expected_run])
        self.assertEqual(result.get(KEY_INFRASTRUCTURE_BLOCKS), [])
        self.assertEqual(result.get(KEY_PASSES, {}).get(KEY_FULL), [])

    def test_SummarizeOutcomes_UnscoredRunWithOutput_IsListedNowhere(self) -> None:
        # Arrange
        record = self._make_record(
            exit_status=0,
            tool_calls=1,
            final_message="ok",
            score=None,
            passed=None,
            unscored=True,
            grader_passes=(),
        )
        expected_empty_lists = [[], [], []]

        # Act
        result = summarize_outcomes([record])

        # Assert
        actual_lists = [
            result.get(KEY_AGENT_FAILURES),
            result.get(KEY_INFRASTRUCTURE_BLOCKS),
            result.get(KEY_FORMAT_MISMATCHES),
        ]
        self.assertEqual(actual_lists, expected_empty_lists)
        self.assertEqual(result.get(KEY_PASSES), {KEY_FULL: [], KEY_PARTIAL: []})


class TestSummarizeOutcomesAgentFailureReasons(_OutcomeFixtureMixin, unittest.TestCase):
    """Verify the agent failure reason strings for timed out, exit status and graders failed."""

    def test_SummarizeOutcomes_TimedOutWithToolCall_AgentFailureReasonTimedOut(self) -> None:
        # Arrange
        record = self._make_graders_failed(
            exit_status=-1,
            timed_out=True,
            tool_calls=1,
            final_message="nope",
        )
        expected_failures = [{"run": self._run_label(), "reason": REASON_TIMED_OUT}]

        # Act
        result = summarize_outcomes([record])

        # Assert
        self.assertEqual(result.get(KEY_AGENT_FAILURES), expected_failures)
        self.assertEqual(result.get(KEY_INFRASTRUCTURE_BLOCKS), [])

    def test_SummarizeOutcomes_NonZeroExitWithToolCall_AgentFailureReasonExitStatus(self) -> None:
        # Arrange
        record = self._make_graders_failed(
            exit_status=3,
            tool_calls=1,
            final_message="nope",
        )
        expected_failures = [{"run": self._run_label(), "reason": REASON_EXIT_STATUS}]

        # Act
        result = summarize_outcomes([record])

        # Assert
        self.assertEqual(result.get(KEY_AGENT_FAILURES), expected_failures)
        self.assertEqual(result.get(KEY_INFRASTRUCTURE_BLOCKS), [])

    def test_SummarizeOutcomes_ZeroExitNoGraderPassed_AgentFailureReasonGradersFailed(
        self,
    ) -> None:
        # Arrange
        record = self._make_graders_failed(
            exit_status=0,
            tool_calls=1,
            final_message="nope",
        )
        expected_failures = [{"run": self._run_label(), "reason": REASON_GRADERS_FAILED}]

        # Act
        result = summarize_outcomes([record])

        # Assert
        self.assertEqual(result.get(KEY_AGENT_FAILURES), expected_failures)
        self.assertEqual(result.get(KEY_PASSES, {}).get(KEY_PARTIAL), [])


class TestSummarizeOutcomesCheckOrder(_OutcomeFixtureMixin, unittest.TestCase):
    """Verify a run lands in the first matching category of the fixed check order."""

    def test_SummarizeOutcomes_RateLimitWithToolCall_InfrastructureBeforeAgentFailure(
        self,
    ) -> None:
        # Arrange
        record = self._make_graders_failed(
            exit_status=1,
            tool_calls=1,
            final_message="nope",
            rate_limited=True,
        )
        expected_blocks = [{"run": self._run_label(), "reason": REASON_RATE_LIMITED}]

        # Act
        result = summarize_outcomes([record])

        # Assert
        self.assertEqual(result.get(KEY_INFRASTRUCTURE_BLOCKS), expected_blocks)
        self.assertEqual(result.get(KEY_AGENT_FAILURES), [])

    def test_SummarizeOutcomes_ZeroExitBlankNoToolUnscored_MismatchBeforeUnscored(self) -> None:
        # Arrange
        record = self._make_record(
            exit_status=0,
            tool_calls=0,
            final_message="",
            score=None,
            passed=None,
            unscored=True,
            grader_passes=(),
        )
        expected_run = self._run_label()

        # Act
        result = summarize_outcomes([record])

        # Assert
        self.assertEqual(self._runs_of(result.get(KEY_FORMAT_MISMATCHES, [])), [expected_run])
        self.assertEqual(result.get(KEY_AGENT_FAILURES), [])
        self.assertEqual(result.get(KEY_INFRASTRUCTURE_BLOCKS), [])

    def test_SummarizeOutcomes_TimedOutWithPartialScore_AgentFailureBeforePartialPass(
        self,
    ) -> None:
        # Arrange
        record = self._make_record(
            exit_status=-1,
            timed_out=True,
            tool_calls=1,
            final_message="ok",
            score=0.5,
            passed=False,
            grader_passes=(True, False),
        )
        expected_failures = [{"run": self._run_label(), "reason": REASON_TIMED_OUT}]

        # Act
        result = summarize_outcomes([record])

        # Assert
        self.assertEqual(result.get(KEY_AGENT_FAILURES), expected_failures)
        self.assertEqual(result.get(KEY_PASSES, {}).get(KEY_PARTIAL), [])

    def test_SummarizeOutcomes_MixedRecords_EachRunInExactlyOneCategory(self) -> None:
        # Arrange
        records = [
            self._make_full_pass(run_index=0),
            self._make_record(
                run_index=1,
                score=0.5,
                passed=False,
                grader_passes=(True, False),
            ),
            self._make_graders_failed(run_index=2),
            self._make_graders_failed(run_index=3, exit_status=-1, timed_out=True),
            self._make_graders_failed(run_index=4, tool_calls=0, final_message=""),
            self._make_graders_failed(run_index=5, rate_limited=True, exit_status=1, tool_calls=0),
        ]
        expected_label_count = 6

        # Act
        result = summarize_outcomes(records)

        # Assert
        placed_runs: list[str] = []
        placed_runs.extend(self._runs_of(result.get(KEY_AGENT_FAILURES, [])))
        placed_runs.extend(self._runs_of(result.get(KEY_INFRASTRUCTURE_BLOCKS, [])))
        placed_runs.extend(self._runs_of(result.get(KEY_FORMAT_MISMATCHES, [])))
        passes = result.get(KEY_PASSES, {})
        placed_runs.extend(passes.get(KEY_FULL, []))
        placed_runs.extend(passes.get(KEY_PARTIAL, []))
        self.assertEqual(len(placed_runs), expected_label_count)
        self.assertEqual(len(set(placed_runs)), expected_label_count)


class TestSummarizeOutcomesBlockedRuns(_OutcomeFixtureMixin, unittest.TestCase):
    """Verify blocked RunKeys from the invocation appear as rate limited infrastructure blocks."""

    def test_SummarizeOutcomes_BlockedRunKeyWithJudge_ListsRunLabelWithoutJudgeAsRateLimited(
        self,
    ) -> None:
        # Arrange
        blocked = (
            RunKey(
                case_id="case-b",
                harness="opencode",
                arm="without",
                run_index=3,
                judge="claude",
            ),
        )
        expected_blocks = [{"run": "case-b/opencode/without#3", "reason": REASON_RATE_LIMITED}]

        # Act
        result = summarize_outcomes([], blocked)

        # Assert
        self.assertEqual(result.get(KEY_INFRASTRUCTURE_BLOCKS), expected_blocks)
        self.assertEqual(result.get(KEY_AGENT_FAILURES), [])
        self.assertEqual(result.get(KEY_FORMAT_MISMATCHES), [])

    def test_SummarizeOutcomes_SameBlockedRunKeyTwice_ListsRunOnce(self) -> None:
        # Arrange
        repeated_key = RunKey(
            case_id="case-b",
            harness="opencode",
            arm="without",
            run_index=3,
            judge="none",
        )
        blocked = (repeated_key, repeated_key)
        expected_blocks = [{"run": "case-b/opencode/without#3", "reason": REASON_RATE_LIMITED}]

        # Act
        result = summarize_outcomes([], blocked)

        # Assert
        self.assertEqual(result.get(KEY_INFRASTRUCTURE_BLOCKS), expected_blocks)


if __name__ == "__main__":
    unittest.main()
