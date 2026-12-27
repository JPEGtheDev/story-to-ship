"""Tests that the three walkers see a case's bash-checks folder beside graders.

A case folder may hold bash-checks/*.md beside graders/. The grader self-test
(grader_selftest.py), the grader audit (eval_audit.py) and the configuration
fingerprint (fingerprint.py) each walk case folders and must include that
folder: the self-test discovers its fixtures, the audit scans its files, and
the fingerprint counts its files in the grader digest and not in the case
digest. Each test builds a temporary tree; no test reads the live corpus and no
test starts a model program.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.eval_runner import eval_audit
from tools.eval_runner.contracts import CaseSpec
from tools.eval_runner.fingerprint import build_fingerprint

REPO_ROOT = Path(__file__).resolve().parents[3]
MODULE = "tools.eval_runner.grader_selftest"
AUDIT_REL = Path("tools") / "eval_runner" / "audit-data"

HEADER = "path\tcategory\tskill_area\treplacement\treason\tstatus\n"
HEADER10 = HEADER[:-1] + "\tstep\tdecision\tdetail\tcut\n"
LLM_MD = "---\ntype: llm\n---\n\nBehavior: a model judges the output.\n"
LLM_TRACE_MD = "---\ntype: llm\nfocus: trace\n---\n\nBehavior: a model judges the trace.\n"
REGEX_MD = (
    "---\ntype: regex\npattern: 'done'\nmatch: contains\ntarget: last_message\n---\n\n"
    "Behavior: the final message contains the word done.\n"
)
REGEX_FIXTURE = {
    "schema_version": "1",
    "must_pass": [{"label": "passes", "trace": {"assistant_final_message": "all done"}}],
    "must_fail": [{"label": "fails", "trace": {"assistant_final_message": "nothing here"}}],
}
BASH_WORKTREE_MD = (
    "---\ntype: bash_command\ncommand: git\nargs: [worktree]\n---\n\n"
    "Behavior: a Bash call adds a git worktree.\n"
)
OTHER_TYPE_MD = {
    "regex": "---\ntype: regex\npattern: 'done'\nmatch: contains\ntarget: last_message\n---\n\nBody.\n",
    "llm": LLM_MD,
}
NO_FRONTMATTER_MD = "no front matter here\n"


def git_trace():
    """Return a fixture trace whose only call is a Bash git worktree add."""
    return {
        "tool_invocations": [
            {"tool": "Bash", "input": {"command": "git worktree add .worktrees/t1"}}
        ]
    }


def read_trace():
    """Return a fixture trace whose only call is a Read of one file."""
    return {"tool_invocations": [{"tool": "Read", "input": {"file_path": "README.md"}}]}


def bash_fixture(must_pass_trace, must_fail_trace):
    """Build a schema-valid fixture for the worktree check from two traces."""
    return {
        "schema_version": "1",
        "must_pass": [{"label": "must-pass-entry", "trace": must_pass_trace}],
        "must_fail": [{"label": "must-fail-entry", "trace": must_fail_trace}],
    }


def write_text(path, text):
    """Write UTF-8 text to path, creating parent folders."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_json(path, data):
    """Write a JSON object to path, creating parent folders."""
    write_text(path, json.dumps(data))


def run_selftest(eval_dir, extra=()):
    """Run the grader self-test module in a child process over eval_dir and return the process."""
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO_ROOT)
    return subprocess.run(
        [sys.executable, "-B", "-m", MODULE, "--eval-dir", str(eval_dir), *extra],
        cwd=str(eval_dir),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        encoding="utf-8",
        errors="backslashreplace",
        timeout=60,
        check=False,
    )


