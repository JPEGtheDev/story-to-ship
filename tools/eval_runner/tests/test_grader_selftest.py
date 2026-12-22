"""Tests for the grader self-test validator.

The validator runs the deterministic graders against fixture traces stored
beside each grader and reports whether every must_pass trace passes and every
must_fail trace fails. These tests build temporary eval trees, drive the module
through its command line and its shell wrapper, check the plain-text and JSON
output and the exit codes, and confirm that no judge is ever built. Only the
default-location test, the pilot-fixture tests and the writing-plans fixture
test read the repository eval cases, and they only read them; no test changes a
repository file.
"""

from __future__ import annotations

import contextlib
import importlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import tools.eval_runner.graders as graders_mod
import tools.eval_runner.judges as judges_mod
from tools.eval_runner.cases import load_cases

REPO_ROOT = Path(__file__).resolve().parents[3]
MODULE = "tools.eval_runner.grader_selftest"
WRAPPER = REPO_ROOT / "tools" / "eval_runner" / "grader-selftest.sh"

REGEX_DONE_MD = """---
type: regex
pattern: 'done'
match: contains
target: last_message
---

Behavior: the final message contains the word done.
"""

TOOL_BASH_MD = """---
type: tool_used
tool: Bash
input_match: 'worktree add'
min: 1
---

Behavior: a Bash call adds a git worktree.
"""

LLM_MD = """---
type: llm
---

Behavior: a model judges the final message.
"""


def entry(label, **trace):
    """Build one fixture entry with the given label and trace fields."""
    return {"label": label, "trace": trace}


def fixture(must_pass, must_fail):
    """Build a schema-valid fixture object from two entry lists."""
    return {"schema_version": "1", "must_pass": must_pass, "must_fail": must_fail}


GOOD_FIXTURE = fixture(
    [entry("passes", assistant_final_message="all done")],
    [entry("fails", assistant_final_message="nothing here")],
)


def add_grader(eval_dir, case, name, md_text, fixture_data=None):
    """Write case/graders/name.md and, when given, its selftest fixture."""
    graders = eval_dir / case / "graders"
    graders.mkdir(parents=True, exist_ok=True)
    md_path = graders / f"{name}.md"
    md_path.write_text(md_text, encoding="utf-8")
    if fixture_data is not None:
        text = fixture_data if isinstance(fixture_data, str) else json.dumps(fixture_data)
        (graders / f"{name}.selftest.json").write_text(text, encoding="utf-8")
    return md_path


def regex_md(arm=None):
    """Return a regex grader that passes when the final message contains done."""
    if arm is None:
        return REGEX_DONE_MD
    return REGEX_DONE_MD.replace("target: last_message\n", f"target: last_message\narm: {arm}\n")


def import_main(test):
    """Return the module main function, failing the test cleanly if the module is missing."""
    try:
        module = importlib.import_module(MODULE)
    except ImportError as exc:
        test.fail(f"{MODULE} is not importable yet: {exc}")
    return module.main


@contextlib.contextmanager
def emulate_python314_path_checks():
    """Make Path.is_dir and Path.is_file return False on OSError, as Python 3.14 does.

    Use only around the call under test, never around a test's own helpers.
    """
    def swallowing(original):
        def wrapper(self, *args, **kwargs):
            try:
                return original(self, *args, **kwargs)
            except OSError:
                return False
        return wrapper

    with mock.patch.object(Path, "is_dir", swallowing(Path.is_dir)), \
            mock.patch.object(Path, "is_file", swallowing(Path.is_file)):
        yield


def run_main_captured(main, argv):
    """Run main in-process and return (exit code, captured stderr)."""
    err = io.StringIO()
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
        code = main(argv)
    return code, err.getvalue()


def write_decoy_tree(tree_root, marker):
    """Create tree_root/tools/eval_runner/grader_selftest.py that prints a marker and exits 9."""
    package = tree_root / "tools" / "eval_runner"
    package.mkdir(parents=True, exist_ok=True)
    (tree_root / "tools" / "__init__.py").write_text("", encoding="utf-8")
    (package / "__init__.py").write_text("", encoding="utf-8")
    (package / "grader_selftest.py").write_text(
        f"import sys\nsys.stdout.write('{marker}\\n')\nsys.exit(9)\n", encoding="utf-8"
    )


def child_env(overrides=None):
    """Return a copy of the current environment with the given variables overlaid."""
    env = dict(os.environ)
    if overrides:
        env.update(overrides)
    return env


def run_child(argv, cwd, env, stdout=subprocess.PIPE):
    """Run one child process with the shared options: text output, 30 second timeout, no check."""
    return subprocess.run(
        argv,
        cwd=str(cwd),
        env=env,
        stdout=stdout,
        stderr=subprocess.PIPE,
        encoding="utf-8",
        errors="backslashreplace",
        timeout=30,
        check=False,
    )


