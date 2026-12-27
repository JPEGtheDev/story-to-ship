"""Unit tests for aggregate reporting and plain-ASCII comparison tables."""

from __future__ import annotations

import json
import re
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from tools.eval_runner.contracts import (
    SCHEMA_VERSION,
    AggregateReport,
    CanonicalTrace,
    CheckpointRecord,
    GraderResult,
    RunKey,
    ToolInvocation,
)
from tools.eval_runner.report import (
    REPORT_FILENAME,
    build_aggregate_report,
    render_comparison_table,
    write_report,
)


class _ReportFixtureMixin:
    """Helpers for constructing CheckpointRecord and AggregateReport fixtures."""

    def _create_temp_dir(self) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return Path(tmp.name)

    def _make_record(
        self,
        *,
        case_id: str = "case-alpha",
        harness: str = "claude",
        arm: str = "with",
        run_index: int = 0,
        judge: str = "none",
        score: float | None = 1.0,
        passed: bool | None = True,
        unscored: bool = False,
        exit_status: int = 0,
        timed_out: bool = False,
        grader_results: tuple[GraderResult, ...] | None = None,
        timestamp: str = "2026-12-15T05:00:00Z",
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
            tool_invocations=(
                ToolInvocation(tool="Read", input={"file_path": "README.md"}),
            ),
            assistant_final_message="Completed task.",
            full_trace_text="assistant: Completed task.",
            rate_limited=False,
            timed_out=timed_out,
            workspace_snapshot=None,
            duration_seconds=1.0,
            schema_version=SCHEMA_VERSION,
        )
        resolved_graders = (
            grader_results
            if grader_results is not None
            else (
                GraderResult(
                    name="check-output",
                    grader_type="regex",
                    passed=passed,
                    skipped=False,
                    details="ok" if passed else "failed",
                    votes=(),
                ),
            )
        )
        return CheckpointRecord(
            run_key=run_key,
            trace=trace,
            grader_results=resolved_graders,
            score=score,
            passed=passed,
            unscored=unscored,
            timestamp=timestamp,
            schema_version=SCHEMA_VERSION,
        )


