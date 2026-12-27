"""Tests for the check that refuses grader patterns JavaScript reads differently.

The unit tests call find_unportable and grader_findings directly. The self-test
tests build temporary eval trees and drive grader_selftest through its command
line; no test reads or changes the repository eval cases.
"""

from __future__ import annotations

import unittest

from tools.eval_runner.contracts import GraderSpec
from tools.eval_runner.js_patterns import find_unportable, grader_findings
from tools.eval_runner.tests.test_grader_selftest import (
    GOOD_FIXTURE,
    REGEX_DONE_MD,
    TreeTestCase,
    add_grader,
)


def regex_grader_md(pattern):
    """Return a regex grader file text using the given pattern."""
    return REGEX_DONE_MD.replace("pattern: 'done'", f"pattern: '{pattern}'")


def tool_order_md(before, after):
    """Return a tool_order grader file text with both nested input_match patterns."""
    return (
        "---\ntype: tool_order\n"
        f"before:\n  tool: Bash\n  input_match: '{before}'\n"
        f"after:\n  tool: Edit\n  input_match: '{after}'\n"
        "---\n\nBehavior: a Bash call comes before an Edit call.\n"
    )


def spec(grader_type, **config):
    """Build a GraderSpec with the given type and config."""
    return GraderSpec(name="g", grader_type=grader_type, config=config, body="")


class PatternTestCase(unittest.TestCase):
    """Assertions shared by the find_unportable tests."""

    def assert_refused(self, pattern, construct):
        """Assert exactly one finding, naming the construct as written."""
        found = find_unportable(pattern)
        self.assertEqual(len(found), 1, f"{pattern!r} gave {found!r}")
        self.assertIn(construct, found[0])

    def assert_accepted(self, *patterns):
        """Assert that no pattern gives a finding."""
        for pattern in patterns:
            with self.subTest(pattern=pattern):
                self.assertEqual(find_unportable(pattern), [])


class AnchorTests(PatternTestCase):
    """The anchors \\A, \\Z and \\z."""

    def test_start_anchor_is_refused(self):
        self.assert_refused(r"\Adone", r"\A")

    def test_escaped_backslash_before_a_is_accepted(self):
        self.assert_accepted(r"\\A", r"[\\A]")

    def test_three_backslashes_before_a_is_refused(self):
        self.assert_refused(r"\\\A", r"\A")

    def test_letters_after_start_anchor_do_not_hide_it(self):
        self.assert_refused(r"\Ac017f", r"\A")

    def test_upper_end_anchor_is_refused(self):
        self.assert_refused(r"done\Z", r"\Z")

    def test_escaped_backslash_before_upper_z_is_accepted(self):
        self.assert_accepted(r"done\\Z")

    def test_lower_end_anchor_is_refused(self):
        self.assert_refused(r"done\z", r"\z")

    def test_escaped_backslash_before_lower_z_is_accepted(self):
        self.assert_accepted(r"done\\z")


class AtomicGroupTests(PatternTestCase):
    """The atomic group (?>."""

    def test_atomic_group_is_refused(self):
        self.assert_refused(r"(?>ab)c", "(?>")

    def test_escaped_parenthesis_and_other_groups_are_accepted(self):
        self.assert_accepted(r"\(?>", r"(?:a)", r"(?=a)", r"(?!a)", r"(?<=a)", r"(?<!a)")


