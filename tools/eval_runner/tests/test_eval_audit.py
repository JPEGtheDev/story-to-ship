"""Tests for the grader audit checker.

The checker reads TSV classification rows from the audit directory and compares
them with the LLM-judged graders under the eval directories. These tests build
small fake repositories under temporary directories, drive verify_audit and main
in process, and drive the shell wrapper through copies placed in fake trees, so
no test reads the live corpus. No test runs an eval scaffold script.
"""

from __future__ import annotations

import contextlib
import io
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.eval_runner import eval_audit

REPO_ROOT = Path(__file__).resolve().parents[3]
WRAPPER = REPO_ROOT / "tools" / "eval_runner" / "grader-audit.sh"
MODULE_PATH = REPO_ROOT / "tools" / "eval_runner" / "eval_audit.py"
AUDIT_REL = Path("tools") / "eval_runner" / "audit-data"
HEADER = "path\tcategory\tskill_area\treplacement\treason\tstatus\n"
LLM_MD = "---\ntype: llm\n---\n\nBehavior: a model judges the output.\n"
DET_MD = "---\ntype: regex\n---\n\nBehavior: a regex matches the output.\n"
CLEAN_SUMMARY = "graders: 1; classified: 1; category 1: 1; category 2: 0; category 3: 0; unclassified: 0"
UNCLASSIFIED_SUMMARY = "graders: 1; classified: 0; category 1: 0; category 2: 0; category 3: 0; unclassified: 1"
WRAPPER_OUTPUT = "FINDING unclassified: evals/a/graders/g.md\n" + UNCLASSIFIED_SUMMARY + "\n"


def row(
    path="evals/a/graders/g.md",
    category="1",
    area="testing",
    replacement="scripted check",
    reason="-",
    status="llm",
):
    """Return one six-column TSV row with a trailing newline."""
    return "\t".join([path, category, area, replacement, reason, status]) + "\n"


def put(root, rel, text):
    """Write a UTF-8 text file under root, creating parent folders, and return its path."""
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def put_tsv(root, name, body, header=HEADER):
    """Write one TSV file in the audit directory of root."""
    path = root / AUDIT_REL / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((header + body).encode("utf-8"))
    return path


def run_main(argv):
    """Run main in process and return (exit code, stdout, stderr), converting SystemExit to a code."""
    out = io.StringIO()
    err = io.StringIO()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = eval_audit.main(argv)
    except SystemExit as exc:
        code = exc.code
    return code, out.getvalue(), err.getvalue()


def build_wrapper_tree(test, base):
    """Copy the wrapper and the module into base, add one unclassified grader, and return base.

    The copy keeps the wrapper's own location as the repo root, so the wrapper audits base.
    """
    test.assertTrue(WRAPPER.is_file(), f"missing wrapper {WRAPPER}")
    package = base / "tools" / "eval_runner"
    package.mkdir(parents=True)
    shutil.copy2(WRAPPER, package / "grader-audit.sh")
    shutil.copy2(MODULE_PATH, package / "eval_audit.py")
    shutil.copy2(MODULE_PATH.parent / "__init__.py", package / "__init__.py")
    put_tsv(base, "a.tsv", "")
    put(base, "evals/a/graders/g.md", LLM_MD)
    return base


def run_script(script, cwd, env_overrides=None):
    """Run an executable with the given working directory and environment overlay."""
    env = dict(os.environ)
    if env_overrides:
        env.update(env_overrides)
    return subprocess.run(
        [str(script)],
        cwd=str(cwd),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        encoding="utf-8",
        timeout=60,
        check=False,
    )


class AuditTestCase(unittest.TestCase):
    """Base class that gives each test its own temporary repository root."""

    def new_root(self, prefix="audit-"):
        """Return a fresh temporary directory removed after the test."""
        tmp = tempfile.TemporaryDirectory(prefix=prefix)
        self.addCleanup(tmp.cleanup)
        return Path(tmp.name)

    def audit(self, root):
        """Run verify_audit on a fake repo with its default audit directory."""
        return eval_audit.verify_audit(root, root / AUDIT_REL)

    def assert_finding(self, report, kind, fragment):
        """Assert that one finding has the given kind and contains the fragment."""
        matches = [f for f in report.findings if f.startswith(f"FINDING {kind}: ") and fragment in f]
        self.assertTrue(matches, f"no FINDING {kind} containing {fragment!r}: {report.findings}")


