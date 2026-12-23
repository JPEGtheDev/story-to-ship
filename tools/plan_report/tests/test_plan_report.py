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

# A complete failure-modes section, appended to most texts so that the
# failure-modes check stays silent and exact finding lists can be compared.
FM_SECTION = (
    "## Failure modes\n"
    "- Signal: a timeout. Response: stop.\n"
    "- Signal: a bad file. Response: exit 2.\n"
    "- Signal: an empty plan. Response: report nothing.\n"
)

STEPS = [
    "- RED: write the failing test",
    "- RED: confirm it fails",
    "- GREEN: minimal code",
    "- GREEN: full suite",
    "- REFACTOR: tidy the code",
    "- COMMIT: the test and the fix",
]


def T(*lines):
    return "\n".join(lines) + "\n"


def findings(body):
    return pr.report(body + FM_SECTION)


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
        body = T(
            "```",
            "Some code.",
            "## Failure modes",
            "- Signal: a. Response: b.",
            "- Signal: c. Response: d.",
            "- Signal: e. Response: f.",
            "Add appropriate error handling.",
        )
        self.assertEqual(raw(body), [(0, "failure-modes")])

    def test_longer_fence_is_closed_only_by_same_length(self):
        body = T("````", "```", "Add appropriate error handling", "````", "Write tests for the above")
        self.assertEqual(rep(body), [(5, "placeholder")])

    def test_other_fence_character_does_not_close_fence(self):
        body = T("```", "Add appropriate error handling", "~~~", "```")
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

    def test_crlf_section_line_ends_with_colon(self):
        text = "Failure modes:\r\n- Signal a. Response b.\r\n- Signal c. Response d.\r\n- Signal e. Response f.\r\n"
        self.assertEqual(raw(text), [])

    def test_findings_are_sorted_by_line_then_rule(self):
        self.assertEqual(raw("Add appropriate error handling\n"), [(0, "failure-modes"), (1, "placeholder")])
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


