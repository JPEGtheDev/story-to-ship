"""Tests for tools/phrase_evidence/phrase_evidence.py.

Expected values come from the rules the tool documents.
Run: python3 -B -m unittest discover -s tools/phrase_evidence -p 'test_*.py'
"""

import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
SCRIPT = os.path.join(HERE, "phrase_evidence.py")

sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(TOOLS, "context_measure"))
import context_measure  # noqa: E402
import phrase_evidence  # noqa: E402

SHARED_PHRASES = ["should work", "that should do it", "i'm confident"]
FENCE_TEXT = "```\nnpm test\n```"


def scan(text):
    return phrase_evidence.scan(text)


def hit(name, line, phrase):
    return f'{name}:{line}: "{phrase}" has no evidence in this message'


class SharedPhraseTests(unittest.TestCase):
    def test_shared_phrases_are_the_first_three_banned_phrases(self):
        self.assertEqual(list(context_measure.BANNED_PHRASES[:3]), SHARED_PHRASES)

    def test_each_shared_phrase_is_reported(self):
        cases = [
            ("should work", "The fix should work."),
            ("that should do it", "Run the suite. That should do it."),
            ("i'm confident", "I'm confident in this change."),
        ]
        for phrase, text in cases:
            with self.subTest(phrase=phrase):
                self.assertEqual(scan(text), [(1, phrase)])

    def test_each_shared_phrase_passes_with_evidence(self):
        cases = [
            "The fix should work.\n\n3 passed",
            "Run the suite. That should do it.\n\nexit 0",
            "I'm confident in this change.\n\nRan 4 tests.",
        ]
        for text in cases:
            with self.subTest(text=text):
                self.assertEqual(scan(text), [])

    def test_message_with_other_words_gives_nothing(self):
        self.assertEqual(scan("The fix is in place.\n\nReviewing the diff next."), [])

    def test_shared_phrase_wrapped_over_two_lines(self):
        for phrase in SHARED_PHRASES:
            with self.subTest(phrase=phrase):
                wrapped = phrase.replace(" ", "\n", 1)
                self.assertEqual(scan("The change " + wrapped + " now."), [(1, phrase)])

    def test_curly_apostrophe_matches(self):
        self.assertEqual(
            scan("I\u2019m confident in this change."), [(1, "i'm confident")]
        )

    def test_case_insensitive(self):
        cases = [("SHOULD WORK.", "should work"), ("That Should Do It.", "that should do it")]
        for text, phrase in cases:
            with self.subTest(text=text):
                self.assertEqual(scan(text), [(1, phrase)])

    def test_word_boundaries_block_partial_matches(self):
        cases = [
            "We unshould work here.",
            "The fix should workers run.",
            "I'm confidential about it.",
        ]
        for text in cases:
            with self.subTest(text=text):
                self.assertEqual(scan(text), [])

    def test_evidence_exempts_each_shared_phrase(self):
        for phrase in SHARED_PHRASES:
            with self.subTest(phrase=phrase):
                text = "Note: " + phrase + ".\n\n2 failures"
                self.assertEqual(scan(text), [])


class DoneWorksReportedTests(unittest.TestCase):
    def test_done_and_works_reported_at_sentence_starts(self):
        cases = [
            ("Done.", [(1, "Done")]),
            ("Done!", [(1, "Done")]),
            ("Done", [(1, "Done")]),
            ("Works.", [(1, "Works")]),
            ("Looks fine.\n\nDone.", [(3, "Done")]),
            ("Compiled.\nDone.", [(2, "Done")]),
            ("Ready?\nWorks.", [(2, "Works")]),
            ("Check:\nDone!", [(2, "Done")]),
            ("## Plan\nDone.", [(2, "Done")]),
            ("- Done.", [(1, "Done")]),
            ("1. Done.", [(1, "Done")]),
            ("* Works.", [(1, "Works")]),
            ("Fixed it. Done.", [(1, "Done")]),
            ("Fixed it. Works.", [(1, "Works")]),
            ("**Done.**", [(1, "Done")]),
            ("**Done**.", [(1, "Done")]),
            ("_Done._", [(1, "Done")]),
            ("done.", [(1, "Done")]),
        ]
        for text, expected in cases:
            with self.subTest(text=text):
                self.assertEqual(scan(text), expected)

    def test_done_then_works_on_one_line_in_order(self):
        self.assertEqual(scan("Done. Works."), [(1, "Done"), (1, "Works")])

    def test_phrase_hits_sorted_by_line(self):
        self.assertEqual(scan("Done.\nshould work."), [(1, "Done"), (2, "should work")])
        self.assertEqual(
            scan("should work. Done."), [(1, "should work"), (1, "Done")]
        )

    def test_line_numbers_count_skipped_lines(self):
        self.assertEqual(scan("ok\n\n`x`\n\nDone."), [(5, "Done")])