class TestBuildAggregateReportGrouping(_ReportFixtureMixin, unittest.TestCase):
    """Verify grouping, metadata, and per-harness summary aggregation."""

    def test_BuildAggregateReport_MultipleHarnessesAndArms_GroupsRunsAndPopulatesSummary(self) -> None:
        # Arrange
        skipped_grader = GraderResult(
            name="llm-rubric",
            grader_type="llm",
            passed=None,
            skipped=True,
            details="judge=none",
            votes=(),
        )
        scored_pass = GraderResult(
            name="check-output",
            grader_type="regex",
            passed=True,
            skipped=False,
            details="matched",
            votes=(),
        )
        scored_fail = GraderResult(
            name="check-output",
            grader_type="regex",
            passed=False,
            skipped=False,
            details="missed",
            votes=(),
        )
        records = [
            self._make_record(
                case_id="case-alpha",
                harness="claude",
                arm="with",
                run_index=0,
                score=1.0,
                passed=True,
                grader_results=(scored_pass, skipped_grader),
            ),
            self._make_record(
                case_id="case-alpha",
                harness="claude",
                arm="with",
                run_index=1,
                score=0.5,
                passed=False,
                grader_results=(scored_fail,),
            ),
            self._make_record(
                case_id="case-alpha",
                harness="claude",
                arm="without",
                run_index=0,
                score=0.0,
                passed=False,
                grader_results=(scored_fail,),
            ),
            self._make_record(
                case_id="case-alpha",
                harness="agy",
                arm="with",
                run_index=0,
                score=1.0,
                passed=True,
                grader_results=(scored_pass,),
            ),
            self._make_record(
                case_id="case-beta",
                harness="agy",
                arm="with",
                run_index=0,
                score=1.0,
                passed=True,
                grader_results=(scored_pass,),
            ),
        ]
        expected_schema_version = SCHEMA_VERSION
        expected_threshold = 0.75
        expected_total_runs = 5
        expected_skipped_cases = ("case-skipped",)
        expected_claude_with = {
            "runs": 2,
            "scored_runs": 2,
            "unscored_runs": 0,
            "errored_runs": 0,
            "timed_out_runs": 0,
            "passed_runs": 1,
            "pass_rate": 0.5,
            "mean_score": 0.75,
            "skipped_graders": ["llm-rubric"],
            "skipped_grader_count": 1,
            "skipped_grader_counts": {"llm-rubric": 1},
        }
        expected_agy_alpha_runs = 1
        expected_agy_beta_passed = 1
        expected_agy_summary_runs = 2
        expected_agy_summary_pass_rate = 1.0
        expected_claude_summary_runs = 3
        expected_claude_summary_passed = 1

        # Act
        report = build_aggregate_report(
            records,
            threshold=expected_threshold,
            skipped_cases=expected_skipped_cases,
        )

        # Assert
        self.assertEqual(report.schema_version, expected_schema_version)
        self.assertTrue(report.timestamp)
        parsed_timestamp = datetime.fromisoformat(report.timestamp.replace("Z", "+00:00"))
        self.assertEqual(parsed_timestamp.tzinfo, timezone.utc)
        self.assertEqual(report.threshold, expected_threshold)
        self.assertEqual(report.total_runs, expected_total_runs)
        self.assertEqual(report.skipped_cases, expected_skipped_cases)
        self.assertEqual(report.cases["case-alpha"]["claude"]["with"], expected_claude_with)
        self.assertEqual(
            report.cases["case-alpha"]["agy"]["with"]["runs"],
            expected_agy_alpha_runs,
        )
        self.assertEqual(
            report.cases["case-beta"]["agy"]["with"]["passed_runs"],
            expected_agy_beta_passed,
        )
        by_harness = report.summary["by_harness"]
        self.assertEqual(by_harness["claude"]["runs"], expected_claude_summary_runs)
        self.assertEqual(by_harness["claude"]["passed_runs"], expected_claude_summary_passed)
        self.assertEqual(by_harness["agy"]["runs"], expected_agy_summary_runs)
        self.assertEqual(by_harness["agy"]["pass_rate"], expected_agy_summary_pass_rate)

    def test_BuildAggregateReport_EmptyRecords_ReturnsValidPartialReport(self) -> None:
        # Arrange
        records: list[CheckpointRecord] = []
        expected_threshold = 0.9
        expected_skipped = ("case-rate-limited",)
        expected_total_runs = 0
        expected_cases: dict[str, object] = {}
        expected_meets_threshold = True
        expected_by_harness: dict[str, object] = {}

        # Act
        report = build_aggregate_report(
            records,
            threshold=expected_threshold,
            skipped_cases=expected_skipped,
        )

        # Assert
        self.assertEqual(report.schema_version, SCHEMA_VERSION)
        self.assertTrue(report.timestamp)
        self.assertEqual(report.threshold, expected_threshold)
        self.assertEqual(report.total_runs, expected_total_runs)
        self.assertEqual(report.cases, expected_cases)
        self.assertEqual(report.meets_threshold, expected_meets_threshold)
        self.assertEqual(report.skipped_cases, expected_skipped)
        self.assertEqual(report.summary["by_harness"], expected_by_harness)

    def test_BuildAggregateReport_MultipleSkippedGradersAcrossRuns_AccumulatesGroupHarnessAndSummaryCounts(self) -> None:
        # Arrange
        skipped_quality = GraderResult(
            name="llm-quality",
            grader_type="llm",
            passed=None,
            skipped=True,
            details="judge=none",
            votes=(),
        )
        skipped_style = GraderResult(
            name="llm-style",
            grader_type="llm",
            passed=None,
            skipped=True,
            details="judge=none",
            votes=(),
        )
        skipped_safety = GraderResult(
            name="llm-safety",
            grader_type="llm",
            passed=None,
            skipped=True,
            details="judge=none",
            votes=(),
        )
        scored_pass = GraderResult(
            name="check-output",
            grader_type="regex",
            passed=True,
            skipped=False,
            details="ok",
            votes=(),
        )
        records = [
            self._make_record(
                case_id="case-alpha",
                harness="claude",
                arm="with",
                run_index=0,
                score=1.0,
                passed=True,
                grader_results=(scored_pass, skipped_quality),
            ),
            self._make_record(
                case_id="case-alpha",
                harness="claude",
                arm="with",
                run_index=1,
                score=1.0,
                passed=True,
                grader_results=(scored_pass, skipped_quality, skipped_style),
            ),
            self._make_record(
                case_id="case-alpha",
                harness="claude",
                arm="without",
                run_index=0,
                score=1.0,
                passed=True,
                grader_results=(scored_pass, skipped_quality),
            ),
            self._make_record(
                case_id="case-alpha",
                harness="agy",
                arm="with",
                run_index=0,
                score=1.0,
                passed=True,
                grader_results=(scored_pass, skipped_safety),
            ),
        ]
        expected_arm_skipped_graders = ["llm-quality", "llm-style"]
        expected_arm_skipped_count = 3
        expected_arm_skipped_counts = {"llm-quality": 2, "llm-style": 1}
        expected_claude_skipped_count = 4
        expected_claude_skipped_counts = {"llm-quality": 3, "llm-style": 1}
        expected_summary_skipped_count = 5
        expected_summary_skipped_counts = {
            "llm-quality": 3,
            "llm-safety": 1,
            "llm-style": 1,
        }

        # Act
        report = build_aggregate_report(records, threshold=0.8)

        # Assert
        arm_stats = report.cases["case-alpha"]["claude"]["with"]
        self.assertEqual(arm_stats["skipped_graders"], expected_arm_skipped_graders)
        self.assertEqual(arm_stats["skipped_grader_count"], expected_arm_skipped_count)
        self.assertEqual(arm_stats["skipped_grader_counts"], expected_arm_skipped_counts)
        claude_summary = report.summary["by_harness"]["claude"]
        self.assertEqual(
            claude_summary["skipped_grader_count"],
            expected_claude_skipped_count,
        )
        self.assertEqual(
            claude_summary["skipped_grader_counts"],
            expected_claude_skipped_counts,
        )
        self.assertEqual(
            report.summary["skipped_grader_count"],
            expected_summary_skipped_count,
        )
        self.assertEqual(
            report.summary["skipped_grader_counts"],
            expected_summary_skipped_counts,
        )

    def test_BuildAggregateReport_EmptyRecords_SetsZeroSkippedGraderCountsInSummary(self) -> None:
        # Arrange
        records: list[CheckpointRecord] = []
        expected_skipped_grader_count = 0
        expected_skipped_grader_counts: dict[str, int] = {}

        # Act
        report = build_aggregate_report(records, threshold=1.0)

        # Assert
        self.assertEqual(
            report.summary["skipped_grader_count"],
            expected_skipped_grader_count,
        )
        self.assertEqual(
            report.summary["skipped_grader_counts"],
            expected_skipped_grader_counts,
        )

    def test_BuildAggregateReport_EmptyRecords_SetsZeroErroredAndTimedOutCounts(self) -> None:
        # Arrange
        records: list[CheckpointRecord] = []
        expected_errored_runs = 0
        expected_timed_out_runs = 0

        # Act
        report = build_aggregate_report(records, threshold=1.0)

        # Assert
        self.assertEqual(report.summary["errored_runs"], expected_errored_runs)
        self.assertEqual(report.summary["timed_out_runs"], expected_timed_out_runs)

    def test_BuildAggregateReport_TimeoutAndCrashRuns_TracksErroredAndTimedOutCounts(self) -> None:
        # Arrange
        records = [
            self._make_record(
                case_id="case-timeout",
                harness="claude",
                arm="with",
                run_index=0,
                score=1.0,
                passed=True,
                exit_status=0,
                timed_out=False,
            ),
            self._make_record(
                case_id="case-timeout",
                harness="claude",
                arm="with",
                run_index=1,
                score=0.0,
                passed=False,
                exit_status=-1,
                timed_out=True,
            ),
            self._make_record(
                case_id="case-crash",
                harness="agy",
                arm="with",
                run_index=0,
                score=0.0,
                passed=False,
                exit_status=1,
                timed_out=False,
            ),
        ]
        expected_claude_errored = 1
        expected_claude_timed_out = 1
        expected_agy_errored = 1
        expected_agy_timed_out = 0
        expected_summary_errored = 2
        expected_summary_timed_out = 1

        # Act
        report = build_aggregate_report(records, threshold=0.0)

        # Assert
        claude_case = report.cases["case-timeout"]["claude"]["with"]
        agy_case = report.cases["case-crash"]["agy"]["with"]
        self.assertEqual(claude_case["errored_runs"], expected_claude_errored)
        self.assertEqual(claude_case["timed_out_runs"], expected_claude_timed_out)
        self.assertEqual(agy_case["errored_runs"], expected_agy_errored)
        self.assertEqual(agy_case["timed_out_runs"], expected_agy_timed_out)
        by_harness = report.summary["by_harness"]
        self.assertEqual(by_harness["claude"]["errored_runs"], expected_claude_errored)
        self.assertEqual(by_harness["claude"]["timed_out_runs"], expected_claude_timed_out)
        self.assertEqual(by_harness["agy"]["errored_runs"], expected_agy_errored)
        self.assertEqual(by_harness["agy"]["timed_out_runs"], expected_agy_timed_out)
        self.assertEqual(report.summary["errored_runs"], expected_summary_errored)
        self.assertEqual(report.summary["timed_out_runs"], expected_summary_timed_out)