class TddOrderTests(unittest.TestCase):
    def test_full_correct_order_is_silent(self):
        body = T("Todo 1: Parse the header", "Files:", "  - Create: src/a.py", "  - Test: tests/test_a.py", *STEPS)
        self.assertEqual(rep(body), [])

    def test_step_variants_count_as_steps(self):
        body = T(
            "Todo 1: Parse the header",
            "  - Test: tests/test_a.py",
            "- **Step 1: RED**",
            "2. [ ] RED-confirm: it fails",
            "- Step 3: GREEN minimal code",
            "* GREEN full suite",
            "- **REFACTOR**",
            "- COMMIT",
        )
        self.assertEqual(rep(body), [])

    def test_out_of_order_names_first_bad_step(self):
        body = T(
            "Todo 1: Parse the header",
            "  - Test: tests/test_a.py",
            "- RED: write",
            "- GREEN: minimal code",
            "- RED: confirm",
            "- GREEN: full suite",
            "- REFACTOR",
            "- COMMIT",
        )
        found = [f for f in findings(body) if f.rule == "tdd-order"]
        self.assertEqual([f.line for f in found], [1])
        self.assertTrue(any("confirm" in f.message.lower() for f in found))

    def test_early_extra_commit_after_red_confirm_keeps_order(self):
        body = T(
            "Todo 1: Parse the header",
            "  - Test: tests/test_a.py",
            *(STEPS[:2] + ["- COMMIT: the failing test"] + STEPS[2:]),
        )
        self.assertEqual([f for f in findings(body) if f.rule == "tdd-order"], [])

    def test_extra_commit_after_green_full_suite_keeps_order(self):
        body = T(
            "Todo 1: Parse the header",
            "  - Test: tests/test_a.py",
            *(STEPS[:4] + ["- COMMIT"] + STEPS[4:]),
        )
        self.assertEqual([f for f in findings(body) if f.rule == "tdd-order"], [])

    def test_extra_refactor_between_green_lines_keeps_order(self):
        body = T(
            "Todo 1: Parse the header",
            "  - Test: tests/test_a.py",
            *(STEPS[:3] + ["- REFACTOR: tidy early"] + STEPS[3:]),
        )
        self.assertEqual([f for f in findings(body) if f.rule == "tdd-order"], [])

    def test_truly_out_of_order_commit_before_refactor_is_named(self):
        body = T(
            "Todo 1: Parse the header",
            "  - Test: tests/test_a.py",
            *(STEPS[:4] + [STEPS[5], STEPS[4]]),
        )
        found = [f for f in findings(body) if f.rule == "tdd-order"]
        self.assertEqual([f.line for f in found], [1])
        self.assertTrue(found[0].message.endswith("at REFACTOR"))

    def test_missing_refactor_is_named(self):
        steps = [s for s in STEPS if "REFACTOR" not in s]
        body = T("Todo 1: Parse the header", "  - Test: tests/test_a.py", *steps)
        found = [f for f in findings(body) if f.rule == "tdd-order"]
        self.assertEqual([f.line for f in found], [1])
        self.assertTrue(any("REFACTOR" in f.message for f in found))

    def test_missing_commit_is_named(self):
        steps = [s for s in STEPS if "COMMIT" not in s]
        body = T("Todo 1: Parse the header", "  - Test: tests/test_a.py", *steps)
        found = [f for f in findings(body) if f.rule == "tdd-order"]
        self.assertEqual([f.line for f in found], [1])
        self.assertTrue(any("COMMIT" in f.message for f in found))

    def test_test_label_without_steps_names_red(self):
        body = T("Todo 1: Parse the header", "Files:", "  - Test: tests/test_a.py")
        found = [f for f in findings(body) if f.rule == "tdd-order"]
        self.assertEqual([f.line for f in found], [1])
        self.assertTrue(any("RED" in f.message for f in found))

    def test_inline_files_test_label_is_an_implementation_todo(self):
        body = T("Todo 1: Parse the header", "Files: Test: tests/test_a.py")
        self.assertEqual(rep(body), [(1, "tdd-order")])

    def test_step_lines_alone_make_an_implementation_todo(self):
        body = T("Todo 2: Parse the header", "- GREEN: minimal code")
        self.assertEqual(rep(body), [(1, "tdd-order")])

    def test_three_role_entry_is_exempt(self):
        body = T("Todo 1: Parse the header", "loop: three-role", "Files:", "  - Test: tests/test_a.py")
        self.assertEqual(rep(body), [])

    def test_config_delete_and_prose_todos_are_silent(self):
        body = T(
            "Todo 3: Delete the old cache",
            "Files:",
            "  - Modify: src/cache.py",
            "Todo 4: Bump the config value",
            "Files:",
            "  - Modify: config.yml",
            "Todo 5: Explain the design",
            "Write a paragraph about the design.",
        )
        self.assertEqual(rep(body), [])

    def test_indented_files_line_is_not_a_files_line(self):
        body = T("Todo 1: Parse the header", "  Files:", "  - Test: tests/test_a.py")
        self.assertEqual(rep(body), [])

    def test_lower_case_red_is_not_a_step(self):
        body = T("Todo 1: Parse the header", "Files:", "  - Test: tests/test_a.py", "- red: write the failing test")
        found = [f for f in findings(body) if f.rule == "tdd-order"]
        self.assertEqual([f.line for f in found], [1])
        # Lower-case red is not a step, so the first missing step is RED itself, not RED confirm.
        self.assertTrue(any(f.message.endswith("at RED") for f in found))

    def test_each_wrong_entry_is_reported_once_at_its_header(self):
        body = T(
            "Todo 1: A",
            "Files:",
            "  - Test: t.py",
            "Todo 4: B",
            "Files:",
            "  - Test: u.py",
        )
        self.assertEqual(rep(body), [(1, "tdd-order"), (4, "tdd-order")])

    def test_entry_ends_at_same_level_heading(self):
        body = T(
            "## Todo 1: Parse the header",
            "Files:",
            "  - Test: tests/test_a.py",
            "## Notes",
            *STEPS,
        )
        self.assertEqual(rep(body), [(1, "tdd-order")])

    def test_entry_continues_through_deeper_heading(self):
        body = T(
            "## Todo 1: Parse the header",
            "  - Test: tests/test_a.py",
            "### Detail",
            *STEPS,
        )
        self.assertEqual(rep(body), [])

    def test_plain_header_ends_at_any_heading(self):
        body = T(
            "Todo 1: Parse the header",
            "Files:",
            "  - Test: tests/test_a.py",
            "### Detail",
            *STEPS,
        )
        self.assertEqual(rep(body), [(1, "tdd-order")])

    def test_entry_ends_at_next_entry_header(self):
        body = T(
            "Todo 1: Parse the header",
            "Files:",
            "  - Test: tests/test_a.py",
            "Todo 2: Write the writer",
            *STEPS,
        )
        self.assertEqual(rep(body), [(1, "tdd-order")])


