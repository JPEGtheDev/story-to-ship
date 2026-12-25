#!/usr/bin/env python3
"""Tests for review_checks/reply_check.py."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "reply_check.py"
CAP = 4000

IMPL_OK = (
    "STATUS: DONE\n"
    "Worktree: /tmp/wt\n"
    "Branch: agent/x\n"
    "Role: single\n"
    "Tests: 3 passed, 0 failures\n"
    "Files changed: a.py\n"
    "Limitations: none\n"
    "Verification: python3 -m unittest\n"
    "exit status 0\n"
)
S2_OK = "FILE: a.md\nVERDICT: APPROVE\nFINDINGS: none\nAdversarial scenario tested: empty input\n"
S1_OK = "VERDICT: PASS\n1. Requirement A\n   Finding: FULL\n   Formulation: direct check\n"
DEFECT_PREFIXES = ("INCOMPLETE", "UNMARKED", "NO-COMMAND")


def padded(base, target, filler="a"):
    """Append a Pad line so the reply is exactly target characters long."""
    head = "Pad: "
    fill = target - (len(base) + len(head) + 1)
    assert fill >= 0, "base already longer than target"
    return base + head + filler * fill + "\n"


def without_label(text, label):
    return "".join(ln + "\n" for ln in text.splitlines() if not ln.startswith(label))


class ReplyCheckTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def write(self, text, name="reply.md"):
        data = text if isinstance(text, bytes) else text.encode("utf-8")
        path = self.dir / name
        path.write_bytes(data)
        return path

    def run_check(self, kind, reply, files=(), cwd=None):
        args = [sys.executable, str(SCRIPT), "--kind", kind]
        for f in files:
            args += ["--file", f]
        args.append(str(reply))
        proc = subprocess.run(args, capture_output=True, cwd=cwd or self.dir, timeout=60)
        return proc.returncode, proc.stdout.decode("utf-8", "replace").splitlines(), proc.stderr.decode("utf-8", "replace")

    def check(self, kind, text, files=(), rc=0):
        code, lines, _ = self.run_check(kind, self.write(text), files)
        self.assertEqual(code, rc, lines)
        return lines

    def assert_has(self, lines, prefix):
        self.assertTrue(any(ln.startswith(prefix) for ln in lines), f"no {prefix!r} in {lines}")

    def assert_clean(self, lines):
        for prefix in DEFECT_PREFIXES:
            self.assertFalse(any(ln.startswith(prefix) for ln in lines), lines)


class VerdictBlockTest(ReplyCheckTest):
    def test_clean_stage2_block_passes(self):
        lines = self.check("stage2", S2_OK, ["a.md"], rc=0)
        self.assert_clean(lines)

    def test_valid_verdict_values_pass(self):
        values = ["APPROVE", "APPROVE WITH NITS", "REQUEST CHANGES", "REJECT",
                  "PASS", "PASS (size advisory)", "NEEDS WORK"]
        for value in values:
            with self.subTest(verdict=value):
                text = S2_OK.replace("VERDICT: APPROVE", f"VERDICT: {value}")
                lines = self.check("stage2", text, ["a.md"], rc=0)
                self.assert_clean(lines)

    def test_invalid_verdict_values_are_incomplete(self):
        for value in ["APPROVE (with caveats)", "[APPROVE]", "MAYBE"]:
            with self.subTest(verdict=value):
                text = S2_OK.replace("VERDICT: APPROVE", f"VERDICT: {value}")
                lines = self.check("stage2", text, ["a.md"], rc=1)
                self.assert_has(lines, "INCOMPLETE: ")

    def test_missing_block_for_file_is_incomplete(self):
        lines = self.check("stage2", S2_OK, ["a.md", "b.md"], rc=1)
        self.assert_has(lines, "INCOMPLETE: ")
        self.assertTrue(any("b.md" in ln for ln in lines if ln.startswith("INCOMPLETE")), lines)

    def test_two_blocks_for_one_file_is_incomplete(self):
        lines = self.check("stage2", S2_OK + S2_OK, ["a.md"], rc=1)
        self.assert_has(lines, "INCOMPLETE: ")

    def test_block_naming_two_files_is_incomplete(self):
        text = S2_OK.replace("FILE: a.md", "FILE: `a.md`, `b.md`")
        lines = self.check("stage2", text, ["a.md", "b.md"], rc=1)
        self.assert_has(lines, "INCOMPLETE: ")

    def test_empty_adversarial_line_is_incomplete(self):
        text = S2_OK.replace("Adversarial scenario tested: empty input", "Adversarial scenario tested:")
        lines = self.check("stage2", text, ["a.md"], rc=1)
        self.assert_has(lines, "INCOMPLETE: ")

    def test_block_without_findings_line_is_incomplete(self):
        lines = self.check("stage2", without_label(S2_OK, "FINDINGS:"), ["a.md"], rc=1)
        self.assertTrue(any(ln.startswith("INCOMPLETE") and "a.md" in ln for ln in lines), lines)

    def test_findings_label_in_other_case_is_incomplete(self):
        text = S2_OK.replace("FINDINGS: none", "Findings: 1. Bug B (inferred)")
        lines = self.check("stage2", text, ["a.md"], rc=1)
        self.assertTrue(any(ln.startswith("INCOMPLETE") and "a.md" in ln for ln in lines), lines)

    def test_empty_findings_value_is_incomplete(self):
        for value in ["FINDINGS:", "FINDINGS:   "]:
            with self.subTest(value=value):
                text = S2_OK.replace("FINDINGS: none", value)
                lines = self.check("stage2", text, ["a.md"], rc=1)
                self.assertTrue(any(ln.startswith("INCOMPLETE") and "a.md" in ln for ln in lines), lines)

    def test_findings_text_on_following_lines_counts(self):
        text = S2_OK.replace("FINDINGS: none", "FINDINGS:\n1. Bug A (inferred)")
        lines = self.check("stage2", text, ["a.md"], rc=0)
        self.assert_clean(lines)

    def test_top_level_verdict_does_not_count_for_block(self):
        text = "VERDICT: APPROVE\n" + without_label(S2_OK, "VERDICT:")
        lines = self.check("stage2", text, ["a.md"], rc=1)
        self.assert_has(lines, "INCOMPLETE: ")

    def test_block_naming_two_files_reports_that_line(self):
        text = S2_OK.replace("FILE: a.md", "FILE: `a.md`, `b.md`")
        lines = self.check("stage2", text, ["a.md", "b.md"], rc=1)
        self.assertIn("INCOMPLETE: FILE line 1 names more than one file: `a.md`, `b.md`", lines)

    def test_backquoted_and_dot_slash_path_matches(self):
        text = S2_OK.replace("FILE: a.md", "FILE: `./a.md`")
        lines = self.check("stage2", text, ["a.md"], rc=0)
        self.assert_clean(lines)

    def test_blocked_reviewer_reports_only_blocked_line(self):
        text = "STATUS: BLOCKED\nWorktree: /tmp/wt\nLimitations: none\n"
        for kind, files in [("stage1", ()), ("stage2", ("a.md",))]:
            with self.subTest(kind=kind):
                lines = self.check(kind, text, files, rc=1)
                self.assertEqual(lines, ["INCOMPLETE: reviewer returned STATUS: BLOCKED, no verdict"])

    def test_stage1_verdict_values(self):
        self.assert_clean(self.check("stage1", S1_OK, rc=0))
        self.assert_clean(self.check("stage1", S1_OK.replace("PASS", "GAPS"), rc=0))
        for bad in ["VERDICT: [PASS]", "VERDICT: PASS (ok)", "VERDICT: MAYBE"]:
            with self.subTest(verdict=bad):
                text = S1_OK.replace("VERDICT: PASS", bad)
                self.assert_has(self.check("stage1", text, rc=1), "INCOMPLETE: ")


class RequiredLineTest(ReplyCheckTest):
    def test_implementer_clean_reply_passes(self):
        self.assert_clean(self.check("implementer", IMPL_OK, rc=0))

    def test_missing_required_label_is_incomplete(self):
        for label in ["STATUS:", "Worktree:", "Limitations:"]:
            with self.subTest(label=label):
                lines = self.check("implementer", without_label(IMPL_OK, label), rc=1)
                self.assert_has(lines, "INCOMPLETE: ")

    def test_invalid_status_code_is_incomplete(self):
        lines = self.check("implementer", IMPL_OK.replace("DONE", "DONE_WITH_ISSUES", 1), rc=1)
        self.assert_has(lines, "INCOMPLETE: ")

    def test_verification_exit_forms_accepted(self):
        for form in ["exit status 0", "exit status: 0", "exit 1", "exit code: 2",
                     "exited 0", "EXIT STATUS: 0"]:
            with self.subTest(form=form):
                text = IMPL_OK.replace("exit status 0", form)
                self.assert_clean(self.check("implementer", text, rc=0))

    def test_done_family_without_exit_status_is_incomplete(self):
        for status in ["DONE", "DONE_WITH_CONCERNS", "PARTIAL"]:
            with self.subTest(status=status):
                text = IMPL_OK.replace("STATUS: DONE", f"STATUS: {status}")
                text = text.replace("exit status 0", "output was OK")
                lines = self.check("implementer", text, rc=1)
                self.assert_has(lines, "INCOMPLETE: ")

    def test_blocked_needs_no_verification(self):
        text = "STATUS: BLOCKED\nWorktree: /tmp/wt\nLimitations: none\nBlockers: no git\n"
        self.assert_clean(self.check("implementer", text, rc=0))

    def test_code_fence_around_reply_is_ignored(self):
        self.assert_clean(self.check("implementer", "```\n" + IMPL_OK + "```\n", rc=0))


class CapTest(ReplyCheckTest):
    def test_exactly_4000_characters_is_not_over_cap(self):
        text = padded(IMPL_OK, CAP)
        self.assertEqual(len(text), CAP)
        lines = self.check("implementer", text, rc=0)
        self.assertFalse(any(ln.startswith("OVER-CAP") for ln in lines), lines)

    def test_4001_characters_is_over_cap_and_not_incomplete(self):
        lines = self.check("implementer", padded(IMPL_OK, CAP + 1), rc=0)
        self.assertIn("OVER-CAP: 4001 characters, cap 4000; record it in the todo status", lines)
        self.assert_clean(lines)

    def test_multibyte_characters_count_as_one(self):
        filler = "\u00e9"
        lines = self.check("implementer", padded(IMPL_OK, CAP, filler), rc=0)
        self.assertFalse(any(ln.startswith("OVER-CAP") for ln in lines), lines)
        lines = self.check("implementer", padded(IMPL_OK, CAP + 1, filler), rc=0)
        self.assertIn("OVER-CAP: 4001 characters, cap 4000; record it in the todo status", lines)


class MarkTest(ReplyCheckTest):
    def test_stage1_checked_finding_prints_rerun(self):
        text = ("VERDICT: GAPS\n1. Requirement A\n"
                "   Finding: PARTIAL, checked by running `python3 -m unittest discover` (one failure)\n")
        lines = self.check("stage1", text, rc=0)
        self.assertIn("RERUN: python3 -m unittest discover", lines)

    def test_stage1_unmarked_finding_is_unmarked(self):
        text = "VERDICT: GAPS\n1. Requirement A\n   Finding: MISSING, no test exists\n"
        self.assert_has(self.check("stage1", text, rc=1), "UNMARKED: ")

    def test_stage1_contradicts_without_mark_is_unmarked(self):
        text = "VERDICT: GAPS\n1. Requirement A\n   Finding: CONTRADICTS the spec\n"
        self.assert_has(self.check("stage1", text, rc=1), "UNMARKED: ")

    def test_stage1_formulation_is_not_a_finding(self):
        text = ("VERDICT: PASS\n1. Requirement A\n   Finding: FULL\n"
                "   Formulation: not checked -- reference not found\n")
        self.assert_clean(self.check("stage1", text, rc=0))

    def test_stage1_formulation_line_is_not_part_of_partial_finding(self):
        text = ("VERDICT: GAPS\n1. Requirement A\n   Finding: PARTIAL, no test exists\n"
                "   Formulation: not checked -- reference not found\n")
        lines = self.check("stage1", text, rc=1)
        self.assertIn("UNMARKED: Finding: PARTIAL, no test exists", lines)

    def test_stage1_column0_label_line_stays_in_entry(self):
        text = ("VERDICT: GAPS\n1. Requirement A\n   Finding: PARTIAL, no test exists\n"
                "Evidence (inferred): the code path reads the label only\n")
        self.assert_clean(self.check("stage1", text, rc=0))

    def test_stage1_entry_ends_at_next_requirement(self):
        text = ("VERDICT: GAPS\n1. Requirement A\n   Finding: PARTIAL, no test exists\n"
                "2. Requirement B\n   Finding: FULL\n   Evidence: checked by running `python3 -m unittest`\n")
        lines = self.check("stage1", text, rc=1)
        self.assertIn("UNMARKED: Finding: PARTIAL, no test exists", lines)

    def test_stage1_finding_entry_ends_at_next_finding_line(self):
        text = ("VERDICT: GAPS\n1. Requirement A\n   Finding: PARTIAL, no test exists\n"
                "   Finding: FULL, checked by running `python3 -m unittest`\n")
        self.assertIn("UNMARKED: Finding: PARTIAL, no test exists", self.check("stage1", text, rc=1))

    def test_stage1_missing_verdict_line_is_incomplete(self):
        lines = self.check("stage1", without_label(S1_OK, "VERDICT:"), rc=1)
        self.assertIn('INCOMPLETE: no "VERDICT:" line', lines)

    def test_findings_continue_past_label_like_lines(self):
        text = S2_OK.replace("FINDINGS: none", "FINDINGS: 1. Bug A (inferred)\nExpected output: 0\n2. Bug B")
        lines = self.check("stage2", text, ["a.md"], rc=1)
        self.assertEqual([ln for ln in lines if ln.startswith("UNMARKED: ")], ["UNMARKED: Bug B"])

    def test_critical_list_continues_past_prose_label(self):
        text = S2_OK.replace("VERDICT: APPROVE", "VERDICT: REQUEST CHANGES") + (
            "\nCritical issues:\n1. Bug A (inferred)\nExpected output: 0\n2. Bug B\n")
        lines = self.check("stage2", text, ["a.md"], rc=1)
        self.assertEqual([ln for ln in lines if ln.startswith("UNMARKED: ")], ["UNMARKED: Bug B"])

    def test_nits_list_continues_past_prose_label(self):
        text = S2_OK + "\nNits:\n- Typo (inferred)\nExpected output: 0\n- Also a typo\n"
        lines = self.check("stage2", text, ["a.md"], rc=1)
        self.assertEqual([ln for ln in lines if ln.startswith("UNMARKED: ")], ["UNMARKED: Also a typo"])

    def test_contract_label_with_parenthetical_ends_critical_list(self):
        text = S2_OK + ("\nCritical issues:\n1. Bug A (inferred)\n"
                        "Missing tests (fix or explain): 2. Bug C\n")
        self.assert_clean(self.check("stage2", text, ["a.md"], rc=0))

    def test_byte_order_mark_and_crlf_judged_as_without(self):
        plain = S2_OK.replace("VERDICT: APPROVE", "VERDICT: REQUEST CHANGES") + (
            "\nCritical issues:\n1. Bug A (inferred)\n2. Bug B\n")
        variants = {
            "bom": "\ufeff" + plain,
            "crlf": plain.replace("\n", "\r\n"),
            "bom and crlf": "\ufeff" + plain.replace("\n", "\r\n"),
        }
        want_code, want_lines, _ = self.run_check("stage2", self.write(plain), ["a.md"])
        for name, text in variants.items():
            with self.subTest(variant=name):
                code, lines, _ = self.run_check("stage2", self.write(text, "variant.md"), ["a.md"])
                self.assertEqual(code, want_code, lines)
                self.assertEqual([ln for ln in lines if not ln.startswith("OVER-CAP")],
                                 [ln for ln in want_lines if not ln.startswith("OVER-CAP")])

    def test_none_followed_by_dash_means_none(self):
        findings = S2_OK.replace("FINDINGS: none", "FINDINGS: NONE -- all fixed.")
        nits = S2_OK + "\nNits: NONE - all fixed.\n"
        for text in [findings, nits]:
            with self.subTest(text=text):
                self.assert_clean(self.check("stage2", text, ["a.md"], rc=0))

    def test_none_then_bullet_line_is_judged(self):
        cases = [
            (S2_OK.replace("FINDINGS: none", "FINDINGS: None\n- real bug"), "UNMARKED: real bug"),
            (S2_OK + "\nNits: none\n- real nit\n", "UNMARKED: real nit"),
        ]
        for text, want in cases:
            with self.subTest(want=want):
                self.assertIn(want, self.check("stage2", text, ["a.md"], rc=1))

    def test_none_hyphen_word_is_a_finding(self):
        text = S2_OK.replace("FINDINGS: none", "FINDINGS: None-type input crashes")
        self.assertIn("UNMARKED: None-type input crashes", self.check("stage2", text, ["a.md"], rc=1))

    def test_inferred_and_shown_by_reading_marks_pass(self):
        for mark in ["inferred", "shown by reading"]:
            with self.subTest(mark=mark):
                text = S2_OK.replace("FINDINGS: none", f"FINDINGS: 1. Bug A ({mark})")
                self.assert_clean(self.check("stage2", text, ["a.md"], rc=0))

    def test_unchecked_is_not_a_mark(self):
        text = S2_OK.replace("FINDINGS: none", "FINDINGS: 1. Bug A (unchecked)")
        self.assert_has(self.check("stage2", text, ["a.md"], rc=1), "UNMARKED: ")

    def test_checked_without_spaced_span_is_no_command(self):
        text = S2_OK.replace("FINDINGS: none", "FINDINGS: 1. Crash on empty input (checked `pytest`)")
        self.assert_has(self.check("stage2", text, ["a.md"], rc=1), "NO-COMMAND: ")

    def test_duplicate_rerun_printed_once(self):
        text = S2_OK.replace(
            "FINDINGS: none",
            "FINDINGS: 1. Bug A (checked `python3 -m unittest`)\n2. Bug B (checked `python3 -m unittest`)")
        lines = self.check("stage2", text, ["a.md"], rc=0)
        self.assertEqual([ln for ln in lines if ln.startswith("RERUN: ")], ["RERUN: python3 -m unittest"])

    def test_inferred_finding_prints_no_rerun(self):
        text = S2_OK.replace("FINDINGS: none", "FINDINGS: 1. Bug A (inferred `python3 -m unittest`)")
        lines = self.check("stage2", text, ["a.md"], rc=0)
        self.assertFalse(any(ln.startswith("RERUN: ") for ln in lines), lines)

    def test_none_forms_and_finding_forms(self):
        cases = [
            ("none", True), ("None.", True), ("none (checked `python3 -m unittest`)", True),
            ("None of the tests run", False), ("Nonexistent path /x/y", False),
        ]
        for finding, clean in cases:
            with self.subTest(finding=finding):
                text = S2_OK.replace("FINDINGS: none", f"FINDINGS: {finding}")
                lines = self.check("stage2", text, ["a.md"], rc=0 if clean else 1)
                if clean:
                    self.assert_clean(lines)
                else:
                    self.assert_has(lines, "UNMARKED: ")

    def test_numbered_items_split_on_separate_lines_and_inline(self):
        text = S2_OK.replace("FINDINGS: none", "FINDINGS: 1. Bug A (inferred)\n2. Bug B")
        lines = self.check("stage2", text, ["a.md"], rc=1)
        unmarked = [ln for ln in lines if ln.startswith("UNMARKED: ")]
        self.assertEqual(len(unmarked), 1, lines)
        self.assertIn("Bug B", unmarked[0])
        text = S2_OK.replace("FINDINGS: none", "FINDINGS: 1. Bug A (inferred) 2. Bug B")
        self.assert_has(self.check("stage2", text, ["a.md"], rc=1), "UNMARKED: ")

    def test_version_number_is_not_a_split_point(self):
        text = S2_OK.replace("FINDINGS: none", "FINDINGS: Python 3.12 breaks the parser (inferred)")
        self.assert_clean(self.check("stage2", text, ["a.md"], rc=0))

    def test_bullets_split_into_items(self):
        text = S2_OK.replace("FINDINGS: none", "FINDINGS:\n- Bug A (inferred)\n- Bug B\n")
        lines = self.check("stage2", text, ["a.md"], rc=1)
        self.assertTrue(any(ln.startswith("UNMARKED: ") and "Bug B" in ln for ln in lines), lines)

    def test_unmarked_text_is_first_100_characters(self):
        text = S2_OK.replace("FINDINGS: none", "FINDINGS: " + "A" * 150)
        lines = self.check("stage2", text, ["a.md"], rc=1)
        self.assertIn("UNMARKED: " + "A" * 100, lines)

    def test_critical_label_mark_applies_to_items(self):
        text = S2_OK.replace("VERDICT: APPROVE", "VERDICT: REQUEST CHANGES") + (
            "\nCritical issues, both `checked`:\n1. Crash on empty input\n2. Leak on error\n")
        lines = self.check("stage2", text, ["a.md"], rc=1)
        self.assertEqual([ln for ln in lines if ln.startswith("NO-COMMAND: ")],
                         ["NO-COMMAND: Crash on empty input", "NO-COMMAND: Leak on error"])

    def test_label_checked_item_prints_rerun_for_its_own_span(self):
        text = S2_OK.replace("VERDICT: APPROVE", "VERDICT: REQUEST CHANGES") + (
            "\nCritical issues, both `checked`:\n1. Crash on empty input (`python3 -m unittest discover`)\n")
        lines = self.check("stage2", text, ["a.md"], rc=0)
        self.assertIn("RERUN: python3 -m unittest discover", lines)

    def test_critical_items_without_mark_are_unmarked(self):
        text = S2_OK + "\nCritical issues:\n- Crash on empty input\n"
        self.assert_has(self.check("stage2", text, ["a.md"], rc=1), "UNMARKED: ")

    def test_nits_none_and_nits_items(self):
        self.assert_clean(self.check("stage2", S2_OK + "\nNits: NONE\n", ["a.md"], rc=0))
        text = S2_OK + "\nNits:\n- Typo in heading\n"
        self.assert_has(self.check("stage2", text, ["a.md"], rc=1), "UNMARKED: ")

    def test_none_label_line_does_not_join_next_label(self):
        text = S2_OK + ("\nCritical issues (must fix before merge -- INTRODUCED only): NONE\n"
                        "Nits (fix or explain): NONE\n")
        self.assert_clean(self.check("stage2", text, ["a.md"], rc=0))

    def test_none_followed_by_text_on_label_line_means_none(self):
        text = S2_OK + ("\nNits (fix or explain): NONE. The earlier finding is resolved: "
                        "the false sentence is gone.\n")
        self.assert_clean(self.check("stage2", text, ["a.md"], rc=0))

    def test_prose_paragraph_after_blank_line_ends_list(self):
        text = S2_OK + ("\nNits (fix or explain): NONE\n\n"
                        "Supporting evidence, not a substitute, the new fixtures against "
                        "the origin/main guard give exit 1, 2 and 0.\n")
        self.assert_clean(self.check("stage2", text, ["a.md"], rc=0))


class UsageAndPathTest(ReplyCheckTest):
    def test_usage_errors_exit_2(self):
        reply = self.write(IMPL_OK)
        code, lines, _ = self.run_check("implementer", reply)
        self.assertEqual(code, 0, "control run must pass before usage errors are checked")
        bad_bytes = self.write(b"STATUS: DONE\n\xff\xfe\n", "bytes.md")
        dangling = self.dir / "dangling.md"
        os.symlink(self.dir / "missing.md", dangling)
        cases = {
            "no arguments": [sys.executable, str(SCRIPT)],
            "unknown kind": [sys.executable, str(SCRIPT), "--kind", "bogus", str(reply)],
            "stage2 without --file": [sys.executable, str(SCRIPT), "--kind", "stage2", str(reply)],
            "--file for implementer": [sys.executable, str(SCRIPT), "--kind", "implementer",
                                       "--file", "a.md", str(reply)],
            "missing reply file": [sys.executable, str(SCRIPT), "--kind", "implementer",
                                   str(self.dir / "nope.md")],
            "not UTF-8": [sys.executable, str(SCRIPT), "--kind", "implementer", str(bad_bytes)],
            "dangling symlink": [sys.executable, str(SCRIPT), "--kind", "implementer", str(dangling)],
        }
        for name, args in cases.items():
            with self.subTest(case=name):
                proc = subprocess.run(args, capture_output=True, cwd=self.dir, timeout=60)
                self.assertEqual(proc.returncode, 2, proc.stdout)
                self.assertTrue(proc.stderr.strip(), "usage error needs a stderr message")

    def test_file_option_rejected_for_stage1(self):
        code, _, err = self.run_check("stage1", self.write(S1_OK), ["a.md"])
        self.assertEqual(code, 2, err)
        self.assertIn("--file is only valid with --kind stage2", err)

    def test_single_file_with_and_in_name_is_not_flagged(self):
        text = S2_OK.replace("FILE: a.md", "FILE: drag and drop.md")
        self.assert_clean(self.check("stage2", text, ["drag and drop.md"], rc=0))

    def test_file_line_joined_by_and_names_more_than_one_file(self):
        text = S2_OK.replace("FILE: a.md", "FILE: a.md and b.md")
        lines = self.check("stage2", text, ["a.md"], rc=1)
        self.assertIn("INCOMPLETE: FILE line 1 names more than one file: a.md and b.md", lines)

    def test_symlinked_reply_file_is_read(self):
        real = self.write(IMPL_OK, "real.md")
        link = self.dir / "link.md"
        os.symlink(real, link)
        code, lines, _ = self.run_check("implementer", link)
        self.assertEqual(code, 0, lines)
        self.assert_clean(lines)

    def test_file_path_forms(self):
        for name in ["r\u00e9sum\u00e9.md", "my file.md"]:
            with self.subTest(path=name):
                text = S2_OK.replace("FILE: a.md", f"FILE: `{name}`")
                code, lines, _ = self.run_check("stage2", self.write(text), [name])
                self.assertEqual(code, 0, lines)
                self.assert_clean(lines)

    def test_run_from_subfolder_with_relative_reply_path(self):
        sub = self.dir / "sub dir"
        sub.mkdir()
        self.write(IMPL_OK)
        rel = os.path.relpath(self.dir / "reply.md", sub)
        code, lines, _ = self.run_check("implementer", rel, cwd=sub)
        self.assertEqual(code, 0, lines)
        self.assert_clean(lines)


class SampleTableTest(unittest.TestCase):
    def test_sample_reply_table(self):
        # Rows: (name, reply text, wanted exit code), checked as stage2 with one file a.md.
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        d = Path(tmp.name)
        rows = [
            ('file prose', 'FILE: a.md\nQUOTED LINE: x 1\nVERDICT: APPROVE\nFINDINGS: none\nAdversarial scenario tested: t\n\nCritical issues:\n1. Bug A (inferred)\nFILE a.md line 12 is affected: yes\n2. Bug B\n', 1),
            ('missing prose', 'FILE: a.md\nQUOTED LINE: x 1\nVERDICT: APPROVE\nFINDINGS: none\nAdversarial scenario tested: t\n\nCritical issues:\n1. Bug A (inferred)\nMissing tests in test_a.py: two cases\n2. Bug B\n', 1),
            ('verdict prose', 'FILE: a.md\nQUOTED LINE: x 1\nVERDICT: APPROVE\nFINDINGS: none\nAdversarial scenario tested: t\n\nCritical issues:\n1. Bug A (inferred)\nVERDICT for a.md: stays\n2. Bug B\n', 1),
            ('worktree prose', 'FILE: a.md\nQUOTED LINE: x 1\nVERDICT: APPROVE\nFINDINGS: none\nAdversarial scenario tested: t\n\nCritical issues:\n1. Bug A (inferred)\nWorktree /tmp/wt: clean\n2. Bug B\n', 1),
            ('expected output', 'FILE: a.md\nQUOTED LINE: x 1\nVERDICT: APPROVE\nFINDINGS: none\nAdversarial scenario tested: t\n\nCritical issues:\n1. Bug A (inferred)\nExpected output: 0\n2. Bug B\n', 1),
            ('evidence prose', 'FILE: a.md\nQUOTED LINE: x 1\nVERDICT: APPROVE\nFINDINGS: none\nAdversarial scenario tested: t\n\nCritical issues:\n1. Bug A (inferred)\nEvidence: see log\n2. Bug B\n', 1),
            ('no FINDINGS', 'FILE: a.md\nQUOTED LINE: x 1\nVERDICT: APPROVE\nAdversarial scenario tested: t\n', 1),
            ('ends at Nits', 'FILE: a.md\nQUOTED LINE: x 1\nVERDICT: APPROVE\nFINDINGS: none\nAdversarial scenario tested: t\n\nCritical issues:\n1. Bug A (inferred)\nNits:\n1. Nit B\n', 1),
            ('label ends list', 'FILE: a.md\nQUOTED LINE: x 1\nVERDICT: APPROVE\nFINDINGS: none\nAdversarial scenario tested: t\n\nCritical issues:\n1. Bug A (inferred)\nMissing tests: none\n2. Bug B\n', 0),
            ('paren label ends', 'FILE: a.md\nQUOTED LINE: x 1\nVERDICT: APPROVE\nFINDINGS: none\nAdversarial scenario tested: t\n\nCritical issues:\n1. Bug A (inferred)\nShipped-file hygiene (planning tags, attribution): none\n2. Bug B\n', 0),
            ('comma label ends', 'FILE: a.md\nQUOTED LINE: x 1\nVERDICT: APPROVE\nFINDINGS: none\nAdversarial scenario tested: t\n\nCritical issues:\n1. Bug A (inferred)\nTwo-edit check, tests: not run\n2. Bug B\n', 0),
            ('clean', 'FILE: a.md\nQUOTED LINE: x 1\nVERDICT: APPROVE\nFINDINGS: none\nAdversarial scenario tested: t\n', 0),
        ]
        for name, text, want in rows:
            with self.subTest(name=name):
                path = d / "reply.md"
                path.write_bytes(text.encode("utf-8"))
                proc = subprocess.run(
                    [sys.executable, str(SCRIPT), "--kind", "stage2", "--file", "a.md", str(path)],
                    capture_output=True, cwd=d, timeout=60,
                )
                self.assertEqual(proc.returncode, want, proc.stdout.decode("utf-8", "replace"))


if __name__ == "__main__":
    unittest.main()
