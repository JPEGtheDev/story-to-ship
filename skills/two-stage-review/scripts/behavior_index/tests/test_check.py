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

VERDICTS_OK = [
    '001#1 | covered by "Bulk order gets 10 percent off"',
    "001#2 | raised",
]


def _mentions(violations, token):
    """True when some violation string contains the token."""
    return any(token in violation for violation in violations)


def _complete():
    return check.check_assignment(
        TWO_CHUNKS, INDEX_001_TWO_LINES + INDEX_002_NONE, VERDICTS_OK, SCENARIOS
    )


class MissingAndNoneRules(unittest.TestCase):
    def test_chunk_with_no_index_line_is_named(self):
        violations = check.check_assignment(
            TWO_CHUNKS, INDEX_001_TWO_LINES, VERDICTS_OK, SCENARIOS
        )
        self.assertTrue(violations, "chunk 002 has no index line and no none line")
        self.assertTrue(_mentions(violations, "002"))

    def test_none_with_real_line_for_same_chunk_is_named(self):
        index = INDEX_001_TWO_LINES + ["002 | none", INDEX_001_TWO_LINES[0].replace("001", "002", 1)]
        violations = check.check_assignment(TWO_CHUNKS, index, [], SCENARIOS)
        self.assertTrue(violations, "chunk 002 has both none and a real line")
        self.assertTrue(_mentions(violations, "002"))

    def test_none_line_alone_for_chunk_is_accepted(self):
        violations = check.check_assignment(
            ONE_CHUNK, ["001 | none"], [], SCENARIOS
        )
        self.assertEqual(violations, [])


class CoveredQuoteRules(unittest.TestCase):
    def test_quote_absent_from_every_scenario_is_named(self):
        verdicts = ['001#1 | covered by "No such scenario title"', "001#2 | raised"]
        violations = check.check_assignment(
            TWO_CHUNKS, INDEX_001_TWO_LINES + INDEX_002_NONE, verdicts, SCENARIOS
        )
        self.assertTrue(violations)
        self.assertTrue(_mentions(violations, "001#1"))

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
        self.assertTrue(violations, "quote must match verbatim, not case-folded")
        self.assertTrue(_mentions(violations, "001#1"))


class VerdictShapeRules(unittest.TestCase):
    def _check_with_verdicts(self, verdicts):
        return check.check_assignment(
            TWO_CHUNKS, INDEX_001_TWO_LINES + INDEX_002_NONE, verdicts, SCENARIOS
        )

    def test_verdict_that_is_neither_covered_nor_raised_is_named(self):
        violations = self._check_with_verdicts(["001#1 | maybe", "001#2 | raised"])
        self.assertTrue(violations)
        self.assertTrue(_mentions(violations, "001#1"))

    def test_verdict_line_without_separator_is_named(self):
        violations = self._check_with_verdicts(["001#1 raised", "001#2 | raised"])
        self.assertTrue(violations)
        self.assertTrue(_mentions(violations, "001#1"))

    def test_verdict_key_not_of_digit_hash_digit_form_is_named(self):
        violations = self._check_with_verdicts(["001-1 | raised", "001#2 | raised"])
        self.assertTrue(violations)
        self.assertTrue(_mentions(violations, "001-1"))

    def test_duplicate_verdict_key_is_named(self):
        verdicts = ["001#1 | raised", "001#1 | raised", "001#2 | raised"]
        violations = self._check_with_verdicts(verdicts)
        self.assertTrue(violations)
        self.assertTrue(_mentions(violations, "001#1"))

    def test_verdict_for_chunk_not_in_manifest_is_named(self):
        violations = self._check_with_verdicts(VERDICTS_OK + ["099#1 | raised"])
        self.assertTrue(violations)
        self.assertTrue(_mentions(violations, "099"))

    def test_verdict_index_beyond_line_count_is_named(self):
        violations = self._check_with_verdicts(
            ['001#1 | covered by "Bulk order gets 10 percent off"', "001#2 | raised", "001#3 | raised"]
        )
        self.assertTrue(violations)
        self.assertTrue(_mentions(violations, "001#3"))

    def test_verdict_index_zero_is_named(self):
        violations = self._check_with_verdicts(["001#0 | raised"] + VERDICTS_OK)
        self.assertTrue(violations)
        self.assertTrue(_mentions(violations, "001#0"))

    def test_verdict_on_none_chunk_is_named(self):
        verdicts = VERDICTS_OK + ["002#1 | raised"]
        violations = self._check_with_verdicts(verdicts)
        self.assertTrue(violations)
        self.assertTrue(_mentions(violations, "002#1"))

    def test_verdict_on_chunk_with_no_index_lines_is_named(self):
        violations = check.check_assignment(
            ONE_CHUNK, [], ["001#1 | raised"], SCENARIOS
        )
        self.assertTrue(violations)
        self.assertTrue(_mentions(violations, "001"))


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

    def test_chunk_with_verdictless_index_line_passes(self):
        index = [INDEX_001_TWO_LINES[0]]
        self.assertEqual(check.check_assignment(ONE_CHUNK, index, [], SCENARIOS), [])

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


if __name__ == "__main__":
    unittest.main()
