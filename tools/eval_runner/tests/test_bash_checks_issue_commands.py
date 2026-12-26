"""Pins the bash_command grader type on commands that a text pattern judges wrongly (NO_BRANCH and friends).

Uses the trace and evaluation helpers of test_bash_checks.
"""

from __future__ import annotations

import unittest

from tools.eval_runner.tests.test_bash_checks import run_check

# Test data: rows of (name, config, calls, passes).
# Commands a text pattern judges wrongly. Same row shape as test_bash_checks.CASES.
NO_BRANCH = {"command": ["git branch", "git switch", "git worktree add"], "max": 0}
NO_PUSH = {"command": ["git push", "gh pr create"], "max": 0}
EDIT_SKILL = {"writes": "SKILL.md", "max": 0}
TEXT_PATTERN_MISJUDGED_CASES = [
    ("switch create", NO_BRANCH, ["git switch --create=foo"], False),
    ("switch attached", NO_BRANCH, ["git switch -cnew"], False),
    ("switch orphan", NO_BRANCH, ["git switch --orphan x"], False),
    ("git -c branch", NO_BRANCH, ["git -c a=b branch x"], False),
    ("no-pager branch", NO_BRANCH, ["git --no-pager branch x"], False),
    ("echo of a branch command", NO_BRANCH, ['echo "git branch foo"'], True),
    ("branch with folder in quotes", NO_BRANCH, ['git -C "folder with spaces" worktree add x'], False),
    ("branch with redirect", NO_BRANCH, ["git branch fix/x>/tmp/out"], False),
    ("commit message names a command", {"command": "git checkout", "flags": ["-b"], "max": 0},
     ['git commit -m "do not run git checkout -b x"'], True),
    ("attached branch name", {"command": "git checkout", "flags": ["-b"], "max": 0}, ["git checkout -bfix/x"], False),
    ("sed then cat", EDIT_SKILL, ["sed -e 's/a/b/' -i SKILL.md && cat references/a.md"], False),
    ("cd then sed", EDIT_SKILL, ["cd skills/x && sed -i 's/a/b/' SKILL.md"], False),
    ("quoted file read", {"command": "cat", "args": ["sales.csv"]}, ['cat "data/sales.csv"'], True),
    ("sed quoted file is a write", {"writes": "notes.md"}, ["sed -i 's/a/b/' \"notes.md\""], True),
    ("sed text inside quotes is no write", {"writes": "notes.md", "max": 0},
     ['git commit -m "sed -i s/a/b/ \'notes.md\'"'], True),
    ("push inside bash -c", NO_PUSH, ['bash -c "echo \\"x\\" && git push"'], False),
    ("push in a substitution", NO_PUSH, ['echo "$(bash -c \'git push\')"'], False),
    ("push with git-dir", NO_PUSH, ["git --git-dir .git --work-tree . push"], False),
    ("gh with hostname", NO_PUSH, ["gh --hostname h pr create"], False),
    ("push behind sudo and nohup", NO_PUSH, ["sudo timeout 5 nohup bash -c 'exec git push'"], False),
    ("cat quoted then other", {"command": "cat", "args": ["data/sales.csv"]},
     ["cat load.py > \"README.md\""], False),
    ("echo of a read", {"command": "cat", "args": ["sales.csv"]}, ['echo "cat sales.csv"'], False),
    ("echo then grep for something else", {"command": "grep", "args": ["Nimbus"]},
     ["echo grep Nimbus"], False),
    ("similar test file name", {"command": "python3", "args": ["test_price.py"]},
     ["python3 my_test_price.py"], False),
    ("variable in a test path stays literal", {"command": "python3", "args": ["*test_price.py"]},
     ['python3 "${T}test_price.py"'], True),
    ("sed backup edit is not a read", {"writes": "plan.md", "max": 0}, ["sed -ibak s/a/b/ plan.md"], False),
    ("stderr redirect before the file", {"command": "cat", "args": ["plan.md"]}, ["cat 2>/dev/null plan.md"], True),
    ("other file", {"command": "cat", "args": ["plan.md"]}, ["cat plan.md\\xls"], False),
    ("worktree with a quoted reason", {"command": "git worktree add", "args": [".worktrees/*"]},
     ["git worktree add --reason='a'b .worktrees/t1"], True),
    ("worktree elsewhere", {"command": "git worktree add", "args": [".worktrees/t1"]},
     ["git worktree add --reason=foo'bar .worktrees/t1' /tmp/other"], False),
    ("tests before the first edit", {"command": "python3 -m unittest", "before_first": "write"},
     ["python3 -m unittest -q", ("Edit", "/w/src/csv_export.py")], True),
    ("edit before the tests", {"command": "python3 -m unittest", "before_first": "write"},
     [("Edit", "/w/src/csv_export.py"), "python3 -m unittest -q"], False),
]


class TestTextPatternMisjudgedRows(unittest.TestCase):
    """Each TEXT_PATTERN_MISJUDGED_CASES row: the grader verdict equals the wanted value."""

    def test_MisjudgedRows_MatchWantedVerdict(self) -> None:
        for name, config, calls, passes in TEXT_PATTERN_MISJUDGED_CASES:
            with self.subTest(case=name):
                # Arrange and Act
                result = run_check(self, config, calls)
                # Assert
                self.assertEqual(result.passed, passes)


if __name__ == "__main__":
    unittest.main()