class TestBuildAggregateReportAblationDelta(_ReportFixtureMixin, unittest.TestCase):
    """Verify with-minus-without ablation delta calculations."""

    def test_BuildAggregateReport_BothArmsPresent_ComputesCaseAndHarnessDeltas(self) -> None:
        # Arrange
        records = [
            self._make_record(
                case_id="case-alpha",
                harness="claude",
                arm="with",
                run_index=0,
                score=1.0,
                passed=True,
            ),
            self._make_record(
                case_id="case-alpha",
                harness="claude",
                arm="without",
                run_index=0,
                score=0.25,
                passed=False,
            ),
            self._make_record(
                case_id="case-beta",
                harness="claude",
                arm="with",
                run_index=0,
                score=0.8,
                passed=True,
            ),
            self._make_record(
                case_id="case-beta",
                harness="claude",
                arm="without",
                run_index=0,
                score=0.6,
                passed=False,
            ),
        ]
        expected_alpha_delta = 0.75
        expected_beta_delta = 0.2
        expected_harness_delta = 0.475

        # Act
        report = build_aggregate_report(records, threshold=0.8)

        # Assert
        self.assertAlmostEqual(
            report.cases["case-alpha"]["claude"]["ablation_delta"],
            expected_alpha_delta,
        )
        self.assertAlmostEqual(
            report.cases["case-beta"]["claude"]["ablation_delta"],
            expected_beta_delta,
        )
        self.assertAlmostEqual(
            report.summary["by_harness"]["claude"]["ablation_delta"],
            expected_harness_delta,
        )

    def test_BuildAggregateReport_SingleArmOnly_LeavesAblationDeltaNone(self) -> None:
        # Arrange
        records = [
            self._make_record(
                case_id="case-alpha",
                harness="claude",
                arm="with",
                run_index=0,
                score=1.0,
                passed=True,
            ),
            self._make_record(
                case_id="case-alpha",
                harness="agy",
                arm="without",
                run_index=0,
                score=0.5,
                passed=False,
            ),
        ]
        expected_delta = None

        # Act
        report = build_aggregate_report(records, threshold=0.8)

        # Assert
        self.assertIs(report.cases["case-alpha"]["claude"]["ablation_delta"], expected_delta)
        self.assertIs(report.cases["case-alpha"]["agy"]["ablation_delta"], expected_delta)
        self.assertIs(report.summary["by_harness"]["claude"]["ablation_delta"], expected_delta)
        self.assertIs(report.summary["by_harness"]["agy"]["ablation_delta"], expected_delta)


class TestBuildAggregateReportThresholdAndUnscored(_ReportFixtureMixin, unittest.TestCase):
    """Verify meets_threshold gating and unscored run accounting."""

    def test_BuildAggregateReport_WithArmPassesAndWithoutArmFails_MeetsThreshold(self) -> None:
        # Arrange
        records = [
            self._make_record(
                case_id="case-alpha",
                harness="claude",
                arm="with",
                run_index=0,
                score=1.0,
                passed=True,
            ),
            self._make_record(
                case_id="case-alpha",
                harness="claude",
                arm="without",
                run_index=0,
                score=0.0,
                passed=False,
            ),
        ]
        expected_meets_threshold = True

        # Act
        report = build_aggregate_report(records, threshold=0.8)

        # Assert
        self.assertEqual(report.meets_threshold, expected_meets_threshold)

    def test_BuildAggregateReport_WithoutArmOnlyBelowThreshold_FailsThreshold(self) -> None:
        # Arrange
        records = [
            self._make_record(
                case_id="case-alpha",
                harness="claude",
                arm="without",
                run_index=0,
                score=0.25,
                passed=False,
            ),
        ]
        expected_meets_threshold = False

        # Act
        report = build_aggregate_report(records, threshold=0.8)

        # Assert
        self.assertEqual(report.meets_threshold, expected_meets_threshold)

    def test_BuildAggregateReport_WithoutArmOnlyAtOrAboveThreshold_MeetsThreshold(self) -> None:
        # Arrange
        records = [
            self._make_record(
                case_id="case-alpha",
                harness="claude",
                arm="without",
                run_index=0,
                score=1.0,
                passed=True,
            ),
        ]
        expected_meets_threshold = True

        # Act
        report = build_aggregate_report(records, threshold=0.8)

        # Assert
        self.assertEqual(report.meets_threshold, expected_meets_threshold)

    def test_BuildAggregateReport_ScoredWithArmBelowThreshold_FailsThreshold(self) -> None:
        # Arrange
        records = [
            self._make_record(
                case_id="case-alpha",
                harness="claude",
                arm="with",
                run_index=0,
                score=1.0,
                passed=True,
            ),
            self._make_record(
                case_id="case-alpha",
                harness="claude",
                arm="with",
                run_index=1,
                score=0.4,
                passed=False,
            ),
        ]
        expected_meets_threshold = False

        # Act
        report = build_aggregate_report(records, threshold=0.8)

        # Assert
        self.assertEqual(report.meets_threshold, expected_meets_threshold)

    def test_BuildAggregateReport_AllRunsUnscored_PreservesMeetsThresholdAndCountsUnscored(self) -> None:
        # Arrange
        skipped_llm = GraderResult(
            name="llm-quality",
            grader_type="llm",
            passed=None,
            skipped=True,
            details="judge=none",
            votes=(),
        )
        records = [
            self._make_record(
                case_id="case-llm-only",
                harness="claude",
                arm="with",
                run_index=0,
                score=None,
                passed=None,
                unscored=True,
                grader_results=(skipped_llm,),
            ),
            self._make_record(
                case_id="case-llm-only",
                harness="claude",
                arm="with",
                run_index=1,
                score=None,
                passed=None,
                unscored=True,
                grader_results=(skipped_llm,),
            ),
        ]
        expected_arm_stats = {
            "runs": 2,
            "scored_runs": 0,
            "unscored_runs": 2,
            "errored_runs": 0,
            "timed_out_runs": 0,
            "passed_runs": 0,
            "pass_rate": None,
            "mean_score": None,
            "skipped_graders": ["llm-quality"],
            "skipped_grader_count": 2,
            "skipped_grader_counts": {"llm-quality": 2},
        }
        expected_meets_threshold = True

        # Act
        report = build_aggregate_report(records, threshold=1.0)

        # Assert
        self.assertEqual(report.meets_threshold, expected_meets_threshold)
        self.assertEqual(
            report.cases["case-llm-only"]["claude"]["with"],
            expected_arm_stats,
        )

    def test_BuildAggregateReport_MixedScoredAndUnscoredWithRuns_ExcludesUnscoredFromThreshold(self) -> None:
        # Arrange
        skipped_llm = GraderResult(
            name="llm-quality",
            grader_type="llm",
            passed=None,
            skipped=True,
            details="judge=none",
            votes=(),
        )
        records = [
            self._make_record(
                case_id="case-scored",
                harness="claude",
                arm="with",
                run_index=0,
                score=1.0,
                passed=True,
            ),
            self._make_record(
                case_id="case-unscored",
                harness="claude",
                arm="with",
                run_index=0,
                score=None,
                passed=None,
                unscored=True,
                grader_results=(skipped_llm,),
            ),
        ]
        expected_meets_threshold = True
        expected_unscored_runs = 1
        expected_skipped_graders = ["llm-quality"]

        # Act
        report = build_aggregate_report(records, threshold=1.0)

        # Assert
        self.assertEqual(report.meets_threshold, expected_meets_threshold)
        self.assertEqual(
            report.cases["case-unscored"]["claude"]["with"]["unscored_runs"],
            expected_unscored_runs,
        )
        self.assertEqual(
            report.cases["case-unscored"]["claude"]["with"]["skipped_graders"],
            expected_skipped_graders,
        )

    def test_BuildAggregateReport_MixedScoredAndUnscoredInSameGroup_DividesRatesByScoredRuns(self) -> None:
        # Arrange
        skipped_llm = GraderResult(
            name="llm-quality",
            grader_type="llm",
            passed=None,
            skipped=True,
            details="judge=none",
            votes=(),
        )
        scored_pass = GraderResult(
            name="check-output",
            grader_type="regex",
            passed=True,
            skipped=False,
            details="ok",
            votes=(),
        )
        scored_fail = GraderResult(
            name="check-output",
            grader_type="regex",
            passed=False,
            skipped=False,
            details="fail",
            votes=(),
        )
        records = [
            self._make_record(
                case_id="case-mixed",
                harness="claude",
                arm="with",
                run_index=0,
                score=1.0,
                passed=True,
                grader_results=(scored_pass,),
            ),
            self._make_record(
                case_id="case-mixed",
                harness="claude",
                arm="with",
                run_index=1,
                score=0.5,
                passed=False,
                grader_results=(scored_fail,),
            ),
            self._make_record(
                case_id="case-mixed",
                harness="claude",
                arm="with",
                run_index=2,
                score=None,
                passed=None,
                unscored=True,
                grader_results=(skipped_llm,),
            ),
            self._make_record(
                case_id="case-mixed",
                harness="claude",
                arm="with",
                run_index=3,
                score=None,
                passed=None,
                unscored=True,
                grader_results=(skipped_llm,),
            ),
        ]
        expected_runs = 4
        expected_scored_runs = 2
        expected_unscored_runs = 2
        expected_passed_runs = 1
        expected_pass_rate = 0.5
        expected_mean_score = 0.75

        # Act
        report = build_aggregate_report(records, threshold=0.5)

        # Assert
        group_stats = report.cases["case-mixed"]["claude"]["with"]
        self.assertEqual(group_stats["runs"], expected_runs)
        self.assertEqual(group_stats["scored_runs"], expected_scored_runs)
        self.assertEqual(group_stats["unscored_runs"], expected_unscored_runs)
        self.assertEqual(group_stats["passed_runs"], expected_passed_runs)
        self.assertAlmostEqual(group_stats["pass_rate"], expected_pass_rate)
        self.assertAlmostEqual(group_stats["mean_score"], expected_mean_score)
        harness_summary = report.summary["by_harness"]["claude"]
        self.assertAlmostEqual(harness_summary["pass_rate"], expected_pass_rate)
        self.assertAlmostEqual(harness_summary["mean_score"], expected_mean_score)
        self.assertAlmostEqual(report.summary["pass_rate"], expected_pass_rate)
        self.assertAlmostEqual(report.summary["mean_score"], expected_mean_score)

    def test_BuildAggregateReport_StaleErroredRecordsAcrossHarnesses_TreatedAsScoredFailures(self) -> None:
        # Arrange
        records = [
            self._make_record(
                case_id="case-stale",
                harness="claude",
                arm="with",
                run_index=0,
                score=1.0,
                passed=True,
                unscored=False,
                exit_status=0,
                timed_out=False,
            ),
            self._make_record(
                case_id="case-stale",
                harness="claude",
                arm="with",
                run_index=1,
                score=1.0,
                passed=True,
                unscored=False,
                exit_status=1,
                timed_out=False,
            ),
            self._make_record(
                case_id="case-stale",
                harness="agy",
                arm="with",
                run_index=0,
                score=None,
                passed=None,
                unscored=True,
                exit_status=-1,
                timed_out=True,
            ),
            self._make_record(
                case_id="case-stale",
                harness="opencode",
                arm="with",
                run_index=0,
                score=1.0,
                passed=True,
                unscored=False,
                exit_status=0,
                timed_out=True,
            ),
        ]
        expected_meets_threshold = False
        expected_claude_scored = 2
        expected_claude_unscored = 0
        expected_claude_passed = 1
        expected_claude_mean_score = 0.5
        expected_single_errored_scored = 1
        expected_single_errored_unscored = 0
        expected_single_errored_passed = 0
        expected_single_errored_mean_score = 0.0
        expected_summary_scored = 4
        expected_summary_unscored = 0
        expected_summary_passed = 1
        expected_summary_mean_score = 0.25

        # Act
        report = build_aggregate_report(records, threshold=0.5)

        # Assert
        self.assertEqual(report.meets_threshold, expected_meets_threshold)
        by_harness = report.summary["by_harness"]
        self.assertEqual(by_harness["claude"]["scored_runs"], expected_claude_scored)
        self.assertEqual(by_harness["claude"]["unscored_runs"], expected_claude_unscored)
        self.assertEqual(by_harness["claude"]["passed_runs"], expected_claude_passed)
        self.assertAlmostEqual(by_harness["claude"]["mean_score"], expected_claude_mean_score)
        for harness in ("agy", "opencode"):
            with self.subTest(harness=harness):
                self.assertEqual(by_harness[harness]["scored_runs"], expected_single_errored_scored)
                self.assertEqual(by_harness[harness]["unscored_runs"], expected_single_errored_unscored)
                self.assertEqual(by_harness[harness]["passed_runs"], expected_single_errored_passed)
                self.assertAlmostEqual(by_harness[harness]["mean_score"], expected_single_errored_mean_score)
        self.assertEqual(report.summary["scored_runs"], expected_summary_scored)
        self.assertEqual(report.summary["unscored_runs"], expected_summary_unscored)
        self.assertEqual(report.summary["passed_runs"], expected_summary_passed)
        self.assertAlmostEqual(report.summary["mean_score"], expected_summary_mean_score)


