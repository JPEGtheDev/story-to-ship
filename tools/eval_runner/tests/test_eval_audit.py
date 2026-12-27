"""Tests for the grader audit checker.

The checker reads TSV classification rows from the audit directory and compares
them with the graders judged by a large language model (LLM) under the eval
directories. These tests build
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
    """Copy the wrapper, the module and the runner parser into base, add one unclassified grader, and return base.

    The copy keeps the wrapper's own location as the repo root, so the wrapper audits base.
    """
    test.assertTrue(WRAPPER.is_file(), f"missing wrapper {WRAPPER}")
    package = base / "tools" / "eval_runner"
    package.mkdir(parents=True)
    shutil.copy2(WRAPPER, package / "grader-audit.sh")
    shutil.copy2(MODULE_PATH, package / "eval_audit.py")
    shutil.copy2(MODULE_PATH.parent / "__init__.py", package / "__init__.py")
    # The checker imports the runner's front matter parser, so the copy needs it and its import.
    for name in ("cases.py", "contracts.py", "redact.py"):
        shutil.copy2(MODULE_PATH.parent / name, package / name)
    put_tsv(base, "a.tsv", "")
    put(base, "evals/a/graders/g.md", LLM_MD)
    return base


def write_decoy_package(base):
    """Write a regular tools package under base whose audit module prints DECOY and exits 9.

    The tools and tools/eval_runner __init__ files make the package regular, so it outranks
    the repo's namespace package when it appears earlier on the import path.
    """
    put(base, "tools/__init__.py", "")
    put(base, "tools/eval_runner/__init__.py", "")
    put(base, "tools/eval_runner/eval_audit.py", "import sys\nsys.stdout.write('DECOY\\n')\nsys.exit(9)\n")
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
    """One test per finding kind."""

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

    # "CRLF line ending" means carriage return plus line feed (CRLF); "leading BOM" means a byte order mark (BOM).
    BAD_ROWS = {
        "wrong column count": (
            "evals/a/graders/g.md\t1\ttesting\tscripted check\t-\n", "wrong column count"),
        "blank line": ("\n", "blank line"),
        "CRLF line ending": (row().replace("\n", "\r\n"), "CRLF line ending"),
        "leading BOM": ("\ufeff" + row(), "leading BOM"),
        "non-ASCII byte": (row(reason="caf\u00e9"), "non-ASCII byte"),
        "unknown status": (row(status="maybe"), "unknown status"),
        "unknown category": (row(category="4"), "unknown category"),
        "absolute path": (row(path="/evals/a/graders/g.md"), "bad path"),
        "parent segment in path": (row(path="evals/../evals/a/graders/g.md"), "bad path"),
        "backslash in path": (row(path="evals\\a\\graders\\g.md"), "bad path"),
        "empty skill_area": (row(area=""), "empty skill_area"),
        "category 1 with empty replacement": (row(category="1", replacement=""), "replacement required"),
        "category 1 with dash replacement": (row(category="1", replacement="-"), "replacement required"),
        "category 2 with empty replacement": (row(category="2", replacement=""), "replacement required"),
        "category 3 with empty reason": (row(category="3", replacement="-", reason=""), "reason required"),
        "category 3 with dash reason": (row(category="3", replacement="-", reason="-"), "reason required"),
        "converted with category 2": (
            row(category="2", replacement="x", status="converted"), "converted needs category 1"),
    }

    def test_each_row_problem_is_a_bad_row_finding(self):
        for label, (bad, reason) in self.BAD_ROWS.items():
            with self.subTest(problem=label):
                root = self.new_root()
                put(root, "evals/a/graders/g.md", LLM_MD)
                put_tsv(root, "a.tsv", bad)
                report = self.audit(root)
                self.assertIn(
                    f"FINDING bad-row: a.tsv:2: {reason}",
                    report.findings,
                    f"{label}: {report.findings}",
                )


class PathRuleTests(AuditTestCase):
    """Row paths must be canonical and inside the eval folders; rejected rows classify nothing."""

    def test_non_canonical_path_is_a_bad_row(self):
        spellings = ("./evals/a/graders/g.md", "evals//a/graders/g.md", "evals/a/graders/g.md/")
        for status in ("llm", "converted"):
            for spelling in spellings:
                with self.subTest(status=status, path=spelling):
                    root = self.new_root()
                    put(root, "evals/a/graders/g.md", LLM_MD)
                    put_tsv(root, "a.tsv", row(path=spelling, status=status))
                    report = self.audit(root)
                    self.assertIn("FINDING bad-row: a.tsv:2: path is not canonical", report.findings)
                    self.assertEqual(report.classified, 0)

    def test_three_spellings_of_one_file_give_no_duplicate(self):
        root = self.new_root()
        put(root, "evals/a/graders/g.md", LLM_MD)
        put_tsv(
            root,
            "a.tsv",
            row(path="evals/a/graders/g.md")
            + row(path="./evals/a/graders/g.md")
            + row(path="evals//a/graders/g.md"),
        )
        report = self.audit(root)
        self.assertEqual(
            report.findings,
            (
                "FINDING bad-row: a.tsv:3: path is not canonical",
                "FINDING bad-row: a.tsv:4: path is not canonical",
            ),
        )
        self.assertEqual(report.graders, 1)
        self.assertEqual(report.classified, 1)

    def test_path_outside_eval_folders_is_a_bad_row(self):
        for status in ("llm", "converted"):
            with self.subTest(status=status):
                root = self.new_root()
                put(root, "README.md", LLM_MD)
                put_tsv(root, "a.tsv", row(path="README.md", status=status))
                report = self.audit(root)
                self.assertEqual(
                    report.findings,
                    ("FINDING bad-row: a.tsv:2: path is outside the eval folders",),
                )
                self.assertEqual(report.graders, 0)
                self.assertEqual(report.classified, 0)

    def test_skill_area_must_be_printable_text(self):
        for area in ("   ", "a\x01b", "a\x7fb"):
            with self.subTest(skill_area=repr(area)):
                root = self.new_root()
                put(root, "evals/a/graders/g.md", LLM_MD)
                put_tsv(root, "a.tsv", row(area=area))
                report = self.audit(root)
                self.assertIn(
                    "FINDING bad-row: a.tsv:2: skill_area is not printable text",
                    report.findings,
                )
                self.assertEqual(report.classified, 0)

    def test_non_printable_path_is_a_bad_row(self):
        # A path with a non-ASCII byte is rejected by the whole-row rule, which fires before the path rule.
        cases = (
            ("evals/a\x00b/graders/g.md", "path is not printable text"),
            ("evals/a\x01b/graders/g.md", "path is not printable text"),
            ("evals/caf\u00e9/graders/g.md", "non-ASCII byte"),
        )
        for path, reason in cases:
            with self.subTest(path=repr(path)):
                root = self.new_root()
                put(root, "evals/a/graders/g.md", LLM_MD)
                put_tsv(root, "a.tsv", row(path=path))
                try:
                    report = self.audit(root)
                except Exception as exc:
                    self.fail(f"verify_audit raised {type(exc).__name__}: {exc}")
                self.assertIn(
                    f"FINDING bad-row: a.tsv:2: {reason}",
                    report.findings,
                )
                self.assertEqual(report.classified, 0)

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root reads files with mode 000")
    def test_unreadable_row_file_is_reported_not_passed(self):
        for status in ("llm", "converted"):
            with self.subTest(status=status):
                root = self.new_root()
                target = put(root, "evals/a/graders/g.md", LLM_MD)
                put_tsv(root, "a.tsv", row(status=status))
                target.chmod(0o000)
                self.addCleanup(target.chmod, 0o644)
                report = self.audit(root)
                self.assertEqual(report.findings, ("FINDING unreadable: evals/a/graders/g.md",))
                self.assertEqual(report.classified, 0)

    def test_directory_symlink_loop_terminates(self):
        root = self.new_root()
        put(root, "evals/a/graders/g.md", LLM_MD)
        os.symlink("..", root / "evals" / "a" / "graders" / "loop", target_is_directory=True)
        put_tsv(root, "a.tsv", row())
        report = self.audit(root)
        self.assertEqual(report.findings, ())
        self.assertEqual(report.graders, 1)
        self.assertEqual(report.classified, 1)

    def test_row_through_symlink_is_a_bad_row(self):
        root = self.new_root()
        put(root, "evals/a/graders/g.md", LLM_MD)
        put(root, "evals/a/graders/d.md", DET_MD)
        try:
            os.symlink("a", root / "evals" / "l", target_is_directory=True)
            os.symlink("d.md", root / "evals" / "a" / "graders" / "sym.md")
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"symlinks cannot be created: {exc}")
        put_tsv(
            root,
            "a.tsv",
            row(path="evals/l/graders/g.md")
            + row(path="evals/l/graders/g.md", status="converted")
            + row(path="evals/a/graders/sym.md")
            + row(path="evals/a/graders/g.md"),
        )
        report = self.audit(root)
        for line_no in (2, 3, 4):
            self.assertIn(
                f"FINDING bad-row: a.tsv:{line_no}: path crosses a symlink",
                report.findings,
                f"row {line_no}: {report.findings}",
            )
        self.assertFalse(
            [f for f in report.findings if "FINDING duplicate" in f],
            f"rejected rows must not give duplicates: {report.findings}",
        )
        self.assertEqual(report.graders, 1, f"graders counted once: {report.findings}")
        self.assertEqual(report.classified, 1, f"only the real path classifies: {report.findings}")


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

    def test_variant_front_matter_spellings_count_as_llm(self):
        variants = (
            ("quoted value", '---\ntype: "llm"\n---\n\nBehavior.\n'),
            ("double space", "---\ntype:  llm\n---\n\nBehavior.\n"),
            ("trailing-space fence", "---\ntype: llm\n--- \n\nBehavior.\n"),
            ("trailing-space opening fence", "--- \ntype: llm\n---\n\nBehavior.\n"),
        )
        for name, text in variants:
            with self.subTest(variant=name):
                root = self.new_root()
                put(root, "evals/a/graders/g.md", text)
                put_tsv(root, "a.tsv", "")
                report = self.audit(root)
                self.assertEqual(report.findings, ("FINDING unclassified: evals/a/graders/g.md",))
                self.assertEqual(report.graders, 1)

    def test_linked_case_folder_scans_only_its_graders(self):
        # A case folder that is a link is scanned through its graders folder only, as the runner loads it.
        # A case folder that is not a link keeps counting llm files anywhere under it.
        with self.subTest(case="linked case folder"):
            root = self.new_root()
            put(root, "other/real/graders/g.md", LLM_MD)
            put(root, "other/real/notes.md", LLM_MD)
            put(root, "other/real/fixtures/x.md", LLM_MD)
            os.makedirs(root / "evals")
            try:
                os.symlink("../other/real", root / "evals/l")
            except OSError as exc:
                self.skipTest(f"symlinks cannot be created: {exc}")
            put_tsv(root, "a.tsv", "")
            report = self.audit_or_fail(root)
            self.assertEqual(report.findings, ("FINDING unclassified: evals/l/graders/g.md",))
            self.assertEqual(report.graders, 1)
        with self.subTest(case="case folder that is not a link"):
            root = self.new_root()
            put(root, "evals/a/graders/g.md", LLM_MD)
            put(root, "evals/a/notes.md", LLM_MD)
            put(root, "evals/a/fixtures/x.md", LLM_MD)
            put_tsv(root, "a.tsv", "")
            report = self.audit_or_fail(root)
            self.assertEqual(
                tuple(sorted(report.findings)),
                (
                    "FINDING unclassified: evals/a/fixtures/x.md",
                    "FINDING unclassified: evals/a/graders/g.md",
                    "FINDING unclassified: evals/a/notes.md",
                ),
            )
            self.assertEqual(report.graders, 3)

    def audit_or_fail(self, root):
        """Run the audit; an exception inside it is a test failure, not an error."""
        try:
            return self.audit(root)
        except Exception as exc:  # noqa: BLE001 - a raise must read as a failed assertion
            self.fail(f"audit raised {type(exc).__name__}: {exc}")

    def test_unreadable_header_is_reported(self):
        # The runner's own header parser refuses each of these files or finds no text type in it.
        variants = (
            ("broken value", "---\ntype: llm\nbroken: [unclosed\n---\n\nBehavior.\n"),
            ("no closing fence", "---\ntype: llm\n"),
            ("list-style header", "---\n- type: llm\n---\n\nBehavior.\n"),
            ("type value is a list", "---\ntype: [llm]\n---\n\nBehavior.\n"),
            ("type repeated as a number", "---\ntype: llm\ntype: 5\n---\n\nBehavior.\n"),
            ("indented key", "---\n  type: llm\n---\n"),
            ("no opening fence", "type: llm\n"),
            ("tab-indented type line", "---\n\ttype: llm\n---\n"),
            ("unclosed fence", "---\ntype: regex\n\nBehavior.\n"),
            ("missing type", "---\nname: x\n---\n"),
            ("type is a number", "---\ntype: 5\n---\n"),
            ("type is empty", "---\ntype:\n---\n"),
        )
        for name, text in variants:
            with self.subTest(variant=name):
                root = self.new_root()
                put(root, "evals/a/graders/g.md", text)
                put_tsv(root, "a.tsv", "")
                report = self.audit_or_fail(root)
                self.assertEqual(report.findings, ("FINDING unparseable: evals/a/graders/g.md",))
                self.assertEqual(report.graders, 0)
                code, out, err = run_main(["--repo-root", str(root), "--audit-dir", str(root / AUDIT_REL)])
                self.assertEqual(code, 1, err)
                self.assertIn("FINDING unparseable: evals/a/graders/g.md\n", out)

    def test_invalid_utf8_in_a_grader_is_unparseable(self):
        # The runner reads a grader strictly as UTF-8, so one invalid byte anywhere makes it unreadable.
        variants = (
            ("regex body", b"---\ntype: regex\n---\n\nBody " + b"\xff"),
            ("llm body", LLM_MD.encode("utf-8") + b"\xff"),
            ("llm header", b"---\ntype: llm" + b"\xff" + b"\n---\n\nBehavior.\n"),
            ("lone byte", b"\xff"),
        )
        for name, data in variants:
            with self.subTest(variant=name):
                root = self.new_root()
                path = root / "evals/a/graders/g.md"
                path.parent.mkdir(parents=True)
                path.write_bytes(data)
                put_tsv(root, "a.tsv", "")
                report = self.audit_or_fail(root)
                self.assertEqual(report.findings, ("FINDING unparseable: evals/a/graders/g.md",))
                self.assertEqual(report.graders, 0)
                code, out, err = run_main(["--repo-root", str(root), "--audit-dir", str(root / AUDIT_REL)])
                self.assertEqual(code, 1, err)
                self.assertIn("FINDING unparseable: evals/a/graders/g.md\n", out)

    def test_invalid_utf8_grader_with_a_row(self):
        data = LLM_MD.encode("utf-8") + b"\xff"
        for status in ("llm", "converted"):
            with self.subTest(status=status):
                root = self.new_root()
                path = root / "evals/a/graders/g.md"
                path.parent.mkdir(parents=True)
                path.write_bytes(data)
                put_tsv(root, "a.tsv", row(status=status))
                report = self.audit_or_fail(root)
                self.assertEqual(report.findings, ("FINDING unparseable: evals/a/graders/g.md",))
                self.assertEqual(report.graders, 0)
                self.assertEqual(report.classified, 0)

    def test_invalid_utf8_outside_the_rule_is_ignored(self):
        # Boundary guard: may already pass.
        root = self.new_root()
        for rel in ("evals/a/notes.md", "evals/a/graders/g.selftest.json"):
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"text \xff text")
        put_tsv(root, "a.tsv", "")
        report = self.audit_or_fail(root)
        self.assertEqual(report.findings, ())
        code, out, err = run_main(["--repo-root", str(root), "--audit-dir", str(root / AUDIT_REL)])
        self.assertEqual(code, 0, err)

    def test_non_grader_without_frontmatter_and_later_invalid_utf8_is_other(self):
        variants = (
            ("evals/a/notes.md", b"# Heading\nbody \xff\n"),
            ("evals/a/graders/g.selftest.json", b'{"ok": true}\n\xff\n'),
            ("evals/a/empty.txt", b""),
        )
        for rel, data in variants:
            with self.subTest(rel=rel):
                # Arrange
                root = self.new_root()
                path = root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
                put_tsv(root, "a.tsv", "")
                # Act
                report = eval_audit.verify_audit(root, root / AUDIT_REL)
                # Assert
                self.assertEqual(report.findings, ())
                self.assertEqual(report.graders, 0)

    def test_non_grader_with_frontmatter_llm_is_still_classified_as_llm(self):
        for rel in ("evals/a/stray.md", "evals/a/fixtures/stray.md"):
            with self.subTest(rel=rel):
                # Arrange
                root = self.new_root()
                put(root, rel, LLM_MD)
                put_tsv(root, "a.tsv", "")
                # Act
                report = eval_audit.verify_audit(root, root / AUDIT_REL)
                # Assert
                self.assertEqual(report.findings, (f"FINDING unclassified: {rel}",))
                self.assertEqual(report.graders, 1)

    def test_non_grader_with_long_first_line(self):
        padding = " " * 140
        variants = (
            ("non-frontmatter", f"# {'x' * 140}\ntype: llm\n---\n", (), 0),
            ("padded fence", f"{padding}---\ntype: llm\n---\n", ("FINDING unclassified: evals/a/notes.md",), 1),
        )
        for name, text, expected_findings, expected_graders in variants:
            with self.subTest(variant=name):
                # Arrange
                root = self.new_root()
                put(root, "evals/a/notes.md", text)
                put_tsv(root, "a.tsv", "")
                # Act
                report = eval_audit.verify_audit(root, root / AUDIT_REL)
                # Assert
                self.assertEqual(report.findings, expected_findings)
                self.assertEqual(report.graders, expected_graders)

    def test_non_grader_with_non_lf_ascii_frontmatter_separators(self):
        separators = (
            ("cr", b"\r"),
            ("crlf", b"\r\n"),
            ("vt", b"\x0b"),
            ("ff", b"\x0c"),
            ("fs", b"\x1c"),
            ("gs", b"\x1d"),
            ("rs", b"\x1e"),
        )
        for name, sep in separators:
            with self.subTest(separator=name):
                # Arrange
                root = self.new_root()
                path = root / "evals/a/notes.md"
                path.parent.mkdir(parents=True)
                path.write_bytes(sep.join((b"---", b"type: llm", b"---", b"")))
                put_tsv(root, "a.tsv", "")
                # Act
                report = eval_audit.verify_audit(root, root / AUDIT_REL)
                # Assert
                self.assertEqual(report.findings, ("FINDING unclassified: evals/a/notes.md",))
                self.assertEqual(report.graders, 1)

    def test_non_grader_with_non_ascii_first_line(self):
        variants = (
            ("valid non-ascii heading", "# Caf\u00e9\n".encode("utf-8"), (), 0),
            ("unicode nel separator", b"---\xc2\x85type: llm\xc2\x85---\n", ("FINDING unclassified: evals/a/notes.md",), 1),
            ("invalid utf-8 prefix", b"\xff---\ntype: llm\n---\n", (), 0),
        )
        for name, data, expected_findings, expected_graders in variants:
            with self.subTest(variant=name):
                # Arrange
                root = self.new_root()
                path = root / "evals/a/notes.md"
                path.parent.mkdir(parents=True)
                path.write_bytes(data)
                put_tsv(root, "a.tsv", "")
                # Act
                report = eval_audit.verify_audit(root, root / AUDIT_REL)
                # Assert
                self.assertEqual(report.findings, expected_findings)
                self.assertEqual(report.graders, expected_graders)

    def test_non_grader_with_frontmatter_spanning_past_prefix_is_classified_as_llm(self):
        # Arrange
        root = self.new_root()
        padding = "a" * 160
        put(root, "evals/a/note.txt", f"---\nnote: {padding}\ntype: llm\n---\nbody\n")
        put_tsv(root, "a.tsv", "")
        # Act
        report = eval_audit.verify_audit(root, root / AUDIT_REL)
        # Assert
        self.assertEqual(report.findings, ("FINDING unclassified: evals/a/note.txt",))
        self.assertEqual(report.graders, 1)

    def test_valid_non_ascii_grader_stays_clean(self):
        # Boundary guard: may already pass.
        accent = "\u00e9".encode("utf-8")
        regex_data = b"---\ntype: regex\n---\n\nBody " + accent + b"\n"
        llm_data = LLM_MD.encode("utf-8") + accent + b"\n"
        root = self.new_root()
        path = root / "evals/a/graders/k.md"
        path.parent.mkdir(parents=True)
        path.write_bytes(regex_data)
        put_tsv(root, "a.tsv", "")
        report = self.audit_or_fail(root)
        self.assertEqual(report.findings, ())
        self.assertEqual(report.graders, 0)
        path.unlink()
        path = root / "evals/a/graders/g.md"
        path.write_bytes(llm_data)
        report = self.audit_or_fail(root)
        self.assertEqual(report.findings, ("FINDING unclassified: evals/a/graders/g.md",))
        self.assertEqual(report.graders, 1)
        put_tsv(root, "a.tsv", row())
        report = self.audit_or_fail(root)
        self.assertEqual(report.findings, ())
        self.assertEqual(report.graders, 1)
        self.assertEqual(report.classified, 1)

    def test_deterministic_grader_with_a_broken_header_is_reported(self):
        variants = (
            ("broken value", "---\ntype: regex\nbroken: [unclosed\n---\n"),
            ("indented key", "---\ntype: tool_used\n  indented: x\n---\n"),
        )
        for name, text in variants:
            with self.subTest(variant=name):
                root = self.new_root()
                put(root, "evals/a/graders/k.md", text)
                put_tsv(root, "a.tsv", "")
                report = self.audit_or_fail(root)
                self.assertEqual(report.findings, ("FINDING unparseable: evals/a/graders/k.md",))
                self.assertEqual(report.graders, 0)
                code, out, err = run_main(["--repo-root", str(root), "--audit-dir", str(root / AUDIT_REL)])
                self.assertEqual(code, 1, err)
                self.assertIn("FINDING unparseable: evals/a/graders/k.md\n", out)

    def test_broken_header_outside_the_rule_is_ignored(self):
        root = self.new_root()
        put(root, "evals/a/notes.md", "---\ntype: llm\nbroken: [unclosed\n---\n")
        put(root, "evals/a/graders/g.selftest.json", "---\nbroken: [unclosed\n")
        put(root, "evals/a/graders/k.md", DET_MD)
        put_tsv(root, "a.tsv", "")
        report = self.audit_or_fail(root)
        self.assertEqual(report.findings, ())
        self.assertEqual(report.graders, 0)

    def test_unparseable_llm_grader_with_a_row(self):
        llm_text = "---\ntype: llm\nbroken: [unclosed\n---\n\nBehavior.\n"
        regex_text = "---\ntype: regex\nbroken: [unclosed\n---\n\nBehavior.\n"
        cases = (
            ("llm", llm_text),
            ("converted", llm_text),
            ("llm", regex_text),
        )
        for status, text in cases:
            with self.subTest(status=status, text=text[:20]):
                root = self.new_root()
                put(root, "evals/a/graders/g.md", text)
                put_tsv(root, "a.tsv", row(status=status))
                report = self.audit_or_fail(root)
                self.assertEqual(report.findings, ("FINDING unparseable: evals/a/graders/g.md",))
                self.assertEqual(report.graders, 0)
                self.assertEqual(report.classified, 0)

    def test_unparseable_grader_is_a_finding_not_a_crash(self):
        # A header that makes the runner's parser raise ValueError or RecursionError, or a type the runner
        # does not support, is one unparseable finding, with or without a TSV row, and no traceback.
        deep = "[" * 1100 + "]" * 1100
        variants = (
            ("huge integer", "---\ntype: llm\nbig: " + "1" * 5000 + "\n---\n\nBehavior: a model judges.\n"),
            ("nested lists", "---\ntype: llm\nnest: " + deep + "\n---\n\nBehavior: a model judges.\n"),
            ("type LLM", "---\ntype: LLM\n---\n\nBehavior: a model judges.\n"),
            ("type llmm", "---\ntype: llmm\n---\n\nBehavior: a model judges.\n"),
        )
        for name, text in variants:
            for with_row in (False, True):
                with self.subTest(variant=name, with_row=with_row):
                    base = build_wrapper_tree(self, self.new_root())
                    put(base, "evals/a/graders/g.md", text)
                    put_tsv(base, "a.tsv", row() if with_row else "")
                    proc = run_script(base / "tools" / "eval_runner" / "grader-audit.sh", base)
                    findings = [line for line in proc.stdout.splitlines() if line.startswith("FINDING ")]
                    self.assertEqual(findings, ["FINDING unparseable: evals/a/graders/g.md"], proc.stdout + proc.stderr)
                    self.assertEqual(proc.returncode, 1, proc.stderr)
                    self.assertNotIn("Traceback", proc.stderr)

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root lists folders with mode 000")
    def test_unreadable_graders_folder_is_reported(self):
        root = self.new_root()
        put(root, "evals/a/graders/g.md", LLM_MD)
        put(root, "evals/b/graders/h.md", LLM_MD)
        put_tsv(root, "a.tsv", row(path="evals/b/graders/h.md"))
        folder = root / "evals" / "a" / "graders"
        folder.chmod(0o000)
        self.addCleanup(folder.chmod, 0o755)
        report = self.audit_or_fail(root)
        self.assertEqual(report.findings, ("FINDING unreadable: evals/a/graders",))
        self.assertEqual(report.graders, 1)
        self.assertEqual(report.classified, 1)

    def test_row_to_dangling_symlink_is_a_bad_row(self):
        root = self.new_root()
        put(root, "evals/a/graders/g.md", LLM_MD)
        try:
            os.symlink("missing.md", root / "evals" / "a" / "graders" / "dang.md")
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"symlinks cannot be created: {exc}")
        put_tsv(root, "a.tsv", row(path="evals/a/graders/dang.md") + row())
        report = self.audit_or_fail(root)
        self.assertIn("FINDING bad-row: a.tsv:2: path crosses a symlink", report.findings)
        self.assertEqual(report.graders, 1)

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root reads files with mode 000")
    def test_unreadable_grader_without_a_row_is_reported(self):
        root = self.new_root()
        target = put(root, "evals/a/graders/g.md", LLM_MD)
        put_tsv(root, "a.tsv", "")
        target.chmod(0o000)
        self.addCleanup(target.chmod, 0o644)
        report = self.audit(root)
        self.assertEqual(report.findings, ("FINDING unreadable: evals/a/graders/g.md",))
        self.assertEqual(report.graders, 0)
        code, out, err = run_main(["--repo-root", str(root), "--audit-dir", str(root / AUDIT_REL)])
        self.assertEqual(code, 1, err)
        self.assertIn("FINDING unreadable: evals/a/graders/g.md\n", out)

    def test_graders_link_with_a_row_gives_only_the_bad_row(self):
        """A row under a dangling or unlistable graders link gives only the bad-row finding.

        Without a row, the link is one unreadable finding.
        """
        for kind in ("dangling", "unlistable"):
            for with_row in (True, False):
                with self.subTest(kind=kind, with_row=with_row):
                    if kind == "unlistable" and hasattr(os, "geteuid") and os.geteuid() == 0:
                        self.skipTest("root lists folders with mode 000")
                    root = self.new_root()
                    (root / "evals" / "c").mkdir(parents=True)
                    if kind == "dangling":
                        target = root / "missing"
                    else:
                        target = put(root, "elsewhere/graders/g.md", LLM_MD).parent
                    try:
                        os.symlink(target, root / "evals" / "c" / "graders", target_is_directory=True)
                    except (OSError, NotImplementedError) as exc:
                        self.skipTest(f"symlinks cannot be created: {exc}")
                    if kind == "unlistable":
                        target.chmod(0o000)
                        self.addCleanup(target.chmod, 0o755)
                    put_tsv(root, "a.tsv", row(path="evals/c/graders/g.md") if with_row else "")
                    report = self.audit_or_fail(root)
                    if with_row:
                        expected = ("FINDING bad-row: a.tsv:2: path crosses a symlink",)
                    else:
                        expected = ("FINDING unreadable: evals/c/graders",)
                    self.assertEqual(report.findings, expected, f"{kind}, row={with_row}")

    def test_linked_case_folder_graders_gives_only_the_bad_row(self):
        """A row under the graders entry of a linked case folder gives only the bad-row finding.

        The graders entry is a regular file or an unlistable folder. Without a row, it is one
        unreadable finding.
        """
        for kind in ("file", "unlistable"):
            for with_row in (True, False):
                with self.subTest(kind=kind, with_row=with_row):
                    if kind == "unlistable" and hasattr(os, "geteuid") and os.geteuid() == 0:
                        self.skipTest("root lists folders with mode 000")
                    root = self.new_root()
                    (root / "evals").mkdir()
                    target = root / "elsewhere" / "c"
                    if kind == "file":
                        put(root, "elsewhere/c/graders", "not a folder\n")
                    else:
                        put(root, "elsewhere/c/graders/g.md", LLM_MD)
                    try:
                        os.symlink(target, root / "evals" / "c", target_is_directory=True)
                    except (OSError, NotImplementedError) as exc:
                        self.skipTest(f"symlinks cannot be created: {exc}")
                    if kind == "unlistable":
                        (target / "graders").chmod(0o000)
                        self.addCleanup((target / "graders").chmod, 0o755)
                    put_tsv(root, "a.tsv", row(path="evals/c/graders/g.md") if with_row else "")
                    report = self.audit_or_fail(root)
                    if with_row:
                        expected = ("FINDING bad-row: a.tsv:2: path crosses a symlink",)
                    else:
                        expected = ("FINDING unreadable: evals/c/graders",)
                    self.assertEqual(report.findings, expected, f"{kind}, row={with_row}")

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

    def assert_exact_findings(self, root, expected):
        """Run the audit in process and assert the whole findings tuple, order aside."""
        report = self.audit_or_fail(root)
        self.assertEqual(tuple(sorted(report.findings)), tuple(sorted(expected)))

    def test_odd_grader_entries_match_the_runner_loader(self):
        # The runner loads <case>/graders/*.md, one level, following links. Cases a to i below pin
        # what the audit reports for entries the loader would meet oddly. Each subTest asserts the whole tuple.
        user_is_root = hasattr(os, "geteuid") and os.geteuid() == 0
        unreadable_d = ("FINDING unreadable: evals/a/graders/d.md",)
        unreadable_graders = ("FINDING unreadable: evals/a/graders",)

        # a. A folder named d.md under graders is unreadable, with or without a row.
        for with_row in (False, True):
            with self.subTest(case="a", with_row=with_row):
                root = self.new_root()
                os.makedirs(root / "evals/a/graders/d.md")
                put(root, "evals/a/graders/g.md", LLM_MD)
                rows = row() + (row(path="evals/a/graders/d.md") if with_row else "")
                put_tsv(root, "a.tsv", rows)
                self.assert_exact_findings(root, unreadable_d)

        # b. A dangling link named d.md under graders is unreadable; with a row for it, the row is bad instead.
        for with_row in (False, True):
            with self.subTest(case="b", with_row=with_row):
                root = self.new_root()
                put(root, "evals/a/graders/g.md", LLM_MD)
                os.symlink("missing.md", root / "evals/a/graders/d.md")
                rows = row() + (row(path="evals/a/graders/d.md") if with_row else "")
                put_tsv(root, "a.tsv", rows)
                expected = ("FINDING bad-row: a.tsv:3: path crosses a symlink",) if with_row else unreadable_d
                self.assert_exact_findings(root, expected)

        # c. A named pipe (FIFO) named f.md under graders is reported unreadable and never opened. Run in a subprocess
        # with a timeout so a hang fails the subTest instead of the suite.
        for with_row in (False, True):
            with self.subTest(case="c", with_row=with_row):
                if not hasattr(os, "mkfifo"):
                    self.skipTest("mkfifo is missing")
                base = build_wrapper_tree(self, self.new_root())
                rows = row() + (row(path="evals/a/graders/f.md") if with_row else "")
                put_tsv(base, "a.tsv", rows)
                os.mkfifo(base / "evals/a/graders/f.md")
                try:
                    proc = run_script(base / "tools" / "eval_runner" / "grader-audit.sh", base)
                except subprocess.TimeoutExpired:
                    self.fail("grader audit hung on a named pipe (FIFO) grader")
                findings = tuple(line for line in proc.stdout.splitlines() if line.startswith("FINDING "))
                self.assertEqual(findings, ("FINDING unreadable: evals/a/graders/f.md",))
                self.assertNotIn("Traceback", proc.stderr)

        # d. A plain file, or a dangling link, named graders in a case folder is one unreadable finding.
        for kind in ("plain file", "dangling link"):
            with self.subTest(case="d", kind=kind):
                root = self.new_root()
                if kind == "plain file":
                    put(root, "evals/a/graders", "not a folder\n")
                else:
                    os.makedirs(root / "evals/a")
                    os.symlink("missing", root / "evals/a/graders")
                put_tsv(root, "a.tsv", "")
                self.assert_exact_findings(root, unreadable_graders)

        # e. Anything below a subfolder of graders is not reported, llm or broken alike. A row naming
        # such a file is a bad row and nothing else.
        with self.subTest(case="e", with_row=False):
            root = self.new_root()
            put(root, "evals/a/graders/g.md", LLM_MD)
            put(root, "evals/a/graders/sub/x.md", LLM_MD)
            put(root, "evals/a/graders/sub/y.md", "---\ntype: llm\nbroken: [unclosed\n---\n\nBehavior.\n")
            put_tsv(root, "a.tsv", row())
            self.assert_exact_findings(root, ())
        with self.subTest(case="e", with_row=True):
            root = self.new_root()
            put(root, "evals/a/graders/g.md", LLM_MD)
            put(root, "evals/a/graders/sub/x.md", LLM_MD)
            put(root, "evals/a/graders/sub/y.md", "---\ntype: llm\nbroken: [unclosed\n---\n\nBehavior.\n")
            put_tsv(
                root,
                "a.tsv",
                row()
                + row(path="evals/a/graders/sub/x.md")
                + row(path="evals/a/graders/sub/y.md"),
            )
            self.assert_exact_findings(
                root,
                (
                    "FINDING bad-row: a.tsv:3: path is below a graders folder",
                    "FINDING bad-row: a.tsv:4: path is below a graders folder",
                ),
            )

        # f. A graders folder or a case folder that cannot be listed, with a row for a file inside, is one
        # unreadable finding for that folder and no missing-file.
        with self.subTest(case="f", folder="graders", mode=0):
            if user_is_root:
                self.skipTest("root lists folders with mode 000")
            root = self.new_root()
            put(root, "evals/a/graders/g.md", LLM_MD)
            put_tsv(root, "a.tsv", row())
            folder = root / "evals/a/graders"
            folder.chmod(0o000)
            self.addCleanup(folder.chmod, 0o755)
            self.assert_exact_findings(root, unreadable_graders)
        with self.subTest(case="f", folder="case", mode=0):
            if user_is_root:
                self.skipTest("root lists folders with mode 000")
            root = self.new_root()
            put(root, "evals/a/graders/g.md", LLM_MD)
            put_tsv(root, "a.tsv", row())
            folder = root / "evals/a"
            folder.chmod(0o000)
            self.addCleanup(folder.chmod, 0o755)
            self.assert_exact_findings(root, ("FINDING unreadable: evals/a",))

        # g. A graders folder listable but not searchable gives one unreadable finding per *.md entry,
        # and a row there gives no missing-file.
        with self.subTest(case="g"):
            if user_is_root:
                self.skipTest("root searches folders with mode 0o444")
            root = self.new_root()
            put(root, "evals/a/graders/g.md", LLM_MD)
            put(root, "evals/a/graders/h.md", LLM_MD)
            put_tsv(root, "a.tsv", row())
            folder = root / "evals/a/graders"
            folder.chmod(0o444)
            self.addCleanup(folder.chmod, 0o755)
            self.assert_exact_findings(
                root,
                (
                    "FINDING unreadable: evals/a/graders/g.md",
                    "FINDING unreadable: evals/a/graders/h.md",
                ),
            )

        # h. A case folder that is a link, or a graders folder that is a link, is scanned, and its llm grader
        # with no row is unclassified under the logical path. A dangling case link is skipped.
        with self.subTest(case="h", link="case folder"):
            root = self.new_root()
            put(root, "other/real/graders/g.md", LLM_MD)
            os.makedirs(root / "evals")
            os.symlink("../other/real", root / "evals/l")
            put_tsv(root, "a.tsv", "")
            self.assert_exact_findings(root, ("FINDING unclassified: evals/l/graders/g.md",))
        with self.subTest(case="h", link="graders folder"):
            root = self.new_root()
            put(root, "other/gr/g.md", LLM_MD)
            os.makedirs(root / "evals/a")
            os.symlink("../../other/gr", root / "evals/a/graders")
            put_tsv(root, "a.tsv", "")
            self.assert_exact_findings(root, ("FINDING unclassified: evals/a/graders/g.md",))
        with self.subTest(case="h", link="dangling case folder"):
            root = self.new_root()
            put(root, "evals/a/graders/g.md", LLM_MD)
            os.symlink("missing", root / "evals/d")
            put_tsv(root, "a.tsv", row())
            self.assert_exact_findings(root, ())

        # i. A row whose path crosses a link gives only the bad-row finding: no unclassified, unparseable or
        # unreadable for that path, even though the linked folder holds a grader.
        with self.subTest(case="i"):
            root = self.new_root()
            put(root, "other/real/graders/g.md", LLM_MD)
            put(root, "other/broken/graders/k.md", "---\ntype: llm\nbroken: [unclosed\n---\n\nBehavior.\n")
            put(root, "other/gr/x.md", LLM_MD)
            os.makedirs(root / "evals/a")
            os.symlink("../other/real", root / "evals/l")
            os.symlink("../other/broken", root / "evals/m")
            os.symlink("../../other/gr", root / "evals/a/graders")
            put_tsv(
                root,
                "a.tsv",
                row(path="evals/l/graders/g.md")
                + row(path="evals/m/graders/k.md")
                + row(path="evals/a/graders/x.md"),
            )
            self.assert_exact_findings(
                root,
                (
                    "FINDING bad-row: a.tsv:2: path crosses a symlink",
                    "FINDING bad-row: a.tsv:3: path crosses a symlink",
                    "FINDING bad-row: a.tsv:4: path crosses a symlink",
                ),
            )

    def test_non_md_row_in_a_graders_folder_is_a_bad_row(self):
        # The runner loads only <case>/graders/*.md. A row naming any other file directly in a graders folder is
        # one bad-row finding and nothing else, whatever the file's state. Without a row the file stays unreported.
        x_path = "evals/a/graders/x.txt"
        bad = ("FINDING bad-row: a.tsv:2: path is not a .md file directly in a graders folder",)
        converted = row(path=x_path, category="1", replacement="scripted", status="converted")
        # Each case is (label, x.txt content, the row for x.txt or "", the whole findings tuple, mode 000 flag).
        cases = (
            ("llm row on a readable file", LLM_MD, row(path=x_path), bad, False),
            ("converted row on a readable file", DET_MD, converted, bad, False),
            ("row on a mode 000 file", LLM_MD, row(path=x_path), bad, True),
            ("no row", LLM_MD, "", (), False),
        )
        for label, text, x_row, expected, locked in cases:
            with self.subTest(label):
                if locked and hasattr(os, "geteuid") and os.geteuid() == 0:
                    self.skipTest("root reads files with mode 000")
                root = self.new_root()
                put(root, "evals/a/graders/g.md", LLM_MD)
                target = put(root, x_path, text)
                if locked:
                    target.chmod(0o000)
                    self.addCleanup(target.chmod, 0o644)
                put_tsv(root, "a.tsv", x_row + row())
                self.assert_exact_findings(root, expected)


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
        tmpdir = self.new_root(prefix="tmp dir ")
        proc = run_script(
            base / "tools" / "eval_runner" / "grader-audit.sh",
            base,
            {"TMPDIR": str(tmpdir)},
        )
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertEqual(proc.stdout, WRAPPER_OUTPUT)

    def test_wrapper_ignores_cdpath_decoy_when_called_by_relative_path(self):
        base = build_wrapper_tree(self, self.new_root())
        decoy = self.new_root(prefix="cdpath decoy ") / "cdpath"
        (decoy / "eval_runner").mkdir(parents=True)
        proc = run_script(
            Path("eval_runner") / "grader-audit.sh",
            base / "tools",
            {"CDPATH": str(decoy)},
        )
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertEqual(proc.stdout, WRAPPER_OUTPUT)

    def test_wrapper_ignores_decoy_tools_package_in_cwd(self):
        base = build_wrapper_tree(self, self.new_root())
        cwd = self.new_root(prefix="decoy cwd ")
        write_decoy_package(cwd)
        proc = run_script(base / "tools" / "eval_runner" / "grader-audit.sh", cwd)
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertEqual(proc.stdout, WRAPPER_OUTPUT)
        self.assertNotIn("DECOY", proc.stdout)

    def test_wrapper_run_from_another_repo_still_audits_its_own_tree(self):
        base = build_wrapper_tree(self, self.new_root())
        other = self.new_root(prefix="other repo ")
        put(other, "evals/b/graders/h.md", LLM_MD)
        decoy = self.new_root(prefix="decoy ")
        write_decoy_package(decoy)
        proc = run_script(
            base / "tools" / "eval_runner" / "grader-audit.sh",
            other,
            {"PYTHONPATH": str(decoy)},
        )
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertEqual(proc.stdout, WRAPPER_OUTPUT)
        self.assertNotIn("DECOY", proc.stdout)
        self.assertNotIn("evals/b/graders/h.md", proc.stdout)


HEADER10 = HEADER[:-1] + "\tstep\tdecision\tdetail\tcut\n"
GRADER_PATH = "evals/a/graders/g.md"
BASE_FIELDS = [GRADER_PATH, "1", "testing", "scripted check", "-", "llm"]
NO_DECISION = "FINDING no-decision: evals/a/graders/g.md"
BOTH_HEADERS = (HEADER, HEADER10)


def llm_md(focus=""):
    """Return an llm grader file with the given front matter lines (already newline terminated)."""
    return "---\ntype: llm\n" + focus + "---\n\nBehavior: a model judges the output.\n"


def fields_row(*fields):
    """Return one TSV line joining the fields with tabs."""
    return "\t".join(fields) + "\n"


def decision_row(step, decision, detail, cut="-"):
    """Return one 10-field row: the six base fields plus step, decision, detail and cut."""
    return fields_row(*BASE_FIELDS, step, decision, detail, cut)


class DecisionRowTestCase(AuditTestCase):
    """Runs main on a fake repo holding one grader file, one TSV file and returns (code, stdout, stderr)."""

    def run_case(self, grader_text, body, header=HEADER, rel=GRADER_PATH):
        """Write the grader at rel and the TSV body under header, then run main."""
        root = self.new_root()
        put(root, rel, grader_text)
        put_tsv(root, "a.tsv", body, header=header)
        return run_main(["--repo-root", str(root)])


class DecisionAcceptTests(DecisionRowTestCase):
    """A complete decision row of each kind is accepted under either header."""

    ACCEPT = (
        ("mechanical tool_used", "mechanical", "tool_used: Grep", "-"),
        ("mechanical tool_order", "mechanical", "tool_order: Read before Edit", "-"),
        ("mechanical file_exists", "mechanical", "file_exists: out/report.md", "-"),
        ("mechanical regex", "mechanical", "regex: ^PASS$", "-"),
        ("mechanical missing primitive", "mechanical", "tool_used: Grep; missing primitive: wc", "-"),
        ("judge reply", "judge", "reply: says PASS", "-"),
        ("judge file", "judge", "file out/answer.txt", "-"),
        ("remove reason", "remove", "grader no longer needed", "-"),
        ("cut empty", "judge", "reply: says PASS", ""),
        ("cut free text", "remove", "reason", "any text; with words"),
    )

    def test_complete_decision_rows_pass_with_no_finding(self):
        for header in BOTH_HEADERS:
            for name, decision, detail, cut in self.ACCEPT:
                with self.subTest(header=header == HEADER10, case=name):
                    code, out, err = self.run_case(
                        llm_md("focus: trace\n"), decision_row("3", decision, detail, cut), header=header
                    )
                    self.assertEqual(code, 0, out + err)
                    self.assertNotIn("FINDING", out)


class DecisionInvalidTests(DecisionRowTestCase):
    """A 10-field row whose decision breaks a rule leaves the trace grader without a decision."""

    INVALID = (
        ("step empty", "", "mechanical", "tool_used: Grep"),
        ("step dash", "-", "mechanical", "tool_used: Grep"),
        ("step blank", " ", "mechanical", "tool_used: Grep"),
        ("decision capitalized", "3", "Mechanical", "tool_used: Grep"),
        ("decision trailing space", "3", "judge ", "reply: x"),
        ("decision empty", "3", "", "tool_used: Grep"),
        ("decision dash", "3", "-", "reply: x"),
        ("decision unknown word", "3", "auto", "tool_used: Grep"),
        ("mechanical detail empty", "3", "mechanical", ""),
        ("judge detail dash", "3", "judge", "-"),
        ("remove detail blank", "3", "remove", " "),
        ("mechanical no space after colon", "3", "mechanical", "tool_used:Grep"),
        ("mechanical wrong prefix", "3", "mechanical", "reply: x"),
        ("mechanical capitalized prefix", "3", "mechanical", "Tool_used: Grep"),
        ("mechanical unknown kind", "3", "mechanical", "shell: ls"),
        ("mechanical dash value", "3", "mechanical", "tool_used: -"),
        ("judge dash value", "3", "judge", "reply: -"),
        ("mechanical blank value", "3", "mechanical", "tool_used:  "),
        ("judge with mechanical detail", "3", "judge", "tool_used: Grep"),
        ("judge reply no space", "3", "judge", "reply:x"),
        ("judge file without space", "3", "judge", "file"),
        ("judge file-prefixed word", "3", "judge", "filename: a"),
        ("judge unknown prefix", "3", "judge", "answer: x"),
    )

    def test_invalid_decision_rows_give_no_decision_finding(self):
        for header in BOTH_HEADERS:
            for name, step, decision, detail in self.INVALID:
                with self.subTest(header=header == HEADER10, case=name):
                    code, out, err = self.run_case(
                        llm_md("focus: trace\n"), decision_row(step, decision, detail), header=header
                    )
                    self.assertEqual(code, 1, out + err)
                    self.assertIn(NO_DECISION, out.splitlines())
                    self.assertNotIn("bad-row", out)


class DecisionMissingTests(DecisionRowTestCase):
    """A trace grader with a 6-field row, or with no row at all, has no recorded decision."""

    def test_six_field_row_has_no_decision(self):
        for header in BOTH_HEADERS:
            with self.subTest(header=header == HEADER10):
                code, out, err = self.run_case(llm_md("focus: trace\n"), row(), header=header)
                self.assertEqual(code, 1, out + err)
                self.assertIn(NO_DECISION, out.splitlines())

    def test_grader_without_any_row_has_no_decision(self):
        for header in BOTH_HEADERS:
            with self.subTest(header=header == HEADER10):
                code, out, err = self.run_case(llm_md("focus: trace\n"), "", header=header)
                self.assertEqual(code, 1, out + err)
                self.assertIn(NO_DECISION, out.splitlines())
                self.assertIn("FINDING unclassified: evals/a/graders/g.md", out.splitlines())

    def test_trace_focus_with_trailing_comment_counts_as_trace(self):
        for focus in ("focus: trace # a comment\n", "focus: trace   # note\n"):
            with self.subTest(focus=focus):
                code, out, err = self.run_case(llm_md(focus), row())
                self.assertEqual(code, 1, out + err)
                self.assertIn(NO_DECISION, out.splitlines())

    def test_non_ascii_grader_name_is_printed_with_question_marks(self):
        rel = "evals/a/graders/g\u00e9\u4e2d.md"
        code, out, err = self.run_case(llm_md("focus: trace\n"), "", rel=rel)
        self.assertEqual(code, 1, out + err)
        self.assertIn("FINDING no-decision: evals/a/graders/g??.md", out.splitlines())
        self.assertTrue(out.isascii(), out)

    def test_duplicate_rejected_complete_row_does_not_decide(self):
        code, out, err = self.run_case(
            llm_md("focus: trace\n"),
            row() + decision_row("3", "mechanical", "tool_used: Grep"),
            header=HEADER10,
        )
        self.assertIn("FINDING duplicate: evals/a/graders/g.md at a.tsv:2 and a.tsv:3", out.splitlines())
        self.assertEqual(code, 1, out + err)
        self.assertIn(NO_DECISION, out.splitlines())

    def test_symlink_rejected_complete_row_does_not_decide(self):
        # The eval root is a link, so os.walk still finds the grader and the row path crosses a link.
        root = self.new_root()
        put(root, "real/a/graders/g.md", llm_md("focus: trace\n"))
        try:
            os.symlink("real", root / "evals", target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"symlinks cannot be created: {exc}")
        complete = [GRADER_PATH, "1", "testing", "scripted check", "-", "llm",
                    "3", "mechanical", "tool_used: Grep", "-"]
        put_tsv(root, "a.tsv", fields_row(*complete), header=HEADER10)
        report = self.audit(root)
        # A row that crosses a link is a bad row only: it decides nothing and its grader is not counted.
        self.assertEqual(report.findings, ("FINDING bad-row: a.tsv:2: path crosses a symlink",))
        self.assertEqual((report.graders, report.classified), (0, 0))

    def test_trace_focus_with_tab_before_comment_counts_as_trace(self):
        for focus in ("focus: trace\t# c\n", "focus: trace \t# note\n"):
            with self.subTest(focus=focus):
                code, out, err = self.run_case(llm_md(focus), row())
                self.assertEqual(code, 1, out + err)
                self.assertIn(NO_DECISION, out.splitlines())


class DecisionNotRequiredTests(DecisionRowTestCase):
    """Graders that do not judge the trace, and converted rows, never get a no-decision finding."""

    CASES = (
        ("no focus", "---\ntype: llm\n---\n\nBehavior: x.\n", row()),
        ("focus last_message", llm_md("focus: last_message\n"), row()),
        ("inline mapping focus", llm_md("focus: {source: file, path: x.md}\n"), row()),
        ("block mapping focus", llm_md("focus:\n  source: file\n  path: x.md\n"), row()),
        ("regex target trace", "---\ntype: regex\ntarget: trace\n---\n\nBehavior: x.\n",
         row(category="1", status="converted")),
        ("converted row on non-llm trace grader", "---\ntype: regex\nfocus: trace\n---\n\nBehavior: x.\n",
         row(category="1", status="converted")),
    )

    def test_no_no_decision_finding(self):
        for header in BOTH_HEADERS:
            for name, grader_text, body in self.CASES:
                with self.subTest(header=header == HEADER10, case=name):
                    code, out, err = self.run_case(grader_text, body, header=header)
                    self.assertNotIn("no-decision", out)
                    self.assertEqual(code, 0, out + err)


class DecisionWidthTests(DecisionRowTestCase):
    """Rows of 6 or 10 fields are accepted under either header; any other width is a bad row."""

    def test_converted_row_of_either_width_is_accepted(self):
        widths = {
            6: row(category="1", status="converted"),
            10: fields_row(*BASE_FIELDS[:1], "1", "testing", "scripted check", "-", "converted",
                           "-", "-", "-", "-"),
        }
        for header in BOTH_HEADERS:
            for width, body in widths.items():
                with self.subTest(header=header == HEADER10, width=width):
                    code, out, err = self.run_case(
                        "---\ntype: regex\n---\n\nBehavior: x.\n", body, header=header
                    )
                    self.assertEqual(code, 0, out + err)
                    self.assertNotIn("FINDING", out)

    def test_other_field_counts_are_bad_rows(self):
        for header in BOTH_HEADERS:
            for count in (7, 9, 11):
                with self.subTest(header=header == HEADER10, count=count):
                    body = fields_row(*(["x"] * count))
                    code, out, err = self.run_case(DET_MD, body, header=header)
                    self.assertEqual(code, 1, out + err)
                    self.assertIn("FINDING bad-row: a.tsv:2: wrong column count", out.splitlines())


if __name__ == "__main__":
    unittest.main()
