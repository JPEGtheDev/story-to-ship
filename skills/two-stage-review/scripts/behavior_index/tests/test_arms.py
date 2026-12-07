"""Tests for behavior_index arms.py: list the branch arms that no test takes.

Every test writes its own lcov files in a temporary folder, runs the seam
(untaken_arms) or the command line, and checks the returned entries or the
exit status and output. Only the standard library is used.
"""

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ARMS_PATH = Path(__file__).resolve().parent.parent / "arms.py"
FIXTURE_MINIAPP = Path(__file__).resolve().parent / "fixtures" / "miniapp"
MINIAPP_LCOV = FIXTURE_MINIAPP / "expected" / "feature.lcov"
MINIAPP_ANSWER = FIXTURE_MINIAPP / "answer.json"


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
        self.assertEqual(result, ["app/pricing.py:6"])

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
        self.assertLess(result.index("a.py:9"), result.index("a.py:10"))
        self.assertLess(result.index("a.py:10"), result.index("b.py:2"))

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


if __name__ == "__main__":
    unittest.main()
