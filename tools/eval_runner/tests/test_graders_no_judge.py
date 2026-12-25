"""Tests for llm graders with file focus when no judge is configured."""

from __future__ import annotations

import unittest

from tools.eval_runner.contracts import (
    SCHEMA_VERSION,
    CanonicalTrace,
    GraderResult,
    GraderSpec,
)
from tools.eval_runner.graders import evaluate_grader


class TestLlmFileFocusWithoutJudge(unittest.TestCase):
    """The focused file is checked even when no judge can read it."""

    def _evaluate_without_judge(self, files: dict[str, str]) -> GraderResult:
        grader = GraderSpec(
            name="file-focus-rubric",
            grader_type="llm",
            config={"focus": {"source": "file", "path": "notes/decision.md"}},
            body="Check the decision file.",
        )
        trace = CanonicalTrace(
            case_id="sample-case",
            harness="claude",
            arm="with",
            exit_status=0,
            tool_invocations=(),
            assistant_final_message="All done.",
            full_trace_text="Trace line 1",
            workspace_snapshot={"files": files},
            schema_version=SCHEMA_VERSION,
        )
        return evaluate_grader(grader, trace, judge=None)

    def test_EvaluateGrader_NoJudgeFocusFileAbsent_Fails(self) -> None:
        # Arrange
        files = {"other.md": "unrelated content"}

        # Act
        result = self._evaluate_without_judge(files)

        # Assert
        self.assertIs(result.passed, False)
        self.assertFalse(result.skipped)
        self.assertIn("absent from workspace snapshot", result.details)

    def test_EvaluateGrader_NoJudgeFocusFilePresent_IsSkipped(self) -> None:
        # Arrange
        files = {"notes/decision.md": "We chose the file queue."}

        # Act
        result = self._evaluate_without_judge(files)

        # Assert
        self.assertTrue(result.skipped)
        self.assertIsNone(result.passed)


if __name__ == "__main__":
    unittest.main()
