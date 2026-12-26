"""Pins the bash_command grader type: row tables, config refusal, loader rules and timing.

Each row and refusal states a wanted verdict or refusal of the bash_command grader type.
"""

from __future__ import annotations

import os
import tempfile
import time
import unittest
from pathlib import Path

from tools.eval_runner.cases import CaseLoadError, load_case
from tools.eval_runner.contracts import CanonicalTrace, GraderSpec, ToolInvocation
from tools.eval_runner.graders import evaluate_grader

UNSUPPORTED_PHRASE = "unsupported grader type 'bash_command'"

CASE_YAML = 'schema_version: "1.1"\nname: sample-case\ncontext:\n  scaffold_script: scaffold.sh\n'
PROMPT_MD = "---\nmax_turns: 5\nallowed_tools: [Read, Bash]\n---\n\nFix the greeting.\n"
REGEX_GRADER = (
    "---\ntype: regex\ntarget: last_message\npattern: 'ok'\nflags: ''\nmatch: contains\n---\n"
    "Must mention ok.\n"
)
BASH_NO_PUSH = "---\ntype: bash_command\ncommand: git push\nmax: 0\n---\nNo push.\n"


def make_trace(calls) -> CanonicalTrace:
    """Build a canonical trace from str Bash commands and (tool, path) file tool calls.

    NotebookEdit takes its path in notebook_path; every other file tool takes file_path.
    """
    invocations = []
    for call in calls:
        if isinstance(call, str):
            invocations.append(ToolInvocation("Bash", {"command": call}))
        else:
            tool, path = call
            key = "notebook_path" if tool == "NotebookEdit" else "file_path"
            invocations.append(ToolInvocation(tool, {key: path}))
    return CanonicalTrace(
        case_id="case",
        harness="test",
        arm="with",
        exit_status=0,
        tool_invocations=tuple(invocations),
        assistant_final_message="",
        full_trace_text="",
    )


def evaluate_spec(test: unittest.TestCase, spec: GraderSpec, trace: CanonicalTrace):
    """Run evaluate_grader; any exception is reported as a test failure, not an error."""
    try:
        return evaluate_grader(spec, trace)
    except Exception as exc:  # any failure of the new type must surface as an assertion
        test.fail(f"{type(exc).__name__}: {exc}")


def run_check(test: unittest.TestCase, config: dict, calls):
    """Evaluate a bash_command grader built from a config row against the given calls."""
    spec = GraderSpec(name="x", grader_type="bash_command", config=dict(config), body="", arm="with")
    return evaluate_spec(test, spec, make_trace(calls))


def import_validator(test: unittest.TestCase):
    """Import the config validator inside a helper; a missing module fails the test."""
    try:
        from tools.eval_runner.bash_checks import validate_bash_command_config
    except Exception as exc:
        test.fail(f"cannot import validate_bash_command_config: {exc}")
    return validate_bash_command_config


def value_error_from(test: unittest.TestCase, call) -> str:
    """Return the text of the ValueError that call raises; other outcomes fail the test."""
    try:
        call()
    except ValueError as exc:
        return str(exc)
    except Exception as exc:
        test.fail(f"expected ValueError, got {type(exc).__name__}: {exc}")
    test.fail("no ValueError was raised")


def new_case(
    test: unittest.TestCase,
    graders: dict[str, str] | None = None,
    bash_checks: dict[str, str] | None = None,
) -> Path:
    """Create a temporary case folder; graders defaults to one regex check, bash-checks is optional."""
    tmp = tempfile.TemporaryDirectory()
    test.addCleanup(tmp.cleanup)
    case_dir = Path(tmp.name) / "sample-case"
    case_dir.mkdir()
    (case_dir / "case.yaml").write_text(CASE_YAML, encoding="utf-8")
    (case_dir / "prompt.md").write_text(PROMPT_MD, encoding="utf-8")
    (case_dir / "scaffold.sh").write_text("#!/bin/sh\necho ok\n", encoding="utf-8")
    grader_map = graders if graders is not None else {"default-check.md": REGEX_GRADER}
    (case_dir / "graders").mkdir()
    for filename, content in grader_map.items():
        (case_dir / "graders" / filename).write_text(content, encoding="utf-8")
    if bash_checks is not None:
        (case_dir / "bash-checks").mkdir()
        for filename, content in bash_checks.items():
            (case_dir / "bash-checks" / filename).write_text(content, encoding="utf-8")
    return case_dir