class SelfTestBashChecksTests(unittest.TestCase):
    """The grader self-test discovers, selects and checks the bash-checks folder."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.evals = Path(tmp.name) / "evals"
        self.evals.mkdir()

    def add_regex_case(self, case="alpha"):
        """Add a case with one passing regex grader and its fixture."""
        write_text(self.evals / case / "graders" / "greet.md", REGEX_MD)
        write_json(self.evals / case / "graders" / "greet.selftest.json", REGEX_FIXTURE)

    def add_bash_check(self, case, fixture, name="worktree"):
        """Add one bash-checks worktree check and its fixture under case."""
        write_text(self.evals / case / "bash-checks" / f"{name}.md", BASH_WORKTREE_MD)
        write_json(self.evals / case / "bash-checks" / f"{name}.selftest.json", fixture)

    def test_wrong_bash_check_makes_the_selftest_fail(self):
        self.add_regex_case()
        # The fixture says a read-only trace must pass the worktree check: the check is wrong.
        self.add_bash_check(
            "alpha", bash_fixture(read_trace(), git_trace())
        )
        proc = run_selftest(self.evals)
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertRegex(
            proc.stdout,
            r"(?m)^FAIL .*bash-checks/worktree\.md \[must-pass-entry\] expected pass actual fail$",
        )

    def test_right_bash_check_passes_and_is_counted_with_the_graders(self):
        self.add_regex_case()
        self.add_bash_check("alpha", bash_fixture(git_trace(), read_trace()))
        proc = run_selftest(self.evals)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("bash-checks/worktree.md", proc.stdout)
        self.assertEqual(
            proc.stdout.strip().splitlines()[-1],
            "checked 4 fixtures in 2 graders: 0 failed, 0 invalid",
        )

    def test_grader_option_accepts_a_file_in_bash_checks(self):
        self.add_regex_case()
        self.add_bash_check("alpha", bash_fixture(git_trace(), read_trace()))
        check = self.evals / "alpha" / "bash-checks" / "worktree.md"
        proc = run_selftest(self.evals, ["--grader", str(check)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("bash-checks/worktree.md", proc.stdout)
        self.assertIn("checked 2 fixtures in 1 graders", proc.stdout)

    def test_bash_checks_md_without_selftest_fixture_exits_two(self):
        self.add_regex_case()
        write_text(self.evals / "alpha" / "bash-checks" / "worktree.md", BASH_WORKTREE_MD)
        proc = run_selftest(self.evals)
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        self.assertIn("worktree.md", proc.stderr)

    def test_bash_checks_case_without_graders_folder_is_named_and_exits_two(self):
        self.add_regex_case()
        self.add_bash_check("beta", bash_fixture(git_trace(), read_trace()))
        proc = run_selftest(self.evals)
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        self.assertIn("a case with bash-checks needs at least one graders/*.md file", proc.stderr)

    def test_bash_checks_entry_that_is_not_a_file_without_fixture_exits_two(self):
        for shape in ("dangling-nofixture", "dir-md"):
            with self.subTest(shape=shape):
                tmp = tempfile.TemporaryDirectory()
                self.addCleanup(tmp.cleanup)
                evals = Path(tmp.name) / "evals"
                write_text(evals / "alpha" / "graders" / "greet.md", REGEX_MD)
                write_json(evals / "alpha" / "graders" / "greet.selftest.json", REGEX_FIXTURE)
                entry = evals / "alpha" / "bash-checks" / f"{shape}.md"
                entry.parent.mkdir(parents=True)
                if shape == "dir-md":
                    entry.mkdir()
                else:
                    try:
                        os.symlink("no-such-target.md", entry)
                    except (OSError, NotImplementedError) as exc:
                        self.skipTest(f"symlinks cannot be created: {exc}")
                proc = run_selftest(evals)
                self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
                self.assertIn(f"{shape}.md", proc.stderr)

    def test_bash_checks_that_is_a_plain_file_exits_two_as_not_a_folder(self):
        self.add_regex_case()
        write_text(self.evals / "alpha" / "bash-checks", "not a folder\n")
        proc = run_selftest(self.evals)
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        self.assertIn("bash-checks must be a folder", proc.stderr)

    def test_bash_checks_that_is_a_dangling_link_exits_two_as_not_a_folder(self):
        self.add_regex_case()
        try:
            os.symlink("no-such-folder", self.evals / "alpha" / "bash-checks")
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"symlinks cannot be created: {exc}")
        proc = run_selftest(self.evals)
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        self.assertIn("bash-checks must be a folder", proc.stderr)

    def test_case_with_only_a_plain_file_bash_checks_exits_two_as_not_a_folder(self):
        write_text(self.evals / "alpha" / "bash-checks", "not a folder\n")
        proc = run_selftest(self.evals)
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        self.assertIn("bash-checks must be a folder", proc.stderr)

    def test_case_with_only_a_dangling_link_bash_checks_exits_two_as_not_a_folder(self):
        (self.evals / "alpha").mkdir()
        try:
            os.symlink("no-such-folder", self.evals / "alpha" / "bash-checks")
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"symlinks cannot be created: {exc}")
        proc = run_selftest(self.evals)
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        self.assertIn("bash-checks must be a folder", proc.stderr)

    def test_case_with_bash_checks_and_no_graders_md_exits_two_without_graders_folder(self):
        self.add_regex_case()
        self.add_bash_check("beta", bash_fixture(git_trace(), read_trace()))
        proc = run_selftest(self.evals)
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        self.assertTrue(proc.stderr.startswith("grader-selftest: "), proc.stderr)

    def test_case_with_bash_checks_and_empty_graders_folder_exits_two(self):
        self.add_regex_case()
        (self.evals / "beta" / "graders").mkdir(parents=True)
        self.add_bash_check("beta", bash_fixture(git_trace(), read_trace()))
        proc = run_selftest(self.evals)
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        self.assertTrue(proc.stderr.startswith("grader-selftest: "), proc.stderr)

    def test_same_check_name_in_graders_and_bash_checks_exits_two(self):
        self.add_regex_case()
        self.add_bash_check("alpha", bash_fixture(git_trace(), read_trace()), name="greet")
        grader = self.evals / "alpha" / "graders" / "greet.md"
        check = self.evals / "alpha" / "bash-checks" / "greet.md"
        for extra in ((), ("--grader", str(grader)), ("--grader", str(check))):
            with self.subTest(extra=extra[1:]):
                proc = run_selftest(self.evals, extra)
                self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
                self.assertIn(str(grader), proc.stderr)
                self.assertIn(str(check), proc.stderr)


class AuditBashChecksTests(unittest.TestCase):
    """The grader audit scans bash-checks like graders and applies the type rules there."""

    def new_root(self):
        """Return a fresh repository root with an empty audit folder, removed after the test."""
        tmp = tempfile.TemporaryDirectory(prefix="audit-bash-")
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.put_tsv(root, "")
        return root

    def put(self, root, rel, text):
        """Write UTF-8 text under root, creating parent folders, and return the path."""
        path = root / rel
        write_text(path, text)
        return path

    def put_tsv(self, root, body, header=HEADER):
        """Write one audit TSV file with the given header and body under root."""
        path = root / AUDIT_REL / "a.tsv"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((header + body).encode("utf-8"))

    def audit(self, root):
        """Run verify_audit on root with its default audit folder."""
        return eval_audit.verify_audit(root, root / AUDIT_REL)

    def test_unparseable_file_in_bash_checks_is_reported(self):
        root = self.new_root()
        self.put(root, "evals/a/graders/g.md", LLM_MD)
        self.put(root, "evals/a/bash-checks/junk.md", NO_FRONTMATTER_MD)
        report = self.audit(root)
        self.assertIn("FINDING unparseable: evals/a/bash-checks/junk.md", report.findings)

    def test_unreadable_entry_in_bash_checks_is_reported(self):
        root = self.new_root()
        self.put(root, "evals/a/graders/g.md", LLM_MD)
        folder = root / "evals" / "a" / "bash-checks"
        folder.mkdir(parents=True)
        try:
            os.symlink("no-such-target.md", folder / "dangling.md")
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"symlinks cannot be created: {exc}")
        report = self.audit(root)
        self.assertIn("FINDING unreadable: evals/a/bash-checks/dangling.md", report.findings)

    def test_other_types_in_bash_checks_are_unparseable_llm_included(self):
        for type_name, text in OTHER_TYPE_MD.items():
            with self.subTest(type=type_name):
                root = self.new_root()
                self.put(root, "evals/a/graders/g.md", LLM_MD)
                rel = f"evals/a/bash-checks/other-{type_name}.md"
                self.put(root, rel, text)
                report = self.audit(root)
                self.assertIn(f"FINDING unparseable: {rel}", report.findings)
                self.assertFalse(
                    any(finding.startswith("FINDING unclassified: " + rel) for finding in report.findings),
                    report.findings,
                )

    def test_other_type_below_a_deeper_bash_checks_folder_is_unparseable(self):
        root = self.new_root()
        self.put(root, "evals/a/graders/g.md", LLM_MD)
        rel = "evals/a/deep/bash-checks/x.md"
        self.put(root, rel, OTHER_TYPE_MD["regex"])
        report = self.audit(root)
        self.assertIn(f"FINDING unparseable: {rel}", report.findings)

    def test_valid_bash_command_in_bash_checks_audits_clean(self):
        root = self.new_root()
        self.put(root, "evals/a/graders/g.md", LLM_TRACE_MD)
        self.put(root, "evals/a/bash-checks/worktree.md", BASH_WORKTREE_MD)
        row = "\t".join([
            "evals/a/graders/g.md", "1", "testing", "scripted check", "-", "llm",
            "3", "mechanical", "bash_command: git worktree add", "-",
        ]) + "\n"
        self.put_tsv(root, row, header=HEADER10)
        report = self.audit(root)
        self.assertEqual(report.findings, (), report.findings)

    def test_linked_case_folder_scans_its_bash_checks(self):
        root = self.new_root()
        real = root / "elsewhere" / "case-real"
        self.put(root, "elsewhere/case-real/graders/g.md", LLM_MD)
        self.put(root, "elsewhere/case-real/bash-checks/j.md", NO_FRONTMATTER_MD)
        (root / "evals").mkdir()
        try:
            os.symlink(real, root / "evals" / "linked", target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"symlinks cannot be created: {exc}")
        report = self.audit(root)
        self.assertIn("FINDING unparseable: evals/linked/bash-checks/j.md", report.findings)

    def test_bash_command_in_graders_is_unparseable(self):
        # Pins: a bash_command grader placed in graders/ is reported as unparseable.
        root = self.new_root()
        self.put(root, "evals/a/graders/g.md", LLM_MD)
        self.put(root, "evals/a/graders/worktree.md", BASH_WORKTREE_MD)
        report = self.audit(root)
        self.assertIn("FINDING unparseable: evals/a/graders/worktree.md", report.findings)

    def test_bash_command_detail_is_an_accepted_mechanical_decision(self):
        root = self.new_root()
        self.put(root, "evals/a/graders/g.md", LLM_TRACE_MD)
        row = "\t".join([
            "evals/a/graders/g.md", "1", "testing", "scripted check", "-", "llm",
            "3", "mechanical", "bash_command: git worktree add", "-",
        ]) + "\n"
        self.put_tsv(root, row, header=HEADER10)
        report = self.audit(root)
        self.assertEqual(report.findings, (), report.findings)


class FingerprintBashChecksTests(unittest.TestCase):
    """The fingerprint puts bash-checks in the grader digest and keeps it out of the case digest."""

    # Digests of the case layout below, computed from the code before bash-checks was walked.
    CASE_DIGEST_WITHOUT_FOLDER = (
        "sha256:1c33ad15531fc767e2d04fa8f9c4f81cce2f5cad4287ff47a8751d5843fe8154"
    )
    GRADER_DIGEST_WITHOUT_FOLDER = (
        "sha256:66a5b66bf63c798f22c70b2fc04b4d113084bc05d3730db13e1d24cc2c65e092"
    )

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name) / "repo"
        self.home = Path(tmp.name) / "home"
        self.home.mkdir()
        write_text(self.repo / "evals" / "alpha" / "prompt.md", "prompt v1\n")
        write_text(self.repo / "evals" / "alpha" / "scaffold.sh", "true\n")
        write_text(self.repo / "evals" / "alpha" / "graders" / "g1.md", "grader v1\n")
        self.case = CaseSpec(
            name="alpha",
            schema_version="1.0",
            case_dir="evals/alpha",
            scaffold_script="scaffold.sh",
            prompt="prompt.md",
            max_turns=5,
            allowed_tools=("Read",),
            graders=(),
        )

    def build(self):
        """Return the fingerprint of the repo with the one case."""
        return build_fingerprint(
            repo_root=self.repo,
            cases=[self.case],
            harness_models={},
            judge="none",
            judge_model=None,
            timeout_seconds=120,
            opencode_config=None,
            env={"HOME": str(self.home)},
        )

    def test_bash_checks_edit_changes_grader_digest_and_not_case_digest(self):
        write_text(self.repo / "evals" / "alpha" / "bash-checks" / "worktree.md", "check v1\n")
        before = self.build()
        write_text(self.repo / "evals" / "alpha" / "bash-checks" / "worktree.md", "check v2\n")
        after = self.build()
        self.assertNotEqual(
            after["cases"]["alpha"]["grader"], before["cases"]["alpha"]["grader"]
        )
        self.assertEqual(after["cases"]["alpha"]["case"], before["cases"]["alpha"]["case"])

    def test_case_without_bash_checks_keeps_both_digests_it_had_before(self):
        # Pins: a case with no bash-checks folder keeps its case and grader digests unchanged.
        entry = self.build()["cases"]["alpha"]
        self.assertEqual(entry["case"], self.CASE_DIGEST_WITHOUT_FOLDER)
        self.assertEqual(entry["grader"], self.GRADER_DIGEST_WITHOUT_FOLDER)


if __name__ == "__main__":
    unittest.main()
