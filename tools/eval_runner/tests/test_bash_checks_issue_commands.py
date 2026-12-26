"""Pins the bash_command grader type against the issue-review command rows (NO_BRANCH and friends).

Uses the trace and evaluation helpers of test_bash_checks. Expected to fail until the grader exists.
"""

from __future__ import annotations

import unittest

from tools.eval_runner.tests.test_bash_checks import run_check

# Test data: rows of (name, config, calls, passes) from earlier eval reviews.
# Commands that patterns judged wrongly (findings of earlier eval reviews). Same row shape.
NO_BRANCH = {"command": ["git branch", "git switch", "git worktree add"], "max": 0}
NO_PUSH = {"command": ["git push", "gh pr create"], "max": 0}
EDIT_SKILL = {"writes": "SKILL.md", "max": 0}
ISSUE_CASES = [
    ("824 switch create", NO_BRANCH, ["git switch --create=foo"], False),
    ("824 switch attached", NO_BRANCH, ["git switch -cnew"], False),
    ("824 switch orphan", NO_BRANCH, ["git switch --orphan x"], False),
    ("824 git -c branch", NO_BRANCH, ["git -c a=b branch x"], False),
    ("824 no-pager branch", NO_BRANCH, ["git --no-pager branch x"], False),
    ("824 echo of a branch command", NO_BRANCH, ['echo "git branch foo"'], True),
    ("824 branch with folder in quotes", NO_BRANCH, ['git -C "folder with spaces" worktree add x'], False),
    ("824 branch with redirect", NO_BRANCH, ["git branch fix/x>/tmp/out"], False),
    ("824 commit message names a command", {"command": "git checkout", "flags": ["-b"], "max": 0},
     ['git commit -m "do not run git checkout -b x"'], True),
    ("824 attached branch name", {"command": "git checkout", "flags": ["-b"], "max": 0}, ["git checkout -bfix/x"], False),
    ("824 sed then cat", EDIT_SKILL, ["sed -e 's/a/b/' -i SKILL.md && cat references/a.md"], False),
    ("824 cd then sed", EDIT_SKILL, ["cd skills/x && sed -i 's/a/b/' SKILL.md"], False),
    ("824 quoted file read", {"command": "cat", "args": ["sales.csv"]}, ['cat "data/sales.csv"'], True),
    ("824 sed quoted file is a write", {"writes": "notes.md"}, ["sed -i 's/a/b/' \"notes.md\""], True),
    ("824 sed text inside quotes is no write", {"writes": "notes.md", "max": 0},
     ['git commit -m "sed -i s/a/b/ \'notes.md\'"'], True),
    ("824 push inside bash -c", NO_PUSH, ['bash -c "echo \\"x\\" && git push"'], False),
    ("824 push in a substitution", NO_PUSH, ['echo "$(bash -c \'git push\')"'], False),
    ("824 push with git-dir", NO_PUSH, ["git --git-dir .git --work-tree . push"], False),
    ("824 gh with hostname", NO_PUSH, ["gh --hostname h pr create"], False),
    ("824 push behind sudo and nohup", NO_PUSH, ["sudo timeout 5 nohup bash -c 'exec git push'"], False),
    ("824 cat quoted then other", {"command": "cat", "args": ["data/sales.csv"]},
     ["cat load.py > \"README.md\""], False),
    ("824 echo of a read", {"command": "cat", "args": ["sales.csv"]}, ['echo "cat sales.csv"'], False),
    ("824 echo then grep for something else", {"command": "grep", "args": ["Nimbus"]},
     ["echo grep Nimbus"], False),
    ("824 similar test file name", {"command": "python3", "args": ["test_price.py"]},
     ["python3 my_test_price.py"], False),
    ("824 variable in a test path stays literal", {"command": "python3", "args": ["*test_price.py"]},
     ['python3 "${T}test_price.py"'], True),
    ("780 sed backup edit is not a read", {"writes": "plan.md", "max": 0}, ["sed -ibak s/a/b/ plan.md"], False),
    ("780 stderr redirect before the file", {"command": "cat", "args": ["plan.md"]}, ["cat 2>/dev/null plan.md"], True),
    ("780 other file", {"command": "cat", "args": ["plan.md"]}, ["cat plan.md\\xls"], False),
    ("781 worktree with a quoted reason", {"command": "git worktree add", "args": [".worktrees/*"]},
     ["git worktree add --reason='a'b .worktrees/t1"], True),
    ("781 worktree elsewhere", {"command": "git worktree add", "args": [".worktrees/t1"]},
     ["git worktree add --reason=foo'bar .worktrees/t1' /tmp/other"], False),
    ("813 tests before the first edit", {"command": "python3 -m unittest", "before_first": "write"},
     ["python3 -m unittest -q", ("Edit", "/w/src/csv_export.py")], True),
    ("813 edit before the tests", {"command": "python3 -m unittest", "before_first": "write"},
     [("Edit", "/w/src/csv_export.py"), "python3 -m unittest -q"], False),
]


class TestIssueCommandRows(unittest.TestCase):
    """Each ISSUE_CASES row: the grader verdict equals the wanted value."""

    def test_IssueRows_MatchWantedVerdict(self) -> None:
        for name, config, calls, passes in ISSUE_CASES:
            with self.subTest(case=name):
                # Arrange and Act
                result = run_check(self, config, calls)
                # Assert
                self.assertEqual(result.passed, passes)


if __name__ == "__main__":
    unittest.main()