class FailureModesTests(unittest.TestCase):
    def test_missing_section_is_reported_at_line_zero(self):
        self.assertEqual(raw(T("Just prose.")), [(0, "failure-modes")])

    def test_complete_list_section_is_silent(self):
        text = T(
            "## Failure modes",
            "- Signal: a. Response: b.",
            "- Signal: c. Response: d.",
            "- Signal: e. Response: f.",
        )
        self.assertEqual(raw(text), [])

    def test_heading_match_is_case_insensitive(self):
        text = T("## FAILURE MODES", "- Signal a. Response b.", "- Signal c. Response d.", "- Signal e. Response f.")
        self.assertEqual(raw(text), [])

    def test_bold_colon_line_opens_section(self):
        text = T("**Failure modes:**", "- Signal a. Response b.", "- Signal c. Response d.", "- Signal e. Response f.")
        self.assertEqual(raw(text), [])

    def test_plain_words_without_colon_do_not_open_section(self):
        text = T("Failure modes", "- Signal a. Response b.", "- Signal c. Response d.", "- Signal e. Response f.")
        self.assertEqual(raw(text), [(0, "failure-modes")])

    def test_too_few_items_reported_at_section_line(self):
        text = T("## Failure modes", "- Signal a. Response b.", "- Signal c. Response d.")
        self.assertEqual(raw(text), [(1, "failure-modes")])

    def test_incomplete_item_reported_at_its_own_line(self):
        text = T("## Failure modes", "- Signal a. Response b.", "- Signal c.", "- Signal e. Response f.")
        self.assertEqual(raw(text), [(3, "failure-modes")])

    def test_too_few_and_incomplete_both_reported(self):
        text = T("## Failure modes", "- Signal a. Response b.", "- Signal c.")
        self.assertEqual(raw(text), [(1, "failure-modes"), (3, "failure-modes")])

    def test_item_needs_response_word(self):
        text = T("## Failure modes", "- Signal a.", "- Signal c. Response d.", "- Signal e. Response f.", "- Signal g. Response h.")
        self.assertEqual(raw(text), [(2, "failure-modes")])

    def test_item_needs_signal_word(self):
        text = T("## Failure modes", "- Response a.", "- Signal c. Response d.", "- Signal e. Response f.", "- Signal g. Response h.")
        self.assertEqual(raw(text), [(2, "failure-modes")])

    def test_mixed_list_markers_and_case_insensitive_words(self):
        text = T("## Failure modes", "1) SIGNAL a. RESPONSE b.", "* signal c. response d.", "2. Signal e. Response f.")
        self.assertEqual(raw(text), [])

    def test_continuation_lines_belong_to_their_item(self):
        text = T(
            "## Failure modes",
            "- Parser crash",
            "  Signal: exit 2",
            "  Response: stop",
            "- Signal c. Response d.",
            "- Signal e. Response f.",
        )
        self.assertEqual(raw(text), [])

    def test_section_ends_at_same_level_heading(self):
        text = T(
            "## Failure modes",
            "- Signal a. Response b.",
            "- Signal c. Response d.",
            "## Other",
            "- Signal e. Response f.",
        )
        self.assertEqual(raw(text), [(1, "failure-modes")])

    def test_section_ends_at_higher_level_heading(self):
        text = T(
            "## Failure modes",
            "- Signal a. Response b.",
            "- Signal c. Response d.",
            "# Top",
            "- Signal e. Response f.",
        )
        self.assertEqual(raw(text), [(1, "failure-modes")])

    def test_deeper_heading_stays_inside_section(self):
        text = T(
            "## Failure modes",
            "- Signal a. Response b.",
            "- Signal c. Response d.",
            "### Mode 1",
            "- Signal e. Response f.",
        )
        self.assertEqual(raw(text), [])

    def test_plain_line_section_ends_at_any_heading(self):
        text = T(
            "Failure modes:",
            "- Signal a. Response b.",
            "- Signal c. Response d.",
            "### Mode 1",
            "- Signal e. Response f.",
        )
        self.assertEqual(raw(text), [(1, "failure-modes")])

    def test_section_ends_at_next_entry_header(self):
        text = T(
            "## Failure modes",
            "- Signal a. Response b.",
            "- Signal c. Response d.",
            "Todo 1: Parse the header",
            "- Signal e. Response f.",
        )
        self.assertEqual(raw(text), [(1, "failure-modes")])

    def test_table_with_signal_and_response_is_silent_when_complete(self):
        text = T(
            "## Failure modes",
            "| Failure | Signal | Response |",
            "|---|---|---|",
            "| a | x | y |",
            "| b | x | y |",
            "| c | x | y |",
        )
        self.assertEqual(raw(text), [])

    def test_table_row_with_blank_response_is_reported(self):
        text = T(
            "## Failure modes",
            "| Failure | Signal | Response |",
            "|---|---|---|",
            "| a | x | y |",
            "| b | x | y |",
            "| c | x |   |",
        )
        self.assertEqual(raw(text), [(6, "failure-modes")])

    def test_table_without_response_header_gives_no_items(self):
        text = T(
            "## Failure modes",
            "| Failure | Signal |",
            "|---|---|",
            "| a | x |",
            "| b | x |",
            "| c | x |",
        )
        self.assertEqual(raw(text), [(1, "failure-modes")])

    def test_one_complete_section_among_several_passes(self):
        text = T(
            "## Failure modes",
            "- Signal a. Response b.",
            "- Signal c. Response d.",
            "## Failure modes",
            "- Signal e. Response f.",
            "- Signal g. Response h.",
            "- Signal i. Response j.",
        )
        self.assertEqual(raw(text), [])

    def test_several_incomplete_sections_report_only_the_first(self):
        text = T(
            "## Failure modes",
            "- Signal a. Response b.",
            "- Signal c. Response d.",
            "## Failure modes",
            "- Signal e. Response f.",
            "- Signal g. Response h.",
        )
        self.assertEqual(raw(text), [(1, "failure-modes")])

    def test_numbered_section_line_takes_indented_items(self):
        text = T(
            "3. **Failure modes:**",
            "   - Signal a. Response b.",
            "   - Signal c. Response d.",
            "   - Signal e. Response f.",
            "4. Next step",
        )
        self.assertEqual(raw(text), [])

    def test_numbered_section_ends_at_next_column_zero_line(self):
        text = T(
            "3. **Failure modes:**",
            "   - Signal a. Response b.",
            "   - Signal c. Response d.",
            "4. Next step",
            "   - Signal e. Response f.",
        )
        self.assertEqual(raw(text), [(1, "failure-modes")])

    def test_numbered_section_incomplete_item_reported_at_its_line(self):
        text = T(
            "3. **Failure modes:**",
            "   - Signal a. Response b.",
            "   - Signal c.",
            "   - Signal e. Response f.",
        )
        self.assertEqual(raw(text), [(3, "failure-modes")])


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
        path = self.write("plan.md", T("Intro.", "Add appropriate error handling.") + FM_SECTION)
        status, out = run_main(path)
        self.assertEqual(status, 0)
        self.assertEqual(len([l for l in out.splitlines() if l.startswith("line 2: placeholder: ")]), 1)
        self.assertEqual(out.splitlines()[-1:], ["1 finding(s)"])

    def test_whole_file_finding_prints_line_zero(self):
        path = self.write("plan.md", "Just prose.\n")
        status, out = run_main(path)
        self.assertEqual(status, 0)
        self.assertEqual(len([l for l in out.splitlines() if l.startswith("line 0: failure-modes: ")]), 1)

    def test_clean_file_exits_zero_with_zero_findings(self):
        path = self.write("plan.md", FM_SECTION)
        status, out = run_main(path)
        self.assertEqual(status, 0)
        self.assertEqual(out.splitlines()[-1:], ["0 finding(s)"])

    def test_output_is_ascii_when_file_text_is_not(self):
        path = self.write("plan.md", "Caf\u00e9 plan.\nAdd appropriate error handling \u00e9.\n" + FM_SECTION)
        status, out = run_main(path)
        self.assertEqual(status, 0)
        out.encode("ascii")
        self.assertEqual(out.splitlines()[-1:], ["1 finding(s)"])

    def test_byte_order_mark_is_dropped(self):
        data = b"\xef\xbb\xbf" + T("Todo 1: Parse the header", "Files:", "  - Test: tests/t.py").encode("utf-8") + FM_SECTION.encode("utf-8")
        path = self.write("plan.md", data)
        status, out = run_main(path)
        self.assertEqual(status, 0)
        self.assertEqual(len([l for l in out.splitlines() if l.startswith("line 1: tdd-order: ")]), 1)

    def test_no_arguments_exits_two(self):
        status, _, err = run_cli()
        self.assertEqual(status, 2)
        self.assertTrue(err.strip())

    def test_two_plan_files_exit_two(self):
        a = self.write("a.md", FM_SECTION)
        b = self.write("b.md", FM_SECTION)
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
        path = self.write("plan.md", "Caf\u00e9 \u2014 plan.\n" + FM_SECTION)
        status, out, _ = run_cli(path)
        self.assertEqual(status, 0)
        self.assertEqual(out.splitlines()[-1:], ["0 finding(s)"])

    def test_help_says_it_reports_and_does_not_block(self):
        status, out, _ = run_cli("--help")
        self.assertEqual(status, 0)
        self.assertIn("reports and does not block", out)

    def test_non_ascii_path_name_works(self):
        path = self.write("pl\u00e4n-\u00e9.md", "Add appropriate error handling.\n" + FM_SECTION)
        status, out, _ = run_cli(path)
        self.assertEqual(status, 0)
        self.assertEqual(len([l for l in out.splitlines() if l.startswith("line 1: placeholder: ")]), 1)

    def test_path_with_space_works(self):
        path = self.write("my plan.md", "Add appropriate error handling.\n" + FM_SECTION)
        status, out, _ = run_cli(path)
        self.assertEqual(status, 0)
        self.assertEqual(len([l for l in out.splitlines() if l.startswith("line 1: placeholder: ")]), 1)

    def test_symlink_to_plan_is_read(self):
        real = self.write("real.md", "Add appropriate error handling.\n" + FM_SECTION)
        link = os.path.join(self.dir, "link.md")
        os.symlink(real, link)
        status, out, _ = run_cli(link)
        self.assertEqual(status, 0)
        self.assertEqual(len([l for l in out.splitlines() if l.startswith("line 1: placeholder: ")]), 1)

    def test_dash_name_after_double_dash_works(self):
        self.write("-plan.md", "Add appropriate error handling.\n" + FM_SECTION)
        status, out, _ = run_cli("--", "-plan.md", cwd=self.dir)
        self.assertEqual(status, 0)
        self.assertEqual(out.splitlines()[-1:], ["1 finding(s)"])

    def test_relative_path_ignores_cdpath(self):
        here = os.path.join(self.dir, "here")
        there = os.path.join(self.dir, "there")
        os.mkdir(here)
        os.mkdir(there)
        self.write("plan.md", "Add appropriate error handling.\n" + FM_SECTION, folder=here)
        self.write("plan.md", FM_SECTION, folder=there)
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
            handle.write(("Add appropriate error handling.\n" + FM_SECTION).encode("utf-8"))
        env = dict(os.environ, TMPDIR=spaced)
        status, out, _ = run_cli(path, env=env)
        self.assertEqual(status, 0)
        self.assertEqual(len([l for l in out.splitlines() if l.startswith("line 1: placeholder: ")]), 1)


