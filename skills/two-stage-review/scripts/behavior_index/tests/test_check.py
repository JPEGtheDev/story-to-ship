"""Tests for behavior_index check.py: the assignment checker.

Every test calls the seam check_assignment(manifest, index_lines, verdicts,
scenario_texts) or runs the CLI on temporary input files. An empty violation
list means the assignment passes. A violation must name the chunk id or the
verdict key it is about.
"""

import importlib.util
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

CHECK_PATH = Path(__file__).resolve().parent.parent / "check.py"
MINIAPP = Path(__file__).resolve().parent / "fixtures" / "miniapp"
PRICING_FEATURE = MINIAPP / "features" / "pricing.feature"


def _load_check():
    """Load check.py by file path, independent of the current directory."""
    spec = importlib.util.spec_from_file_location("check", CHECK_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check = _load_check()

TWO_CHUNKS = {"chunks": [{"id": "001"}, {"id": "002"}]}
ONE_CHUNK = {"chunks": [{"id": "001"}]}
EMPTY = {"chunks": []}

INDEX_001_TWO_LINES = [
    "001 | Given a quantity of 10 | When price_for runs | Then the price is 90"
    " | Effects: store.write last_price | app/pricing.py:7",
    "001 | Given a quantity of 1 | When price_for runs | Then the price is 10"
    " | Effects: none | app/pricing.py:12",
]
INDEX_002_NONE = ["002 | none"]

SCENARIO = (
    "Feature: Pricing\n"
    "  Scenario: Bulk order gets 10 percent off\n"
    "    Given a quantity of 10 at unit price 10\n"
    "    When price_for runs\n"
    "    Then the price is 90\n"
)
SCENARIOS = [SCENARIO]
NEAR_MISS_TITLE = "Bulk order gets 10 percent off"

VERDICTS_OK = [
    '001#1 | covered by "Bulk order gets 10 percent off"',
    "001#2 | raised",
]


def _complete():
    return check.check_assignment(
        TWO_CHUNKS, INDEX_001_TWO_LINES + INDEX_002_NONE, VERDICTS_OK, SCENARIOS
    )


class MissingAndNoneRules(unittest.TestCase):
    def test_chunk_with_no_index_line_is_named(self):
        violations = check.check_assignment(
            TWO_CHUNKS, INDEX_001_TWO_LINES, VERDICTS_OK, SCENARIOS
        )
        self.assertEqual(violations, ["chunk 002: no index line and no none line"])

    def test_none_with_real_line_for_same_chunk_is_named(self):
        index = INDEX_001_TWO_LINES + ["002 | none", INDEX_001_TWO_LINES[0].replace("001", "002", 1)]
        verdicts = VERDICTS_OK + ["002#1 | raised"]
        violations = check.check_assignment(TWO_CHUNKS, index, verdicts, SCENARIOS)
        self.assertEqual(violations, ["chunk 002: both a none line and a real index line"])

    def test_index_line_without_separator_has_a_malformed_location(self):
        violations = check.check_assignment(ONE_CHUNK, ["001"], [], SCENARIOS)
        self.assertEqual(violations, ["001: malformed location", "001#1: no verdict"])

    def test_extra_field_none_line_is_a_malformed_none_line(self):
        violations = check.check_assignment(ONE_CHUNK, ["001 | none | extra"], [], SCENARIOS)
        self.assertEqual(violations, ["001 | none | extra: malformed none line"])

    def test_extra_field_line_mixed_with_none_line_is_named(self):
        violations = check.check_assignment(
            ONE_CHUNK, ["001 | none | extra", "001 | none"], [], SCENARIOS
        )
        self.assertEqual(violations, ["001 | none | extra: malformed none line"])

    def test_none_line_with_comment_text_is_a_malformed_none_line(self):
        manifest = {"chunks": [{"id": "006"}]}
        index = ["006 | none (comment-only changes in HostSession.cs)"]
        violations = check.check_assignment(manifest, index, [], SCENARIOS)
        self.assertEqual(
            violations,
            ["006 | none (comment-only changes in HostSession.cs): malformed none line"],
        )

    def test_none_line_with_nonempty_first_field_is_a_malformed_none_line(self):
        index = ["001 | nonempty handler | When x | Then y | Effects: none | app/a.py:1"]
        violations = check.check_assignment(ONE_CHUNK, index, [], SCENARIOS)
        self.assertEqual(
            violations,
            ["001 | nonempty handler | When x | Then y | Effects: none | app/a.py:1: malformed none line"],
        )

    def test_malformed_none_line_next_to_real_line_is_named(self):
        index = [
            "001 | none (comment)",
            INDEX_001_TWO_LINES[0],
        ]
        violations = check.check_assignment(ONE_CHUNK, index, ["001#1 | raised"], SCENARIOS)
        self.assertEqual(
            violations,
            [
                "chunk 001: both a none line and a real index line",
                "001 | none (comment): malformed none line",
            ],
        )

    def test_capitalised_none_lines_are_real_lines(self):
        index = [
            "001 | None | Given a quantity of 10 | When price_for runs"
            " | Then the price is 90 | app/pricing.py:7",
            "001 | NONE | Given a quantity of 1 | When price_for runs"
            " | Then the price is 10 | app/pricing.py:12",
        ]
        verdicts = ["001#1 | raised", "001#2 | raised"]
        violations = check.check_assignment(ONE_CHUNK, index, verdicts, SCENARIOS)
        self.assertEqual(violations, [])

    def test_two_valid_none_lines_for_one_chunk_count_as_one(self):
        violations = check.check_assignment(ONE_CHUNK, ["001 | none", "001 | none"], [], SCENARIOS)
        self.assertEqual(violations, [])

    def test_none_line_alone_for_chunk_is_accepted(self):
        violations = check.check_assignment(
            ONE_CHUNK, ["001 | none"], [], SCENARIOS
        )
        self.assertEqual(violations, [])

    def test_none_line_with_extra_spaces_is_a_none_line(self):
        violations = check.check_assignment(
            ONE_CHUNK, ["001 |  none"], ["001#1 | raised"], SCENARIOS
        )
        self.assertEqual(violations, ["verdict 001#1: index 1 is outside 1..0"])


class CoveredQuoteRules(unittest.TestCase):
    def test_quote_absent_from_every_scenario_is_named(self):
        verdicts = ['001#1 | covered by "No such scenario title"', "001#2 | raised"]
        violations = check.check_assignment(
            TWO_CHUNKS, INDEX_001_TWO_LINES + INDEX_002_NONE, verdicts, SCENARIOS
        )
        self.assertEqual(violations, ['verdict 001#1: covered title "No such scenario title" is in no scenario'])

    def test_quote_found_in_second_scenario_passes(self):
        other = "Feature: Other\n  Scenario: Shipping is free over 50\n"
        violations = check.check_assignment(
            TWO_CHUNKS,
            INDEX_001_TWO_LINES + INDEX_002_NONE,
            VERDICTS_OK,
            [other, SCENARIO],
        )
        self.assertEqual(violations, [])

    def test_quote_is_matched_case_sensitively(self):
        verdicts = ['001#1 | covered by "bulk order gets 10 percent off"', "001#2 | raised"]
        violations = check.check_assignment(
            TWO_CHUNKS, INDEX_001_TWO_LINES + INDEX_002_NONE, verdicts, SCENARIOS
        )
        self.assertEqual(
            violations,
            ['verdict 001#1: covered title "bulk order gets 10 percent off" is in no scenario'],
        )

    def test_empty_covered_title_is_named(self):
        verdicts = ['001#1 | covered by ""', "001#2 | raised"]
        violations = check.check_assignment(
            TWO_CHUNKS, INDEX_001_TWO_LINES + INDEX_002_NONE, verdicts, SCENARIOS
        )
        self.assertEqual(violations, ["verdict 001#1: covered title is empty and names no scenario"])


class VerdictShapeRules(unittest.TestCase):
    def _check_with_verdicts(self, verdicts):
        return check.check_assignment(
            TWO_CHUNKS, INDEX_001_TWO_LINES + INDEX_002_NONE, verdicts, SCENARIOS
        )

    def test_verdict_that_is_neither_covered_nor_raised_is_named(self):
        violations = self._check_with_verdicts(["001#1 | maybe", "001#2 | raised"])
        self.assertEqual(violations, ["verdict 001#1: neither covered, raised nor near miss: maybe"])

    def test_verdict_line_without_separator_is_named(self):
        violations = self._check_with_verdicts(["001#1 raised", "001#1 | raised", "001#2 | raised"])
        self.assertEqual(violations, ["malformed verdict line (no ' | '): 001#1 raised"])

    def test_verdict_key_not_of_digit_hash_digit_form_is_named(self):
        violations = self._check_with_verdicts(["001-1 | raised", "001#1 | raised", "001#2 | raised"])
        self.assertEqual(violations, ["verdict key 001-1 is not of the form <id>#<k>"])

    def test_duplicate_verdict_key_is_named(self):
        verdicts = ["001#1 | raised", "001#1 | raised", "001#2 | raised"]
        violations = self._check_with_verdicts(verdicts)
        self.assertEqual(violations, ["verdict 001#1: duplicate key"])

    def test_verdict_for_chunk_not_in_manifest_is_named(self):
        violations = self._check_with_verdicts(VERDICTS_OK + ["099#1 | raised"])
        self.assertEqual(violations, ["verdict 099#1: chunk 099 is not in the manifest"])

    def test_verdict_index_beyond_line_count_is_named(self):
        violations = self._check_with_verdicts(
            ['001#1 | covered by "Bulk order gets 10 percent off"', "001#2 | raised", "001#3 | raised"]
        )
        self.assertEqual(violations, ["verdict 001#3: index 3 is outside 1..2"])

    def test_verdict_index_zero_is_named(self):
        violations = self._check_with_verdicts(["001#0 | raised"] + VERDICTS_OK)
        self.assertEqual(violations, ["verdict 001#0: index 0 is outside 1..2"])

    def test_verdict_on_none_chunk_is_named(self):
        verdicts = VERDICTS_OK + ["002#1 | raised"]
        violations = self._check_with_verdicts(verdicts)
        self.assertEqual(violations, ["verdict 002#1: index 1 is outside 1..0"])

    def test_duplicate_key_second_occurrence_gives_one_violation(self):
        verdicts = ["001#1 | raised", '001#1 | covered by "nowhere"', "001#2 | raised"]
        violations = self._check_with_verdicts(verdicts)
        self.assertEqual(violations, ["verdict 001#1: duplicate key"])

    def test_verdict_on_chunk_with_no_index_lines_is_named(self):
        violations = check.check_assignment(
            ONE_CHUNK, [], ["001#1 | raised"], SCENARIOS
        )
        self.assertEqual(
            violations,
            ["chunk 001: no index line and no none line", "verdict 001#1: index 1 is outside 1..0"],
        )


REMOVED_LINE = "001 | Given a quantity of 10 | When price_for runs | Then the price is 90 | app/old.py:3 (removed)"


class VerdictCompletenessRules(unittest.TestCase):
    def test_chunk_with_verdictless_index_line_is_named(self):
        index = [INDEX_001_TWO_LINES[0]]
        violations = check.check_assignment(ONE_CHUNK, index, [], SCENARIOS)
        self.assertEqual(violations, ["001#1: no verdict"])

    def test_second_real_line_without_verdict_is_named(self):
        verdicts = ['001#1 | covered by "Bulk order gets 10 percent off"']
        violations = check.check_assignment(ONE_CHUNK, INDEX_001_TWO_LINES, verdicts, SCENARIOS)
        self.assertEqual(violations, ["001#2: no verdict"])

    def test_none_like_line_needs_no_verdict(self):
        violations = check.check_assignment(ONE_CHUNK, ["001 | none"], [], SCENARIOS)
        self.assertEqual(violations, [])

    def test_verdict_keys_follow_per_chunk_order_in_interleaved_index(self):
        index = [
            INDEX_001_TWO_LINES[0],
            INDEX_001_TWO_LINES[0].replace("001", "002", 1),
            INDEX_001_TWO_LINES[1],
        ]
        verdicts = ["001#1 | raised", "001#2 | raised"]
        violations = check.check_assignment(TWO_CHUNKS, index, verdicts, SCENARIOS)
        self.assertEqual(violations, ["002#1: no verdict"])

    def test_real_line_for_chunk_not_in_manifest_needs_no_verdict(self):
        index = INDEX_001_TWO_LINES + INDEX_002_NONE + [INDEX_001_TWO_LINES[0].replace("001", "099", 1)]
        violations = check.check_assignment(TWO_CHUNKS, index, VERDICTS_OK, SCENARIOS)
        self.assertEqual(violations, [])

    def test_none_line_with_text_for_chunk_not_in_manifest_is_a_malformed_none_line(self):
        # Arrange
        index = ["001 | none", "099 | none (x)"]
        # Act
        violations = check.check_assignment(ONE_CHUNK, index, [], SCENARIOS)
        # Assert
        self.assertEqual(violations, ["099 | none (x): malformed none line"])

    def test_verdict_for_real_line_of_chunk_not_in_manifest_is_named(self):
        index = INDEX_001_TWO_LINES + INDEX_002_NONE + [INDEX_001_TWO_LINES[0].replace("001", "099", 1)]
        verdicts = VERDICTS_OK + ["099#1 | raised"]
        violations = check.check_assignment(TWO_CHUNKS, index, verdicts, SCENARIOS)
        self.assertEqual(violations, ["verdict 099#1: chunk 099 is not in the manifest"])

    def test_removed_real_line_needs_verdict(self):
        violations = check.check_assignment(ONE_CHUNK, [REMOVED_LINE], [], SCENARIOS)
        self.assertEqual(violations, ["001#1: no verdict"])

    def test_violation_order_is_coverage_then_no_verdict_then_verdict(self):
        index = INDEX_001_TWO_LINES
        verdicts = ["001#1 | maybe"]
        violations = check.check_assignment(TWO_CHUNKS, index, verdicts, SCENARIOS)
        self.assertEqual(
            violations,
            [
                "chunk 002: no index line and no none line",
                "001#2: no verdict",
                "verdict 001#1: neither covered, raised nor near miss: maybe",
            ],
        )


def _real_line(location):
    return f"001 | Given a | When b | Then c | Effects: none | {location}"


class LocationRules(unittest.TestCase):
    def test_valid_locations_pass(self):
        locations = [
            "app/pricing.py:7",
            "README.md:3",
            "my app/a b.py:7",
            "app/old.py:3 (removed)",
            "a.py:1",
        ]
        for location in locations:
            with self.subTest(location=location):
                violations = check.check_assignment(
                    ONE_CHUNK, [_real_line(location)], ["001#1 | raised"], SCENARIOS
                )
                self.assertEqual(violations, [])

    def test_malformed_locations_are_named(self):
        locations = [
            "HostSession.cs:65, 348",
            "a.py:",
            ":7",
            "a.py:07",
            "a.py:0",
            "a.py:-1",
            "a.py:7(removed)",
            "a.py:7 (Removed)",
            "a.py:7  (removed)",
            "/a.py:7",
            "C:\\a.py:7",
            "./a.py:7",
            "a/../b.py:7",
            "a/./b.py:7",
            "a//b.py:7",
            "a/:7",
            "a\\b.py:7",
            "a.py:7:8",
            "README.md :3",
            "a.py: 3",
        ]
        for location in locations:
            with self.subTest(location=location):
                line = _real_line(location)
                violations = check.check_assignment(
                    ONE_CHUNK, [line], ["001#1 | raised"], SCENARIOS
                )
                self.assertEqual(violations, [f"{line}: malformed location"])

    def test_real_line_whose_last_field_is_a_word_is_malformed(self):
        line = "001 | Given"
        self.assertEqual(
            check.check_assignment(ONE_CHUNK, [line], [], SCENARIOS),
            ["001 | Given: malformed location", "001#1: no verdict"],
        )
        self.assertEqual(
            check.check_assignment(ONE_CHUNK, [line], ["001#1 | raised"], SCENARIOS),
            ["001 | Given: malformed location"],
        )

    def test_malformed_location_without_verdict_gives_location_violation_first(self):
        line = _real_line("a.py:07")
        violations = check.check_assignment(ONE_CHUNK, [line], [], SCENARIOS)
        self.assertEqual(
            violations,
            [f"{line}: malformed location", "001#1: no verdict"],
        )

    def test_none_line_is_not_location_checked(self):
        violations = check.check_assignment(ONE_CHUNK, ["001 | none"], [], SCENARIOS)
        self.assertEqual(violations, [])

    def test_malformed_none_line_is_not_location_checked(self):
        violations = check.check_assignment(ONE_CHUNK, ["001 | none (x)"], [], SCENARIOS)
        self.assertEqual(violations, ["001 | none (x): malformed none line"])

    def test_removed_location_with_verdict_passes(self):
        violations = check.check_assignment(
            ONE_CHUNK, [REMOVED_LINE], ["001#1 | raised"], SCENARIOS
        )
        self.assertEqual(violations, [])

    def test_location_listing_two_paths_with_comma_is_named(self):
        # Arrange
        line = _real_line("a.py, b.py:7")
        # Act
        violations = check.check_assignment(ONE_CHUNK, [line], ["001#1 | raised"], SCENARIOS)
        # Assert
        self.assertEqual(violations, [f"{line}: malformed location"])


class PassingAssignments(unittest.TestCase):
    def test_empty_manifest_and_no_lines_passes(self):
        self.assertEqual(check.check_assignment(EMPTY, [], [], []), [])

    def test_complete_assignment_passes(self):
        self.assertEqual(_complete(), [])

    def test_stray_index_line_for_unknown_chunk_passes(self):
        index = INDEX_001_TWO_LINES + INDEX_002_NONE + ["099 | none"]
        self.assertEqual(
            check.check_assignment(TWO_CHUNKS, index, VERDICTS_OK, SCENARIOS), []
        )

    def test_blank_lines_in_index_and_verdicts_are_ignored(self):
        index = ["", INDEX_001_TWO_LINES[0], "   ", INDEX_001_TWO_LINES[1], ""] + INDEX_002_NONE + [""]
        verdicts = ["", VERDICTS_OK[0], "", VERDICTS_OK[1], ""]
        self.assertEqual(
            check.check_assignment(TWO_CHUNKS, index, verdicts, SCENARIOS), []
        )

    def test_miniapp_fixture_passes(self):
        scenario_text = PRICING_FEATURE.read_text(encoding="utf-8")
        index = [
            "001 | Given an order of 10 units at 10 each | When price_for runs"
            " | Then the price is 90 | Effects: store.write last_price | app/pricing.py:7"
        ]
        verdicts = ['001#1 | covered by "Bulk order gets 10 percent off"']
        self.assertEqual(
            check.check_assignment(ONE_CHUNK, index, verdicts, [scenario_text]), []
        )


class CommandLine(unittest.TestCase):
    def _write_inputs(self, tmp, manifest, index_lines, verdicts):
        base = Path(tmp)
        manifest_path = base / "manifest.json"
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        index_path = base / "index.txt"
        index_path.write_text("\n".join(index_lines) + "\n", encoding="utf-8")
        verdict_path = base / "verdicts.txt"
        verdict_path.write_text("\n".join(verdicts) + "\n", encoding="utf-8")
        scenario_dir = base / "scenarios"
        scenario_dir.mkdir()
        (scenario_dir / "pricing.feature").write_text(SCENARIO, encoding="utf-8")
        return manifest_path, index_path, verdict_path, scenario_dir

    def _run(self, *args):
        return subprocess.run(
            ["python3", str(CHECK_PATH), *map(str, args)],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_cli_complete_assignment_exits_zero_with_no_stdout(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = self._write_inputs(
                tmp, TWO_CHUNKS, INDEX_001_TWO_LINES + INDEX_002_NONE, VERDICTS_OK
            )
            result = self._run(*paths)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "")

    def test_cli_violation_exits_one_and_names_each_violation(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = self._write_inputs(
                tmp,
                TWO_CHUNKS,
                INDEX_001_TWO_LINES,
                ['001#1 | covered by "Missing title"', "001#2 | raised"],
            )
            result = self._run(*paths)
        self.assertEqual(result.returncode, 1, result.stderr)
        lines = [line for line in result.stdout.splitlines() if line.strip()]
        self.assertTrue(lines, "each violation must print on its own stdout line")
        self.assertTrue(any("002" in line for line in lines), "chunk 002 is unaccounted for")
        self.assertTrue(any("001#1" in line for line in lines), "quote 001#1 is not in any scenario")

    def test_cli_real_line_without_verdict_exits_one_and_names_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = self._write_inputs(
                tmp,
                TWO_CHUNKS,
                INDEX_001_TWO_LINES + INDEX_002_NONE,
                ['001#1 | covered by "Bulk order gets 10 percent off"'],
            )
            result = self._run(*paths)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("001#2: no verdict", result.stdout.splitlines())

    def test_cli_none_line_with_comment_text_exits_one_and_names_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = self._write_inputs(
                tmp,
                {"chunks": [{"id": "006"}]},
                ["006 | none (comment)"],
                [],
            )
            result = self._run(*paths)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("006 | none (comment): malformed none line", result.stdout.splitlines())

    def test_cli_real_line_with_malformed_location_exits_one_and_names_it(self):
        line = _real_line("HostSession.cs:65, 348")
        with tempfile.TemporaryDirectory() as tmp:
            paths = self._write_inputs(tmp, ONE_CHUNK, [line], ["001#1 | raised"])
            result = self._run(*paths)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn(f"{line}: malformed location", result.stdout.splitlines())

    def test_cli_unreadable_manifest_exits_two_with_stderr_message(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, index_path, verdict_path, scenario_dir = self._write_inputs(
                tmp, TWO_CHUNKS, INDEX_001_TWO_LINES + INDEX_002_NONE, VERDICTS_OK
            )
            missing = Path(tmp) / "no-such-manifest.json"
            result = self._run(missing, index_path, verdict_path, scenario_dir)
        self.assertEqual(result.returncode, 2)
        self.assertTrue(result.stderr.strip(), "stderr must explain the unreadable manifest")
        self.assertEqual(result.stdout, "")

    def _assert_input_error(self, result):
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertTrue(result.stderr.strip(), "stderr must explain the bad input")
        self.assertEqual(result.stdout, "")

    def test_cli_scenario_file_in_subdirectory_is_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = self._write_inputs(
                tmp, TWO_CHUNKS, INDEX_001_TWO_LINES + INDEX_002_NONE, VERDICTS_OK
            )
            scenario_dir = paths[3]
            (scenario_dir / "pricing.feature").unlink()
            nested = scenario_dir / "nested"
            nested.mkdir()
            (nested / "pricing.feature").write_text(SCENARIO, encoding="utf-8")
            result = self._run(*paths)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "")

    def test_cli_wrong_argument_count_exits_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = self._write_inputs(
                tmp, TWO_CHUNKS, INDEX_001_TWO_LINES + INDEX_002_NONE, VERDICTS_OK
            )
            result = self._run(paths[0], paths[1], paths[2])
        self._assert_input_error(result)

    def test_cli_manifest_that_is_a_list_exits_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = self._write_inputs(
                tmp, [{"id": "001"}], INDEX_001_TWO_LINES + INDEX_002_NONE, VERDICTS_OK
            )
            result = self._run(*paths)
        self._assert_input_error(result)

    def test_cli_manifest_with_chunks_string_exits_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = self._write_inputs(
                tmp, {"chunks": "001"}, INDEX_001_TWO_LINES + INDEX_002_NONE, VERDICTS_OK
            )
            result = self._run(*paths)
        self._assert_input_error(result)

    def test_cli_chunk_without_id_exits_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = self._write_inputs(
                tmp,
                {"chunks": [{"name": "001"}]},
                INDEX_001_TWO_LINES + INDEX_002_NONE,
                VERDICTS_OK,
            )
            result = self._run(*paths)
        self._assert_input_error(result)

    def test_cli_invalid_json_manifest_exits_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = self._write_inputs(
                tmp, TWO_CHUNKS, INDEX_001_TWO_LINES + INDEX_002_NONE, VERDICTS_OK
            )
            paths[0].write_text("{not json", encoding="utf-8")
            result = self._run(*paths)
        self._assert_input_error(result)

    def test_cli_scenario_dir_that_is_a_file_exits_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = self._write_inputs(
                tmp, TWO_CHUNKS, INDEX_001_TWO_LINES + INDEX_002_NONE, VERDICTS_OK
            )
            not_a_dir = Path(tmp) / "scenarios-file.txt"
            not_a_dir.write_text(SCENARIO, encoding="utf-8")
            result = self._run(paths[0], paths[1], paths[2], not_a_dir)
        self._assert_input_error(result)

    def test_cli_missing_index_file_exits_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = self._write_inputs(
                tmp, TWO_CHUNKS, INDEX_001_TWO_LINES + INDEX_002_NONE, VERDICTS_OK
            )
            result = self._run(paths[0], Path(tmp) / "no-such-index.txt", paths[2], paths[3])
        self._assert_input_error(result)

    def test_cli_missing_verdict_file_exits_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = self._write_inputs(
                tmp, TWO_CHUNKS, INDEX_001_TWO_LINES + INDEX_002_NONE, VERDICTS_OK
            )
            result = self._run(paths[0], paths[1], Path(tmp) / "no-such-verdicts.txt", paths[3])
        self._assert_input_error(result)

    def test_cli_binary_file_in_scenario_dir_is_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = self._write_inputs(
                tmp, TWO_CHUNKS, INDEX_001_TWO_LINES + INDEX_002_NONE, VERDICTS_OK
            )
            bin_dir = paths[3] / "bin"
            bin_dir.mkdir()
            (bin_dir / "Steps.dll").write_bytes(b"\xff\xfe\x00")
            result = self._run(*paths)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "")

    def test_cli_non_utf8_index_file_exits_two_and_names_the_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = self._write_inputs(
                tmp, TWO_CHUNKS, INDEX_001_TWO_LINES + INDEX_002_NONE, VERDICTS_OK
            )
            paths[1].write_bytes(b"\xff\xfe\x00")
            result = self._run(*paths)
        self._assert_input_error(result)
        self.assertIn("index.txt", result.stderr)

    def test_cli_integer_chunk_id_exits_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = self._write_inputs(
                tmp,
                {"chunks": [{"id": 1}]},
                ["1 | none"],
                [],
            )
            result = self._run(*paths)
        self._assert_input_error(result)

    def test_cli_near_miss_with_bad_part_exits_one_and_quotes_the_verdict(self):
        # Arrange
        verdict_line = f'001#1 | near miss "{NEAR_MISS_TITLE}" | differs on: wording'
        expected_stdout = (
            'verdict 001#1: near miss part "wording" is not one of inputs, trigger, outcome, side effects: '
            f'near miss "{NEAR_MISS_TITLE}" | differs on: wording\n'
        )
        with tempfile.TemporaryDirectory() as tmp:
            paths = self._write_inputs(
                tmp,
                TWO_CHUNKS,
                INDEX_001_TWO_LINES + INDEX_002_NONE,
                [verdict_line, "001#2 | raised"],
            )
            # Act
            result = self._run(*paths)
        # Assert
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(result.stdout, expected_stdout)

    def test_cli_near_miss_with_good_part_exits_zero_with_no_stdout(self):
        # Arrange
        verdict_line = f'001#1 | near miss "{NEAR_MISS_TITLE}" | differs on: side effects'
        with tempfile.TemporaryDirectory() as tmp:
            paths = self._write_inputs(
                tmp,
                TWO_CHUNKS,
                INDEX_001_TWO_LINES + INDEX_002_NONE,
                [verdict_line, "001#2 | raised"],
            )
            # Act
            result = self._run(*paths)
        # Assert
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "")


class NoteLineRules(unittest.TestCase):
    def test_note_lines_are_accounted_without_verdict_keys(self):
        note = "001 | note | lock swapped for a semaphore | app/a.py:3"
        real = INDEX_001_TWO_LINES[0]
        second_real = INDEX_001_TWO_LINES[1]
        out_of_range_one = ["verdict 001#1: index 1 is outside 1..0"]
        cases = [
            ("note alone with no verdicts", ONE_CHUNK, [note], [], []),
            (
                "note beside a none line",
                ONE_CHUNK,
                [note, "001 | none"],
                [],
                ["chunk 001: both a none line and a note line"],
            ),
            ("verdict on a note-only chunk", ONE_CHUNK, [note], ["001#1 | raised"], out_of_range_one),
            ("note beside a real line, index 1", ONE_CHUNK, [note, real], ["001#1 | raised"], []),
            (
                "note beside a real line, index 2",
                ONE_CHUNK,
                [note, real],
                ["001#1 | raised", "001#2 | raised"],
                ["verdict 001#2: index 2 is outside 1..1"],
            ),
            (
                "note between two real lines, index 2",
                ONE_CHUNK,
                [note, real, second_real],
                ["001#1 | raised", "001#2 | raised"],
                [],
            ),
            (
                "note between two real lines, index 3",
                ONE_CHUNK,
                [note, real, second_real],
                ["001#1 | raised", "001#2 | raised", "001#3 | raised"],
                ["verdict 001#3: index 3 is outside 1..2"],
            ),
            (
                "capitalized Note keyword",
                ONE_CHUNK,
                ["001 | Note | text | app/a.py:3"],
                ["001#1 | raised"],
                out_of_range_one,
            ),
            (
                "two spaces before note keyword",
                ONE_CHUNK,
                ["001 |  note | text | app/a.py:3"],
                ["001#1 | raised"],
                out_of_range_one,
            ),
            ("bare note line", ONE_CHUNK, ["001 | note"], ["001#1 | raised"], out_of_range_one),
            (
                "note text holding separators",
                ONE_CHUNK,
                ["001 | note | a | b | c"],
                ["001#1 | raised"],
                out_of_range_one,
            ),
            (
                "Given line whose second field starts with note",
                ONE_CHUNK,
                ["001 | Given a note taken | When x | Then y | Effects: none | app/a.py:3"],
                ["001#1 | raised"],
                [],
            ),
            (
                "stray note for unknown chunk",
                ONE_CHUNK,
                [note, "009 | note | stray | app/z.py:1", real],
                ["001#1 | raised"],
                [],
            ),
        ]
        for label, manifest, index, verdicts, expected in cases:
            with self.subTest(case=label):
                violations = check.check_assignment(manifest, index, verdicts, SCENARIOS)
                self.assertEqual(violations, expected)


class IndexerReplyHeaders(unittest.TestCase):
    def test_headers_and_footer_around_none_line_give_no_violation(self):
        # Arrange
        index = ["Class: Pricing", "Case: Bulk", "001 | none", "Limitations: none", "Folder: prepared", "END"]
        # Act
        violations = check.check_assignment(ONE_CHUNK, index, [], SCENARIOS)
        # Assert
        self.assertEqual(violations, [])

    def test_headers_and_footer_around_one_real_line_with_verdict_give_no_violation(self):
        # Arrange
        index = [
            "Class: Pricing",
            "Case: Bulk",
            INDEX_001_TWO_LINES[0],
            "Limitations: none",
            "Folder: prepared",
            "END",
        ]
        verdicts = ["001#1 | raised"]
        # Act
        violations = check.check_assignment(ONE_CHUNK, index, verdicts, SCENARIOS)
        # Assert
        self.assertEqual(violations, [])


def _check_first_verdict(verdict_text):
    """Check verdict_text as key 001#1, with a valid raised verdict for 001#2."""
    return check.check_assignment(
        TWO_CHUNKS,
        INDEX_001_TWO_LINES + INDEX_002_NONE,
        ["001#1 | " + verdict_text, "001#2 | raised"],
        SCENARIOS,
    )


class NearMissVerdictRules(unittest.TestCase):
    def test_check_assignment_near_miss_part_inputs_passes(self):
        # Arrange
        verdict_text = f'near miss "{NEAR_MISS_TITLE}" | differs on: inputs'
        # Act
        violations = _check_first_verdict(verdict_text)
        # Assert
        self.assertEqual(violations, [])

    def test_check_assignment_near_miss_part_trigger_passes(self):
        # Arrange
        verdict_text = f'near miss "{NEAR_MISS_TITLE}" | differs on: trigger'
        # Act
        violations = _check_first_verdict(verdict_text)
        # Assert
        self.assertEqual(violations, [])

    def test_check_assignment_near_miss_part_outcome_passes(self):
        # Arrange
        verdict_text = f'near miss "{NEAR_MISS_TITLE}" | differs on: outcome'
        # Act
        violations = _check_first_verdict(verdict_text)
        # Assert
        self.assertEqual(violations, [])

    def test_check_assignment_near_miss_part_side_effects_passes(self):
        # Arrange
        verdict_text = f'near miss "{NEAR_MISS_TITLE}" | differs on: side effects'
        # Act
        violations = _check_first_verdict(verdict_text)
        # Assert
        self.assertEqual(violations, [])

    def test_check_assignment_near_miss_title_in_no_scenario_is_named(self):
        # Arrange
        verdict_text = 'near miss "No such scenario title" | differs on: outcome'
        expected = [
            'verdict 001#1: near miss title "No such scenario title" is in no scenario: '
            + verdict_text
        ]
        # Act
        violations = _check_first_verdict(verdict_text)
        # Assert
        self.assertEqual(violations, expected)

    def test_check_assignment_near_miss_part_wording_is_named(self):
        # Arrange
        verdict_text = f'near miss "{NEAR_MISS_TITLE}" | differs on: wording'
        expected = [
            'verdict 001#1: near miss part "wording" is not one of '
            "inputs, trigger, outcome, side effects: " + verdict_text
        ]
        # Act
        violations = _check_first_verdict(verdict_text)
        # Assert
        self.assertEqual(violations, expected)

    def test_check_assignment_near_miss_part_capitalized_is_named(self):
        # Arrange
        verdict_text = f'near miss "{NEAR_MISS_TITLE}" | differs on: Outcome'
        expected = [
            'verdict 001#1: near miss part "Outcome" is not one of '
            "inputs, trigger, outcome, side effects: " + verdict_text
        ]
        # Act
        violations = _check_first_verdict(verdict_text)
        # Assert
        self.assertEqual(violations, expected)

    def test_check_assignment_near_miss_part_missing_is_named(self):
        # Arrange
        verdict_text = f'near miss "{NEAR_MISS_TITLE}" | differs on:'
        expected = ["verdict 001#1: near miss names no part: " + verdict_text]
        # Act
        violations = _check_first_verdict(verdict_text)
        # Assert
        self.assertEqual(violations, expected)

    def test_check_assignment_near_miss_empty_title_is_named(self):
        # Arrange
        verdict_text = 'near miss "" | differs on: outcome'
        expected = [
            "verdict 001#1: near miss title is empty and names no scenario: " + verdict_text
        ]
        # Act
        violations = _check_first_verdict(verdict_text)
        # Assert
        self.assertEqual(violations, expected)

    def test_check_assignment_near_miss_part_with_second_part_is_named(self):
        # Arrange
        verdict_text = f'near miss "{NEAR_MISS_TITLE}" | differs on: outcome, trigger'
        expected = [
            'verdict 001#1: near miss part "outcome, trigger" is not one of '
            "inputs, trigger, outcome, side effects: " + verdict_text
        ]
        # Act
        violations = _check_first_verdict(verdict_text)
        # Assert
        self.assertEqual(violations, expected)

    def test_check_assignment_near_miss_part_with_trailing_word_is_named(self):
        # Arrange
        verdict_text = f'near miss "{NEAR_MISS_TITLE}" | differs on: outcome extra'
        expected = [
            'verdict 001#1: near miss part "outcome extra" is not one of '
            "inputs, trigger, outcome, side effects: " + verdict_text
        ]
        # Act
        violations = _check_first_verdict(verdict_text)
        # Assert
        self.assertEqual(violations, expected)

    def test_check_assignment_near_miss_without_space_after_colon_is_generic(self):
        # Arrange
        verdict_text = f'near miss "{NEAR_MISS_TITLE}" | differs on:outcome'
        expected = [
            "verdict 001#1: neither covered, raised nor near miss: " + verdict_text
        ]
        # Act
        violations = _check_first_verdict(verdict_text)
        # Assert
        self.assertEqual(violations, expected)

    def test_check_assignment_near_miss_part_with_doubled_inner_space_is_named(self):
        # Arrange
        verdict_text = f'near miss "{NEAR_MISS_TITLE}" | differs on: side  effects'
        expected = [
            'verdict 001#1: near miss part "side  effects" is not one of '
            "inputs, trigger, outcome, side effects: " + verdict_text
        ]
        # Act
        violations = _check_first_verdict(verdict_text)
        # Assert
        self.assertEqual(violations, expected)

    def test_check_assignment_near_miss_unquoted_title_is_generic(self):
        # Arrange
        verdict_text = f"near miss {NEAR_MISS_TITLE} | differs on: outcome"
        expected = [
            "verdict 001#1: neither covered, raised nor near miss: " + verdict_text
        ]
        # Act
        violations = _check_first_verdict(verdict_text)
        # Assert
        self.assertEqual(violations, expected)

    def test_check_assignment_near_miss_part_spelling_variants_are_named(self):
        # Arrange
        variants = ["input", "side-effects", "sideeffects"]
        # Act and Assert
        for part in variants:
            with self.subTest(part=part):
                verdict_text = f'near miss "{NEAR_MISS_TITLE}" | differs on: {part}'
                expected = [
                    f'verdict 001#1: near miss part "{part}" is not one of '
                    "inputs, trigger, outcome, side effects: " + verdict_text
                ]
                self.assertEqual(_check_first_verdict(verdict_text), expected)

    def test_check_assignment_near_miss_title_with_double_quote_in_a_scenario_passes(
        self,
    ):
        # Arrange
        scenario = (
            "Feature: Login\n"
            '  Scenario: User types "admin" as name\n'
            "    Given a blank name field\n"
            "    When the user types admin\n"
            "    Then the name is admin\n"
        )
        verdicts = [
            '001#1 | near miss "User types "admin" as name" | differs on: outcome',
            "001#2 | raised",
        ]
        # Act
        violations = check.check_assignment(
            TWO_CHUNKS, INDEX_001_TWO_LINES + INDEX_002_NONE, verdicts, [scenario]
        )
        # Assert
        self.assertEqual(violations, [])

    def test_check_assignment_near_miss_title_with_double_quote_in_no_scenario_is_named(
        self,
    ):
        # Arrange
        verdict_text = 'near miss "Bulk "order"" | differs on: outcome'
        expected = [
            'verdict 001#1: near miss title "Bulk "order"" is in no scenario: '
            + verdict_text
        ]
        # Act
        violations = _check_first_verdict(verdict_text)
        # Assert
        self.assertEqual(violations, expected)

    def test_check_assignment_near_miss_title_substring_of_scenario_passes(self):
        # Arrange
        verdict_text = 'near miss "Bulk order" | differs on: outcome'
        # Act
        violations = _check_first_verdict(verdict_text)
        # Assert
        self.assertEqual(violations, [])

    def test_check_assignment_near_miss_title_with_other_case_is_named(self):
        # Arrange
        verdict_text = 'near miss "bulk order gets 10 percent off" | differs on: outcome'
        expected = [
            'verdict 001#1: near miss title "bulk order gets 10 percent off" is in no scenario: '
            + verdict_text
        ]
        # Act
        violations = _check_first_verdict(verdict_text)
        # Assert
        self.assertEqual(violations, expected)

    def test_check_assignment_near_miss_on_none_only_chunk_is_key_error(self):
        # Arrange
        verdict_line = f'002#1 | near miss "{NEAR_MISS_TITLE}" | differs on: outcome'
        expected = [
            "001#1: no verdict",
            "001#2: no verdict",
            "verdict 002#1: index 1 is outside 1..0",
        ]
        # Act
        violations = check.check_assignment(
            TWO_CHUNKS, INDEX_001_TWO_LINES + INDEX_002_NONE, [verdict_line], SCENARIOS
        )
        # Assert
        self.assertEqual(violations, expected)

    def test_check_assignment_near_miss_on_note_only_chunk_is_key_error(self):
        # Arrange
        note = "001 | note | lock swapped for a semaphore | app/a.py:3"
        verdict_line = f'001#1 | near miss "{NEAR_MISS_TITLE}" | differs on: outcome'
        expected = ["verdict 001#1: index 1 is outside 1..0"]
        # Act
        violations = check.check_assignment(ONE_CHUNK, [note], [verdict_line], SCENARIOS)
        # Assert
        self.assertEqual(violations, expected)

    def test_check_assignment_near_miss_and_raised_same_key_is_duplicate(self):
        # Arrange
        verdicts = [
            f'001#1 | near miss "{NEAR_MISS_TITLE}" | differs on: outcome',
            "001#1 | raised",
            "001#2 | raised",
        ]
        expected = ["verdict 001#1: duplicate key"]
        # Act
        violations = check.check_assignment(
            TWO_CHUNKS, INDEX_001_TWO_LINES + INDEX_002_NONE, verdicts, SCENARIOS
        )
        # Assert
        self.assertEqual(violations, expected)

    def test_check_assignment_near_miss_bad_key_and_bad_part_names_key_first(self):
        # Arrange
        bad_verdict = f'near miss "{NEAR_MISS_TITLE}" | differs on: wording'
        verdicts = [f"099#1 | {bad_verdict}", "001#2 | raised"]
        expected = [
            "001#1: no verdict",
            "verdict 099#1: chunk 099 is not in the manifest",
            'verdict 099#1: near miss part "wording" is not one of '
            "inputs, trigger, outcome, side effects: " + bad_verdict,
        ]
        # Act
        violations = check.check_assignment(
            TWO_CHUNKS, INDEX_001_TWO_LINES + INDEX_002_NONE, verdicts, SCENARIOS
        )
        # Assert
        self.assertEqual(violations, expected)

    def test_check_assignment_near_miss_title_with_separator_is_named(self):
        # Arrange
        verdict_text = 'near miss "Bulk | order" | differs on: outcome'
        expected = [
            'verdict 001#1: near miss title "Bulk | order" is in no scenario: ' + verdict_text
        ]
        # Act
        violations = _check_first_verdict(verdict_text)
        # Assert
        self.assertEqual(violations, expected)


if __name__ == "__main__":
    unittest.main()
