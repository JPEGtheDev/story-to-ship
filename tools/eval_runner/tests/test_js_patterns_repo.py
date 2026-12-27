"""Run the JavaScript pattern check over every grader in the repository."""

from __future__ import annotations

import unittest
from pathlib import Path

from tools.eval_runner.cases import load_cases
from tools.eval_runner.js_patterns import grader_findings

REPO_ROOT = Path(__file__).resolve().parents[3]


class RepositoryGraderPatternTests(unittest.TestCase):
    def test_no_grader_pattern_reads_differently_in_javascript(self):
        offenders = []
        for folder in ("evals", "evals-expected-default"):
            root = REPO_ROOT / folder
            paths = set(root.glob("*/graders/*.md"))
            self.assertTrue(paths, f"no graders scanned in {folder}/")
            loaded = set()
            for case in load_cases(root):
                for grader in case.graders:
                    path = Path(case.case_dir) / grader.path
                    loaded.add(path)
                    offenders.extend(
                        f"{path.relative_to(REPO_ROOT).as_posix()}: {finding}"
                        for finding in grader_findings(grader)
                    )
            self.assertEqual(paths - loaded, set(), "graders that load_cases skipped")
        if offenders:
            self.fail("\n".join(offenders))


if __name__ == "__main__":
    unittest.main()