class PossessiveRepeatTests(PatternTestCase):
    """The possessive repeats."""

    def test_possessive_star_is_refused(self):
        self.assert_refused(r"a*+", "*+")

    def test_escaped_star_and_lazy_star_are_accepted(self):
        self.assert_accepted(r"\*+", r"a*?")

    def test_possessive_plus_is_refused(self):
        self.assert_refused(r"a++", "++")

    def test_escaped_plus_and_lazy_plus_are_accepted(self):
        self.assert_accepted(r"\++", r"a+?")

    def test_possessive_optional_is_refused(self):
        self.assert_refused(r"a?+", "?+")

    def test_escaped_question_mark_and_lazy_optional_are_accepted(self):
        self.assert_accepted(r"\?+", r"a??")

    def test_possessive_exact_count_is_refused(self):
        self.assert_refused(r"a{2}+", "{2}+")

    def test_escaped_brace_and_lazy_count_are_accepted(self):
        self.assert_accepted(r"\{2}+", r"a{2}?")

    def test_possessive_open_count_is_refused(self):
        self.assert_refused(r"a{2,}+", "{2,}+")

    def test_greedy_open_count_is_accepted(self):
        self.assert_accepted(r"a{2,}", r"a{2,}?")

    def test_possessive_range_count_is_refused(self):
        self.assert_refused(r"a{2,3}+", "{2,3}+")

    def test_greedy_range_count_is_accepted(self):
        self.assert_accepted(r"a{2,3}", r"a{2,3}?")

    def test_possessive_upper_count_is_refused(self):
        self.assert_refused(r"a{,3}+", "{,3}+")

    def test_possessive_any_count_is_refused(self):
        self.assert_refused(r"a{,}+", "{,}+")

    def test_braces_that_are_not_a_count_are_accepted(self):
        self.assert_accepted(r"a{b}+")

    def test_repeat_characters_inside_a_class_are_accepted(self):
        # The last two only show that class text is skipped; Node cannot compile them.
        self.assert_accepted(r"[*+]", r"[]*+]", r"[^]*+]")


class FlagGroupTests(PatternTestCase):
    """Unscoped flag groups and scoped flag letters other than i, m and s."""

    def test_unscoped_ignore_case_flag_is_refused(self):
        self.assert_refused(r"(?i)done", "(?i)")

    def test_scoped_ignore_case_flag_is_accepted(self):
        self.assert_accepted(r"(?i:x)", r"(?-i:x)", r"(?i-s:x)")

    def test_unscoped_dot_all_flag_is_refused(self):
        self.assert_refused(r"(?s)a.b", "(?s)")

    def test_scoped_dot_all_flag_is_accepted(self):
        self.assert_accepted(r"(?s:a.b)")

    def test_unscoped_multiline_flag_is_refused(self):
        self.assert_refused(r"(?m)^a", "(?m)")

    def test_scoped_multiline_flag_is_accepted(self):
        self.assert_accepted(r"(?m:^a)")

    def test_scoped_verbose_flag_is_refused(self):
        self.assert_refused(r"(?x:a)", "(?x")


class NamedGroupTests(PatternTestCase):
    """The Python named group (?P<name>."""

    def test_python_named_group_is_refused(self):
        self.assert_refused(r"(?P<name>x)", "(?P<")

    def test_javascript_named_group_and_backreference_are_accepted(self):
        self.assert_accepted(r"(?<name>x)", r"(?=(a*))\1", r"\(?P<name>")


class CommentTests(PatternTestCase):
    """Text inside a (?#...) comment."""

    def test_constructs_inside_a_comment_are_ignored(self):
        # Python only: Node cannot compile a (?#...) comment.
        self.assert_accepted(r"a(?#\A (?i *+ (?P<n>)b")

    def test_construct_after_a_comment_is_refused(self):
        self.assert_refused(r"(?#note)\Ab", r"\A")


class GraderFindingsTests(unittest.TestCase):
    """grader_findings names the field and the construct."""

    def assert_one_finding(self, grader, field_name, construct):
        """Assert one finding naming the field and the construct."""
        found = grader_findings(grader)
        self.assertEqual(len(found), 1, found)
        self.assertIn(field_name, found[0])
        self.assertIn(construct, found[0])

    def test_pattern_field_is_checked(self):
        self.assert_one_finding(spec("regex", pattern=r"\Aa"), "pattern", r"\A")

    def test_input_match_field_is_checked(self):
        grader = spec("tool_used", tool="Bash", input_match="a*+")
        self.assert_one_finding(grader, "input_match", "*+")

    def test_before_input_match_is_checked(self):
        grader = spec(
            "tool_order",
            before={"tool": "Bash", "input_match": "(?i)a"},
            after={"tool": "Edit", "input_match": "b"},
        )
        self.assert_one_finding(grader, "before.input_match", "(?i)")

    def test_after_input_match_is_checked(self):
        grader = spec(
            "tool_order",
            before={"tool": "Bash", "input_match": "a"},
            after={"tool": "Edit", "input_match": "(?P<n>b)"},
        )
        self.assert_one_finding(grader, "after.input_match", "(?P<")

    def test_every_construct_gives_its_own_finding(self):
        found = grader_findings(spec("regex", pattern=r"\Aa*+"))
        self.assertEqual(len(found), 2, found)

    def test_absent_and_non_string_fields_are_ignored(self):
        for grader in (
            spec("llm"),
            spec("regex", pattern=None),
            spec("tool_used", tool="Bash", input_match=3),
            spec("tool_order", before={"tool": "Bash"}, after="x"),
        ):
            with self.subTest(config=grader.config):
                self.assertEqual(grader_findings(grader), [])