class DoneWorksNotReportedTests(unittest.TestCase):
    def test_all_caps_done_not_reported(self):
        for text in ["DONE.", "DONE", "The work is.\n\nDONE!"]:
            with self.subTest(text=text):
                self.assertEqual(scan(text), [])

    def test_continuation_line_is_not_a_sentence_start(self):
        for text in ["The work is\ndone.", "The work is\nDone."]:
            with self.subTest(text=text):
                self.assertEqual(scan(text), [])

    def test_followed_by_colon_or_comma_not_reported(self):
        for text in ["Done: the fix is in.", "Done:", "Done, the fix is in."]:
            with self.subTest(text=text):
                self.assertEqual(scan(text), [])

    def test_not_a_bare_sentence_not_reported(self):
        cases = ["Done with the fix.", "The work is done.", "It works.", "Works: yes."]
        for text in cases:
            with self.subTest(text=text):
                self.assertEqual(scan(text), [])

    def test_heading_and_table_cell_not_reported(self):
        cases = ["## Done", "## Done.", "| Done | ok |\n| --- | --- |"]
        for text in cases:
            with self.subTest(text=text):
                self.assertEqual(scan(text), [])


class MentionTests(unittest.TestCase):
    def test_mentions_are_not_reported(self):
        cases = [
            "```\nshould work\n```",
            "~~~\nDone.\n~~~",
            "Run `should work` next.",
            "`Done.`",
            'Say "should work" twice.',
            "Say \u201cshould work\u201d twice.",
            '"Done." was the ack.',
            "> should work",
            "> Done.",
        ]
        for text in cases:
            with self.subTest(text=text):
                self.assertEqual(scan(text), [])


class EvidenceTests(unittest.TestCase):
    def test_each_evidence_form_exempts_the_message(self):
        forms = [
            "exit 0",
            "Exit Code 3",
            "EXIT STATUS 255",
            "exit -1",
            "`exit 0`",
            "5 passed",
            "1 failed",
            "2 failures",
            "1 test failed",
            "2 tests failed",
            "Ran 5 tests",
            "Ran 1 test",
            "5 tests run",
            "1 test ran",
            "3 tests ran",
            'the log says "3 passed"',
            "> 3 passed",
            "```\nnpm test\n```",
            "~~~\nok\n~~~",
            "  ```\n  ok\n  ```",
            "````\nok\n`````",
            "```\nok",
            "~~~\nok",
        ]
        for form in forms:
            with self.subTest(form=form):
                self.assertEqual(scan("Done.\n\n" + form), [])

    def test_passed_test_count_wording_exempts_the_message(self):
        # Arrange
        forms = ["12 tests passed", "1 test passed", "3 tests passed"]
        for form in forms:
            with self.subTest(form=form):
                # Act
                result = scan("Done.\n\n" + form)
                # Assert
                self.assertEqual(result, [])

    def test_exit_code_colon_wording_exempts_the_message(self):
        # Arrange
        forms = ["Exit code: 0", "exit code: 1", "Exit status: 0", "exit status: 2"]
        for form in forms:
            with self.subTest(form=form):
                # Act
                result = scan("Done.\n\n" + form)
                # Assert
                self.assertEqual(result, [])

    def test_exited_wording_exempts_the_message(self):
        # Arrange
        forms = ["exited 0", "Exited 3", "exited -1"]
        for form in forms:
            with self.subTest(form=form):
                # Act
                result = scan("Done.\n\n" + form)
                # Assert
                self.assertEqual(result, [])

    def test_exited_with_code_wording_exempts_the_message(self):
        # Arrange
        forms = ["exited with code 0", "Exited with status 4", "exited with code: 0"]
        for form in forms:
            with self.subTest(form=form):
                # Act
                result = scan("Done.\n\n" + form)
                # Assert
                self.assertEqual(result, [])

    def test_works_with_evidence_is_not_reported(self):
        # Arrange
        text = "Works.\n\n3 passed"
        # Act
        result = scan(text)
        # Assert
        self.assertEqual(result, [])

    def test_text_that_is_not_evidence_does_not_exempt(self):
        forms = [
            "exit cleanly",
            "exited cleanly",
            "exit",
            "3 passing",
            "passed 3",
            "failed 3",
            "Ran tests",
            "3 tests",
        ]
        for form in forms:
            with self.subTest(form=form):
                self.assertEqual(scan("Done.\n\n" + form), [(1, "Done")])

    def test_empty_fenced_block_is_not_evidence(self):
        forms = [
            "```\n```",
            "~~~\n~~~",
            "```\n   \n```",
            "  ```\n\n  ```",
            "```",
        ]
        for form in forms:
            with self.subTest(form=form):
                self.assertEqual(scan("Done.\n\n" + form), [(1, "Done")])


class CommandLineTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="pe-")
        self.addCleanup(shutil.rmtree, self.dir, True)

    def write(self, name, data, directory=None):
        path = os.path.join(directory or self.dir, name)
        with open(path, "wb") as handle:
            handle.write(data)
        return path

    def run_cli(self, args=(), stdin=b"", cwd=None, script=SCRIPT):
        return subprocess.run(
            [sys.executable, "-B", script, *args],
            input=stdin,
            capture_output=True,
            cwd=cwd,
            check=False,
        )

    @staticmethod
    def lines(proc):
        return proc.stdout.decode("utf-8").splitlines()

    def test_stdin_with_hit_exits_1(self):
        proc = self.run_cli([], b"Done.\n")
        self.assertEqual(proc.returncode, 1, proc.stderr)
        self.assertEqual(self.lines(proc), [hit("<stdin>", 1, "Done")])

    def test_dash_reads_stdin(self):
        proc = self.run_cli(["-"], b"Done.\n")
        self.assertEqual(proc.returncode, 1, proc.stderr)
        self.assertEqual(self.lines(proc), [hit("<stdin>", 1, "Done")])

    def test_clean_stdin_exits_0_with_no_output(self):
        proc = self.run_cli(["-"], b"The fix is in place.\n\n3 passed\n")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout, b"")

    def test_file_with_hit_exits_1(self):
        self.write("msg.md", b"Done.\n")
        proc = self.run_cli(["msg.md"], cwd=self.dir)
        self.assertEqual(proc.returncode, 1, proc.stderr)
        self.assertEqual(self.lines(proc), [hit("msg.md", 1, "Done")])

    def test_clean_file_exits_0(self):
        self.write("msg.md", b"The fix is in place.\n\nReviewing next.\n")
        proc = self.run_cli(["msg.md"], cwd=self.dir)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout, b"")

    def test_each_file_is_its_own_message(self):
        self.write("a.md", b"Done.\n\n3 passed\n")
        self.write("b.md", b"Done.\n")
        proc = self.run_cli(["a.md", "b.md"], cwd=self.dir)
        self.assertEqual(proc.returncode, 1, proc.stderr)
        self.assertEqual(self.lines(proc), [hit("b.md", 1, "Done")])

    def test_missing_file_exits_2(self):
        proc = self.run_cli(["no-such-file.md"], cwd=self.dir)
        self.assertEqual(proc.returncode, 2)
        self.assertTrue(proc.stderr.strip())

    def test_directory_exits_2(self):
        os.mkdir(os.path.join(self.dir, "sub"))
        proc = self.run_cli(["sub"], cwd=self.dir)
        self.assertEqual(proc.returncode, 2)
        self.assertTrue(proc.stderr.strip())

    def test_dangling_symlink_exits_2(self):
        os.symlink("no-such-target.md", os.path.join(self.dir, "dangling.md"))
        proc = self.run_cli(["dangling.md"], cwd=self.dir)
        self.assertEqual(proc.returncode, 2)
        self.assertTrue(proc.stderr.strip())

    def test_exit_2_wins_over_1_and_hits_still_print(self):
        self.write("hit.md", b"Done.\n")
        for args in (["hit.md", "no-such-file.md"], ["no-such-file.md", "hit.md"]):
            with self.subTest(args=args):
                proc = self.run_cli(args, cwd=self.dir)
                self.assertEqual(proc.returncode, 2)
                self.assertEqual(self.lines(proc), [hit("hit.md", 1, "Done")])

    def test_utf8_bom_is_accepted(self):
        self.write("bom.md", b"\xef\xbb\xbfDone.\n")
        proc = self.run_cli(["bom.md"], cwd=self.dir)
        self.assertEqual(proc.returncode, 1, proc.stderr)
        self.assertEqual(self.lines(proc), [hit("bom.md", 1, "Done")])

    def test_invalid_utf8_is_replaced_not_fatal(self):
        self.write("bad.md", b"Done.\n\xff\xfe\n")
        proc = self.run_cli(["bad.md"], cwd=self.dir)
        self.assertEqual(proc.returncode, 1, proc.stderr)
        self.assertNotIn("Traceback", proc.stderr.decode("utf-8", "replace"))
        self.assertEqual(self.lines(proc), [hit("bad.md", 1, "Done")])

    def test_crlf_and_cr_are_normalized(self):
        cases = [
            (b"Done\r\n", 1),
            (b"Done\r", 1),
            (b"```\r\nnpm test\r\n```\r\n\r\nDone.\r\n", 0),
        ]
        for data, expected in cases:
            with self.subTest(data=data):
                self.write("crlf.md", data)
                proc = self.run_cli(["crlf.md"], cwd=self.dir)
                self.assertEqual(proc.returncode, expected, proc.stderr)
                proc = self.run_cli([], data)
                self.assertEqual(proc.returncode, expected, proc.stderr)

    def test_non_ascii_file_name(self):
        name = "caf\u00e9.md"
        self.write(name, b"Done.\n")
        proc = self.run_cli([name], cwd=self.dir)
        self.assertEqual(proc.returncode, 1, proc.stderr)
        self.assertEqual(self.lines(proc), [hit(name, 1, "Done")])

    def test_runs_from_another_folder(self):
        self.write("msg.md", b"Done.\n")
        sub = os.path.join(self.dir, "sub")
        os.mkdir(sub)
        proc = self.run_cli(["../msg.md"], cwd=sub)
        self.assertEqual(proc.returncode, 1, proc.stderr)
        self.assertEqual(self.lines(proc), [hit("../msg.md", 1, "Done")])

    def test_runs_through_symlink_to_script(self):
        link = os.path.join(self.dir, "link-to-script.py")
        os.symlink(SCRIPT, link)
        proc = self.run_cli([], b"Done.\n", script=link)
        self.assertEqual(proc.returncode, 1, proc.stderr)
        self.assertEqual(self.lines(proc), [hit("<stdin>", 1, "Done")])

    def test_temporary_directory_with_space_in_path(self):
        spaced = tempfile.mkdtemp(prefix="pe space ")
        self.addCleanup(shutil.rmtree, spaced, True)
        path = self.write("msg.md", b"Done.\n", directory=spaced)
        proc = self.run_cli([path])
        self.assertEqual(proc.returncode, 1, proc.stderr)
        self.assertEqual(self.lines(proc), [hit(path, 1, "Done")])


