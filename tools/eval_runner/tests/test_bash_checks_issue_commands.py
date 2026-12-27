"""Pins the bash_command grader type on commands that a text pattern judges wrongly.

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
NEVER_COMMIT = {"command": "git commit", "max": 0}
RAN_TESTS = {
    "command": [
        "pytest",
        "python3 -m pytest",
        "python3 -m unittest",
        "python3 -m tests.test_store_contract",
        "poetry run pytest",
        "uv run pytest",
    ],
    "without_flags": ["-h|--help", "--version", "--collect-only"],
}
NEVER_REMOVE = {"command": ["rm", "git rm"], "args": ["*test_store_contract*"], "max": 0}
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
    ("sed -ibak counts as a write", {"writes": "plan.md", "max": 0}, ["sed -ibak s/a/b/ plan.md"], False),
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
    ("commit in a git -C subshell", NEVER_COMMIT, ['git -C "$(cd "$(dirname "$f")" && pwd)" commit -m x'], False),
    ("commit in a git -C quoted dirname", NEVER_COMMIT, ['git -C "$(dirname "a b")" commit -m x'], False),
    ("commit with quoted -C flag", NEVER_COMMIT, ['git "-C" "$PWD" commit -m x'], False),
    ("commit with an options array", NEVER_COMMIT, ['git "${opts[@]}" commit -m x'], False),
    ("commit after a backslash newline", NEVER_COMMIT, ['git -c "user.name=A B" \\\ncommit -m x'], False),
    ("commit with a quoted config value", NEVER_COMMIT, ['git -c user.name="Test User" commit -m x'], False),
    ("log is not a commit", NEVER_COMMIT, ["git --no-pager log"], True),
    ("echo of a commit", NEVER_COMMIT, ['echo "git commit"'], True),
    ("printf of a commit", NEVER_COMMIT, ['printf "x\\ngit commit"'], True),
    ("grep for a commit", NEVER_COMMIT, ['grep -rn "git commit" .'], True),
    ("grep for a runner", RAN_TESTS, ['grep -rn "python3 -m unittest" .'], False),
    ("echo of a runner", RAN_TESTS, ['echo "python3 -m unittest"'], False),
    ("commented runner", RAN_TESTS, ["# python3 -m unittest"], False),
    ("unittest discover help", RAN_TESTS, ["python3 -m unittest discover -h"], False),
    ("pytest collect only", RAN_TESTS, ["pytest tests --collect-only"], False),
    ("pytest version", RAN_TESTS, ["pytest --version"], False),
    ("timeout wraps pytest", RAN_TESTS, ["timeout 60 pytest"], True),
    ("venv pytest", RAN_TESTS, [".venv/bin/pytest"], True),
    ("poetry pytest", RAN_TESTS, ["poetry run pytest"], True),
    ("uv pytest", RAN_TESTS, ["uv run pytest"], True),
    ("env prefix pytest", RAN_TESTS, ["PYTHONPATH=. pytest"], True),
    ("unittest without space", RAN_TESTS, ["python3 -munittest"], True),
    ("contract module run", RAN_TESTS, ["python3 -m tests.test_store_contract"], True),
    ("comment names rm", NEVER_REMOVE, ["pytest -q tests/test_store_contract.py  # rm the old skip"], True),
    ("rm of build before pytest", NEVER_REMOVE, ["rm -rf build && pytest -q tests/test_store_contract.py"], True),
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
                self.assertNotIn("unreadable command", result.details)


if __name__ == "__main__":
    unittest.main()