class FindingKindTests(AuditTestCase):
    """One test per finding kind named in the spec."""

    def test_unclassified_llm_file_is_reported(self):
        root = self.new_root()
        put(root, "evals/a/graders/g.md", LLM_MD)
        put_tsv(root, "a.tsv", "")
        report = self.audit(root)
        self.assertEqual(report.findings, ("FINDING unclassified: evals/a/graders/g.md",))
        self.assertEqual(report.graders, 1)
        self.assertEqual(report.unclassified, 1)
        self.assertEqual(report.classified, 0)

    def test_duplicate_path_across_two_tsv_files_is_reported(self):
        root = self.new_root()
        put(root, "evals/a/graders/g.md", LLM_MD)
        put_tsv(root, "a.tsv", row())
        put_tsv(root, "b.tsv", row())
        report = self.audit(root)
        self.assert_finding(report, "duplicate", "evals/a/graders/g.md")
        self.assertEqual(report.graders, 1)

    def test_row_with_missing_file_is_reported(self):
        root = self.new_root()
        put_tsv(root, "a.tsv", row(path="evals/a/graders/gone.md"))
        report = self.audit(root)
        self.assert_finding(report, "missing-file", "evals/a/graders/gone.md")

    def test_llm_row_on_non_llm_file_is_reported(self):
        root = self.new_root()
        put(root, "evals/a/graders/d.md", DET_MD)
        put_tsv(root, "a.tsv", row(path="evals/a/graders/d.md", status="llm"))
        report = self.audit(root)
        self.assert_finding(report, "not-llm", "evals/a/graders/d.md")

    def test_converted_row_on_llm_file_is_reported(self):
        root = self.new_root()
        put(root, "evals/a/graders/g.md", LLM_MD)
        put_tsv(root, "a.tsv", row(path="evals/a/graders/g.md", status="converted"))
        report = self.audit(root)
        self.assert_finding(report, "still-llm", "evals/a/graders/g.md")


class BadRowTests(AuditTestCase):
    """Each row-format problem is one bad-row finding at the row's line number."""

    BAD_ROWS = {
        "wrong column count": "evals/a/graders/g.md\t1\ttesting\tscripted check\t-\n",
        "blank line": "\n",
        "CRLF line ending": row().replace("\n", "\r\n"),
        "leading BOM": "\ufeff" + row(),
        "non-ASCII byte": row(reason="caf\u00e9"),
        "unknown status": row(status="maybe"),
        "unknown category": row(category="4"),
        "absolute path": row(path="/evals/a/graders/g.md"),
        "parent segment in path": row(path="evals/../evals/a/graders/g.md"),
        "backslash in path": row(path="evals\\a\\graders\\g.md"),
        "empty skill_area": row(area=""),
        "category 1 with empty replacement": row(category="1", replacement=""),
        "category 1 with dash replacement": row(category="1", replacement="-"),
        "category 2 with empty replacement": row(category="2", replacement=""),
        "category 3 with empty reason": row(category="3", replacement="-", reason=""),
        "category 3 with dash reason": row(category="3", replacement="-", reason="-"),
        "converted with category 2": row(category="2", replacement="x", status="converted"),
    }

    def test_each_row_problem_is_a_bad_row_finding(self):
        for label, bad in self.BAD_ROWS.items():
            with self.subTest(reason=label):
                root = self.new_root()
                put(root, "evals/a/graders/g.md", LLM_MD)
                put_tsv(root, "a.tsv", bad)
                report = self.audit(root)
                self.assertTrue(
                    any(f.startswith("FINDING bad-row: a.tsv:2: ") for f in report.findings),
                    f"{label}: {report.findings}",
                )


class InputErrorTests(AuditTestCase):
    """Unreadable input raises AuditInputError."""

    def test_header_error_raises_audit_input_error(self):
        root = self.new_root()
        put(root, "evals/a/graders/g.md", LLM_MD)
        put_tsv(root, "a.tsv", row(), header="path\tcategory\tskill_area\treplacement\treason\n")
        with self.assertRaises(eval_audit.AuditInputError):
            self.audit(root)

    def test_empty_audit_dir_raises_audit_input_error(self):
        root = self.new_root()
        put(root, "evals/a/graders/g.md", LLM_MD)
        (root / AUDIT_REL).mkdir(parents=True)
        with self.assertRaises(eval_audit.AuditInputError):
            self.audit(root)

    def test_non_tsv_file_in_audit_dir_is_ignored(self):
        root = self.new_root()
        put(root, "evals/a/graders/g.md", LLM_MD)
        put_tsv(root, "a.tsv", row())
        put(root, AUDIT_REL / "notes.txt", "garbage that is not a table\n")
        put(root, AUDIT_REL / "b.tsv.bak", "not a header\n")
        report = self.audit(root)
        self.assertEqual(report.findings, ())
        self.assertEqual(report.graders, 1)
        self.assertEqual(report.classified, 1)