class TestWriteReport(_ReportFixtureMixin, unittest.TestCase):
    """Verify deterministic ASCII JSON writing and round-trip fidelity."""

    def test_WriteReport_NestedFilePath_CreatesParentsWritesAsciiJsonAndRoundTrips(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        target_file = root / "nested" / "reports" / "custom-report.json"
        expected_report = AggregateReport(
            schema_version=SCHEMA_VERSION,
            timestamp="2026-12-15T06:00:00Z",
            threshold=0.8,
            meets_threshold=True,
            total_runs=1,
            cases={
                "case-alpha": {
                    "claude": {
                        "with": {
                            "runs": 1,
                            "scored_runs": 1,
                            "unscored_runs": 0,
                            "passed_runs": 1,
                            "pass_rate": 1.0,
                            "mean_score": 1.0,
                            "skipped_graders": [],
                            "reason": "caf\u00e9",
                        },
                        "ablation_delta": None,
                    }
                }
            },
            summary={"by_harness": {"claude": {"runs": 1, "ablation_delta": None}}},
            skipped_cases=("case-skipped",),
        )
        expected_trailing_newline = "\n"
        expected_indent_marker = "\n  "

        # Act
        written_path = write_report(expected_report, target_file)

        # Assert
        self.assertEqual(written_path, target_file)
        self.assertTrue(written_path.is_file())
        raw_text = written_path.read_text(encoding="utf-8")
        self.assertTrue(raw_text.isascii())
        self.assertTrue(raw_text.endswith(expected_trailing_newline))
        self.assertIn(expected_indent_marker, raw_text)
        parsed = AggregateReport.from_dict(json.loads(raw_text))
        self.assertEqual(parsed, expected_report)

    def test_WriteReport_DirectoryPath_WritesDefaultFilenameDeterministically(self) -> None:
        # Arrange
        target_dir = self._create_temp_dir() / "eval-out"
        target_dir.mkdir(parents=True, exist_ok=True)
        report = AggregateReport(
            schema_version=SCHEMA_VERSION,
            timestamp="2026-12-15T06:00:00Z",
            threshold=1.0,
            meets_threshold=True,
            total_runs=0,
            cases={},
            summary={"by_harness": {}},
            skipped_cases=(),
        )
        expected_path = target_dir / REPORT_FILENAME

        # Act
        first_path = write_report(report, target_dir)
        first_bytes = first_path.read_bytes()
        second_path = write_report(report, str(target_dir))
        second_bytes = second_path.read_bytes()

        # Assert
        self.assertEqual(first_path, expected_path)
        self.assertEqual(second_path, expected_path)
        self.assertEqual(first_bytes, second_bytes)

    def test_WriteReport_TrailingSlashNonexistentDirectory_CreatesDirectoryAndWritesDefaultFilename(self) -> None:
        # Arrange
        target_dir = self._create_temp_dir() / "new-eval-out"
        trailing_slash_path = f"{target_dir}/"
        report = AggregateReport(
            schema_version=SCHEMA_VERSION,
            timestamp="2026-12-15T06:00:00Z",
            threshold=1.0,
            meets_threshold=True,
            total_runs=0,
            cases={},
            summary={"by_harness": {}},
            skipped_cases=(),
        )
        expected_path = target_dir / REPORT_FILENAME

        # Act
        written_path = write_report(report, trailing_slash_path)

        # Assert
        self.assertEqual(written_path, expected_path)
        self.assertTrue(written_path.is_file())


class TestRenderComparisonTable(unittest.TestCase):
    """Verify plain-ASCII comparison table rendering."""

    def test_RenderComparisonTable_MultiHarnessWithDeltaUnscoredAndSkipped_RendersPlainAscii(self) -> None:
        # Arrange
        report = AggregateReport(
            schema_version=SCHEMA_VERSION,
            timestamp="2026-12-15T06:00:00Z",
            threshold=0.8,
            meets_threshold=True,
            total_runs=5,
            cases={
                "case-alpha": {
                    "claude": {
                        "with": {
                            "runs": 2,
                            "scored_runs": 2,
                            "unscored_runs": 0,
                            "passed_runs": 2,
                            "pass_rate": 1.0,
                            "mean_score": 0.75,
                            "skipped_graders": [],
                        },
                        "without": {
                            "runs": 2,
                            "scored_runs": 2,
                            "unscored_runs": 0,
                            "passed_runs": 0,
                            "pass_rate": 0.0,
                            "mean_score": 0.25,
                            "skipped_graders": [],
                        },
                        "ablation_delta": 0.5,
                    },
                    "agy": {
                        "with": {
                            "runs": 1,
                            "scored_runs": 0,
                            "unscored_runs": 1,
                            "passed_runs": 0,
                            "pass_rate": None,
                            "mean_score": None,
                            "skipped_graders": ["llm-rubric"],
                        },
                        "ablation_delta": None,
                    },
                },
            },
            summary={
                "by_harness": {
                    "claude": {
                        "runs": 4,
                        "scored_runs": 4,
                        "unscored_runs": 0,
                        "passed_runs": 2,
                        "pass_rate": 0.5,
                        "mean_score": 0.5,
                        "ablation_delta": 0.5,
                    },
                    "agy": {
                        "runs": 1,
                        "scored_runs": 0,
                        "unscored_runs": 1,
                        "passed_runs": 0,
                        "pass_rate": None,
                        "mean_score": None,
                        "ablation_delta": None,
                    },
                }
            },
            skipped_cases=("case-skipped-one",),
        )
        expected_tokens = ("case-alpha", "claude", "agy", "with", "without", "UNSCORED", "case-skipped-one")
        expected_score_markers = ("0.75", "75%")
        expected_delta_markers = ("+0.50", "0.50", "+0.5", "0.5")
        expected_skipped_marker = "skipped"

        # Act
        table = render_comparison_table(report)

        # Assert
        self.assertIsInstance(table, str)
        self.assertTrue(table)
        self.assertTrue(table.isascii())
        for token in expected_tokens:
            self.assertIn(token, table)
        self.assertTrue(any(marker in table for marker in expected_score_markers))
        self.assertTrue(any(marker in table for marker in expected_delta_markers))
        self.assertIn(expected_skipped_marker, table.lower())

    def test_RenderComparisonTable_EmptyReport_RendersPlainAsciiWithoutErrors(self) -> None:
        # Arrange
        report = AggregateReport(
            schema_version=SCHEMA_VERSION,
            timestamp="2026-12-15T06:00:00Z",
            threshold=1.0,
            meets_threshold=True,
            total_runs=0,
            cases={},
            summary={"by_harness": {}},
            skipped_cases=(),
        )
        expected_zero_marker = "0"
        expected_status_line = "Total runs: 0 | Threshold: 1.00 | Meets threshold: PASS"
        expected_empty_notice = "No runs recorded."

        # Act
        table = render_comparison_table(report)

        # Assert
        self.assertIsInstance(table, str)
        self.assertTrue(table)
        self.assertTrue(table.isascii())
        self.assertIn(expected_zero_marker, table)
        self.assertIn(expected_status_line, table)
        self.assertIn(expected_empty_notice, table)

    def test_RenderComparisonTable_FailsThreshold_RendersMeetsThresholdFail(self) -> None:
        # Arrange
        report = AggregateReport(
            schema_version=SCHEMA_VERSION,
            timestamp="2026-12-15T06:00:00Z",
            threshold=0.9,
            meets_threshold=False,
            total_runs=1,
            cases={
                "case-alpha": {
                    "claude": {
                        "with": {
                            "runs": 1,
                            "scored_runs": 1,
                            "unscored_runs": 0,
                            "passed_runs": 0,
                            "pass_rate": 0.0,
                            "mean_score": 0.0,
                        },
                        "ablation_delta": None,
                    }
                }
            },
            summary={"by_harness": {}},
            skipped_cases=(),
        )
        expected_fail_line = "Total runs: 1 | Threshold: 0.90 | Meets threshold: FAIL"
        unexpected_pass_label = "Meets threshold: PASS"

        # Act
        table = render_comparison_table(report)

        # Assert
        self.assertIn(expected_fail_line, table)
        self.assertNotIn(unexpected_pass_label, table)

    def test_RenderComparisonTable_MixedScoredAndUnscoredCell_RendersUnscoredSuffix(self) -> None:
        # Arrange
        report = AggregateReport(
            schema_version=SCHEMA_VERSION,
            timestamp="2026-12-15T06:00:00Z",
            threshold=0.5,
            meets_threshold=True,
            total_runs=4,
            cases={
                "case-mixed": {
                    "claude": {
                        "with": {
                            "runs": 4,
                            "scored_runs": 2,
                            "unscored_runs": 2,
                            "passed_runs": 1,
                            "pass_rate": 0.5,
                            "mean_score": 0.75,
                        },
                        "ablation_delta": None,
                    }
                }
            },
            summary={"by_harness": {}},
            skipped_cases=(),
        )
        expected_cell = "50% (1/2, 0.75, +2u)"

        # Act
        table = render_comparison_table(report)

        # Assert
        self.assertIn(expected_cell, table)

    def test_RenderComparisonTable_HarnessSummarySection_RendersExactHeadersAndRows(self) -> None:
        # Arrange
        report = AggregateReport(
            schema_version=SCHEMA_VERSION,
            timestamp="2026-12-15T06:00:00Z",
            threshold=0.8,
            meets_threshold=True,
            total_runs=5,
            cases={},
            summary={
                "by_harness": {
                    "claude": {
                        "runs": 4,
                        "scored_runs": 4,
                        "unscored_runs": 0,
                        "passed_runs": 2,
                        "pass_rate": 0.5,
                        "mean_score": 0.5,
                        "ablation_delta": 0.5,
                    },
                    "agy": {
                        "runs": 1,
                        "scored_runs": 0,
                        "unscored_runs": 1,
                        "passed_runs": 0,
                        "pass_rate": None,
                        "mean_score": None,
                        "ablation_delta": None,
                    },
                }
            },
            skipped_cases=(),
        )
        expected_section_title = "Harness Summary"
        expected_header_line = (
            "Harness | Runs | Scored | Unscored | Errored | Timed Out | Pass Rate | Mean Score | Delta"
        )
        expected_agy_row = (
            "agy     | 1    | 0      | 1        | 0       | 0         | UNSCORED  | UNSCORED   | -    "
        )
        expected_claude_row = (
            "claude  | 4    | 4      | 0        | 0       | 0         | 50% (2/4) | 0.50       | +0.50"
        )

        # Act
        table = render_comparison_table(report)

        # Assert
        lines = table.splitlines()
        self.assertIn(expected_section_title, lines)
        self.assertIn(expected_header_line, lines)
        self.assertIn(expected_agy_row, lines)
        self.assertIn(expected_claude_row, lines)

    def test_RenderComparisonTable_CustomArmNames_OrdersStandardArmsThenSortedCustomArms(self) -> None:
        # Arrange
        arm_cell = {
            "runs": 1,
            "scored_runs": 1,
            "unscored_runs": 0,
            "passed_runs": 1,
            "pass_rate": 1.0,
            "mean_score": 1.0,
        }
        report = AggregateReport(
            schema_version=SCHEMA_VERSION,
            timestamp="2026-12-15T06:00:00Z",
            threshold=1.0,
            meets_threshold=True,
            total_runs=4,
            cases={
                "case-custom": {
                    "claude": {
                        "zebra": dict(arm_cell),
                        "without": dict(arm_cell),
                        "alpha": dict(arm_cell),
                        "with": dict(arm_cell),
                        "ablation_delta": 0.0,
                    }
                }
            },
            summary={"by_harness": {}},
            skipped_cases=(),
        )
        expected_header_columns = [
            "Case",
            "Harness",
            "with",
            "without",
            "alpha",
            "zebra",
            "Delta",
        ]

        # Act
        table = render_comparison_table(report)

        # Assert
        header_line = table.splitlines()[3]
        actual_columns = [col.strip() for col in header_line.split("|")]
        self.assertEqual(actual_columns, expected_header_columns)

    def test_RenderComparisonTable_HarnessSummaryWithErrorsAndTimeouts_RendersExactCounts(self) -> None:
        # Arrange
        report = AggregateReport(
            schema_version=SCHEMA_VERSION,
            timestamp="2026-12-15T06:00:00Z",
            threshold=1.0,
            meets_threshold=False,
            total_runs=5,
            cases={},
            summary={
                "by_harness": {
                    "claude": {
                        "runs": 3,
                        "scored_runs": 3,
                        "unscored_runs": 0,
                        "errored_runs": 2,
                        "timed_out_runs": 1,
                        "passed_runs": 1,
                        "pass_rate": 1.0 / 3.0,
                        "mean_score": 1.0 / 3.0,
                        "ablation_delta": None,
                    },
                    "opencode": {
                        "runs": 2,
                        "scored_runs": 2,
                        "unscored_runs": 0,
                        "errored_runs": 1,
                        "timed_out_runs": 0,
                        "passed_runs": 1,
                        "pass_rate": 0.5,
                        "mean_score": 0.5,
                        "ablation_delta": None,
                    },
                }
            },
            skipped_cases=(),
        )
        expected_header_line = (
            "Harness  | Runs | Scored | Unscored | Errored | Timed Out | Pass Rate | Mean Score | Delta"
        )
        expected_claude_row = (
            "claude   | 3    | 3      | 0        | 2       | 1         | 33% (1/3) | 0.33       | -    "
        )
        expected_opencode_row = (
            "opencode | 2    | 2      | 0        | 1       | 0         | 50% (1/2) | 0.50       | -    "
        )

        # Act
        table = render_comparison_table(report)

        # Assert
        lines = table.splitlines()
        self.assertIn(expected_header_line, lines)
        self.assertIn(expected_claude_row, lines)
        self.assertIn(expected_opencode_row, lines)

    def test_RenderComparisonTable_HarnessSummaryWithExplicitNoneErrorAndTimeoutCounts_DefaultsToZero(self) -> None:
        # Arrange
        report = AggregateReport(
            schema_version=SCHEMA_VERSION,
            timestamp="2026-12-15T06:00:00Z",
            threshold=1.0,
            meets_threshold=True,
            total_runs=1,
            cases={},
            summary={
                "by_harness": {
                    "claude": {
                        "runs": 1,
                        "scored_runs": 1,
                        "unscored_runs": 0,
                        "errored_runs": None,
                        "timed_out_runs": None,
                        "passed_runs": 1,
                        "pass_rate": 1.0,
                        "mean_score": 1.0,
                        "ablation_delta": None,
                    },
                }
            },
            skipped_cases=(),
        )
        expected_claude_row = (
            "claude  | 1    | 1      | 0        | 0       | 0         | 100% (1/1) | 1.00       | -    "
        )

        # Act
        table = render_comparison_table(report)

        # Assert
        self.assertIn(expected_claude_row, table.splitlines())



class _OutcomeReportMixin(_ReportFixtureMixin):
    """Builders for records whose trace shape places a run in an outcome category."""

    def _make_shaped_record(
        self,
        *,
        case_id: str = "case-alpha",
        harness: str = "claude",
        arm: str = "with",
        run_index: int = 0,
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
            judge="none",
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
            duration_seconds=1.0,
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
            timestamp="2026-12-25T05:00:00Z",
            schema_version=SCHEMA_VERSION,
        )

    def _make_full_record(self, **overrides: object) -> CheckpointRecord:
        return self._make_shaped_record(**overrides)  # type: ignore[arg-type]

    def _make_failing_record(self, **overrides: object) -> CheckpointRecord:
        settings: dict[str, object] = {
            "final_message": "nope",
            "score": 0.0,
            "passed": False,
            "grader_passes": (False,),
        }
        settings.update(overrides)
        return self._make_shaped_record(**settings)  # type: ignore[arg-type]

    def _make_infrastructure_record(self, **overrides: object) -> CheckpointRecord:
        settings: dict[str, object] = {
            "exit_status": -1,
            "timed_out": True,
            "tool_calls": 0,
            "final_message": "",
            "score": 0.0,
            "passed": False,
            "grader_passes": (False,),
        }
        settings.update(overrides)
        return self._make_shaped_record(**settings)  # type: ignore[arg-type]

    def _make_mismatch_record(self, **overrides: object) -> CheckpointRecord:
        settings: dict[str, object] = {
            "exit_status": 0,
            "tool_calls": 0,
            "final_message": "",
            "score": 1.0,
            "passed": True,
            "grader_passes": (True,),
        }
        settings.update(overrides)
        return self._make_shaped_record(**settings)  # type: ignore[arg-type]


class TestBuildAggregateReportOutcomes(_OutcomeReportMixin, unittest.TestCase):
    """Verify summary outcomes, pass rate, threshold, delta and blocked_runs rules."""

    def test_BuildAggregateReport_AnyRecords_SummaryHasOutcomesWithFourCategories(self) -> None:
        # Arrange
        records = [self._make_full_record()]
        expected_outcome_keys = {
            "agent_failures",
            "infrastructure_blocks",
            "harness_format_mismatches",
            "passes",
        }
        expected_pass_keys = {"full", "partial"}

        # Act
        report = build_aggregate_report(records, threshold=1.0)

        # Assert
        outcomes = report.summary.get("outcomes")
        self.assertIsInstance(outcomes, dict)
        self.assertEqual(set(outcomes or {}), expected_outcome_keys)
        self.assertEqual(set((outcomes or {}).get("passes", {})), expected_pass_keys)

    def test_BuildAggregateReport_InfraAndMismatchRuns_ExcludedFromScoredRunsAndPassRate(
        self,
    ) -> None:
        # Arrange
        records = [
            self._make_full_record(run_index=0),
            self._make_failing_record(run_index=1),
            self._make_infrastructure_record(run_index=2),
            self._make_mismatch_record(run_index=3),
        ]
        expected_total_runs = 4
        expected_scored_runs = 2
        expected_unscored_runs = 2
        expected_passed_runs = 1
        expected_pass_rate = 0.5

        # Act
        report = build_aggregate_report(records, threshold=0.0)

        # Assert
        self.assertEqual(report.total_runs, expected_total_runs)
        self.assertEqual(report.summary.get("scored_runs"), expected_scored_runs)
        self.assertEqual(report.summary.get("unscored_runs"), expected_unscored_runs)
        self.assertEqual(report.summary.get("passed_runs"), expected_passed_runs)
        self.assertAlmostEqual(report.summary.get("pass_rate"), expected_pass_rate)

    def test_BuildAggregateReport_MismatchAndFailingRuns_MeanScoreExcludesMismatch(self) -> None:
        # Arrange
        records = [
            self._make_full_record(run_index=0),
            self._make_failing_record(run_index=1),
            self._make_mismatch_record(run_index=2),
        ]
        expected_mean_score = 0.5

        # Act
        report = build_aggregate_report(records, threshold=0.0)

        # Assert
        self.assertAlmostEqual(report.summary.get("mean_score"), expected_mean_score)

    def test_BuildAggregateReport_MismatchOnly_ThresholdCountsMismatchAsNotPassed(self) -> None:
        # Arrange
        records = [self._make_mismatch_record()]
        expected_meets_threshold = False

        # Act
        report = build_aggregate_report(records, threshold=1.0)

        # Assert
        self.assertEqual(report.meets_threshold, expected_meets_threshold)

    def test_BuildAggregateReport_InfrastructureBlockOnly_ThresholdCountsBlockAsNotPassed(
        self,
    ) -> None:
        # Arrange
        records = [self._make_infrastructure_record()]
        expected_meets_threshold = False

        # Act
        report = build_aggregate_report(records, threshold=1.0)

        # Assert
        self.assertEqual(report.meets_threshold, expected_meets_threshold)

    def test_BuildAggregateReport_FullPassPlusMismatch_ThresholdDenominatorKeepsMismatch(
        self,
    ) -> None:
        # Arrange
        records = [
            self._make_full_record(run_index=0),
            self._make_mismatch_record(run_index=1),
        ]
        expected_meets_threshold = False
        expected_pass_rate = 1.0

        # Act
        report = build_aggregate_report(records, threshold=1.0)

        # Assert
        self.assertEqual(report.meets_threshold, expected_meets_threshold)
        self.assertAlmostEqual(report.summary.get("pass_rate"), expected_pass_rate)

    def test_BuildAggregateReport_MismatchInWithoutArm_AblationDeltaExcludesMismatch(self) -> None:
        # Arrange
        records = [
            self._make_full_record(arm="with", run_index=0),
            self._make_failing_record(arm="without", run_index=0),
            self._make_mismatch_record(arm="without", run_index=1),
        ]
        expected_delta = 1.0

        # Act
        report = build_aggregate_report(records, threshold=0.0)

        # Assert
        harness_entry = report.cases.get("case-alpha", {}).get("claude", {})
        self.assertAlmostEqual(harness_entry.get("ablation_delta"), expected_delta)

    def test_BuildAggregateReport_BlockedRunKeys_ListedAsRateLimitedAndNotInTotalRuns(self) -> None:
        # Arrange
        records = [self._make_full_record(case_id="case-alpha", run_index=0)]
        blocked = (
            RunKey(
                case_id="case-beta",
                harness="claude",
                arm="with",
                run_index=0,
                judge="none",
            ),
        )
        expected_blocks = [{"run": "case-beta/claude/with#0", "reason": "rate_limited"}]
        expected_total_runs = 1

        # Act
        report = build_aggregate_report(records, threshold=1.0, blocked_runs=blocked)

        # Assert
        outcomes = report.summary.get("outcomes") or {}
        self.assertEqual(outcomes.get("infrastructure_blocks"), expected_blocks)
        self.assertEqual(report.total_runs, expected_total_runs)

    def test_BuildAggregateReport_BlockedRunKeys_DoNotChangePassRateOrTotalRuns(self) -> None:
        # Arrange
        records = [
            self._make_full_record(run_index=0),
            self._make_failing_record(run_index=1),
        ]
        blocked = (
            RunKey(
                case_id="case-beta",
                harness="claude",
                arm="with",
                run_index=0,
                judge="none",
            ),
        )
        expected_total_runs = 2
        expected_pass_rate = 0.5

        # Act
        report = build_aggregate_report(records, threshold=0.0, blocked_runs=blocked)

        # Assert
        self.assertEqual(report.total_runs, expected_total_runs)
        self.assertAlmostEqual(report.summary.get("pass_rate"), expected_pass_rate)

    def test_BuildAggregateReport_BlockedWithKeyAmongPasses_ThresholdCountsBlockInRatio(
        self,
    ) -> None:
        # Arrange
        records = [
            self._make_full_record(arm="with", run_index=0),
            self._make_full_record(arm="with", run_index=1),
            self._make_full_record(arm="with", run_index=2),
        ]
        blocked = (
            RunKey(
                case_id="case-alpha",
                harness="claude",
                arm="with",
                run_index=3,
                judge="none",
            ),
        )
        threshold = 0.8
        expected_meets_threshold = False

        # Act
        report = build_aggregate_report(records, threshold=threshold, blocked_runs=blocked)

        # Assert
        self.assertEqual(report.meets_threshold, expected_meets_threshold)

    def test_BuildAggregateReport_BlockedWithKeyAloneWithWithoutRecords_SelectsWithArm(
        self,
    ) -> None:
        # Arrange
        records = [
            self._make_full_record(arm="without", run_index=0),
            self._make_full_record(arm="without", run_index=1),
        ]
        blocked = (
            RunKey(
                case_id="case-alpha",
                harness="claude",
                arm="with",
                run_index=0,
                judge="none",
            ),
        )
        threshold = 0.5
        expected_meets_threshold = False

        # Act
        report = build_aggregate_report(records, threshold=threshold, blocked_runs=blocked)

        # Assert
        self.assertEqual(report.meets_threshold, expected_meets_threshold)

    def test_BuildAggregateReport_DuplicateBlockedWithKey_CountedOnceInThreshold(self) -> None:
        # Arrange
        records = [self._make_full_record(arm="with", run_index=0)]
        duplicated_key = RunKey(
            case_id="case-alpha",
            harness="claude",
            arm="with",
            run_index=1,
            judge="none",
        )
        blocked = (duplicated_key, duplicated_key)
        threshold = 0.5
        expected_meets_threshold = True

        # Act
        report = build_aggregate_report(records, threshold=threshold, blocked_runs=blocked)

        # Assert
        self.assertEqual(report.meets_threshold, expected_meets_threshold)

    def test_BuildAggregateReport_BlockedWithoutKeyWithWithRecords_ThresholdIgnoresBlock(
        self,
    ) -> None:
        # Arrange
        records = [
            self._make_full_record(arm="with", run_index=0),
            self._make_full_record(arm="with", run_index=1),
            self._make_full_record(arm="with", run_index=2),
        ]
        blocked = (
            RunKey(
                case_id="case-alpha",
                harness="claude",
                arm="without",
                run_index=0,
                judge="none",
            ),
        )
        threshold = 1.0
        expected_meets_threshold = True

        # Act
        report = build_aggregate_report(records, threshold=threshold, blocked_runs=blocked)

        # Assert
        self.assertEqual(report.meets_threshold, expected_meets_threshold)

    def test_BuildAggregateReport_OneFullPassAndBlockedWithKey_ThresholdBelowRatioFails(
        self,
    ) -> None:
        # Arrange
        records = [self._make_full_record(arm="with", run_index=0)]
        blocked = (
            RunKey(
                case_id="case-alpha",
                harness="claude",
                arm="with",
                run_index=1,
                judge="none",
            ),
        )
        threshold = 0.75
        expected_meets_threshold = False

        # Act
        report = build_aggregate_report(records, threshold=threshold, blocked_runs=blocked)

        # Assert
        self.assertEqual(report.meets_threshold, expected_meets_threshold)

    def test_BuildAggregateReport_NoRecordsAndBlockedWithKey_ThresholdCountsBlockAsNotPassed(
        self,
    ) -> None:
        # Arrange
        records: list[CheckpointRecord] = []
        blocked = (
            RunKey(
                case_id="case-alpha",
                harness="claude",
                arm="with",
                run_index=0,
                judge="none",
            ),
        )
        threshold = 1.0
        expected_meets_threshold = False

        # Act
        report = build_aggregate_report(records, threshold=threshold, blocked_runs=blocked)

        # Assert
        self.assertEqual(report.meets_threshold, expected_meets_threshold)

    def test_BuildAggregateReport_RunsNotExecuted_SummaryNamesCountAndFailsThreshold(self) -> None:
        # Arrange
        records = [self._make_full_record(run_index=0)]
        runs_not_executed = 2
        threshold = 0.0
        expected_summary_count = 2
        expected_meets_threshold = False

        # Act
        report = build_aggregate_report(
            records, threshold=threshold, runs_not_executed=runs_not_executed
        )

        # Assert
        self.assertEqual(report.summary["runs_not_executed"], expected_summary_count)
        self.assertEqual(report.meets_threshold, expected_meets_threshold)

    def test_BuildAggregateReport_NoRunsNotExecuted_SummaryHasNoRunsNotExecutedKey(self) -> None:
        # Arrange
        records = [self._make_full_record(run_index=0)]
        threshold = 0.0

        # Act
        report = build_aggregate_report(records, threshold=threshold)

        # Assert
        self.assertNotIn("runs_not_executed", report.summary)


class TestRenderComparisonTableOutcomes(_OutcomeReportMixin, unittest.TestCase):
    """Verify the text Outcomes section: counts, listed runs and the no-outcomes layout."""

    def _outcomes_section(self, table: str) -> list[str]:
        lines = table.splitlines()
        for index, line in enumerate(lines):
            if line.strip().startswith("Outcomes"):
                return lines[index:]
        return []

    def _category_count(self, section: list[str], label_pattern: str) -> int | None:
        """Return the first integer on the first section line matching the label.

        Run labels (case/harness/arm#index) are removed from the line first.
        """
        for line in section:
            if re.search(label_pattern, line, re.IGNORECASE) is None:
                continue
            without_labels = re.sub(r"\S+/\S+#\d+", "", line)
            number = re.search(r"\b(\d+)\b", without_labels)
            if number is not None:
                return int(number.group(1))
        return None

    def test_RenderComparisonTable_RunsNotExecuted_RendersRunCapLine(self) -> None:
        # Arrange
        records = [self._make_full_record(run_index=0)]
        report = build_aggregate_report(records, threshold=0.0, runs_not_executed=2)
        expected_line = "Runs not executed (run cap): 2"

        # Act
        table = render_comparison_table(report)

        # Assert
        self.assertIn(expected_line, table.splitlines())

    def test_RenderComparisonTable_NoRunsNotExecuted_OmitsRunCapLine(self) -> None:
        # Arrange
        records = [self._make_full_record(run_index=0)]
        report = build_aggregate_report(records, threshold=0.0)
        unexpected_prefix = "Runs not executed"

        # Act
        table = render_comparison_table(report)

        # Assert
        self.assertFalse(any(line.startswith(unexpected_prefix) for line in table.splitlines()))

    def test_RenderComparisonTable_OutcomesPresent_RendersCountsAndRunsExceptFullPasses(
        self,
    ) -> None:
        # Arrange
        records = [
            self._make_full_record(case_id="case-a", run_index=0),
            self._make_record_partial(case_id="case-b"),
            self._make_failing_record(case_id="case-c", run_index=0),
            self._make_mismatch_record(case_id="case-d", run_index=0),
        ]
        blocked = (
            RunKey(
                case_id="case-e",
                harness="claude",
                arm="with",
                run_index=0,
                judge="none",
            ),
        )
        report = build_aggregate_report(records, threshold=0.0, blocked_runs=blocked)
        expected_counts = {
            r"agent[ _]failure": 1,
            r"infrastructure": 1,
            r"mismatch": 1,
            r"\bfull\b": 1,
            r"\bpartial\b": 1,
        }
        listed_runs = (
            "case-b/claude/with#0",
            "case-c/claude/with#0",
            "case-d/claude/with#0",
            "case-e/claude/with#0",
        )
        full_run = "case-a/claude/with#0"

        # Act
        table = render_comparison_table(report)

        # Assert
        section = self._outcomes_section(table)
        self.assertTrue(section, "expected an Outcomes section in the rendered table")
        section_text = "\n".join(section)
        for label_pattern, expected_count in expected_counts.items():
            with self.subTest(category=label_pattern):
                self.assertEqual(self._category_count(section, label_pattern), expected_count)
        for run_label in listed_runs:
            with self.subTest(run=run_label):
                self.assertIn(run_label, section_text)
        self.assertNotIn(full_run, section_text)

    def test_RenderComparisonTable_SummaryWithoutOutcomesKey_RendersNoOutcomesSection(self) -> None:
        # Arrange
        report = AggregateReport(
            schema_version=SCHEMA_VERSION,
            timestamp="2026-12-25T06:00:00Z",
            threshold=1.0,
            meets_threshold=True,
            total_runs=1,
            cases={},
            summary={"by_harness": {}},
            skipped_cases=(),
        )
        unexpected_label = "Outcomes"

        # Act
        table = render_comparison_table(report)

        # Assert
        self.assertNotIn(unexpected_label, table)
        self.assertIn("Meets threshold: PASS", table)

    def _make_record_partial(self, *, case_id: str) -> CheckpointRecord:
        return self._make_shaped_record(
            case_id=case_id,
            run_index=0,
            score=0.5,
            passed=False,
            grader_passes=(True, False),
        )


if __name__ == "__main__":
    unittest.main()