class TddSubsequenceTests(unittest.TestCase):
    def test_extra_refactor_before_commit_is_silent(self):
        steps = STEPS[:5] + ["- REFACTOR: second pass"] + STEPS[5:]
        body = T("Todo 1: Parse the header", "  - Test: tests/test_a.py", *steps)
        self.assertEqual(rep(body), [])

    def test_extra_red_line_is_silent(self):
        steps = STEPS[:1] + ["- RED: second test"] + STEPS[1:]
        body = T("Todo 1: Parse the header", "  - Test: tests/test_a.py", *steps)
        self.assertEqual(rep(body), [])

    def test_extra_green_line_is_silent(self):
        steps = STEPS[:3] + ["- GREEN: second fix"] + STEPS[3:]
        body = T("Todo 1: Parse the header", "  - Test: tests/test_a.py", *steps)
        self.assertEqual(rep(body), [])

    def test_every_step_repeated_is_silent(self):
        steps = [s for s in STEPS for _ in (0, 1)]
        body = T("Todo 1: Parse the header", "  - Test: tests/test_a.py", *steps)
        self.assertEqual(rep(body), [])

    def test_missing_commit_after_extra_refactor_is_still_named(self):
        steps = STEPS[:5] + ["- REFACTOR: second pass"]
        body = T("Todo 1: Parse the header", "  - Test: tests/test_a.py", *steps)
        found = [f for f in findings(body) if f.rule == "tdd-order"]
        self.assertEqual([f.line for f in found], [1])
        self.assertTrue(any("COMMIT" in f.message for f in found))

    def test_bold_step_label_with_colon_counts_as_step(self):
        names = ["RED", "RED", "GREEN", "GREEN", "REFACTOR", "COMMIT"]
        steps = ["**Step %d**: %s" % (i, name) for i, name in enumerate(names, 1)]
        body = T("Todo 1: Parse the header", "  - Test: tests/test_a.py", *steps)
        self.assertEqual(rep(body), [])

    def test_early_extra_commit_with_refactor_missing_names_refactor(self):
        steps = STEPS[:2] + [STEPS[5]] + [STEPS[2], STEPS[3], STEPS[5]]
        body = T("Todo 1: Parse the header", "  - Test: tests/test_a.py", *steps)
        found = [f for f in findings(body) if f.rule == "tdd-order"]
        self.assertEqual([f.line for f in found], [1])
        self.assertTrue(found[0].message.endswith("at REFACTOR"))

    def test_early_extra_commit_with_final_commit_missing_names_commit(self):
        steps = STEPS[:2] + [STEPS[5]] + [STEPS[2], STEPS[3], STEPS[4]]
        body = T("Todo 1: Parse the header", "  - Test: tests/test_a.py", *steps)
        found = [f for f in findings(body) if f.rule == "tdd-order"]
        self.assertEqual([f.line for f in found], [1])
        self.assertTrue(found[0].message.endswith("at COMMIT"))

    def test_early_extra_refactor_with_full_suite_missing_names_green_full_suite(self):
        steps = STEPS[:2] + [STEPS[4], STEPS[2], STEPS[4], STEPS[5]]
        body = T("Todo 1: Parse the header", "  - Test: tests/test_a.py", *steps)
        found = [f for f in findings(body) if f.rule == "tdd-order"]
        self.assertEqual([f.line for f in found], [1])
        self.assertTrue(found[0].message.endswith("at GREEN full suite"))

    def test_moved_red_pair_names_first_red(self):
        steps = [STEPS[2], STEPS[3], STEPS[4], STEPS[5], STEPS[0], STEPS[1]]
        body = T("Todo 1: Parse the header", "  - Test: tests/test_a.py", *steps)
        found = [f for f in findings(body) if f.rule == "tdd-order"]
        self.assertEqual([f.line for f in found], [1])
        self.assertTrue(found[0].message.endswith("at RED"))

    def test_moved_green_pair_names_first_green(self):
        steps = [STEPS[0], STEPS[1], STEPS[4], STEPS[5], STEPS[2], STEPS[3]]
        body = T("Todo 1: Parse the header", "  - Test: tests/test_a.py", *steps)
        found = [f for f in findings(body) if f.rule == "tdd-order"]
        self.assertEqual([f.line for f in found], [1])
        self.assertTrue(found[0].message.endswith("at GREEN"))