class CorpusTests(AuditTestCase):
    """Corpus scope, converted rows and body-only markers."""

    def test_file_under_evals_expected_default_is_audited(self):
        root = self.new_root()
        put(root, "evals-expected-default/x/graders/z.md", LLM_MD)
        put_tsv(root, "a.tsv", "")
        report = self.audit(root)
        self.assertEqual(report.findings, ("FINDING unclassified: evals-expected-default/x/graders/z.md",))
        self.assertEqual(report.graders, 1)

    def test_body_only_type_llm_line_is_not_counted(self):
        root = self.new_root()
        put(root, "evals/a/graders/k.md", "---\ntype: regex\n---\n\ntype: llm\n")
        put(root, "evals/a/graders/g.md", LLM_MD)
        put_tsv(root, "a.tsv", row())
        report = self.audit(root)
        self.assertEqual(report.findings, ())
        self.assertEqual(report.graders, 1)
        self.assertEqual(report.classified, 1)

    def test_converted_row_leaves_graders_unchanged(self):
        root = self.new_root()
        put(root, "evals/a/graders/g.md", LLM_MD)
        put(root, "evals/a/graders/h.md", DET_MD)
        put_tsv(
            root,
            "a.tsv",
            row(path="evals/a/graders/g.md", category="2", replacement="x", status="llm")
            + row(path="evals/a/graders/h.md", category="1", replacement="scripted", status="converted"),
        )
        report = self.audit(root)
        self.assertEqual(report.findings, ())
        self.assertEqual(report.graders, 2)
        self.assertEqual(report.classified, 2)
        self.assertEqual(report.unclassified, 0)
        self.assertEqual(report.by_category, {1: 1, 2: 1, 3: 0})

    def test_non_ascii_file_name_keeps_output_ascii(self):
        root = self.new_root()
        put(root, "evals/a/graders/caf\u00e9.md", LLM_MD)
        put_tsv(root, "a.tsv", "")
        code, out, err = run_main(
            ["--repo-root", str(root), "--audit-dir", str(root / AUDIT_REL)]
        )
        self.assertEqual(code, 1, err)
        self.assertTrue(out.isascii(), out)
        self.assertIn("FINDING unclassified: evals/a/graders/caf?.md", out)