class SelfTestPatternTests(TreeTestCase):
    """The self-test refuses unportable grader patterns with exit two."""

    def add_clean(self, case="alpha", name="clean"):
        """Add a portable grader with a passing fixture."""
        return add_grader(self.evals, case, name, REGEX_DONE_MD, GOOD_FIXTURE)

    def run_tree(self, *extra):
        """Run the self-test over the temporary evals tree."""
        return self.run_cli(["--eval-dir", str(self.evals), *extra])

    def assert_reported(self, proc, path, *texts):
        """Assert exit 2 and exactly one stderr line for path that holds every text."""
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        lines = [line for line in proc.stderr.splitlines() if str(path) in line]
        self.assertEqual(len(lines), 1, proc.stderr)
        for text in texts:
            self.assertIn(text, lines[0])

    def test_fixtured_grader_is_refused_once(self):
        path = add_grader(
            self.evals, "alpha", "bad", regex_grader_md(r"done\Z"), GOOD_FIXTURE
        )
        self.assert_reported(self.run_tree(), path, "pattern", r"\Z")

    def test_fixtureless_grader_is_refused(self):
        self.add_clean()
        path = add_grader(self.evals, "beta", "bare", regex_grader_md(r"(?P<w>done)"))
        self.assert_reported(self.run_tree(), path, "pattern", "(?P<")

    def test_nested_tool_order_patterns_give_one_error_each(self):
        self.add_clean()
        path = add_grader(self.evals, "alpha", "order", tool_order_md("a*+", "(?i)b"))
        proc = self.run_tree()
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        lines = [line for line in proc.stderr.splitlines() if str(path) in line]
        self.assertEqual(len(lines), 2, proc.stderr)
        self.assertTrue(any("before.input_match" in x and "*+" in x for x in lines), lines)
        self.assertTrue(any("after.input_match" in x and "(?i)" in x for x in lines), lines)

    def test_clean_tree_exits_zero(self):
        self.add_clean()
        add_grader(self.evals, "alpha", "bare", regex_grader_md(r"(?i:done)"))
        proc = self.run_tree()
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_case_option_checks_only_selected_case_folders(self):
        self.add_clean()
        chosen = add_grader(self.evals, "alpha", "bare", regex_grader_md(r"\Aa"))
        other = add_grader(self.evals, "beta", "bare", regex_grader_md(r"\Aa"))
        proc = self.run_tree("--case", "alpha")
        self.assert_reported(proc, chosen, r"\A")
        self.assertNotIn(str(other), proc.stderr)

    def test_grader_option_checks_the_named_grader(self):
        named = add_grader(
            self.evals, "alpha", "named", regex_grader_md(r"done\Z"), GOOD_FIXTURE
        )
        other = add_grader(self.evals, "alpha", "other", regex_grader_md(r"\Aa"))
        proc = self.run_tree("--grader", str(named))
        self.assert_reported(proc, named, r"\Z")
        self.assertNotIn(str(other), proc.stderr)

    def test_grader_option_ignores_graders_not_named(self):
        clean = self.add_clean()
        add_grader(self.evals, "alpha", "bare", regex_grader_md(r"\Aa"))
        proc = self.run_tree("--grader", str(clean))
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_undecodable_fixtureless_grader_is_one_error(self):
        clean = self.add_clean()
        path = clean.with_name("binary.md")
        path.write_bytes(b"\xff\xfe\x00")
        self.assert_reported(self.run_tree(), path)

    def test_unloadable_fixtureless_grader_is_one_error(self):
        clean = self.add_clean()
        path = clean.with_name("broken.md")
        path.write_text("---\ntype: nonsense\n---\n", encoding="utf-8")
        self.assert_reported(self.run_tree(), path, "nonsense")

    def test_undecodable_fixtured_grader_is_not_reported_twice(self):
        path = self.add_clean()
        path.write_bytes(b"\xff\xfe\x00")
        self.assert_reported(self.run_tree(), path)


if __name__ == "__main__":
    unittest.main()
