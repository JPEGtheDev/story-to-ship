"""Run the JavaScript pattern check over every grader in the repository."""

from __future__ import annotations

import unittest
from pathlib import Path

from tools.eval_runner.cases import _load_grader
from tools.eval_runner.js_patterns import grader_findings

REPO_ROOT = Path(__file__).resolve().parents[3]


class RepositoryGraderPatternTests(unittest.TestCase):
    def test_no_grader_pattern_reads_differently_in_javascript(self):
        offenders = []
        for folder in ("evals", "evals-expected-default"):
            paths = sorted((REPO_ROOT / folder).glob("*/graders/*.md"))
            self.assertTrue(paths, f"no graders scanned in {folder}/")
            for path in paths:
                grader = _load_grader(path, path.parent.parent)
                offenders.extend(
                    f"{path.relative_to(REPO_ROOT).as_posix()}: {finding}"
                    for finding in grader_findings(grader)
                )
        if offenders:
            self.fail("\n".join(offenders))


if __name__ == "__main__":
    unittest.main()
