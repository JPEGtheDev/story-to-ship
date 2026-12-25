"""Tests for tools/plan_report/plan_report.py.

Each expectation states the wanted behavior of the checks, never the script's current code.
"""

import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PARENT = os.path.dirname(HERE)
sys.path.insert(0, PARENT)

import plan_report as pr  # noqa: E402

SCRIPT = os.path.join(PARENT, "plan_report.py")

def T(*lines):
    return "\n".join(lines) + "\n"


def findings(body):
    return pr.report(body)


def rep(body):
    return [(f.line, f.rule) for f in findings(body)]


def raw(text):
    return [(f.line, f.rule) for f in pr.report(text)]


def run_cli(*args, cwd=None, env=None):
    proc = subprocess.run(
        [sys.executable, "-B", SCRIPT] + list(args),
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=60,
    )
    return (
        proc.returncode,
        proc.stdout.decode("utf-8", "replace"),
        proc.stderr.decode("utf-8", "replace"),
    )


def run_main(*args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        status = pr.main(list(args))
    return status, out.getvalue()


class TempCase(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="plan-report-")
        self.addCleanup(shutil.rmtree, self.dir, True)

    def write(self, name, data, folder=None):
        base = folder or self.dir
        path = os.path.join(base, name)
        if isinstance(data, str):
            data = data.encode("utf-8")
        with open(path, "wb") as handle:
            handle.write(data)
        return path


class PlaceholderTests(unittest.TestCase):
    def test_add_appropriate_error_handling_is_reported(self):
        body = T("Intro.", "- Add appropriate error handling to the parser.")
        self.assertEqual(rep(body), [(2, "placeholder")])

    def test_write_tests_for_the_above_is_reported(self):
        self.assertEqual(rep(T("Write tests for the above.")), [(1, "placeholder")])

    def test_phrase_match_is_case_insensitive(self):
        self.assertEqual(rep(T("ADD APPROPRIATE ERROR HANDLING now")), [(1, "placeholder")])

    def test_similar_wording_is_silent(self):
        self.assertEqual(rep(T("Write tests for the parser.", "Add error handling to the parser.")), [])

    def test_tbd_and_todo_words_are_not_reported_here(self):
        self.assertEqual(rep(T("TBD: pick a parser.", "TODO: fix the parser.")), [])

    def test_phrase_inside_inline_backticks_is_ignored(self):
        self.assertEqual(rep(T("Run `add appropriate error handling` in the docs.")), [])
        self.assertEqual(rep(T("Quote `write tests for the above` only.")), [])

    def test_phrase_outside_backticks_on_same_line_is_reported(self):
        self.assertEqual(rep(T("Add appropriate error handling `now`")), [(1, "placeholder")])

    def test_phrase_inside_backtick_fence_is_ignored(self):
        self.assertEqual(rep(T("```", "Add appropriate error handling", "```")), [])

    def test_phrase_inside_tilde_fence_is_ignored(self):
        self.assertEqual(rep(T("~~~", "Write tests for the above", "~~~")), [])

    def test_fence_may_be_indented(self):
        self.assertEqual(rep(T("   ```", "Add appropriate error handling", "   ```")), [])

    def test_fence_line_itself_is_ignored(self):
        self.assertEqual(rep(T("``` Add appropriate error handling", "```")), [])

    def test_unclosed_fence_hides_rest_of_file(self):
        body = T("```", "Some code.", "Add appropriate error handling.")
        self.assertEqual(rep(body), [])

    def test_longer_fence_is_closed_only_by_same_length(self):
        body = T("````", "```", "Add appropriate error handling", "````", "Write tests for the above")
        self.assertEqual(rep(body), [(5, "placeholder")])

    def test_other_fence_character_does_not_close_fence(self):
        body = T("```", "~~~", "Add appropriate error handling", "```")
        self.assertEqual(rep(body), [])


class ListFenceTests(unittest.TestCase):
    def test_backtick_fence_opened_on_list_line_hides_its_block(self):
        body = T("- ```sh", "  Add appropriate error handling", "  ```", "Write tests for the above.")
        self.assertEqual(rep(body), [(4, "placeholder")])

    def test_tilde_fence_opened_on_numbered_line_hides_its_block(self):
        body = T("1. ~~~", "  Add appropriate error handling", "   ~~~", "Write tests for the above.")
        self.assertEqual(rep(body), [(4, "placeholder")])

    def test_inline_code_on_list_line_opens_no_fence(self):
        body = T("- ```run.sh``` starts it", "Write tests for the above.")
        self.assertEqual(rep(body), [(2, "placeholder")])


class DeferTests(unittest.TestCase):
    def test_dash_dash_vague_defer_is_reported(self):
        self.assertEqual(rep(T("DEFER -- revisit when needed")), [(1, "defer")])

    def test_colon_defer_with_later_is_reported(self):
        self.assertEqual(rep(T("Cache: DEFER, revisit later")), [(1, "defer")])

    def test_single_dash_defer_with_eventually_is_reported(self):
        self.assertEqual(rep(T("DEFER - revisit eventually")), [(1, "defer")])

    def test_other_vague_phrases_and_delimiters_are_reported(self):
        cases = [
            "DEFER * -- revisit as needed",
            "DEFER (revisit when necessary)",
            "DEFER revisit if required",
            "DEFER -- revisit if necessary",
            "DEFER -- revisit when required",
            "DEFER, revisit as needed",
            "DEFER: revisit later",
        ]
        for text in cases:
            with self.subTest(text=text):
                self.assertEqual(rep(T(text)), [(1, "defer")])

    def test_vague_phrase_before_defer_is_reported_when_tail_is_vague(self):
        self.assertEqual(rep(T("Maybe later: DEFER -- revisit")), [(1, "defer")])

    def test_concrete_condition_is_silent(self):
        self.assertEqual(rep(T("DEFER -- revisit when p95 is over 300 ms")), [])

    def test_later_with_once_clause_is_silent(self):
        self.assertEqual(rep(T("DEFER -- revisit later, once a second consumer exists")), [])

    def test_after_clause_without_vague_phrase_is_silent(self):
        self.assertEqual(rep(T("DEFER -- revisit after the v2 release")), [])

    def test_decide_now_line_is_silent(self):
        self.assertEqual(rep(T("DECIDE NOW: we will tune later")), [])

    def test_defer_not_followed_by_delimiter_is_silent(self):
        self.assertEqual(rep(T("report DEFER lines saying later, when needed")), [])

    def test_lower_case_defer_is_silent(self):
        self.assertEqual(rep(T("defer -- revisit when needed")), [])

    def test_digit_in_condition_is_silent(self):
        self.assertEqual(rep(T("DEFER -- revisit in 2 sprints, when needed")), [])

    def test_when_clause_with_words_is_silent(self):
        self.assertEqual(rep(T("DEFER -- revisit when the cache is hot, if needed")), [])

    def test_defer_inside_inline_backticks_is_ignored(self):
        self.assertEqual(rep(T("Use `DEFER -- revisit when needed` as an example.")), [])

    def test_defer_inside_fence_is_ignored(self):
        self.assertEqual(rep(T("```", "DEFER -- revisit when needed", "```")), [])


class UnclearTests(unittest.TestCase):
    def test_marker_and_clear_line_are_reported(self):
        body = T("[UNCLEAR: which store]", "Requirements are clear.")
        found = findings(body)
        self.assertEqual([(f.line, f.rule) for f in found], [(2, "unclear")])
        self.assertRegex(found[0].message if found else "", r"\b1\b")

    def test_each_clear_line_is_reported(self):
        body = T("[UNCLEAR: x]", "", "Nothing is unclear.", "Discovery is not needed.", "Clarification is not needed.")
        self.assertEqual(rep(body), [(3, "unclear"), (4, "unclear"), (5, "unclear")])

    def test_message_names_line_of_first_marker(self):
        body = T("one", "two", "three", "[UNCLEAR: z]", "five", "Requirements are clear.")
        found = [f for f in findings(body) if f.rule == "unclear"]
        self.assertEqual([f.line for f in found], [6])
        self.assertTrue(any(f.message and "4" in f.message for f in found))

    def test_phrase_without_marker_is_silent(self):
        self.assertEqual(rep(T("Requirements are clear.")), [])

    def test_marker_inside_fence_is_silent(self):
        self.assertEqual(rep(T("```", "[UNCLEAR", "```", "Requirements are clear.")), [])

    def test_marker_inside_inline_backticks_is_silent(self):
        self.assertEqual(rep(T("`[UNCLEAR`", "Requirements are clear.")), [])

    def test_case_insensitive_phrase_is_reported(self):
        self.assertEqual(rep(T("[UNCLEAR: x]", "NOTHING IS UNCLEAR.")), [(2, "unclear")])

    def test_phrase_inside_double_quotes_is_silent(self):
        body = T("[UNCLEAR: x]", 'The log says "requirements are clear" twice.')
        self.assertEqual(rep(body), [])

    def test_until_before_phrase_in_same_sentence_is_silent(self):
        body = T("[UNCLEAR: x]", "Do not start until the requirements are clear.")
        self.assertEqual(rep(body), [])

    def test_if_before_phrase_in_same_sentence_is_silent(self):
        body = T("[UNCLEAR: x]", "If the requirements are clear, go ahead.")
        self.assertEqual(rep(body), [])

    def test_not_before_phrase_in_same_sentence_is_silent(self):
        body = T("[UNCLEAR: x]", "This is not a case where requirements are clear.")
        self.assertEqual(rep(body), [])

    def test_earlier_sentence_word_does_not_block_phrase(self):
        body = T("[UNCLEAR: x]", "Ship it before lunch. Requirements are clear.")
        self.assertEqual(rep(body), [(2, "unclear")])

    def test_no_or_zero_mention_of_marker_is_not_an_open_marker(self):
        lines = (
            "No [UNCLEAR:] markers remain.",
            "Zero [UNCLEAR:] markers remain.",
            "No open [UNCLEAR:] markers.",
            "No remaining [UNCLEAR:] markers.",
            "No more [UNCLEAR:] markers remain.",
        )
        for line in lines:
            with self.subTest(line=line):
                self.assertEqual(rep(T(line, "Requirements are clear.")), [])

    def test_real_marker_elsewhere_still_counts_after_no_mention(self):
        body = T("No [UNCLEAR:] markers remain.", "[UNCLEAR: which store]", "Requirements are clear.")
        found = findings(body)
        self.assertEqual([(f.line, f.rule) for f in found], [(3, "unclear")])
        self.assertIn("line 2", found[0].message)

    def test_real_marker_on_same_line_still_counts_after_no_mention(self):
        body = T("No [UNCLEAR:] markers remain, but [UNCLEAR: which store] is open. Requirements are clear.")
        self.assertEqual(rep(body), [(1, "unclear")])


class ParsingTests(unittest.TestCase):
    def test_trailing_cr_is_removed_from_each_line(self):
        self.assertEqual(rep("Plain\r\nAdd appropriate error handling\r\n"), [(2, "placeholder")])

    def test_crlf_entry_header_is_read_like_lf(self):
        self.assertEqual(rep("Todo 4 -\r\nFiles:\r\n  - Create: a.py\r\n"), [(1, "description")])
        self.assertEqual(rep("Todo 6: Parse the header\r\nloop: single\r\n"), [])

    def test_findings_are_sorted_by_line_then_rule(self):
        self.assertEqual(raw("Add appropriate error handling\nDEFER -- revisit later\n"), [(1, "placeholder"), (2, "defer")])
        self.assertEqual(
            rep("Add appropriate error handling; DEFER -- revisit later\n"),
            [(1, "defer"), (1, "placeholder")],
        )

    def test_todo_and_task_headers_need_a_boundary(self):
        self.assertEqual(rep(T("Todos 9", "Todoist 9")), [])
        self.assertEqual(rep(T("Todo 9")), [(1, "description")])
        self.assertEqual(rep(T("## Task 9 .")), [(1, "description")])

    def test_indented_wrapped_todo_line_is_not_a_header(self):
        lines = pr.visible_lines(T("Todo 1: Parse the header", "  Todo 2 for the writer.", "Write a paragraph."))
        self.assertEqual([entry.number for entry in pr.find_entries(lines)], [1])

    def test_indented_bare_todo_or_task_line_is_silent(self):
        for text in ("  Todo 2.", "   Task 3 ."):
            with self.subTest(text=text):
                self.assertEqual(rep(T("Todo 1: Parse the header", text)), [])


class DescriptionTests(unittest.TestCase):
    def test_header_with_only_loop_line_is_reported(self):
        self.assertEqual(rep(T("Todo 4", "loop: three-role")), [(1, "description")])

    def test_header_with_files_depends_and_lane_only_is_reported(self):
        body = T("Todo 4 -", "Files:", "  - Create: src/a.py", "Depends on: Todo 3", "lane: a")
        self.assertEqual(rep(body), [(1, "description")])

    def test_markdown_header_without_title_is_reported(self):
        self.assertEqual(rep(T("## Task 5 .")), [(1, "description")])

    def test_header_with_title_is_silent(self):
        self.assertEqual(rep(T("Todo 6: Parse the header", "loop: single")), [])

    def test_prose_body_is_concrete(self):
        self.assertEqual(rep(T("Todo 7", "Parse the header into fields.")), [])


class MainTests(TempCase):
    def test_finding_lines_and_count_are_printed(self):
        path = self.write("plan.md", T("Intro.", "Add appropriate error handling."))
        status, out = run_main(path)
        self.assertEqual(status, 0)
        self.assertEqual(len([l for l in out.splitlines() if l.startswith("line 2: placeholder: ")]), 1)
        self.assertEqual(out.splitlines()[-1:], ["1 finding(s)"])

    def test_clean_file_exits_zero_with_zero_findings(self):
        path = self.write("plan.md", "Plain prose.\n")
        status, out = run_main(path)
        self.assertEqual(status, 0)
        self.assertEqual(out.splitlines()[-1:], ["0 finding(s)"])

    def test_output_is_ascii_when_file_text_is_not(self):
        path = self.write("plan.md", "Caf\u00e9 plan.\nAdd appropriate error handling \u00e9.\n")
        status, out = run_main(path)
        self.assertEqual(status, 0)
        out.encode("ascii")
        self.assertEqual(out.splitlines()[-1:], ["1 finding(s)"])

    def test_byte_order_mark_is_dropped(self):
        data = b"\xef\xbb\xbf" + T("Todo 4 -", "Files:", "  - Create: a.py").encode("utf-8")
        path = self.write("plan.md", data)
        status, out = run_main(path)
        self.assertEqual(status, 0)
        self.assertEqual(len([l for l in out.splitlines() if l.startswith("line 1: description: ")]), 1)

    def test_no_arguments_exits_two(self):
        status, _, err = run_cli()
        self.assertEqual(status, 2)
        self.assertTrue(err.strip())

    def test_two_plan_files_exit_two(self):
        a = self.write("a.md", "Plain prose.\n")
        b = self.write("b.md", "Plain prose.\n")
        status, _, err = run_cli(a, b)
        self.assertEqual(status, 2)
        self.assertTrue(err.strip())

    def test_missing_file_exits_two(self):
        status, _, err = run_cli(os.path.join(self.dir, "missing.md"))
        self.assertEqual(status, 2)
        self.assertTrue(err.strip())

    def test_directory_exits_two(self):
        folder = os.path.join(self.dir, "dir.md")
        os.mkdir(folder)
        status, _, err = run_cli(folder)
        self.assertEqual(status, 2)
        self.assertTrue(err.strip())

    def test_dangling_symlink_exits_two(self):
        link = os.path.join(self.dir, "link.md")
        os.symlink(os.path.join(self.dir, "missing.md"), link)
        status, _, err = run_cli(link)
        self.assertEqual(status, 2)
        self.assertTrue(err.strip())

    def test_non_utf8_text_exits_two(self):
        path = self.write("plan.md", b"Add appropriate error handling \xff\n")
        status, _, err = run_cli(path)
        self.assertEqual(status, 2)
        self.assertTrue(err.strip())

    def test_non_ascii_text_inside_file_is_allowed(self):
        path = self.write("plan.md", "Caf\u00e9 \u2014 plan.\n")
        status, out, _ = run_cli(path)
        self.assertEqual(status, 0)
        self.assertEqual(out.splitlines()[-1:], ["0 finding(s)"])

    def test_help_says_it_reports_and_does_not_block(self):
        status, out, _ = run_cli("--help")
        self.assertEqual(status, 0)
        self.assertIn("reports and does not block", out)

    def test_non_ascii_path_name_works(self):
        path = self.write("pl\u00e4n-\u00e9.md", "Add appropriate error handling.\n")
        status, out, _ = run_cli(path)
        self.assertEqual(status, 0)
        self.assertEqual(len([l for l in out.splitlines() if l.startswith("line 1: placeholder: ")]), 1)

    def test_path_with_space_works(self):
        path = self.write("my plan.md", "Add appropriate error handling.\n")
        status, out, _ = run_cli(path)
        self.assertEqual(status, 0)
        self.assertEqual(len([l for l in out.splitlines() if l.startswith("line 1: placeholder: ")]), 1)

    def test_symlink_to_plan_is_read(self):
        real = self.write("real.md", "Add appropriate error handling.\n")
        link = os.path.join(self.dir, "link.md")
        os.symlink(real, link)
        status, out, _ = run_cli(link)
        self.assertEqual(status, 0)
        self.assertEqual(len([l for l in out.splitlines() if l.startswith("line 1: placeholder: ")]), 1)

    def test_dash_name_after_double_dash_works(self):
        self.write("-plan.md", "Add appropriate error handling.\n")
        status, out, _ = run_cli("--", "-plan.md", cwd=self.dir)
        self.assertEqual(status, 0)
        self.assertEqual(out.splitlines()[-1:], ["1 finding(s)"])

    def test_relative_path_ignores_cdpath(self):
        here = os.path.join(self.dir, "here")
        there = os.path.join(self.dir, "there")
        os.mkdir(here)
        os.mkdir(there)
        self.write("plan.md", "Add appropriate error handling.\n", folder=here)
        self.write("plan.md", "Plain prose.\n", folder=there)
        env = dict(os.environ, CDPATH=there)
        status, out, _ = run_cli("plan.md", cwd=here, env=env)
        self.assertEqual(status, 0)
        self.assertEqual(len([l for l in out.splitlines() if l.startswith("line 1: placeholder: ")]), 1)
        self.assertEqual(out.splitlines()[-1:], ["1 finding(s)"])

    def test_tmpdir_with_space_holds_the_plan(self):
        base = tempfile.mkdtemp(prefix="plan-report-tmp-")
        self.addCleanup(shutil.rmtree, base, True)
        spaced = os.path.join(base, "tmp dir")
        os.mkdir(spaced)
        path = os.path.join(spaced, "plan.md")
        with open(path, "wb") as handle:
            handle.write("Add appropriate error handling.\n".encode("utf-8"))
        env = dict(os.environ, TMPDIR=spaced)
        status, out, _ = run_cli(path, env=env)
        self.assertEqual(status, 0)
        self.assertEqual(len([l for l in out.splitlines() if l.startswith("line 1: placeholder: ")]), 1)


class FilesNoteTests(unittest.TestCase):
    def test_indented_note_does_not_end_files_list(self):
        body = T("Todo 4 -", "Files:", "  - Modify: a.py", "    (the parser)")
        self.assertEqual(rep(body), [(1, "description")])

    def test_note_does_not_hide_a_later_prose_line(self):
        plain = T("Todo 4 -", "Files:", "  - Modify: a.py", "Parse the header into fields.")
        noted = T("Todo 4 -", "Files:", "  - Modify: a.py", "    (the parser)", "Parse the header into fields.")
        self.assertEqual(rep(plain), [])
        self.assertEqual(rep(noted), rep(plain))


class DoubleBacktickTests(unittest.TestCase):
    def test_double_backtick_span_hides_placeholder(self):
        self.assertEqual(rep(T("Grep for ``add appropriate error handling`` lines.")), [])

    def test_double_backtick_span_hides_defer(self):
        self.assertEqual(rep(T("Example: ``DEFER -- revisit later``.")), [])

    def test_double_backtick_span_hides_unclear_phrase(self):
        self.assertEqual(rep(T("[UNCLEAR: x]", "Please do ``requirements are clear`` early.")), [])

    def test_placeholder_outside_double_backticks_is_reported(self):
        self.assertEqual(rep(T("Add appropriate error handling ``now``")), [(1, "placeholder")])

    def test_defer_code_span_counts_as_one_word(self):
        self.assertEqual(rep(T("DEFER -- revisit later, after `RetryPolicy`")), [])


class FenceCloseTests(unittest.TestCase):
    def test_closing_fence_followed_by_tab_ends_the_fence(self):
        body = T("```", "code", "```\t", "Add appropriate error handling.")
        self.assertEqual(rep(body), [(4, "placeholder")])

    def test_closing_fence_followed_by_spaces_ends_the_fence(self):
        body = T("```", "code", "```   ", "Add appropriate error handling.")
        self.assertEqual(rep(body), [(4, "placeholder")])


class UnclearSentenceTests(unittest.TestCase):
    def test_period_inside_file_name_does_not_end_sentence(self):
        body = T("[UNCLEAR: x]", "Do not start until plan.md says the requirements are clear.")
        self.assertEqual(rep(body), [])

    def test_period_inside_version_does_not_end_sentence(self):
        self.assertEqual(rep(T("[UNCLEAR: x]", "Wait until v2.1 requirements are clear.")), [])

    def test_eg_does_not_end_sentence(self):
        self.assertEqual(rep(T("[UNCLEAR: x]", "Do not proceed, e.g. by saying requirements are clear.")), [])

    def test_ie_does_not_end_sentence(self):
        self.assertEqual(rep(T("[UNCLEAR: x]", "Do not proceed, i.e. when requirements are clear.")), [])

    def test_bare_clear_claim_after_version_is_reported(self):
        body = T("[UNCLEAR: x]", "Plan v2.1 is done. Requirements are clear.")
        self.assertEqual(rep(body), [(2, "unclear")])

    def test_exclamation_ends_sentence(self):
        body = T("[UNCLEAR: x]", "Stop! Requirements are clear.")
        self.assertEqual(rep(body), [(2, "unclear")])

    def test_question_mark_ends_sentence(self):
        body = T("[UNCLEAR: x]", "Stop? Requirements are clear.")
        self.assertEqual(rep(body), [(2, "unclear")])

    def test_phrase_in_curly_double_quotes_is_silent(self):
        self.assertEqual(rep(T("[UNCLEAR: x]", "The log says \u201crequirements are clear\u201d.")), [])

    def test_phrase_in_straight_double_quotes_is_silent(self):
        self.assertEqual(rep(T("[UNCLEAR: x]", 'The log says "requirements are clear".')), [])


if __name__ == "__main__":
    unittest.main()