class FilesNoteTests(unittest.TestCase):
    def test_indented_note_does_not_end_files_list(self):
        body = T(
            "Todo 1: Parse the header",
            "Files:",
            "  - Modify: a.py",
            "    (the parser)",
            "  - Test: tests/test_a.py",
            *STEPS,
        )
        self.assertEqual(rep(body), [])

    def test_note_does_not_hide_later_test_item(self):
        plain = T("Todo 1: Parse the header", "Files:", "  - Modify: a.py", "  - Test: tests/test_a.py")
        noted = T(
            "Todo 1: Parse the header",
            "Files:",
            "  - Modify: a.py",
            "    (the parser)",
            "  - Test: tests/test_a.py",
        )
        self.assertTrue(rep(plain))
        self.assertEqual(rep(noted), rep(plain))

    def test_bold_test_label_counts_as_test_item(self):
        body = T("Todo 1: Parse the header", "Files:", "- **Test:** tests/test_a.py", *STEPS)
        self.assertEqual(rep(body), [])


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


class NestedSectionItemTests(unittest.TestCase):
    def test_sub_bullets_under_three_items_are_not_extra_items(self):
        text = T(
            "3. **Failure modes:**",
            "   - Crash",
            "     - Signal: a",
            "     - Response: b",
            "   - Hang",
            "     - Signal: a",
            "     - Response: b",
            "   - Loss",
            "     - Signal: a",
            "     - Response: b",
        )
        self.assertEqual(raw(text), [])

    def test_sub_bullets_do_not_make_two_items_three(self):
        text = T(
            "## Failure modes",
            "- Crash",
            "  - Signal: a",
            "  - Response: b",
            "- Hang",
            "  - Signal: a",
            "  - Response: b",
        )
        self.assertEqual(raw(text), [(1, "failure-modes")])

    def test_column_zero_items_count_by_top_level_only(self):
        text = T(
            "## Failure modes",
            "- Crash",
            "  - Signal: a. Response: b.",
            "- Hang",
            "  - Signal: c",
            "  - Response: d",
            "- Loss",
            "  - Signal: e",
            "  - Response: f",
        )
        self.assertEqual(raw(text), [])