class MentionAndSentenceStartGapTests(unittest.TestCase):
    def test_blanked_mentions_do_not_join_into_a_phrase(self):
        cases = [
            "The fix should `not` work.",
            'I should "not" work.',
            "The fix should\n> aside\nwork.",
            "Run `a\nshould work\nb` now.",
        ]
        for text in cases:
            with self.subTest(text=text):
                self.assertEqual(scan(text), [])

    def test_blanked_mention_is_not_a_sentence_start(self):
        cases = [
            "`npm test` works.",
            "- `--force` works.",
            'Now.\n\n"--force" works.',
        ]
        for text in cases:
            with self.subTest(text=text):
                self.assertEqual(scan(text), [])

    def test_setext_heading_and_table_cell_are_not_reported(self):
        cases = [
            "Done\n----",
            "a | b\n--|--\nok. Done. | x",
        ]
        for text in cases:
            with self.subTest(text=text):
                self.assertEqual(scan(text), [])

    def test_trailing_space_before_line_end_is_a_sentence_end(self):
        cases = [
            ("Done ", [(1, "Done")]),
            ("**Done** ", [(1, "Done")]),
            ("Done  \nmore", [(1, "Done")]),
        ]
        for text, expected in cases:
            with self.subTest(text=text):
                self.assertEqual(scan(text), expected)