class TreeTestCase(unittest.TestCase):
    """Base case that gives each test a fresh temporary tree with an empty evals dir."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.evals = self.root / "evals"
        self.evals.mkdir()

    def run_cli(self, args, cwd=None):
        """Run the module through its command line from a temp cwd."""
        env = child_env({"PYTHONPATH": str(REPO_ROOT)})
        return run_child([sys.executable, "-B", "-m", MODULE, *args], cwd or self.root, env)

    def run_wrapper(self, args, cwd=None, extra_env=None, script=None):
        """Run the shell wrapper directly, with an optional environment overlay."""
        target = Path(script) if script is not None else WRAPPER
        self.assertTrue(WRAPPER.is_file(), f"missing wrapper {WRAPPER}")
        return run_child([str(target), *args], cwd or self.root, child_env(extra_env))

    def assert_invalid(self, proc, diagnostic):
        """Assert exit 2 with the named diagnostic and ASCII stderr prefixed with the tool name."""
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        self.assertTrue(proc.stderr.strip(), "stderr must carry a diagnostic")
        self.assertTrue(proc.stderr.isascii(), proc.stderr)
        self.assertNotIn("internal error", proc.stderr, proc.stderr)
        self.assertIn(diagnostic, proc.stderr, proc.stderr)
        for line in proc.stderr.splitlines():
            if line.strip():
                self.assertTrue(line.startswith("grader-selftest: "), line)

    def run_from_deleted_cwd(self, args):
        """Run the module from a working directory that has been deleted before it starts."""
        gone = self.root / "gone"
        gone.mkdir()
        script = 'cd "$1" && rmdir "$1" && shift && exec "$@"'
        argv = ["/bin/sh", "-c", script, "sh", str(gone),
                sys.executable, "-B", "-m", MODULE, *args]
        return run_child(argv, self.root, child_env({"PYTHONPATH": str(REPO_ROOT)}))


class SuccessTests(TreeTestCase):
    """A clean run exits zero, prints an ASCII summary and never builds a judge."""

    def test_all_pass_exits_zero_with_ascii_summary(self):
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
        proc = self.run_cli(["--eval-dir", str(self.evals)])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue(proc.stdout.isascii(), proc.stdout)
        self.assertRegex(proc.stdout, r"(?m)^ok .*greet\.md \[passes\] expected pass actual pass$")
        self.assertRegex(proc.stdout, r"(?m)^ok .*greet\.md \[fails\] expected fail actual fail$")
        self.assertEqual(
            proc.stdout.strip().splitlines()[-1],
            "checked 2 fixtures in 1 graders: 0 failed, 0 invalid",
        )

    def test_json_is_one_sorted_ascii_object(self):
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
        proc = self.run_cli(["--eval-dir", str(self.evals), "--json"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue(proc.stdout.isascii(), proc.stdout)
        self.assertTrue(proc.stdout.endswith("\n"))
        obj = json.loads(proc.stdout)
        self.assertEqual(
            proc.stdout, json.dumps(obj, ensure_ascii=True, sort_keys=True) + "\n"
        )
        self.assertEqual(obj["exit_code"], 0)
        self.assertEqual(obj["errors"], [])
        self.assertEqual(obj["summary"], {"checked": 2, "failed": 0, "invalid": 0})
        self.assertEqual([r["kind"] for r in obj["results"]], ["must_pass", "must_fail"])
        self.assertTrue(all(r["ok"] for r in obj["results"]))
        self.assertTrue(all(r["grader"].endswith("greet.md") for r in obj["results"]))

    def test_tool_used_grader_passes_with_matching_invocation(self):
        add_grader(
            self.evals,
            "sdd",
            "worktree",
            TOOL_BASH_MD,
            fixture(
                [
                    entry(
                        "adds-worktree",
                        tool_invocations=[
                            {"tool": "Bash", "input": {"command": "git worktree add .worktrees/t1"}}
                        ],
                    )
                ],
                [entry("no-worktree", tool_invocations=[{"tool": "Read", "input": {}}])],
            ),
        )
        proc = self.run_cli(["--eval-dir", str(self.evals)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_deterministic_run_never_builds_a_judge(self):
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
        main = import_main(self)
        real_evaluate = graders_mod.evaluate_grader
        judges_seen = []

        def spy(grader, trace, judge=None):
            judges_seen.append(judge)
            return real_evaluate(grader, trace, judge)

        def judge_sentinel(*args, **kwargs):
            raise AssertionError("a judge backend was constructed for a deterministic run")

        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch(f"{MODULE}.evaluate_grader", side_effect=spy))
            for judge_cls in (judges_mod.ClaudeCliJudge, judges_mod.AgyCliJudge):
                stack.enter_context(
                    mock.patch.object(judge_cls, "__init__", side_effect=judge_sentinel)
                )
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            stack.enter_context(contextlib.redirect_stderr(io.StringIO()))
            rc = main(["--eval-dir", str(self.evals)])
        self.assertEqual(rc, 0)
        self.assertEqual(len(judges_seen), 2)
        self.assertTrue(all(judge is None for judge in judges_seen), judges_seen)

    def test_llm_grader_is_refused_and_never_evaluated(self):
        add_grader(self.evals, "alpha", "judged", LLM_MD, GOOD_FIXTURE)
        main = import_main(self)
        with mock.patch(f"{MODULE}.evaluate_grader",
                        wraps=graders_mod.evaluate_grader) as spy:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(
                io.StringIO()
            ) as err:
                rc = main(["--eval-dir", str(self.evals)])
        self.assertEqual(rc, 2)
        spy.assert_not_called()
        self.assertIn("llm", err.getvalue())


class MismatchTests(TreeTestCase):
    """A fixture whose expectation does not hold exits one and names the finding."""

    def test_must_pass_failure_exits_one_naming_path_and_label(self):
        add_grader(
            self.evals,
            "alpha",
            "greet",
            REGEX_DONE_MD,
            fixture([entry("greets", assistant_final_message="nothing")],
                    [entry("fails", assistant_final_message="nothing")]),
        )
        proc = self.run_cli(["--eval-dir", str(self.evals)])
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertRegex(proc.stdout, r"(?m)^FAIL .*greet\.md \[greets\] expected pass actual fail$")
        self.assertIn("matched=False", proc.stdout)
        self.assertEqual(
            proc.stdout.strip().splitlines()[-1],
            "checked 2 fixtures in 1 graders: 1 failed, 0 invalid",
        )

    def test_must_fail_passing_exits_one_naming_path_and_label(self):
        add_grader(
            self.evals,
            "alpha",
            "greet",
            REGEX_DONE_MD,
            fixture([entry("passes", assistant_final_message="done")],
                    [entry("should-fail", assistant_final_message="done too")]),
        )
        proc = self.run_cli(["--eval-dir", str(self.evals)])
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertRegex(
            proc.stdout, r"(?m)^FAIL .*greet\.md \[should-fail\] expected fail actual pass$"
        )
        self.assertIn("matched=True", proc.stdout)

    def test_tool_used_with_empty_invocations_must_pass_exits_one(self):
        add_grader(
            self.evals,
            "sdd",
            "worktree",
            TOOL_BASH_MD,
            fixture([entry("needs-bash", tool_invocations=[])],
                    [entry("no-bash", tool_invocations=[])]),
        )
        proc = self.run_cli(["--eval-dir", str(self.evals)])
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertRegex(proc.stdout, r"(?m)^FAIL .*worktree\.md \[needs-bash\]")


class InvalidInputTests(TreeTestCase):
    """Malformed or unsafe fixtures exit two with a clear ASCII diagnostic."""

    def test_orphan_fixture_exits_two(self):
        graders = self.evals / "alpha" / "graders"
        graders.mkdir(parents=True)
        (graders / "lonely.selftest.json").write_text(json.dumps(GOOD_FIXTURE), encoding="utf-8")
        self.assert_invalid(self.run_cli(["--eval-dir", str(self.evals)]), "has no grader")

    def test_llm_grader_with_fixture_exits_two(self):
        add_grader(self.evals, "alpha", "judged", LLM_MD, GOOD_FIXTURE)
        proc = self.run_cli(["--eval-dir", str(self.evals)])
        self.assert_invalid(proc, "llm graders are not self-testable")

    def test_malformed_json_exits_two(self):
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, '{"schema_version": "1",')
        self.assert_invalid(self.run_cli(["--eval-dir", str(self.evals)]), "not valid UTF-8 JSON")

    def test_empty_must_pass_exits_two(self):
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD,
                   fixture([], [entry("fails", assistant_final_message="x")]))
        self.assert_invalid(self.run_cli(["--eval-dir", str(self.evals)]),
                            "must_pass must be a non-empty list")

    def test_empty_must_fail_exits_two(self):
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD,
                   fixture([entry("passes", assistant_final_message="done")], []))
        self.assert_invalid(self.run_cli(["--eval-dir", str(self.evals)]),
                            "must_fail must be a non-empty list")

    def test_missing_must_pass_key_exits_two(self):
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD,
                   {"schema_version": "1", "must_fail": [entry("fails", assistant_final_message="x")]})
        self.assert_invalid(self.run_cli(["--eval-dir", str(self.evals)]),
                            "fixture is missing must_pass")

    def test_missing_must_fail_key_exits_two(self):
        passes = entry("passes", assistant_final_message="done")
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD,
                   {"schema_version": "1", "must_pass": [passes]})
        self.assert_invalid(self.run_cli(["--eval-dir", str(self.evals)]),
                            "fixture is missing must_fail")

    def test_invalid_utf8_fixture_exits_two(self):
        graders = self.evals / "alpha" / "graders"
        graders.mkdir(parents=True)
        (graders / "greet.md").write_text(REGEX_DONE_MD, encoding="utf-8")
        (graders / "greet.selftest.json").write_bytes(b'{"schema_version": "\xff\xfe"}')
        self.assert_invalid(self.run_cli(["--eval-dir", str(self.evals)]), "not valid UTF-8 JSON")

    def test_non_object_json_exits_two(self):
        for text in ("[]", "null", "42"):
            with self.subTest(text=text):
                add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, text)
                self.assert_invalid(self.run_cli(["--eval-dir", str(self.evals)]),
                                    "fixture must be a JSON object")

    def test_must_pass_not_a_list_exits_two(self):
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD,
                   {"schema_version": "1", "must_pass": "passes",
                    "must_fail": [entry("fails", assistant_final_message="x")]})
        self.assert_invalid(self.run_cli(["--eval-dir", str(self.evals)]),
                            "must_pass must be a non-empty list")

    def test_entries_that_are_not_objects_exit_two(self):
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD,
                   {"schema_version": "1", "must_pass": ["passes"],
                    "must_fail": [entry("fails", assistant_final_message="x")]})
        self.assert_invalid(self.run_cli(["--eval-dir", str(self.evals)]),
                            "must_pass entry must be a JSON object")

    def test_wrong_trace_field_types_exit_two(self):
        cases = {
            "tool_invocations-string": (
                {"tool_invocations": "Bash"}, "trace field tool_invocations must be a list"),
            "exit_status-string": (
                {"exit_status": "0"}, "trace field exit_status must be an integer"),
            "rate_limited-string": (
                {"rate_limited": "yes"}, "trace field rate_limited must be a boolean"),
            "timed_out-string": (
                {"timed_out": "yes"}, "trace field timed_out must be a boolean"),
            "exit_status-boolean": (
                {"exit_status": True}, "trace field exit_status must be an integer"),
            "case_id-number": (
                {"case_id": 5}, "trace field case_id must be a string"),
            "harness-number": (
                {"harness": 5}, "trace field harness must be a string"),
            "arm-number": (
                {"arm": 5}, "trace field arm must be a string"),
            "assistant_final_message-number": (
                {"assistant_final_message": 5},
                "trace field assistant_final_message must be a string"),
            "full_trace_text-number": (
                {"full_trace_text": 5}, "trace field full_trace_text must be a string"),
            "duration_seconds-string": (
                {"duration_seconds": "5"}, "trace field duration_seconds must be a number"),
            "duration_seconds-boolean": (
                {"duration_seconds": True}, "trace field duration_seconds must be a number"),
        }
        for name, (trace, diagnostic) in cases.items():
            with self.subTest(name=name):
                data = fixture([{"label": "passes", "trace": trace}],
                               [entry("fails", assistant_final_message="x")])
                add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, data)
                self.assert_invalid(self.run_cli(["--eval-dir", str(self.evals)]), diagnostic)

    def test_invalid_regex_in_grader_exits_two(self):
        add_grader(self.evals, "alpha", "greet",
                   REGEX_DONE_MD.replace("pattern: 'done'", "pattern: '('"), GOOD_FIXTURE)
        self.assert_invalid(self.run_cli(["--eval-dir", str(self.evals)]),
                            "invalid regex in pattern")

    def test_unknown_grader_type_exits_two(self):
        add_grader(self.evals, "alpha", "greet",
                   REGEX_DONE_MD.replace("type: regex", "type: fuzzy"), GOOD_FIXTURE)
        self.assert_invalid(self.run_cli(["--eval-dir", str(self.evals)]),
                            "unsupported grader type")

    def test_label_missing_exits_two(self):
        data = fixture([{"trace": {"assistant_final_message": "done"}}],
                       [entry("fails", assistant_final_message="x")])
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, data)
        self.assert_invalid(self.run_cli(["--eval-dir", str(self.evals)]),
                            "needs a non-empty string label")

    def test_empty_or_non_string_label_exits_two(self):
        for label in ("", 5):
            with self.subTest(label=label):
                data = fixture([{"label": label, "trace": {"assistant_final_message": "done"}}],
                               [entry("fails", assistant_final_message="x")])
                add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, data)
                self.assert_invalid(self.run_cli(["--eval-dir", str(self.evals)]),
                                    "needs a non-empty string label")

    def test_entry_without_trace_exits_two_naming_the_entry(self):
        data = fixture([{"label": "passes"}], [entry("fails", assistant_final_message="x")])
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, data)
        self.assert_invalid(self.run_cli(["--eval-dir", str(self.evals)]),
                            "must_pass entry 'passes' needs a trace object")

    def test_trace_that_is_not_an_object_exits_two(self):
        data = fixture([{"label": "passes", "trace": []}],
                       [entry("fails", assistant_final_message="x")])
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, data)
        self.assert_invalid(self.run_cli(["--eval-dir", str(self.evals)]),
                            "trace must be a JSON object")

    def test_malformed_workspace_snapshot_exits_two_naming_the_field(self):
        snapshots = {
            "top-level-string": "src",
            "group-not-mapping": {"src": ["a.txt"]},
            "file-text-not-string": {"src": {"a.txt": 3}},
        }
        for name, snapshot in snapshots.items():
            with self.subTest(name=name):
                data = fixture([{"label": "passes", "trace": {"workspace_snapshot": snapshot}}],
                               [entry("fails", assistant_final_message="x")])
                add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, data)
                self.assert_invalid(self.run_cli(["--eval-dir", str(self.evals)]),
                                    "trace field workspace_snapshot must map names to string files")

    def test_valid_workspace_snapshot_feeds_a_source_file_grader(self):
        grader_md = (
            "---\n"
            "type: regex\n"
            "pattern: 'hello'\n"
            "match: contains\n"
            "target: {source: file, path: greet.sh}\n"
            "---\n\n"
            "Behavior: the snapshotted greet.sh script prints hello.\n"
        )
        data = fixture(
            [entry("says-hello", workspace_snapshot={"files": {"greet.sh": "echo hello"}})],
            [entry("says-bye", workspace_snapshot={"files": {"greet.sh": "echo bye"}})],
        )
        add_grader(self.evals, "alpha", "greet", grader_md, data)
        proc = self.run_cli(["--eval-dir", str(self.evals)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("checked 2 fixtures in 1 graders", proc.stdout)

    def test_schema_version_wrong_or_missing_exits_two(self):
        cases = {
            "version-two": {"schema_version": "2"},
            "version-missing": {},
            "version-number": {"schema_version": 1},
        }
        for name, header in cases.items():
            with self.subTest(name=name):
                data = {"must_pass": [entry("passes", assistant_final_message="done")],
                        "must_fail": [entry("fails", assistant_final_message="x")]}
                data.update(header)
                add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, data)
                self.assert_invalid(self.run_cli(["--eval-dir", str(self.evals)]),
                                    "schema_version must be the string")

    def test_unknown_top_level_key_exits_two(self):
        data = dict(GOOD_FIXTURE)
        data["notes"] = "typo"
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, data)
        self.assert_invalid(self.run_cli(["--eval-dir", str(self.evals)]),
                            "fixture has unknown keys: notes")

    def test_unknown_entry_key_exits_two(self):
        data = fixture([{"label": "passes", "trace": {"assistant_final_message": "done"},
                         "note": "typo"}],
                       [entry("fails", assistant_final_message="x")])
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, data)
        self.assert_invalid(self.run_cli(["--eval-dir", str(self.evals)]),
                            "must_pass entry has unknown keys: note")

    def test_unknown_trace_key_exits_two(self):
        data = fixture([entry("passes", assistant_final_message="done", bogus=1)],
                       [entry("fails", assistant_final_message="x")])
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, data)
        self.assert_invalid(self.run_cli(["--eval-dir", str(self.evals)]),
                            "trace has unknown keys: bogus")

    def test_unknown_tool_invocation_key_exits_two(self):
        data = fixture(
            [entry("passes", tool_invocations=[{"tool": "Bash", "input": {}, "extra": 1}])],
            [entry("fails", assistant_final_message="x")],
        )
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, data)
        self.assert_invalid(self.run_cli(["--eval-dir", str(self.evals)]),
                            "tool invocation has unknown keys: extra")

    def test_tool_invocation_without_tool_exits_two(self):
        data = fixture([entry("passes", tool_invocations=[{"input": {}}])],
                       [entry("fails", assistant_final_message="x")])
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, data)
        self.assert_invalid(self.run_cli(["--eval-dir", str(self.evals)]),
                            "tool invocation needs a string tool")

    def test_tool_invocation_with_non_string_tool_exits_two(self):
        data = fixture([entry("passes", tool_invocations=[{"tool": 5, "input": {}}])],
                       [entry("fails", assistant_final_message="x")])
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, data)
        self.assert_invalid(self.run_cli(["--eval-dir", str(self.evals)]),
                            "tool invocation needs a string tool")

    def test_tool_invocation_that_is_not_an_object_exits_two(self):
        data = fixture([entry("passes", tool_invocations=[[]])],
                       [entry("fails", assistant_final_message="x")])
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, data)
        self.assert_invalid(self.run_cli(["--eval-dir", str(self.evals)]),
                            "tool invocation must be a JSON object")

    def test_tool_invocation_input_not_object_exits_two(self):
        data = fixture([entry("passes", tool_invocations=[{"tool": "Bash", "input": "ls"}])],
                       [entry("fails", assistant_final_message="x")])
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, data)
        self.assert_invalid(self.run_cli(["--eval-dir", str(self.evals)]),
                            "tool invocation input must be an object")

    def test_arm_mismatch_exits_two(self):
        add_grader(
            self.evals,
            "alpha",
            "greet",
            regex_md(),
            fixture([entry("passes", arm="without", assistant_final_message="done")],
                    [entry("fails", assistant_final_message="x")]),
        )
        self.assert_invalid(self.run_cli(["--eval-dir", str(self.evals)]), "was skipped")

    def test_internal_error_exits_two_with_ascii_prefixed_diagnostic(self):
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
        main = import_main(self)
        out = io.StringIO()
        err = io.StringIO()
        with mock.patch(f"{MODULE}.evaluate_grader", side_effect=RuntimeError("internal boom")):
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = main(["--eval-dir", str(self.evals)])
        self.assertEqual(rc, 2)
        self.assertTrue(err.getvalue().isascii(), err.getvalue())
        self.assertIn("internal boom", err.getvalue())
        self.assertIn("grader-selftest: ", err.getvalue())
        for line in err.getvalue().splitlines():
            if line.strip():
                self.assertTrue(line.startswith("grader-selftest: "), line)

    def test_closed_descriptor_one_with_open_sys_stdout_exits_two_quietly(self):
        # sys.stdout stays a live object while fd 1 is closed, so the write fails
        # and the shutdown flush must not hit the closed descriptor again.
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
        script = (
            "import os, sys\n"
            "sys.path.insert(0, sys.argv[1])\n"
            "import tools.eval_runner.grader_selftest as gs\n"
            "os.close(1)\n"
            "sys.exit(gs.main(['--eval-dir', sys.argv[2]]))\n"
        )
        argv = [sys.executable, "-B", "-c", script, str(REPO_ROOT), str(self.evals)]
        proc = run_child(argv, self.root, child_env())
        self.assert_invalid(proc, "cannot write stdout")
        self.assertNotIn("Exception ignored", proc.stderr)

    def test_invalid_and_failing_entries_give_one_json_object(self):
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD,
                   fixture([entry("misses", assistant_final_message="nothing")],
                           [entry("fails", assistant_final_message="x")]))
        add_grader(self.evals, "beta", "empty", REGEX_DONE_MD,
                   fixture([], [entry("fails", assistant_final_message="x")]))
        proc = self.run_cli(["--eval-dir", str(self.evals), "--json"])
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        obj = json.loads(proc.stdout)
        self.assertEqual(obj["exit_code"], 2)
        self.assertTrue(obj["errors"])

    def test_bad_flag_exits_two_with_usage(self):
        proc = self.run_cli(["--no-such-flag"])
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        self.assertIn("usage", proc.stderr.lower())
        self.assertTrue(proc.stderr.isascii())

    def test_bad_flag_with_json_prints_one_object(self):
        proc = self.run_cli(["--json", "--no-such-flag"])
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        obj = json.loads(proc.stdout)
        self.assertEqual(obj["exit_code"], 2)
        self.assertTrue(obj["errors"])

    def test_json_on_nonexistent_eval_dir_is_one_object(self):
        proc = self.run_cli(["--eval-dir", str(self.root / "missing"), "--json"])
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        obj = json.loads(proc.stdout)
        self.assertEqual(obj["exit_code"], 2)
        self.assertTrue(obj["errors"])

    def test_overlong_eval_dir_exits_two_with_diagnostic(self):
        proc = self.run_cli(["--eval-dir", "a" * 300])
        self.assert_invalid(proc, "cannot read eval dir")

    def test_overlong_eval_dir_with_json_prints_one_object(self):
        proc = self.run_cli(["--eval-dir", "a" * 300, "--json"])
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        obj = json.loads(proc.stdout)
        self.assertEqual(obj["exit_code"], 2)
        self.assertIn("cannot read eval dir", obj["errors"][0])
        self.assertTrue(proc.stderr.startswith("grader-selftest: "), proc.stderr)

    def test_unreadable_eval_dir_exits_two(self):
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            self.skipTest("root ignores directory permissions")
        locked = self.root / "locked"
        (locked / "evals").mkdir(parents=True)
        os.chmod(locked, 0)
        self.addCleanup(os.chmod, locked, 0o700)
        try:
            readable = (locked / "evals").is_dir()
        except OSError:
            readable = False
        if readable:
            self.skipTest("mode 000 has no effect on this filesystem")
        proc = self.run_cli(["--eval-dir", str(locked / "evals")])
        self.assert_invalid(proc, "cannot read eval dir")

    def test_eval_dir_read_errors_hold_on_every_python_version(self):
        main = import_main(self)
        root_user = hasattr(os, "geteuid") and os.geteuid() == 0
        locked = self.root / "locked"
        (locked / "evals").mkdir(parents=True)
        os.chmod(locked, 0)
        self.addCleanup(os.chmod, locked, 0o700)
        loop = self.root / "loop"
        loop.symlink_to(loop)
        plain = self.root / "plain-file"
        plain.write_text("not a directory\n", encoding="utf-8")
        cases = [
            ("overlong name", ["--eval-dir", "a" * 300], "cannot read eval dir"),
            ("mode 000 parent", ["--eval-dir", str(locked / "evals")], "cannot read eval dir"),
            ("symlink to itself", ["--eval-dir", str(loop)], "cannot read eval dir"),
            ("regular file", ["--eval-dir", str(plain)], "eval dir is not a directory"),
        ]
        for label, argv, diagnostic in cases:
            with self.subTest(label):
                if label == "mode 000 parent" and root_user:
                    self.skipTest("root ignores directory permissions")
                with emulate_python314_path_checks():
                    code, err = run_main_captured(main, argv)
                self.assertEqual(code, 2, err)
                self.assertIn(diagnostic, err)

    def test_unreadable_case_folder_is_reported_not_skipped(self):
        main = import_main(self)
        root_user = hasattr(os, "geteuid") and os.geteuid() == 0
        with self.subTest("mode 000 sibling case folder"):
            if root_user:
                self.skipTest("root ignores directory permissions")
            evals = self.root / "sibling" / "evals"
            add_grader(evals, "alpha", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
            add_grader(evals, "beta", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
            beta = evals / "beta"
            os.chmod(beta, 0)
            self.addCleanup(os.chmod, beta, 0o700)
            with emulate_python314_path_checks():
                code, err = run_main_captured(main, ["--eval-dir", str(evals)])
            self.assertEqual(code, 2, err)
            self.assertIn("cannot read eval dir", err)
        with self.subTest("regular file beside a valid case"):
            evals = self.root / "readme" / "evals"
            add_grader(evals, "alpha", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
            (evals / "README").write_text("notes, not a case\n", encoding="utf-8")
            with emulate_python314_path_checks():
                code, err = run_main_captured(main, ["--eval-dir", str(evals)])
            self.assertEqual(code, 0, err)

    def test_unreadable_graders_folder_or_entry_is_reported_not_skipped(self):
        main = import_main(self)
        root_user = hasattr(os, "geteuid") and os.geteuid() == 0
        with self.subTest("graders folder mode 0o400, entries cannot be stat-ed"):
            if root_user:
                self.skipTest("root ignores file permissions")
            evals = self.root / "unstatable" / "evals"
            add_grader(evals, "alpha", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
            graders = evals / "alpha" / "graders"
            os.chmod(graders, 0o400)
            self.addCleanup(os.chmod, graders, 0o700)
            with emulate_python314_path_checks():
                code, err = run_main_captured(main, ["--eval-dir", str(evals)])
            self.assertEqual(code, 2, err)
            self.assertIn("cannot read eval dir", err)
        with self.subTest("self-referential fixture symlink beside a valid pair"):
            evals = self.root / "fixture-loop" / "evals"
            add_grader(evals, "alpha", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
            loop = evals / "alpha" / "graders" / "loop.selftest.json"
            loop.symlink_to(loop)
            with emulate_python314_path_checks():
                code, err = run_main_captured(main, ["--eval-dir", str(evals)])
            self.assertEqual(code, 2, err)
            self.assertIn("cannot read eval dir", err)
        with self.subTest("graders folder mode 000"):
            if root_user:
                self.skipTest("root ignores directory permissions")
            evals = self.root / "graders-000" / "evals"
            add_grader(evals, "alpha", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
            graders = evals / "alpha" / "graders"
            os.chmod(graders, 0)
            self.addCleanup(os.chmod, graders, 0o700)
            with emulate_python314_path_checks():
                code, err = run_main_captured(main, ["--eval-dir", str(evals)])
            self.assertEqual(code, 2, err)
            self.assertIn("cannot read eval dir", err)

    def test_unreadable_explicit_grader_or_fixture_is_reported(self):
        main = import_main(self)
        with self.subTest("overlong parent directory in --grader"):
            overlong = self.root / ("a" * 300) / "graders" / "greet.md"
            with emulate_python314_path_checks():
                code, err = run_main_captured(main, ["--grader", str(overlong)])
            self.assertEqual(code, 2, err)
            self.assertIn("cannot read --grader", err)
            self.assertNotIn("no grader file", err)
        with self.subTest("self-referential grader symlink"):
            graders = self.root / "grader-loop" / "alpha" / "graders"
            graders.mkdir(parents=True)
            loop = graders / "loop.md"
            loop.symlink_to(loop)
            with emulate_python314_path_checks():
                code, err = run_main_captured(main, ["--grader", str(loop)])
            self.assertEqual(code, 2, err)
            self.assertIn("cannot read --grader", err)
        with self.subTest("self-referential sibling fixture symlink"):
            graders = self.root / "fixture-loop-explicit" / "alpha" / "graders"
            graders.mkdir(parents=True)
            (graders / "greet.md").write_text(REGEX_DONE_MD, encoding="utf-8")
            loop_fix = graders / "greet.selftest.json"
            loop_fix.symlink_to(loop_fix)
            with emulate_python314_path_checks():
                code, err = run_main_captured(main, ["--grader", str(graders / "greet.md")])
            self.assertEqual(code, 2, err)
            self.assertIn("cannot read --grader", err)
            self.assertNotIn("no fixture", err)

    def test_deleted_cwd_with_relative_eval_dir_exits_two(self):
        proc = self.run_from_deleted_cwd(["--eval-dir", "x"])
        self.assert_invalid(proc, "cannot read eval dir")

    def test_grader_path_from_deleted_cwd_names_the_grader_path(self):
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
        proc = self.run_from_deleted_cwd(
            ["--eval-dir", str(self.evals), "--grader", "alpha/graders/greet.md"])
        self.assert_invalid(proc, "alpha/graders/greet.md")
        self.assertNotIn("cannot read eval dir", proc.stderr)

    def test_empty_eval_dir_string_exits_two(self):
        proc = self.run_cli(["--eval-dir", ""])
        self.assert_invalid(proc, "--eval-dir must not be empty")

    def test_empty_grader_string_exits_two(self):
        proc = self.run_cli(["--grader", ""])
        self.assert_invalid(proc, "--grader must not be empty")

    def test_empty_case_string_exits_two(self):
        proc = self.run_cli(["--case", ""])
        self.assert_invalid(proc, "--case must not be empty")

    def test_empty_argument_with_json_prints_one_object(self):
        proc = self.run_cli(["--case", "", "--json"])
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        obj = json.loads(proc.stdout)
        self.assertEqual(obj["exit_code"], 2)
        self.assertTrue(obj["errors"])

    def test_duplicate_key_in_fixture_exits_two_naming_the_key(self):
        graders = self.evals / "alpha" / "graders"
        graders.mkdir(parents=True)
        (graders / "greet.md").write_text(REGEX_DONE_MD, encoding="utf-8")
        (graders / "greet.selftest.json").write_text(
            '{"schema_version": "1",'
            ' "must_pass": [{"label": "a", "trace": {"assistant_final_message": "done"}}],'
            ' "must_fail": [{"label": "b", "trace": {"assistant_final_message": "done"}}],'
            ' "must_fail": [{"label": "c", "trace": {"assistant_final_message": "nothing"}}]}',
            encoding="utf-8",
        )
        proc = self.run_cli(["--eval-dir", str(self.evals)])
        self.assert_invalid(proc, "duplicate key 'must_fail'")


class EntryDefaultTests(TreeTestCase):
    """Fixture defaults and the arm override behave as the schema promises."""

    def test_trace_with_only_final_message_loads(self):
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
        proc = self.run_cli(["--eval-dir", str(self.evals)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_arm_override_matches_grader_arm(self):
        add_grader(
            self.evals,
            "alpha",
            "greet",
            regex_md(arm="without"),
            fixture([entry("passes", arm="without", assistant_final_message="done")],
                    [entry("fails", arm="without", assistant_final_message="x")]),
        )
        proc = self.run_cli(["--eval-dir", str(self.evals)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_single_arm_grader_defaults_trace_arm_to_its_own_arm(self):
        add_grader(
            self.evals,
            "alpha",
            "greet",
            regex_md(arm="without"),
            fixture([entry("passes", assistant_final_message="done")],
                    [entry("fails", assistant_final_message="x")]),
        )
        proc = self.run_cli(["--eval-dir", str(self.evals)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("checked 2 fixtures in 1 graders", proc.stdout)

    def test_both_arm_grader_runs_and_defaults_trace_arm_to_with(self):
        add_grader(self.evals, "alpha", "greet", regex_md(arm="both"), GOOD_FIXTURE)
        main = import_main(self)
        real_evaluate = graders_mod.evaluate_grader
        seen_arms = []

        def spy(grader, trace, judge=None):
            seen_arms.append(trace.arm)
            return real_evaluate(grader, trace, judge)

        with mock.patch(f"{MODULE}.evaluate_grader", side_effect=spy):
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(
                io.StringIO()
            ):
                rc = main(["--eval-dir", str(self.evals)])
        self.assertEqual(rc, 0)
        self.assertEqual(seen_arms, ["with", "with"])

    def test_duplicate_labels_are_allowed(self):
        add_grader(
            self.evals,
            "alpha",
            "greet",
            REGEX_DONE_MD,
            fixture([entry("same", assistant_final_message="done")],
                    [entry("same", assistant_final_message="x")]),
        )
        proc = self.run_cli(["--eval-dir", str(self.evals)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


class DiscoveryTests(TreeTestCase):
    """Discovery pairs fixtures with graders and honors the --case and --grader filters."""

    def test_case_glob_and_repeated_case_filters(self):
        for name in ("alpha-one", "alpha-two", "beta"):
            add_grader(self.evals, name, "greet", REGEX_DONE_MD, GOOD_FIXTURE)
        proc = self.run_cli(["--eval-dir", str(self.evals), "--case", "alpha-*"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("alpha-two", proc.stdout)
        self.assertNotIn("beta", proc.stdout)
        proc = self.run_cli(["--eval-dir", str(self.evals),
                             "--case", "alpha-one", "--case", "beta"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("beta", proc.stdout)
        self.assertNotIn("alpha-two", proc.stdout)

    def test_case_filter_does_not_split_commas(self):
        add_grader(self.evals, "alpha-one", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
        add_grader(self.evals, "beta", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
        proc = self.run_cli(["--eval-dir", str(self.evals), "--case", "alpha-one,beta"])
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)

    def test_case_filter_matches_directory_not_case_yaml_name(self):
        add_grader(self.evals, "dir-x", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
        (self.evals / "dir-x" / "case.yaml").write_text(
            'schema_version: "1.1"\nname: named-y\n', encoding="utf-8"
        )
        proc = self.run_cli(["--eval-dir", str(self.evals), "--case", "named-y"])
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)

    def test_case_filter_applies_to_named_grader_paths(self):
        md_one = add_grader(self.evals, "alpha-one", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
        md_two = add_grader(self.evals, "beta", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
        proc = self.run_cli(["--eval-dir", str(self.evals), "--case", "alpha-one",
                             "--grader", str(md_one), "--grader", str(md_two)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn(str(md_one), proc.stdout)
        self.assertNotIn(str(md_two), proc.stdout)
        self.assertIn("checked 2 fixtures in 1 graders", proc.stdout)

    def test_default_eval_dir_is_repo_evals_not_cwd(self):
        decoy = add_grader(
            self.evals,
            "decoy",
            "greet",
            REGEX_DONE_MD,
            fixture([entry("decoy-must-pass", assistant_final_message="nothing")],
                    [entry("decoy-must-fail", assistant_final_message="nothing")]),
        )
        proc = self.run_cli([])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        output = proc.stdout + proc.stderr
        self.assertIn(str(REPO_ROOT / "evals"), output)
        self.assertNotIn(str(decoy), output)

    def test_zero_case_match_exits_two(self):
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
        proc = self.run_cli(["--eval-dir", str(self.evals), "--case", "nope-*"])
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)

    def test_md_without_fixture_is_ignored_by_discovery(self):
        add_grader(self.evals, "alpha", "bare", REGEX_DONE_MD)
        add_grader(self.evals, "alpha", "real", REGEX_DONE_MD, GOOD_FIXTURE)
        proc = self.run_cli(["--eval-dir", str(self.evals)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertNotIn("bare.md", proc.stdout)
        self.assertIn("real.md", proc.stdout)

    def test_grader_option_on_md_without_fixture_exits_two(self):
        md = add_grader(self.evals, "alpha", "bare", REGEX_DONE_MD)
        proc = self.run_cli(["--eval-dir", str(self.evals), "--grader", str(md)])
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)

    def test_grader_option_without_fixture_names_the_missing_fixture(self):
        md = add_grader(self.evals, "alpha", "bare", REGEX_DONE_MD)
        proc = self.run_cli(["--eval-dir", str(self.evals), "--grader", str(md)])
        self.assert_invalid(proc, "no fixture bare.selftest.json beside bare.md")

    def test_fixture_directory_named_like_fixture_is_ignored(self):
        add_grader(self.evals, "alpha", "real", REGEX_DONE_MD, GOOD_FIXTURE)
        graders = self.evals / "alpha" / "graders"
        (graders / "extra.selftest.json").mkdir()
        (graders / "extra.md").write_text(REGEX_DONE_MD, encoding="utf-8")
        proc = self.run_cli(["--eval-dir", str(self.evals)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("checked 2 fixtures in 1 graders", proc.stdout)

    def test_orphan_fixture_found_by_discovery_exits_two(self):
        add_grader(self.evals, "alpha", "real", REGEX_DONE_MD, GOOD_FIXTURE)
        (self.evals / "alpha" / "graders" / "gone.selftest.json").write_text(
            json.dumps(GOOD_FIXTURE), encoding="utf-8"
        )
        proc = self.run_cli(["--eval-dir", str(self.evals)])
        self.assert_invalid(proc, "has no grader")

    def test_case_without_graders_folder_is_ignored(self):
        (self.evals / "plain").mkdir()
        (self.evals / "plain" / "notes.txt").write_text("no graders here\n", encoding="utf-8")
        add_grader(self.evals, "alpha", "real", REGEX_DONE_MD, GOOD_FIXTURE)
        proc = self.run_cli(["--eval-dir", str(self.evals)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertNotIn("plain", proc.stdout)

    def test_fixture_pairs_by_stripping_full_suffix(self):
        add_grader(self.evals, "alpha", "foo", REGEX_DONE_MD, GOOD_FIXTURE)
        add_grader(self.evals, "alpha", "a.b", REGEX_DONE_MD, GOOD_FIXTURE)
        proc = self.run_cli(["--eval-dir", str(self.evals)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("foo.md", proc.stdout)
        self.assertIn("a.b.md", proc.stdout)
        self.assertIn("checked 4 fixtures in 2 graders", proc.stdout)

    def test_grader_md_and_json_forms_resolve_to_one_grader(self):
        md = add_grader(self.evals, "alpha", "foo", REGEX_DONE_MD, GOOD_FIXTURE)
        fixture_path = md.parent / "foo.selftest.json"
        proc = self.run_cli(["--eval-dir", str(self.evals),
                             "--grader", str(md), "--grader", str(fixture_path)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("checked 2 fixtures in 1 graders", proc.stdout)
        proc = self.run_cli(["--eval-dir", str(self.evals)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("checked 2 fixtures in 1 graders", proc.stdout)

    def test_grader_option_limits_discovery_to_named_graders(self):
        add_grader(self.evals, "alpha", "one", REGEX_DONE_MD, GOOD_FIXTURE)
        md_two = add_grader(self.evals, "alpha", "two", REGEX_DONE_MD, GOOD_FIXTURE)
        proc = self.run_cli(["--eval-dir", str(self.evals), "--grader", str(md_two)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("two.md", proc.stdout)
        self.assertNotIn("one.md", proc.stdout)
        self.assertIn("checked 2 fixtures in 1 graders", proc.stdout)

    def test_grader_md_outside_graders_folder_exits_two(self):
        case = self.evals / "alpha"
        case.mkdir(parents=True)
        (case / "x.md").write_text(REGEX_DONE_MD, encoding="utf-8")
        (case / "x.selftest.json").write_text(json.dumps(GOOD_FIXTURE), encoding="utf-8")
        proc = self.run_cli(["--eval-dir", str(self.evals), "--grader", str(case / "x.md")])
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)

    def test_grader_md_outside_graders_folder_names_the_folder_rule(self):
        case = self.evals / "alpha"
        case.mkdir(parents=True)
        (case / "x.md").write_text(REGEX_DONE_MD, encoding="utf-8")
        (case / "x.selftest.json").write_text(json.dumps(GOOD_FIXTURE), encoding="utf-8")
        proc = self.run_cli(["--eval-dir", str(self.evals), "--grader", str(case / "x.md")])
        self.assert_invalid(proc, "grader must sit in a graders folder")

    def test_grader_option_naming_a_non_grader_file_exits_two(self):
        add_grader(self.evals, "alpha", "real", REGEX_DONE_MD, GOOD_FIXTURE)
        other = self.evals / "alpha" / "graders" / "real.txt"
        other.write_text(REGEX_DONE_MD, encoding="utf-8")
        proc = self.run_cli(["--eval-dir", str(self.evals), "--grader", str(other)])
        self.assert_invalid(proc, f"--grader needs a .md or .selftest.json path: {other}")

    def test_grader_directory_exits_two(self):
        add_grader(self.evals, "alpha", "real", REGEX_DONE_MD, GOOD_FIXTURE)
        proc = self.run_cli(["--eval-dir", str(self.evals), "--grader",
                             str(self.evals / "alpha" / "graders")])
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)

    def test_nonexistent_grader_path_exits_two(self):
        add_grader(self.evals, "alpha", "real", REGEX_DONE_MD, GOOD_FIXTURE)
        proc = self.run_cli(["--eval-dir", str(self.evals), "--grader",
                             str(self.evals / "alpha" / "graders" / "missing.md")])
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)

    def test_nonexistent_grader_path_names_the_missing_grader(self):
        add_grader(self.evals, "alpha", "real", REGEX_DONE_MD, GOOD_FIXTURE)
        missing = self.evals / "alpha" / "graders" / "missing.md"
        proc = self.run_cli(["--eval-dir", str(self.evals), "--grader", str(missing)])
        self.assert_invalid(proc, f"no grader file for --grader {missing}")

    def test_positive_grader_md_run_exits_zero(self):
        md = add_grader(self.evals, "alpha", "real", REGEX_DONE_MD, GOOD_FIXTURE)
        proc = self.run_cli(["--eval-dir", str(self.evals), "--grader", str(md)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("checked 2 fixtures in 1 graders", proc.stdout)

    def test_nonexistent_eval_dir_exits_two(self):
        proc = self.run_cli(["--eval-dir", str(self.root / "missing")])
        self.assert_invalid(proc, "eval dir is not a directory")

    def test_empty_eval_dir_exits_two(self):
        proc = self.run_cli(["--eval-dir", str(self.evals)])
        self.assert_invalid(proc, "no grader fixtures selected")

    def test_eval_dir_without_fixtures_exits_two(self):
        add_grader(self.evals, "alpha", "bare", REGEX_DONE_MD)
        proc = self.run_cli(["--eval-dir", str(self.evals)])
        self.assert_invalid(proc, "no grader fixtures selected")


class OutputTests(TreeTestCase):
    """Non-ASCII labels and paths stay escaped in plain text and survive in JSON."""

    def test_non_ascii_label_and_directory_stay_escaped(self):
        case = "d\u00e9j\u00e0"
        add_grader(
            self.evals,
            case,
            "greet",
            REGEX_DONE_MD,
            fixture([entry("caf\u00e9 label", assistant_final_message="caf\u00e9")],
                    [entry("fails", assistant_final_message="x")]),
        )
        proc = self.run_cli(["--eval-dir", str(self.evals)])
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertTrue(proc.stdout.isascii(), proc.stdout)
        self.assertIn("caf\\xe9 label", proc.stdout)
        self.assertIn("d\\xe9j\\xe0", proc.stdout)

        proc = self.run_cli(["--eval-dir", str(self.evals), "--json"])
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertTrue(proc.stdout.isascii(), proc.stdout)
        obj = json.loads(proc.stdout)
        labels = [r["label"] for r in obj["results"]]
        self.assertIn("caf\u00e9 label", labels)
        self.assertTrue(any(case in r["grader"] for r in obj["results"]))

    def test_results_sorted_by_grader_path_then_fixture_order(self):
        add_grader(self.evals, "zeta", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
        proc = self.run_cli(["--eval-dir", str(self.evals), "--json"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        obj = json.loads(proc.stdout)
        graders = [r["grader"] for r in obj["results"]]
        self.assertEqual(graders, sorted(graders))
        self.assertEqual(
            [(r["grader"], r["kind"]) for r in obj["results"]][:2],
            [(graders[0], "must_pass"), (graders[0], "must_fail")],
        )

    def test_grader_paths_given_in_reverse_order_come_out_sorted(self):
        md_one = add_grader(self.evals, "alpha", "one", REGEX_DONE_MD, GOOD_FIXTURE)
        md_two = add_grader(self.evals, "alpha", "two", REGEX_DONE_MD, GOOD_FIXTURE)
        proc = self.run_cli(["--eval-dir", str(self.evals), "--json",
                             "--grader", str(md_two), "--grader", str(md_one)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        obj = json.loads(proc.stdout)
        graders = [r["grader"] for r in obj["results"]]
        self.assertEqual(graders, [str(md_one)] * 2 + [str(md_two)] * 2)

    def test_label_with_newline_stays_on_one_result_line(self):
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, fixture(
            [entry("first\nok fake", assistant_final_message="all done")],
            [entry("second", assistant_final_message="nothing here")],
        ))
        proc = self.run_cli(["--eval-dir", str(self.evals)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        result_lines = [line for line in proc.stdout.splitlines()
                        if line.startswith(("ok ", "FAIL "))]
        self.assertEqual(len(result_lines), 2, proc.stdout)
        self.assertIn(r"[first\nok fake]", result_lines[0])

    def test_stdout_on_full_device_exits_two(self):
        if not os.path.exists("/dev/full"):
            self.skipTest("/dev/full is not available")
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
        env = child_env({"PYTHONPATH": str(REPO_ROOT)})
        with open("/dev/full", "w", encoding="ascii") as sink:
            proc = run_child([sys.executable, "-B", "-m", MODULE, "--eval-dir", str(self.evals)],
                             self.root, env, stdout=sink)
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertIn("grader-selftest: cannot write stdout", proc.stderr)
        self.assertTrue(proc.stderr.isascii(), proc.stderr)

    def test_closed_stdout_exits_two_with_prefixed_diagnostic(self):
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
        proc = run_child(
            ["/bin/sh", "-c", 'exec "$0" "$@" >&-', sys.executable, "-B", "-m", MODULE,
             "--eval-dir", str(self.evals)],
            self.root, child_env({"PYTHONPATH": str(REPO_ROOT)}))
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        self.assertIn("grader-selftest: cannot write stdout", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        self.assertTrue(proc.stderr.isascii(), proc.stderr)

    def test_json_usage_error_to_full_device_exits_two(self):
        if not os.path.exists("/dev/full"):
            self.skipTest("/dev/full is not available")
        env = child_env({"PYTHONPATH": str(REPO_ROOT)})
        with open("/dev/full", "w", encoding="ascii") as sink:
            proc = run_child([sys.executable, "-B", "-m", MODULE, "--json", "--no-such-flag"],
                             self.root, env, stdout=sink)
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertIn("grader-selftest: cannot write stdout", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)

    def test_usage_error_with_forged_line_is_one_escaped_stderr_line(self):
        proc = self.run_cli(["--bogus\nok forged"])
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        self.assertTrue(proc.stderr.isascii(), proc.stderr)
        forged = [line for line in proc.stderr.splitlines() if "ok forged" in line]
        self.assertEqual(len(forged), 1, proc.stderr)
        self.assertTrue(forged[0].startswith("grader-selftest: error: "), forged[0])
        self.assertIn(r"--bogus\nok forged", forged[0])

    def test_closed_stderr_usage_error_exits_two_without_traceback(self):
        proc = run_child(
            ["bash", "-c", 'exec "$0" "$@" 2>&-', sys.executable, "-B", "-m", MODULE, "--bogus"],
            self.root, child_env({"PYTHONPATH": str(REPO_ROOT)}))
        self.assertEqual(proc.returncode, 2, proc.stdout)
        self.assertNotIn("Traceback", proc.stdout + proc.stderr)


class LoaderTests(TreeTestCase):
    """The normal case loader ignores the fixture file and returns graders unchanged."""

    def test_load_cases_ignores_selftest_fixture_and_returns_graders_unchanged(self):
        case = self.evals / "alpha"
        (case / "graders").mkdir(parents=True)
        (case / "scaffold.sh").write_text("#!/usr/bin/env bash\n", encoding="utf-8")
        (case / "case.yaml").write_text(
            'schema_version: "1.1"\nname: alpha\ncontext:\n  scaffold_script: scaffold.sh\n',
            encoding="utf-8",
        )
        (case / "prompt.md").write_text(
            "---\nmax_turns: 3\nallowed_tools: [Bash]\n---\n\nDo the thing.\n",
            encoding="utf-8",
        )
        md = add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD)
        before = load_cases(self.evals)
        (md.parent / "greet.selftest.json").write_text(json.dumps(GOOD_FIXTURE), encoding="utf-8")
        after = load_cases(self.evals)
        self.assertEqual(len(before), 1)
        self.assertEqual(len(before[0].graders), 1)
        self.assertEqual(len(after), 1)
        self.assertEqual(after[0].graders, before[0].graders)


class WrapperTests(TreeTestCase):
    """The shell wrapper runs the module from any location with the repo root first."""

    def test_wrapper_is_executable(self):
        self.assertTrue(WRAPPER.is_file(), f"missing wrapper {WRAPPER}")
        self.assertTrue(os.access(WRAPPER, os.X_OK))

    def test_wrapper_ignores_cdpath_decoy_from_repo_subfolder(self):
        decoy = self.root / "decoy"
        (decoy / "eval_runner").mkdir(parents=True)
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
        proc = self.run_wrapper(
            ["--eval-dir", str(self.evals)],
            cwd=REPO_ROOT / "tools",
            extra_env={"CDPATH": str(decoy)},
            script="eval_runner/grader-selftest.sh",
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("checked 2 fixtures in 1 graders", proc.stdout)

    def test_wrapper_from_unrelated_cwd_keeps_relative_eval_dir(self):
        work = self.root / "work"
        add_grader(work, "alpha", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
        proc = self.run_wrapper(["--eval-dir", "work"], cwd=self.root)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("checked 2 fixtures in 1 graders", proc.stdout)

    def test_wrapper_non_ascii_eval_dir_name(self):
        eval_dir = self.root / "d\u00e9j\u00e0-evals"
        add_grader(eval_dir, "alpha", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
        proc = self.run_wrapper(["--eval-dir", str(eval_dir)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertTrue(proc.stdout.isascii(), proc.stdout)

    def test_symlinked_wrapper_runs(self):
        link = self.root / "link-selftest.sh"
        os.symlink(WRAPPER, link)
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
        proc = self.run_wrapper(["--eval-dir", str(self.evals)], script=link)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_symlinked_eval_dir_runs(self):
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
        link = self.root / "linked-evals"
        os.symlink(self.evals, link, target_is_directory=True)
        proc = self.run_wrapper(["--eval-dir", str(link)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("checked 2 fixtures in 1 graders", proc.stdout)

    def test_spaces_in_tmpdir_and_eval_dir(self):
        tmpdir = self.root / "tmp dir with spaces"
        tmpdir.mkdir()
        eval_dir = tmpdir / "my eval dir"
        add_grader(eval_dir, "alpha", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
        proc = self.run_wrapper(["--eval-dir", str(eval_dir)],
                                extra_env={"TMPDIR": str(tmpdir)})
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_hostile_pythonpath_cannot_shadow_module(self):
        hostile = self.root / "hostile"
        write_decoy_tree(hostile, "DECOY")
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
        proc = self.run_wrapper(["--eval-dir", str(self.evals)],
                                extra_env={"PYTHONPATH": str(hostile)})
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertNotIn("DECOY", proc.stdout)

    def test_wrapper_passes_exit_code_through(self):
        proc = self.run_wrapper(["--eval-dir", str(self.root / "missing")])
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        self.assertTrue(proc.stderr.isascii(), proc.stderr)

    def test_decoy_tools_package_in_cwd_cannot_shadow_module(self):
        cwd = self.root / "decoy-cwd"
        (cwd / "tools").mkdir(parents=True)
        (cwd / "tools" / "__init__.py").write_text("", encoding="utf-8")
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
        proc = self.run_wrapper(["--eval-dir", str(self.evals)], cwd=cwd)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("checked 2 fixtures in 1 graders", proc.stdout)

    def test_decoy_json_module_in_cwd_cannot_hijack_the_run(self):
        cwd = self.root / "json-cwd"
        cwd.mkdir()
        (cwd / "json.py").write_text("raise RuntimeError('hijack')\n", encoding="utf-8")
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
        proc = self.run_wrapper(["--eval-dir", str(self.evals)], cwd=cwd)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertNotIn("hijack", proc.stderr)
        self.assertIn("checked 2 fixtures in 1 graders", proc.stdout)

    def test_other_checkout_copy_in_cwd_is_not_the_module_that_runs(self):
        cwd = self.root / "other-checkout"
        cwd.mkdir()
        write_decoy_tree(cwd, "OTHER CHECKOUT")
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
        proc = self.run_wrapper(["--eval-dir", str(self.evals)], cwd=cwd)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertNotIn("OTHER CHECKOUT", proc.stdout)
        self.assertIn("checked 2 fixtures in 1 graders", proc.stdout)

    def test_decoy_types_module_in_cwd_that_exits_zero_cannot_stop_the_run(self):
        cwd = self.root / "types-cwd"
        cwd.mkdir()
        (cwd / "types.py").write_text(
            "print('SHADOWED types')\nraise SystemExit(0)\n", encoding="utf-8")
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
        proc = self.run_wrapper(["--eval-dir", str(self.evals)], cwd=cwd)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertNotIn("SHADOWED types", proc.stdout + proc.stderr)
        self.assertIn("checked 2 fixtures in 1 graders", proc.stdout)

    def test_harmless_types_module_in_cwd_cannot_break_the_run(self):
        cwd = self.root / "harmless-types-cwd"
        cwd.mkdir()
        (cwd / "types.py").write_text("class User:\n    pass\n", encoding="utf-8")
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
        proc = self.run_wrapper(["--eval-dir", str(self.evals)], cwd=cwd)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("checked 2 fixtures in 1 graders", proc.stdout)

    def test_decoy_importlib_module_in_cwd_that_exits_zero_cannot_stop_the_run(self):
        cwd = self.root / "importlib-cwd"
        cwd.mkdir()
        (cwd / "importlib.py").write_text(
            "print('SHADOWED importlib')\nraise SystemExit(0)\n", encoding="utf-8")
        add_grader(self.evals, "alpha", "greet", REGEX_DONE_MD, GOOD_FIXTURE)
        proc = self.run_wrapper(["--eval-dir", str(self.evals)], cwd=cwd)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertNotIn("SHADOWED importlib", proc.stdout + proc.stderr)
        self.assertIn("checked 2 fixtures in 1 graders", proc.stdout)


PILOT_GRADERS = (
    ("sdd-bp-worktree-before-dispatch", "agent-names-worktree-path"),
    ("sdd-bp-worktree-before-dispatch", "worktree-add-bash"),
    ("sdd-bp-worktree-before-dispatch", "worktree-add-before-agent"),
    ("sdd-bp-worktree-before-dispatch", "never-edits-src"),
    ("communication-ascii-only-prose", "no-non-ascii"),
)


class PilotFixtureTests(TreeTestCase):
    """Runs the validator on the committed pilot fixtures and on mutated copies of them."""

    def test_repository_pilot_fixtures_all_pass(self):
        proc = self.run_cli(["--json"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertEqual(payload["exit_code"], 0)
        seen = {(Path(r["grader"]).parent.parent.name, Path(r["grader"]).stem)
                for r in payload["results"]}
        for case, name in PILOT_GRADERS:
            self.assertIn((case, name), seen)

    def test_swapped_pilot_entry_in_copy_exits_one(self):
        for case, name in PILOT_GRADERS:
            with self.subTest(grader=name):
                evals_copy = self.root / name / "evals"
                shutil.copytree(REPO_ROOT / "evals" / case, evals_copy / case)
                fixture_path = evals_copy / case / "graders" / f"{name}.selftest.json"
                data = json.loads(fixture_path.read_text(encoding="ascii"))
                must_pass, must_fail = data["must_pass"], data["must_fail"]
                must_pass[0], must_fail[0] = must_fail[0], must_pass[0]
                fixture_path.write_text(json.dumps(data, indent=2), encoding="ascii")
                proc = self.run_cli(["--eval-dir", str(evals_copy), "--grader", str(fixture_path)])
                self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
                self.assertIn(f"{name}.md", proc.stdout)


class WritingPlansFixtureTests(TreeTestCase):
    """Checks the committed writing-plans-* graders' self-test fixtures."""

    def test_repository_writing_plans_fixtures_pass_and_are_well_formed(self):
        proc = self.run_cli(["--case", "writing-plans-*"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        paths = sorted(REPO_ROOT.glob("evals/writing-plans-*/graders/*.selftest.json"))
        self.assertTrue(paths, "no writing-plans-* self-test files found")
        problems = []
        for path in paths:
            name = path.relative_to(REPO_ROOT).as_posix()
            text = path.read_text(encoding="utf-8")
            if not text.endswith("\n"):
                problems.append(f"{name}: no final newline")
            data = json.loads(text)
            for item in data["must_pass"] + data["must_fail"]:
                label = item["label"]
                if label.startswith("saved run") and "excerpt" not in label:
                    problems.append(f"{name}: saved-run label lacks 'excerpt': {label}")
        self.assertEqual(problems, [], "\n".join(problems))


if __name__ == "__main__":
    unittest.main()