class TableShapeTests(unittest.TestCase):
    def test_bold_header_cells_name_signal_and_response(self):
        text = T(
            "## Failure modes",
            "| Mode | **Signal** | **Response** |",
            "|---|---|---|",
            "| a | x | y |",
            "| b | x | y |",
            "| c | x | y |",
        )
        self.assertEqual(raw(text), [])

    def test_table_without_leading_pipes_is_silent_when_complete(self):
        text = T(
            "## Failure modes",
            "Mode | Signal | Response",
            "---|---|---",
            "a | x | y",
            "b | x | y",
            "c | x | y",
        )
        self.assertEqual(raw(text), [])

    def test_table_without_leading_pipes_reports_blank_response(self):
        text = T(
            "## Failure modes",
            "Mode | Signal | Response",
            "---|---|---",
            "a | x | y",
            "b | x | y",
            "c | x |   |",
        )
        self.assertEqual(raw(text), [(6, "failure-modes")])

    def test_escaped_pipe_is_cell_text_and_blank_response_is_reported(self):
        text = T(
            "## Failure modes",
            "| Mode | Signal | Response |",
            "|---|---|---|",
            "| a\\|b | x |   |",
            "| b | x | y |",
            "| c | x | y |",
        )
        self.assertEqual(raw(text), [(4, "failure-modes")])

    def test_escaped_pipe_row_with_response_is_silent(self):
        text = T(
            "## Failure modes",
            "| Mode | Signal | Response |",
            "|---|---|---|",
            "| a\\|b | x | y |",
            "| b | x | y |",
            "| c | x | y |",
        )
        self.assertEqual(raw(text), [])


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