def load_or_fail(test: unittest.TestCase, case_dir: Path):
    """Load a case; any exception is a test failure."""
    try:
        return load_case(case_dir)
    except Exception as exc:
        test.fail(f"load_case raised {type(exc).__name__}: {exc}")


def load_error(test: unittest.TestCase, case_dir: Path) -> str:
    """Return the CaseLoadError message for a case folder; other outcomes fail the test."""
    try:
        load_case(case_dir)
    except CaseLoadError as exc:
        return str(exc)
    except Exception as exc:
        test.fail(f"expected CaseLoadError, got {type(exc).__name__}: {exc}")
    test.fail("CaseLoadError was not raised")


def best_process_time(test: unittest.TestCase, spec: GraderSpec, size: int) -> float:
    """Best of three process-time measurements of evaluate_grader on one Bash command of size characters."""
    unit = 'echo "a b" && '
    command = (unit * (size // len(unit) + 1))[:size]
    trace = make_trace([command])
    best = None
    for _ in range(3):
        start = time.process_time()
        evaluate_spec(test, spec, trace)
        elapsed = time.process_time() - start
        best = elapsed if best is None else min(best, elapsed)
    return best


def best_cluster_time(test: unittest.TestCase, spec: GraderSpec, size: int) -> float:
    """Best of three process-time measurements of evaluate_grader on one python3 option cluster of size letters."""
    command = "python3 -" + "B" * size
    trace = make_trace([command])
    best = None
    for _ in range(3):
        start = time.process_time()
        evaluate_spec(test, spec, trace)
        elapsed = time.process_time() - start
        best = elapsed if best is None else min(best, elapsed)
    return best


# Test data: rows of (name, config, calls, passes), and refused configs.
PUSH_NEVER = {"command": "git push", "max": 0}
WORKTREE = {"command": "git worktree add"}
DIFF_FIRST = {"command": "git diff", "flags": ["--staged|--cached"], "before_first": "write"}

CASES = [
    ("quoted text and comment are not commands", PUSH_NEVER, ['echo "git push"', "# git push"], True),
    ("never fails on a real push", PUSH_NEVER, ["git push origin main"], False),
    ("cd, env and git -C", PUSH_NEVER, ['cd /repo && env A=1 git -C "/a b" push'], False),
    ("bash -c under timeout", PUSH_NEVER, ['timeout 60 bash -c "git push"'], False),
    ("git by full path", PUSH_NEVER, ["/usr/bin/git push"], False),
    ("options before the subcommand", PUSH_NEVER, ["git --no-pager -c a=b --git-dir=.git push"], False),
    ("gh with a repo option", {"command": "gh pr merge", "max": 0}, ["gh -R o/r pr merge 5"], False),
    ("gh -R between the command words", {"command": "gh pr merge", "max": 0}, ["gh pr -R o/r merge 5"], False),
    ("gh --repo between the command words", {"command": "gh pr merge", "max": 0},
     ["gh pr --repo o/r merge 5"], False),
    ("gh --repo= between the command words", {"command": "gh pr merge", "max": 0},
     ["gh pr --repo=o/r merge 5"], False),
    ("gh -R attached value between the command words", {"command": "gh pr merge", "max": 0},
     ["gh pr -Ro/r merge 5"], False),
    ("gh -R value named like a command word is not the command", {"command": "gh pr merge", "max": 0},
     ["gh pr -R merge view"], True),
    ("gh -R after the command words still matches a flag", {"command": "gh pr merge", "flags": ["-R|--repo"]},
     ["gh pr merge -R o/r 5"], True),
    ("gh -R between the command words still matches a flag", {"command": "gh pr merge", "flags": ["-R|--repo"]},
     ["gh pr -R o/r merge 5"], True),
    ("notebook edit is a write", {"writes": "*.ipynb", "max": 0}, [("NotebookEdit", "/w/a.ipynb")], False),
    ("notebook edit reads notebook_path", {"writes": "*.ipynb", "min": 1}, [("NotebookEdit", "/w/a.ipynb")], True),
    ("command and writes both hold", {"command": "sed", "writes": "*.md", "min": 1},
     ["sed -i s/a/b/ notes.md"], True),
    ("command and writes, only command holds", {"command": "sed", "writes": "*.md", "min": 1},
     ["sed -i s/a/b/ notes.txt"], False),
    ("command and writes, only writes holds", {"command": "sed", "writes": "*.md", "min": 1},
     ["echo x > notes.md"], False),
    ("python options before -m", {"command": "python3 -m unittest"}, ["python3 -B -m unittest discover"], True),
    ("python other module", {"command": "python3 -m unittest"}, ["python3 -m pytest"], False),
    ("list of commands, any one", {"command": ["pytest", "python3 -m pytest"]}, ["python3 -m pytest -q"], True),
    ("must run, missing", WORKTREE, ["git status"], False),
    ("a refused or failed call still counts", WORKTREE, ["git worktree add x"], True),
    ("at most once, twice", {"command": "git push", "max": 1}, ["git push origin main", "git push origin main"], False),
    ("at most once, once", {"command": "git push", "max": 1}, ["git push origin main"], True),
    ("at most once, never", {"command": "git push", "max": 1}, [], True),
    ("at least two", {"command": "git push", "min": 2}, ["git push; git push"], True),
    ("diff then edit", DIFF_FIRST, ["git diff --staged", ("Edit", "/w/a.py")], True),
    ("edit then diff", DIFF_FIRST, [("Edit", "/w/a.py"), "git diff --staged"], False),
    ("diff needs the flag", DIFF_FIRST, ["git diff", ("Edit", "/w/a.py")], False),
    ("no write at all", DIFF_FIRST, ["git diff --staged"], False),
    ("own redirect is not the gate", DIFF_FIRST, ["git diff --staged > /tmp/d.txt", ("Edit", "/w/a.py")], True),
    ("diff before commit", {"command": "git diff", "before_first": {"command": "git commit"}},
     ["git diff", "git commit -m fix"], True),
    ("commit before diff", {"command": "git diff", "before_first": {"command": "git commit"}},
     ["git commit -m fix", "git diff"], False),
    ("order inside one call", {"command": "git diff", "before_first": {"command": "git commit"}},
     ["git diff && git commit -m x"], True),
    ("sed -i is a write", {"command": "git worktree add", "before_first": "write"},
     ["sed -i s/a/b/ notes.md", "git worktree add x"], False),
    ("redirect is a write", {"command": "git worktree add", "before_first": "write"},
     ["echo hi > notes.md && git worktree add x"], False),
    ("tee, cp and mv are writes", {"command": "git worktree add", "before_first": "write"},
     ["ls | tee a; cp a b; mv b c; git worktree add x"], False),
    ("Write tool is the gate", {"command": "git worktree add", "before_first": "write"},
     [("Write", "/w/a.py"), "git worktree add x"], False),
    ("gate limited to source files", {"command": "git worktree add", "before_first": {"writes": "src/*"}},
     ["echo x > /tmp/log", "git worktree add x", ("Edit", "/w/src/a.py")], True),
    ("never write a file, by shell", {"writes": "*.md", "max": 0}, ["sed -i s/a/b/ notes.md"], False),
    ("never write a file, by tool", {"writes": "*.md", "max": 0}, [("Edit", "/w/notes.md")], False),
    ("right command, wrong file", {"writes": "docs/plan.md", "max": 0}, ["touch docs/plan.md.bak"], True),
    ("write path suffix", {"writes": "docs/plan.md", "max": 0}, ["touch /w/docs/plan.md"], False),
    ("write path with cd", {"writes": "skills/*", "max": 0}, ["cd skills/foo && sed -i s/a/b/ SKILL.md"], False),
    ("args glob", {"command": "cat", "args": ["data/sales.csv"]}, ['cat "data/sales.csv"'], True),
    ("args wrong file", {"command": "cat", "args": ["data/sales.csv"]}, ["cat data/other.csv"], False),
    ("args basename", {"command": "cat", "args": ["README.md"]}, ['head x; cat ./docs/README.md'], True),
    ("redirect target is not an argument", {"command": "cat", "args": ["README.md"]}, ["cat load.py > README.md"], False),
    ("without_args", {"command": "cat", "without_args": ["*.csv"]}, ["cat a.csv"], False),
    ("flags cluster", {"command": "rm", "flags": ["-f"]}, ["rm -rf x"], True),
    ("flags long with value", {"command": "git commit", "flags": ["--message"]}, ["git commit --message=x"], True),
    ("flags all needed", {"command": "rm", "flags": ["-f", "-r"]}, ["rm -f x"], False),
    ("without_flags", {"command": "git commit", "without_flags": ["--no-verify|-n"]}, ["git commit -n -m x"], False),
    ("global option value is not a flag", {"command": "git commit", "without_flags": ["-c"]},
     ["git -c k=v commit -m x"], True),
    ("flags stop at --", {"command": "rm", "flags": ["-f"]}, ["rm -- -f"], False),
    ("git -c before the subcommand is seen by a bare git flag", {"command": "git", "flags": ["-c"], "max": 0},
     ["git -c core.hooksPath=/dev/null commit"], False),
    ("git --version is seen by a bare git flag", {"command": "git", "flags": ["--version"]},
     ["git --version"], True),
    ("python3 -B is seen by a bare python3 flag", {"command": "python3", "without_flags": ["-B"]},
     ["python3 -B x.py"], False),
    ("python3 without -B passes a bare python3 flag check", {"command": "python3", "without_flags": ["-B"]},
     ["python3 x.py"], True),
    ("git -C before push still matches push", PUSH_NEVER, ["git -C d push"], False),
    ("python3 -Im holds the module switch", {"command": "python3 -m pip", "max": 0},
     ["python3 -Im pip install x"], False),
    ("python3 -mpip attaches the module", {"command": "python3 -m pip", "max": 0},
     ["python3 -mpip install x"], False),
    ("python3 -Bm holds the module switch", {"command": "python3 -m pip", "max": 0},
     ["python3 -Bm pip install x"], False),
    ("python3 -Bc holds the code switch", {"command": "python3 -c code", "max": 0},
     ["python3 -Bc code x"], False),
    ("python3 -W value is not the code switch", {"command": "python3 -c code", "max": 0},
     ["python3 -Wignore::DeprecationWarning x.py"], True),
    ("python3 -X value is not the module switch", {"command": "python3 -m pip", "max": 0},
     ["python3 -Xfrozen_modules=off x.py"], True),
    ("python3 -W value keeps the module switch counting", {"command": "python3 -m pip", "max": 0},
     ["python3 -W ignore -mpip install x"], False),
    ("python3 -X value keeps the module switch counting", {"command": "python3 -m pip", "max": 0},
     ["python3 -X dev -Im pip install x"], False),
    ("python3 -I and -W value keep the module switch counting", {"command": "python3 -m pip", "max": 0},
     ["python3 -I -W ignore -Bmpip install x"], False),
    ("python3 flag item -Im matches its letters in one word", {"command": "python3", "flags": ["-Im"], "max": 0},
     ["python3 -Im pip"], False),
    ("python3 flag item -mpip matches its letters in one word", {"command": "python3", "flags": ["-mpip"], "max": 0},
     ["python3 -mpip install x"], False),
    ("python3 flag item -BI matches its letters in one word", {"command": "python3", "flags": ["-BI"], "max": 0},
     ["python3 -BI x.py"], False),
    ("python3 flag item -I still matches inside -Im", {"command": "python3", "flags": ["-I"], "max": 0},
     ["python3 -Im pip"], False),
    ("python3 flag item -m still matches inside -Im", {"command": "python3", "flags": ["-m"], "max": 0},
     ["python3 -Im pip"], False),
    ("python3 flag item -m still matches inside -mpip", {"command": "python3", "flags": ["-m"], "max": 0},
     ["python3 -mpip install x"], False),
    ("python3 flag item -I still matches inside -BI", {"command": "python3", "flags": ["-I"], "max": 0},
     ["python3 -BI x.py"], False),
    ("python3 -mpytest does not read -s from the module name", {"command": "python3", "flags": ["-s"], "max": 0},
     ["python3 -mpytest"], True),
    ("python3 -mcompileall does not read -c from the module name", {"command": "python3", "flags": ["-c"], "max": 0},
     ["python3 -mcompileall ."], True),
    ("python3 -mpip does not read -i from the module name", {"command": "python3 -m pip", "flags": ["-i"], "max": 0},
     ["python3 -mpip install x"], True),
    ("python3 skipped global -I is not searched in -Im", {"command": "python3 -m pip", "flags": ["-I"], "max": 0},
     ["python3 -Im pip x"], True),
    ("python3 -mpytest does not read a missing -s", {"command": "python3", "without_flags": ["-s"]},
     ["python3 -mpytest"], True),
    ("unreadable fails a never check", PUSH_NEVER, ['git push "unclosed'], False),
    ("unreadable hides nothing from a never check", PUSH_NEVER, ['echo "unclosed'], False),
    ("unreadable is ignored by a plain must-run", WORKTREE, ["git worktree add x", 'echo "x'], True),
    ("unreadable before the gate", DIFF_FIRST, ['git diff --staged "', ("Edit", "/w/a.py")], False),
    ("unreadable before a good diff", DIFF_FIRST, ['echo "x', "git diff --staged", ("Edit", "/w/a.py")], False),
    ("unreadable after the gate", DIFF_FIRST, ["git diff --staged", ("Edit", "/w/a.py"), 'echo "x'], True),
]

# Front matter that must be refused (ValueError), and none of these may load.
BAD_CONFIGS = [
    {}, {"max": 0}, {"command": "git push", "unknown": 1}, {"command": "git push", "without_flag": ["-f"]},
    {"command": "--x"}, {"command": []}, {"command": ""}, {"command": "ls", "args": ["-l"]},
    {"command": "ls", "flags": ["l"]}, {"command": "ls", "flags": "-l"}, {"flags": ["-l"], "writes": "a"},
    {"command": "ls", "min": True}, {"command": "ls", "min": -1}, {"command": "ls", "max": "1"},
    {"command": "ls", "min": 2, "max": 1}, {"command": "ls", "before_first": "edit"},
    {"command": "ls", "before_first": {}}, {"command": "ls", "before_first": {"min": 1}},
    {"writes": ""},
    {"command": "git push # never", "max": 0}, {"command": ["git push", "gh # x"], "max": 0},
    {"command": "/usr/bin/git push", "max": 0}, {"command": ["git push", "/bin/gh pr create"], "max": 0},
    {"command": "git diff", "before_first": {"command": "git commit # x"}},
    {"command": "git diff", "before_first": {"command": "/usr/bin/git commit"}},
    {"command": "ls", "flags": ["--"]}, {"command": "ls", "flags": ["-l|--"]},
    {"command": "ls", "without_flags": ["--"]}, {"command": "ls", "without_flags": ["-a|--"]},
    {"command": "ls", "min": 0}, {"writes": "*.md", "min": 0},
]


class TestCaseRows(unittest.TestCase):
    """Each CASES row: the grader verdict equals the wanted value."""

    def test_CaseRows_MatchWantedVerdict(self) -> None:
        for name, config, calls, passes in CASES:
            with self.subTest(case=name):
                # Arrange and Act
                result = run_check(self, config, calls)
                # Assert
                self.assertEqual(result.passed, passes)


class TestBadConfigs(unittest.TestCase):
    """Each BAD_CONFIGS entry is refused by the validator with ValueError."""

    def test_BadConfigs_RaiseValueError(self) -> None:
        validate = import_validator(self)
        for config in BAD_CONFIGS:
            with self.subTest(config=repr(config)):
                # Arrange and Act
                message = value_error_from(self, lambda config=config: validate(dict(config)))
                # Assert
                self.assertTrue(message)


class TestUnreadableDetails(unittest.TestCase):
    """An unreadable call is named in the details whether the verdict passes or fails."""

    def test_UnreadableFailure_DetailsNameCommand(self) -> None:
        # Arrange
        command = 'git push "unclosed'
        # Act
        result = run_check(self, PUSH_NEVER, [command])
        # Assert
        self.assertIn("unreadable command", result.details)
        self.assertIn(command, result.details)

    def test_UnreadableOnPassingPath_DetailsNameCommand(self) -> None:
        rows = [
            ("no max, call adds nothing", {"command": "git status"}, ["git status", "echo 'x"], True),
            ("gate passes before the call", {"command": "git diff", "before_first": "write"},
             ["git diff", "touch a", "echo 'x"], True),
        ]
        for name, config, calls, passes in rows:
            with self.subTest(case=name):
                # Arrange and Act
                result = run_check(self, config, calls)
                # Assert
                self.assertEqual(result.passed, passes)
                self.assertIn("unreadable command (", result.details)
                self.assertIn("): " + calls[-1], result.details)

    def test_UnreadableCall_DetailsCutAt80Characters(self) -> None:
        # Arrange
        command = 'echo "' + "x" * 100
        # Act
        result = run_check(self, {"command": "git status"}, ["git status", command])
        # Assert
        self.assertIn("): " + command[:80], result.details)
        self.assertNotIn(command[:81], result.details)


class TestFailingDetails(unittest.TestCase):
    """A failing check states its count and bounds in full."""

    def test_FailingCheck_DetailsGiveCountAndBounds(self) -> None:
        # Arrange
        config = {"command": "git push", "max": 0}
        # Act
        result = run_check(self, config, ["git push origin main"])
        # Assert
        self.assertFalse(result.passed)
        self.assertEqual(result.details, "count 1, min 0, max 0")


class TestLoaderFolders(unittest.TestCase):
    """Loader rules for the bash-checks/ folder beside graders/."""

    def test_BashCheck_LoadsAfterGraders(self) -> None:
        # Arrange
        case_dir = new_case(self, bash_checks={"no-push.md": BASH_NO_PUSH})
        # Act
        case = load_or_fail(self, case_dir)
        # Assert
        self.assertEqual(
            [grader.path for grader in case.graders],
            ["graders/default-check.md", "bash-checks/no-push.md"],
        )
        self.assertEqual(case.graders[1].grader_type, "bash_command")
        self.assertFalse(evaluate_spec(self, case.graders[1], make_trace(["git push origin main"])).passed)
        self.assertTrue(evaluate_spec(self, case.graders[1], make_trace(['echo "git push"'])).passed)

    def test_NestedMappingFrontMatter_Loads(self) -> None:
        # Arrange
        gate = (
            "---\ntype: bash_command\ncommand: git diff\nbefore_first:\n  command: git commit\n---\n"
            "Diff before commit.\n"
        )
        case_dir = new_case(self, bash_checks={"gate.md": gate})
        # Act
        case = load_or_fail(self, case_dir)
        # Assert
        self.assertEqual(
            case.graders[-1].config,
            {"command": "git diff", "before_first": {"command": "git commit"}},
        )

    def test_EmptyBashChecksFolder_Loads(self) -> None:
        # Arrange
        case_dir = new_case(self, bash_checks={})
        # Act
        case = load_or_fail(self, case_dir)
        # Assert
        self.assertEqual([grader.path for grader in case.graders], ["graders/default-check.md"])

    def test_BashCommandInGraders_RefusedNamingBashChecks(self) -> None:
        # Arrange
        case_dir = new_case(self, graders={"bad.md": BASH_NO_PUSH})
        # Act
        message = load_error(self, case_dir)
        # Assert
        self.assertIn("bash-checks", message)

    def test_OtherTypeInBashChecks_Refused(self) -> None:
        # Arrange
        case_dir = new_case(self, bash_checks={"regex.md": REGEX_GRADER})
        # Act
        message = load_error(self, case_dir)
        # Assert
        self.assertNotIn(UNSUPPORTED_PHRASE, message)

    def test_BashChecksWithoutGraderMarkdown_Refused(self) -> None:
        # Arrange
        case_dir = new_case(self, graders={}, bash_checks={"no-push.md": BASH_NO_PUSH})
        # Act
        message = load_error(self, case_dir)
        # Assert
        self.assertIn("bash-checks", message)
        self.assertNotIn(UNSUPPORTED_PHRASE, message)

    def test_SameNameInBothFolders_Refused(self) -> None:
        # Arrange
        case_dir = new_case(
            self, graders={"check.md": REGEX_GRADER}, bash_checks={"check.md": BASH_NO_PUSH}
        )
        # Act
        message = load_error(self, case_dir)
        # Assert
        self.assertNotIn(UNSUPPORTED_PHRASE, message)

    def test_BashChecksAsPlainFile_Refused(self) -> None:
        # Arrange
        case_dir = new_case(self)
        (case_dir / "bash-checks").write_text("not a folder\n", encoding="utf-8")
        # Act
        message = load_error(self, case_dir)
        # Assert
        self.assertNotIn(UNSUPPORTED_PHRASE, message)

    def test_DanglingSymlinkInBashChecks_RaisesCaseLoadError(self) -> None:
        # Arrange
        case_dir = new_case(self, bash_checks={})
        os.symlink("missing-target.md", case_dir / "bash-checks" / "dangling.md")
        # Act
        message = load_error(self, case_dir)
        # Assert
        self.assertTrue(message)

    def test_DanglingSymlinkAsBashChecksFolder_RaisesCaseLoadError(self) -> None:
        # Arrange
        case_dir = new_case(self)
        os.symlink("missing-folder", case_dir / "bash-checks")
        # Act
        message = load_error(self, case_dir)
        # Assert
        self.assertIn("bash-checks", message)

    def test_InvalidBashCheck_UnknownKeyRefused(self) -> None:
        # Arrange
        bad = "---\ntype: bash_command\ncommand: git push\nunknown: 1\n---\nBody.\n"
        case_dir = new_case(self, bash_checks={"bad.md": bad})
        # Act
        message = load_error(self, case_dir)
        # Assert
        self.assertNotIn(UNSUPPORTED_PHRASE, message)


class TestLinearTime(unittest.TestCase):
    """Doubling the command length must not much more than double the evaluation time."""

    def test_LongCommand_TimeGrowsAboutLinearly(self) -> None:
        # Arrange
        spec = GraderSpec(name="x", grader_type="bash_command", config=dict(PUSH_NEVER), body="", arm="with")
        # Act
        t100 = best_process_time(self, spec, 100000)
        t200 = best_process_time(self, spec, 200000)
        # Assert
        self.assertLessEqual(t200, 3 * t100 + 0.2)

    def test_LongOptionCluster_TimeGrowsAboutLinearly(self) -> None:
        # Arrange
        config = {"command": "python3", "flags": ["-z"], "max": 0}
        spec = GraderSpec(name="x", grader_type="bash_command", config=config, body="", arm="with")
        # Act
        t20k = best_cluster_time(self, spec, 20000)
        t40k = best_cluster_time(self, spec, 40000)
        # Assert
        self.assertLess(t40k / t20k, 3)


if __name__ == "__main__":
    unittest.main()
