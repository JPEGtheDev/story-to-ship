"""Tests for behavior_index arms.py: list the branch arms that no test takes.

Every test writes its own lcov files in a temporary folder, runs the seam
(untaken_arms) or the command line, and checks the returned entries or the
exit status and output. Only the standard library is used.
"""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ARMS_PATH = Path(__file__).resolve().parent.parent / "arms.py"
FIXTURE_MINIAPP = Path(__file__).resolve().parent / "fixtures" / "miniapp"
MINIAPP_LCOV = FIXTURE_MINIAPP / "expected" / "feature.lcov"
MINIAPP_ANSWER = FIXTURE_MINIAPP / "answer.json"
LOAD_AND_PRINT_SNIPPET = (
    "import importlib.util, sys\n"
    "spec = importlib.util.spec_from_file_location('arms', sys.argv[1])\n"
    "module = importlib.util.module_from_spec(spec)\n"
    "spec.loader.exec_module(module)\n"
    "print(ascii(module.untaken_arms([sys.argv[2]])))\n"
)
NON_ASCII_NAME = "caf" + chr(0xE9) + "_m" + chr(0xF3) + "dulo/" + chr(0xF1) + ".py"


def _load_arms():
    """Load arms.py by file path, independent of the current directory."""
    spec = importlib.util.spec_from_file_location("arms", ARMS_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


arms = _load_arms()


def _lcov(records):
    """Build lcov text from (source file, [(line, block, arm, taken), ...]) pairs."""
    lines = []
    for source, branches in records:
        lines.append("SF:" + source)
        for line, block, arm, taken in branches:
            lines.append("BRDA:%s,%s,%s,%s" % (line, block, arm, taken))
        lines.append("end_of_record")
    return "\n".join(lines) + "\n"


def _write(folder, name, text):
    path = Path(folder) / name
    path.write_text(text, encoding="utf-8")
    return str(path)


class UntakenArmsTest(unittest.TestCase):
    def test_miniapp_fixture_lists_the_untaken_qty_arm(self):
        answer = json.loads(MINIAPP_ANSWER.read_text(encoding="utf-8"))
        expected = answer["untaken_arm"]
        expected_entry = "%s:%d" % (expected["file"], expected["line"])
        result = arms.untaken_arms([str(MINIAPP_LCOV)])
        self.assertEqual(result, [expected_entry])

    def test_every_arm_taken_once_gives_empty_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            all_taken = _write(
                tmp,
                "all.info",
                _lcov([("a.py", [(3, 0, 0, 1), (3, 0, 1, 1), (7, 0, 0, 2)])]),
            )
            self.assertEqual(arms.untaken_arms([all_taken]), [])
            # Non-vacuous: the same file with one arm at 0 must list that arm.
            one_untaken = _write(
                tmp,
                "one.info",
                _lcov([("a.py", [(3, 0, 0, 1), (3, 0, 1, 0), (7, 0, 0, 2)])]),
            )
            self.assertEqual(arms.untaken_arms([one_untaken]), ["a.py:3"])

    def test_arm_with_taken_zero_is_listed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = _write(tmp, "zero.info", _lcov([("a.py", [(4, 0, 0, 0), (4, 0, 1, 1)])]))
            result = arms.untaken_arms([path])
        self.assertEqual(result, ["a.py:4"])

    def test_arm_with_dash_taken_is_listed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = _write(tmp, "dash.info", _lcov([("a.py", [(5, 0, 0, "-"), (5, 0, 1, 1)])]))
            result = arms.untaken_arms([path])
        self.assertEqual(result, ["a.py:5"])

    def test_arm_taken_only_in_second_file_is_not_listed(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = _write(tmp, "first.info", _lcov([("a.py", [(2, 0, 0, 0)])]))
            second = _write(tmp, "second.info", _lcov([("a.py", [(2, 0, 0, 1)])]))
            result = arms.untaken_arms([first, second])
            # Non-vacuous: the first file alone still lists the arm.
            alone = arms.untaken_arms([first])
        self.assertEqual(result, [])
        self.assertEqual(alone, ["a.py:2"])

    def test_arm_taken_in_no_file_is_listed(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = _write(tmp, "first.info", _lcov([("a.py", [(2, 0, 0, 0)])]))
            second = _write(tmp, "second.info", _lcov([("a.py", [(2, 0, 0, "-")])]))
            result = arms.untaken_arms([first, second])
        self.assertEqual(result, ["a.py:2"])

    def test_arm_taken_in_first_file_and_absent_from_second_is_not_listed(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = _write(tmp, "first.info", _lcov([("a.py", [(6, 0, 0, 3)])]))
            second = _write(tmp, "second.info", _lcov([("a.py", [(9, 0, 0, 0)])]))
            result = arms.untaken_arms([first, second])
        self.assertEqual(result, ["a.py:9"])

    def test_arm_known_only_in_one_file_and_untaken_there_is_listed(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = _write(tmp, "first.info", _lcov([("a.py", [(3, 0, 0, 0)])]))
            second = _write(tmp, "second.info", _lcov([("b.py", [(1, 0, 0, 1)])]))
            result = arms.untaken_arms([first, second])
        self.assertEqual(result, ["a.py:3"])

    def test_both_untaken_arms_of_one_branch_give_one_entry(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = _write(
                tmp,
                "both.info",
                _lcov([("a.py", [(8, 0, 0, 0), (8, 0, 1, "-")])]),
            )
            result = arms.untaken_arms([path])
        self.assertEqual(result, ["a.py:8"])

    def test_entries_sorted_by_file_then_numeric_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = _write(
                tmp,
                "first.info",
                _lcov(
                    [
                        ("b.py", [(2, 0, 0, 0)]),
                        ("a.py", [(10, 0, 0, 0), (9, 0, 0, 0)]),
                    ]
                ),
            )
            result = arms.untaken_arms([first])
        self.assertEqual(result, ["a.py:9", "a.py:10", "b.py:2"])

    def test_file_without_brda_lines_contributes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            no_branches = _write(
                tmp,
                "no_branches.info",
                "SF:c.py\nDA:1,1\nDA:2,0\nend_of_record\n",
            )
            with_branch = _write(tmp, "with_branch.info", _lcov([("a.py", [(4, 0, 0, 0)])]))
            result = arms.untaken_arms([no_branches, with_branch])
        self.assertEqual(result, ["a.py:4"])

    def test_empty_lcov_list_gives_empty_list(self):
        self.assertEqual(arms.untaken_arms([]), [])
        # Non-vacuous: the same call path lists an untaken arm when given a file.
        with tempfile.TemporaryDirectory() as tmp:
            path = _write(tmp, "one.info", _lcov([("a.py", [(1, 0, 0, 0)])]))
            self.assertEqual(arms.untaken_arms([path]), ["a.py:1"])

    def test_same_arm_id_in_two_files_is_two_arms(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = _write(tmp, "first.info", _lcov([("a.py", [(5, 0, 0, 1)])]))
            second = _write(tmp, "second.info", _lcov([("b.py", [(5, 0, 0, 0)])]))
            result = arms.untaken_arms([first, second])
        self.assertEqual(result, ["b.py:5"])

    def test_malformed_brda_lines_are_skipped_and_valid_arm_kept(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = _write(
                tmp,
                "malformed.info",
                "SF:a.py\n"
                "BRDA:4,0\n"
                "BRDA:x,0,0,0\n"
                "BRDA:4,0,0\n"
                "BRDA:8,0,0,0\n"
                "BRDA:8,0,1,1\n"
                "end_of_record\n",
            )
            result = arms.untaken_arms([path])
        self.assertEqual(result, ["a.py:8"])

    def test_brda_before_first_sf_line_is_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = _write(
                tmp,
                "before_sf.info",
                "BRDA:2,0,0,0\nSF:a.py\nBRDA:4,0,0,0\nend_of_record\n",
            )
            result = arms.untaken_arms([path])
        self.assertEqual(result, ["a.py:4"])

    def test_brda_after_end_of_record_without_new_sf_uses_last_sf(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = _write(
                tmp,
                "after_end.info",
                "SF:a.py\nBRDA:1,0,0,1\nend_of_record\nBRDA:3,0,0,0\n",
            )
            result = arms.untaken_arms([path])
        self.assertEqual(result, ["a.py:3"])

    def test_brda_with_extra_fields_uses_the_first_four(self):
        with tempfile.TemporaryDirectory() as tmp:
            untaken = _write(
                tmp,
                "extra_untaken.info",
                "SF:a.py\nBRDA:3,0,0,0,extra\nend_of_record\n",
            )
            taken = _write(
                tmp,
                "extra_taken.info",
                "SF:a.py\nBRDA:3,0,0,1,9,9\nend_of_record\n",
            )
            untaken_result = arms.untaken_arms([untaken])
            taken_result = arms.untaken_arms([taken])
        self.assertEqual(untaken_result, ["a.py:3"])
        self.assertEqual(taken_result, [])

    def test_brda_with_non_numeric_taken_value_is_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = _write(
                tmp,
                "bad_taken.info",
                "SF:a.py\nBRDA:3,0,0,x\nBRDA:4,0,0,0\nend_of_record\n",
            )
            result = arms.untaken_arms([path])
        self.assertEqual(result, ["a.py:4"])

    def test_negative_line_number_is_accepted_as_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = _write(tmp, "neg_line.info", "SF:a.py\nBRDA:-3,0,0,0\nend_of_record\n")
            result = arms.untaken_arms([path])
        self.assertEqual(result, ["a.py:-3"])

    def test_negative_taken_value_counts_as_untaken(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = _write(
                tmp,
                "neg_taken.info",
                "SF:a.py\nBRDA:3,0,0,-1\nBRDA:3,0,1,1\nend_of_record\n",
            )
            result = arms.untaken_arms([path])
        self.assertEqual(result, ["a.py:3"])

    def test_brda_prefix_without_colon_is_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = _write(
                tmp,
                "no_colon.info",
                "SF:a.py\nBRDA1,0,0,0\nBRDA 3,0,0,0\nend_of_record\n",
            )
            result = arms.untaken_arms([path])
        self.assertEqual(result, [])

    def test_same_line_with_different_blocks_is_two_arms(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = _write(
                tmp,
                "blocks.info",
                "SF:a.py\nBRDA:3,0,0,1\nBRDA:3,1,0,0\nend_of_record\n",
            )
            result = arms.untaken_arms([path])
        self.assertEqual(result, ["a.py:3"])

    def test_indented_sf_and_brda_lines_are_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = _write(
                tmp,
                "indented.info",
                "  SF:a.py\n  BRDA:3,0,0,0\n  end_of_record\n",
            )
            result = arms.untaken_arms([path])
        self.assertEqual(result, ["a.py:3"])

    def test_trailing_space_after_dash_taken_value_is_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = _write(
                tmp,
                "trailing.info",
                "SF:a.py\nBRDA:3,0,0,- \nend_of_record\n",
            )
            result = arms.untaken_arms([path])
        self.assertEqual(result, ["a.py:3"])

    def test_crlf_file_gives_the_same_result_as_lf(self):
        body = "SF:a.py\nBRDA:3,0,0,0\nBRDA:4,0,0,1\nend_of_record\n"
        with tempfile.TemporaryDirectory() as tmp:
            lf = _write(tmp, "lf.info", body)
            crlf = _write(tmp, "crlf.info", body.replace("\n", "\r\n"))
            lf_result = arms.untaken_arms([lf])
            crlf_result = arms.untaken_arms([crlf])
        self.assertEqual(lf_result, ["a.py:3"])
        self.assertEqual(crlf_result, lf_result)

    def test_sf_name_keeps_space_after_colon_as_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = _write(tmp, "sf_space.info", "SF: a.py\nBRDA:3,0,0,0\nend_of_record\n")
            result = arms.untaken_arms([path])
        self.assertEqual(result, [" a.py:3"])

    def test_non_ascii_source_name_is_read_as_utf8(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = _write(
                tmp,
                "utf8.info",
                "SF:" + NON_ASCII_NAME + "\nBRDA:3,0,0,0\nend_of_record\n",
            )
            result = arms.untaken_arms([path])
        self.assertEqual(result, [NON_ASCII_NAME + ":3"])

    def test_non_ascii_source_name_is_read_as_utf8_under_ascii_locale(self):
        env = dict(os.environ, LC_ALL="C", PYTHONUTF8="0", PYTHONCOERCECLOCALE="0")
        with tempfile.TemporaryDirectory() as tmp:
            path = _write(
                tmp,
                "utf8_c_locale.info",
                "SF:" + NON_ASCII_NAME + "\nBRDA:3,0,0,0\nend_of_record\n",
            )
            completed = subprocess.run(
                [sys.executable, "-c", LOAD_AND_PRINT_SNIPPET, str(ARMS_PATH), path],
                capture_output=True,
                env=env,
            )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(
            completed.stdout.decode("ascii").strip(),
            ascii([NON_ASCII_NAME + ":3"]),
        )

    def test_sf_prefix_without_colon_does_not_set_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = _write(
                tmp,
                "sfx.info",
                "SFX:b.py\nBRDA:3,0,0,0\nend_of_record\n",
            )
            result = arms.untaken_arms([path])
        self.assertEqual(result, [])

    def test_sf_prefix_without_colon_keeps_earlier_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = _write(
                tmp,
                "sfx_after.info",
                "SF:a.py\nSFX:b.py\nBRDA:3,0,0,0\nend_of_record\n",
            )
            result = arms.untaken_arms([path])
        self.assertEqual(result, ["a.py:3"])


class UntakenArmsCliTest(unittest.TestCase):
    def _run(self, *args):
        return subprocess.run(
            [sys.executable, str(ARMS_PATH), *args],
            capture_output=True,
            text=True,
        )

    def test_cli_prints_miniapp_entry_and_exits_zero(self):
        completed = self._run(str(MINIAPP_LCOV))
        self.assertEqual(completed.returncode, 0)
        self.assertEqual(completed.stdout, "app/pricing.py:6\n")

    def test_cli_two_files_prints_one_line_per_entry(self):
        with tempfile.TemporaryDirectory() as tmp:
            other = _write(tmp, "other.info", _lcov([("b.py", [(2, 0, 0, 0)])]))
            completed = self._run(str(MINIAPP_LCOV), other)
        self.assertEqual(completed.returncode, 0)
        self.assertEqual(completed.stdout, "app/pricing.py:6\nb.py:2\n")

    def test_cli_missing_file_exits_two_with_stderr(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = str(Path(tmp) / "does_not_exist.info")
            completed = self._run(missing)
        self.assertEqual(completed.returncode, 2)
        self.assertTrue(completed.stderr.strip())
        self.assertEqual(completed.stdout, "")

    def test_cli_no_arguments_exits_two_with_stderr(self):
        completed = self._run()
        self.assertEqual(completed.returncode, 2)
        self.assertTrue(completed.stderr.strip())
        self.assertEqual(completed.stdout, "")

    def test_cli_non_utf8_lcov_exits_two_with_stderr_naming_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            latin1 = Path(tmp) / "latin1.info"
            latin1.write_bytes(b"SF:caf\xe9.py\nBRDA:3,0,0,0\nend_of_record\n")
            completed = self._run(str(latin1))
        self.assertEqual(completed.returncode, 2, completed.stderr)
        self.assertIn("latin1.info", completed.stderr)
        self.assertEqual(len(completed.stderr.strip().splitlines()), 1)
        self.assertEqual(completed.stdout, "")


if __name__ == "__main__":
    unittest.main()