class SoftWrapAndParagraphTests(unittest.TestCase):
    def test_soft_wrap_continuing_a_bare_word_is_not_reported(self):
        cases = [
            ("The parser is fixed. Works\nwith Python 3.12.", []),
            ("Done\nmore", []),
            ("Done\n\nmore", [(1, "Done")]),
            ("Done\n- item", [(1, "Done")]),
            ("Done  \nmore", [(1, "Done")]),
            ("Done\n## Next", [(1, "Done")]),
            ("Done\n```\n```", [(1, "Done")]),
            ("Done\n> quote", [(1, "Done")]),
            ("Done\n| a | b |\n| - | - |", [(1, "Done")]),
            ("Done\n***", [(1, "Done")]),
        ]
        for text, expected in cases:
            with self.subTest(text=text):
                self.assertEqual(scan(text), expected)

    def test_phrase_does_not_join_across_a_paragraph_break(self):
        self.assertEqual(scan("Here is what I should\n\nWork starts Monday."), [])
        self.assertEqual(scan("The change should\n\nwork now."), [])

    def test_phrase_wrapped_with_spaces_and_tabs_around_newline(self):
        self.assertEqual(
            scan("The change should \t\n \twork now."), [(1, "should work")]
        )

    def test_thematic_break_starts_a_sentence(self):
        self.assertEqual(scan("***\nDone."), [(2, "Done")])


class ScanTimeTests(unittest.TestCase):
    LIMIT_SECONDS = 3.0

    def assertFastScan(self, text, expected):
        started = time.perf_counter()
        result = scan(text)
        elapsed = time.perf_counter() - started
        self.assertLess(elapsed, self.LIMIT_SECONDS)
        self.assertEqual(result, expected)

    def test_repeated_sentence_ends_scan_quickly(self):
        self.assertFastScan("done. " * 4000, [(1, "Done")] * 4000)

    def test_spaces_and_dashes_scan_quickly(self):
        self.assertFastScan("x|\n" + " " * 500 + "-" * 500 + " " * 500 + "x|", [])


class WrappedEvidenceTests(unittest.TestCase):
    def test_evidence_wrapped_over_one_line_break_exempts_the_message(self):
        # Arrange
        forms = [
            "12\ntests passed",
            "12 tests\npassed",
            "12 \t\ntests \t passed",
            "Exit\ncode: 0",
            "Exit code:\n0",
            "Exit code:\n\t0",
            "exited\n0",
            "exited\nwith code 0",
            "exited with\ncode 0",
            "exited with code\n0",
            "exit\n0",
            "Ran\n5 tests",
            "Ran 5\ntests",
        ]
        for form in forms:
            with self.subTest(form=form):
                # Act
                result = scan("Done.\n\n" + form)
                # Assert
                self.assertEqual(result, [])

    def test_evidence_split_by_a_blank_line_is_not_evidence(self):
        # Arrange
        forms = [
            "12 tests\n\npassed",
            "12\n\ntests passed",
            "Exit code:\n\n0",
            "exited\n\n0",
            "exited with\n\ncode 0",
            "Ran 5\n\ntests",
        ]
        for form in forms:
            with self.subTest(form=form):
                # Act
                result = scan("Done.\n\n" + form)
                # Assert
                self.assertEqual(result, [(1, "Done")])


class ListTableSetextBoundaryTests(unittest.TestCase):
    def test_list_table_and_setext_boundaries(self):
        cases = [
            ("- press ` to open\n- It should work\n- then ` again", [(2, "should work")]),
            ("a | b\n--|--\n` | x\ny | should work\nz | ` ", [(4, "should work")]),
            ("- Done.\n---", [(1, "Done")]),
            ("Title\n---\nDone.", [(3, "Done")]),
            ("Done\n----", []),
            ("Run `a\nshould work\nb` now.", []),
        ]
        for text, expected in cases:
            with self.subTest(text=text):
                self.assertEqual(scan(text), expected)


if __name__ == "__main__":
    unittest.main()