class SummaryTests(AuditTestCase):
    """The --summary table orders areas and computes savings."""

    def test_summary_table_order_and_savings(self):
        root = self.new_root()
        rows = []
        for i, (area, cat) in enumerate(
            [("alpha", "1"), ("alpha", "2"), ("alpha", "2"),
             ("beta", "1"), ("beta", "1"),
             ("gamma", "1"), ("gamma", "1"), ("gamma", "3")]
        ):
            path = f"evals/{area}/graders/g{i}.md"
            put(root, path, LLM_MD)
            if cat == "3":
                rows.append(row(path=path, category="3", area=area, replacement="-", reason="needs judgment"))
            else:
                rows.append(row(path=path, category=cat, area=area))
        put_tsv(root, "a.tsv", "".join(rows))
        code, out, err = run_main(
            ["--summary", "--repo-root", str(root), "--audit-dir", str(root / AUDIT_REL)]
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(
            out,
            "area\tcategory1\tcategory2\tcategory3\tsavings1\tsavings2\n"
            "beta\t2\t0\t0\t6\t0\n"
            "gamma\t2\t0\t1\t6\t0\n"
            "alpha\t1\t2\t0\t3\t6\n"
            "graders: 8; classified: 8; category 1: 5; category 2: 2; category 3: 1; unclassified: 0\n",
        )


class ExitCodeTests(AuditTestCase):
    """Exit 0 for a clean corpus, 1 for findings, 2 for bad usage or unreadable input."""

    def test_exit_zero_when_clean(self):
        root = self.new_root()
        put(root, "evals/a/graders/g.md", LLM_MD)
        put_tsv(root, "a.tsv", row())
        code, out, err = run_main(
            ["--repo-root", str(root), "--audit-dir", str(root / AUDIT_REL)]
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(out, CLEAN_SUMMARY + "\n")

    def test_exit_one_when_findings(self):
        root = self.new_root()
        put(root, "evals/a/graders/g.md", LLM_MD)
        put_tsv(root, "a.tsv", "")
        code, out, err = run_main(
            ["--repo-root", str(root), "--audit-dir", str(root / AUDIT_REL)]
        )
        self.assertEqual(code, 1, err)
        self.assertEqual(out, WRAPPER_OUTPUT)

    def test_exit_two_on_empty_audit_dir(self):
        root = self.new_root()
        put(root, "evals/a/graders/g.md", LLM_MD)
        (root / AUDIT_REL).mkdir(parents=True)
        code, out, err = run_main(
            ["--repo-root", str(root), "--audit-dir", str(root / AUDIT_REL)]
        )
        self.assertEqual(code, 2)
        self.assertTrue(err.strip(), "stderr must carry the input error")
        self.assertTrue(err.isascii(), err)

    def test_exit_two_on_bad_usage(self):
        code, out, err = run_main(["--no-such-option"])
        self.assertEqual(code, 2)
        self.assertTrue(err.strip(), "stderr must carry the usage error")


class WrapperTests(AuditTestCase):
    """The shell wrapper runs the module from any folder, through any symlink, and ignores the caller's PYTHONPATH."""

    def test_wrapper_exists_and_is_executable(self):
        self.assertTrue(WRAPPER.is_file(), f"missing wrapper {WRAPPER}")
        self.assertTrue(os.access(WRAPPER, os.X_OK), f"wrapper not executable: {WRAPPER}")

    def test_wrapper_audits_its_own_tree_from_a_subfolder(self):
        base = build_wrapper_tree(self, self.new_root(prefix="audit tree "))
        proc = run_script(base / "tools" / "eval_runner" / "grader-audit.sh", base / "evals" / "a")
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertEqual(proc.stdout, WRAPPER_OUTPUT)

    def test_wrapper_with_cdpath_exported(self):
        base = build_wrapper_tree(self, self.new_root())
        proc = run_script(
            base / "tools" / "eval_runner" / "grader-audit.sh",
            base,
            {"CDPATH": str(base / "evals")},
        )
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertEqual(proc.stdout, WRAPPER_OUTPUT)

    def test_wrapper_through_a_symlink(self):
        base = build_wrapper_tree(self, self.new_root())
        link_dir = self.new_root(prefix="link dir ")
        link = link_dir / "grader-audit-link.sh"
        os.symlink(base / "tools" / "eval_runner" / "grader-audit.sh", link)
        proc = run_script(link, base / "evals")
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertEqual(proc.stdout, WRAPPER_OUTPUT)

    def test_wrapper_with_a_space_in_tmpdir(self):
        base = build_wrapper_tree(self, self.new_root())
        tmpdir = base.parent / "tmp dir with space"
        tmpdir.mkdir(exist_ok=True)
        self.addCleanup(lambda: shutil.rmtree(tmpdir, ignore_errors=True))
        proc = run_script(
            base / "tools" / "eval_runner" / "grader-audit.sh",
            base,
            {"TMPDIR": str(tmpdir)},
        )
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertEqual(proc.stdout, WRAPPER_OUTPUT)

    def test_wrapper_run_from_another_repo_still_audits_its_own_tree(self):
        base = build_wrapper_tree(self, self.new_root())
        other = self.new_root(prefix="other repo ")
        put(other, "evals/b/graders/h.md", LLM_MD)
        decoy = self.new_root(prefix="decoy ")
        put(decoy, "tools/eval_runner/eval_audit.py", "import sys\nsys.stdout.write('DECOY\\n')\nsys.exit(9)\n")
        proc = run_script(
            base / "tools" / "eval_runner" / "grader-audit.sh",
            other,
            {"PYTHONPATH": str(decoy)},
        )
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertEqual(proc.stdout, WRAPPER_OUTPUT)
        self.assertNotIn("DECOY", proc.stdout)
        self.assertNotIn("evals/b/graders/h.md", proc.stdout)


if __name__ == "__main__":
    unittest.main()
