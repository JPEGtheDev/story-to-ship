"""Tests for behavior_index attribute.py: attribute behaviors to a coverage run, and run one feature.

Every test builds its own temporary folder, writes the lcov file and effect log
it needs, calls the seam, and checks the returned dict or FeatureRun. No git is
needed. The mini app fixture supplies the end-to-end inputs.
"""

import importlib.util
import json
import os
import shlex
import tempfile
import time
import unittest
from collections import namedtuple
from pathlib import Path

ATTRIBUTE_PATH = Path(__file__).resolve().parent.parent / "attribute.py"
FIXTURE_MINIAPP = Path(__file__).resolve().parent / "fixtures" / "miniapp"
ANSWER_PATH = FIXTURE_MINIAPP / "answer.json"
EXPECTED_LCOV = FIXTURE_MINIAPP / "expected" / "feature.lcov"
EXPECTED_ALL_CLAIMED = FIXTURE_MINIAPP / "expected" / "effect_log_all_claimed.json"
EXPECTED_UNCLAIMED = FIXTURE_MINIAPP / "expected" / "effect_log_unclaimed.json"
PRICING = "app/pricing.py"
NOTIFY_EFFECT = "notifier.notify priced"

Setting = namedtuple("Setting", ["coverage"])


def _load_attribute():
    """Load attribute.py by file path, independent of the current directory."""
    spec = importlib.util.spec_from_file_location("attribute", ATTRIBUTE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


attribute_module = _load_attribute()
FeatureRun = attribute_module.FeatureRun
attribute = attribute_module.attribute
run_feature = attribute_module.run_feature


def _behavior(bid, file=PRICING, line=7):
    return {"id": bid, "file": file, "line": line}


def _miniapp_behaviors():
    """The three behaviors of the mini app, read from answer.json."""
    answer = json.loads(ANSWER_PATH.read_text(encoding="utf-8"))
    return [{"id": b["id"], "file": b["file"], "line": b["line"]} for b in answer["behaviors"]]


def _lcov(records):
    """Build lcov text from a list of (file, [(line, count), ...]) pairs."""
    parts = []
    for file, da in records:
        parts.append("TN:")
        parts.append("SF:" + file)
        for line, count in da:
            parts.append("DA:%d,%d" % (line, count))
        parts.append("end_of_record")
    return "\n".join(parts) + "\n"


class _AttributeCase(unittest.TestCase):
    """Shared helpers: a temporary folder, lcov and log writers, a run builder, and a result lookup."""

    def _tmp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return Path(tmp.name)

    def _write(self, folder, name, text):
        path = folder / name
        path.write_text(text, encoding="utf-8")
        return str(path)

    def _run(self, folder, lcov_text, log_text, passed=True, note=""):
        lcov = self._write(folder, "behavior.lcov", lcov_text)
        log = self._write(folder, "effects.json", log_text)
        return FeatureRun(passed, lcov, log, note)

    def _entry(self, result, bid):
        """Return one behavior's result, asserting it is present so a missing key fails as an assertion."""
        self.assertIn(bid, result)
        return result[bid]


class AttributeRunFailureTests(_AttributeCase):
    def test_failed_run_marks_every_behavior_not_intended_with_note(self):
        folder = self._tmp()
        run = self._run(folder, _lcov([(PRICING, [(7, 1)])]), "[]", passed=False, note="exit 3")
        result = attribute("features/pricing.feature", [_behavior("B1"), _behavior("B2", line=8)], run)
        self.assertEqual(set(result), {"B1", "B2"})
        for bid in ("B1", "B2"):
            entry = self._entry(result, bid)
            self.assertFalse(entry["intended"])
            self.assertIn("run failed", entry["reason"])
            self.assertIn("exit 3", entry["reason"])

    def test_failed_run_is_checked_before_unclaimed_effects(self):
        folder = self._tmp()
        unclaimed = '[{"effect": "%s", "claimed": false}]' % NOTIFY_EFFECT
        run = self._run(folder, _lcov([(PRICING, [(7, 1)])]), unclaimed, passed=False, note="exit 1")
        result = attribute("features/pricing.feature", [_behavior("B1")], run)
        entry = self._entry(result, "B1")
        self.assertFalse(entry["intended"])
        self.assertIn("run failed", entry["reason"])
        self.assertNotIn("unclaimed", entry["reason"])

    def test_passed_run_with_missing_lcov_file_is_not_intended(self):
        folder = self._tmp()
        log = self._write(folder, "effects.json", "[]")
        run = FeatureRun(True, str(folder / "missing.lcov"), log, "")
        result = attribute("features/pricing.feature", [_behavior("B1")], run)
        entry = self._entry(result, "B1")
        self.assertFalse(entry["intended"])
        self.assertIn("lcov", entry["reason"])

    def test_passed_run_with_missing_effect_log_is_not_intended(self):
        folder = self._tmp()
        lcov = self._write(folder, "behavior.lcov", _lcov([(PRICING, [(7, 1)])]))
        run = FeatureRun(True, lcov, str(folder / "missing.json"), "")
        result = attribute("features/pricing.feature", [_behavior("B1")], run)
        entry = self._entry(result, "B1")
        self.assertFalse(entry["intended"])
        self.assertIn("effect log", entry["reason"])

    def test_effect_log_that_is_not_json_is_not_intended(self):
        folder = self._tmp()
        run = self._run(folder, _lcov([(PRICING, [(7, 1)])]), "this is not json")
        result = attribute("features/pricing.feature", [_behavior("B1")], run)
        entry = self._entry(result, "B1")
        self.assertFalse(entry["intended"])
        self.assertIn("effect log", entry["reason"])


class AttributeUnclaimedEffectTests(_AttributeCase):
    def test_unclaimed_effect_marks_every_behavior_not_intended_despite_coverage(self):
        folder = self._tmp()
        log = '[{"effect": "%s", "claimed": false}]' % NOTIFY_EFFECT
        run = self._run(folder, _lcov([(PRICING, [(7, 1), (8, 1)])]), log)
        result = attribute("features/pricing.feature", [_behavior("B1"), _behavior("B2", line=8)], run)
        for bid in ("B1", "B2"):
            entry = self._entry(result, bid)
            self.assertFalse(entry["intended"])
            self.assertIn(NOTIFY_EFFECT, entry["reason"])
            self.assertIn("unclaimed", entry["reason"])

    def test_several_unclaimed_effects_are_all_named_in_each_reason(self):
        folder = self._tmp()
        log = (
            '[{"effect": "%s", "claimed": false},'
            ' {"effect": "store.write last_price", "claimed": false},'
            ' {"effect": "store.write audit", "claimed": true}]' % NOTIFY_EFFECT
        )
        run = self._run(folder, _lcov([(PRICING, [(7, 1)])]), log)
        result = attribute("features/pricing.feature", [_behavior("B1")], run)
        entry = self._entry(result, "B1")
        self.assertFalse(entry["intended"])
        self.assertIn(NOTIFY_EFFECT, entry["reason"])
        self.assertIn("store.write last_price", entry["reason"])
        self.assertNotIn("store.write audit", entry["reason"])


class AttributeCoverageTests(_AttributeCase):
    def test_behavior_on_line_with_positive_count_is_intended_with_reason(self):
        folder = self._tmp()
        run = self._run(folder, _lcov([(PRICING, [(7, 3)])]), "[]")
        result = attribute("features/pricing.feature", [_behavior("B1")], run)
        entry = self._entry(result, "B1")
        self.assertTrue(entry["intended"])
        self.assertTrue(entry["reason"].strip())

    def test_behavior_on_line_with_zero_count_is_not_executed(self):
        folder = self._tmp()
        run = self._run(folder, _lcov([(PRICING, [(7, 0)])]), "[]")
        result = attribute("features/pricing.feature", [_behavior("B1")], run)
        entry = self._entry(result, "B1")
        self.assertFalse(entry["intended"])
        self.assertIn("not executed", entry["reason"])

    def test_line_with_no_da_record_is_not_executed(self):
        folder = self._tmp()
        run = self._run(folder, _lcov([(PRICING, [(6, 1), (8, 1)])]), "[]")
        result = attribute("features/pricing.feature", [_behavior("B1", line=7)], run)
        entry = self._entry(result, "B1")
        self.assertFalse(entry["intended"])
        self.assertIn("not executed", entry["reason"])

    def test_file_with_no_sf_record_is_not_executed(self):
        folder = self._tmp()
        run = self._run(folder, _lcov([("app/other.py", [(7, 1)])]), "[]")
        result = attribute("features/pricing.feature", [_behavior("B1")], run)
        entry = self._entry(result, "B1")
        self.assertFalse(entry["intended"])
        self.assertIn("not executed", entry["reason"])

    def test_record_for_another_file_does_not_mark_behavior_intended(self):
        folder = self._tmp()
        lcov = _lcov([("app/other.py", [(7, 4)]), (PRICING, [(8, 2)])])
        run = self._run(folder, lcov, "[]")
        result = attribute("features/pricing.feature", [_behavior("B1", line=7)], run)
        entry = self._entry(result, "B1")
        self.assertFalse(entry["intended"])

    def test_empty_behaviors_list_gives_empty_dict(self):
        folder = self._tmp()
        run = self._run(folder, _lcov([(PRICING, [(7, 1)])]), "[]")
        self.assertEqual(attribute("features/pricing.feature", [], run), {})


class AttributeMiniAppTests(_AttributeCase):
    def test_miniapp_all_claimed_log_intends_b1_b2_and_b3(self):
        run = FeatureRun(True, str(EXPECTED_LCOV), str(EXPECTED_ALL_CLAIMED), "")
        result = attribute("features/pricing.feature", _miniapp_behaviors(), run)
        self.assertEqual(set(result), {"B1", "B2", "B3"})
        for bid in ("B1", "B2", "B3"):
            entry = self._entry(result, bid)
            self.assertTrue(entry["intended"], bid)
            self.assertTrue(entry["reason"].strip(), bid)

    def test_miniapp_unclaimed_notify_marks_all_three_not_intended(self):
        run = FeatureRun(True, str(EXPECTED_LCOV), str(EXPECTED_UNCLAIMED), "")
        result = attribute("features/pricing.feature", _miniapp_behaviors(), run)
        self.assertEqual(set(result), {"B1", "B2", "B3"})
        for bid in ("B1", "B2", "B3"):
            entry = self._entry(result, bid)
            self.assertFalse(entry["intended"], bid)
            self.assertIn(NOTIFY_EFFECT, entry["reason"], bid)


class RunFeatureTests(unittest.TestCase):
    """run_feature: the command runs in cwd, gets two fresh paths, and reports exit and timeout."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cwd = Path(tmp.name)

    def _forget(self, run):
        """Delete the files a run left in its fresh folders, so tests leave nothing behind."""
        for path in (run.lcov_path, run.effect_log_path):
            if path and os.path.isfile(path):
                self.addCleanup(os.remove, path)

    def _read_in_cwd(self, name):
        """Return the text a command wrote into cwd, asserting the file exists first."""
        path = self.cwd / name
        self.assertTrue(path.is_file(), name)
        return path.read_text(encoding="utf-8")

    def test_command_runs_exactly_once_per_call(self):
        setting = Setting("echo x >> counter.txt # {selector}")
        run = run_feature(setting, "features/x.feature", str(self.cwd))
        self._forget(run)
        lines = self._read_in_cwd("counter.txt").splitlines()
        self.assertEqual(len(lines), 1)

    def test_env_vars_point_to_fresh_folder_outside_cwd_and_files_are_returned(self):
        setting = Setting(
            "printf '%s\\n' 'SF:a.py' > \"$BEHAVIOR_LCOV\" && printf '%s\\n' '[]' > \"$EFFECT_LOG\""
        )
        run = run_feature(setting, "features/x.feature", str(self.cwd))
        self._forget(run)
        self.assertTrue(run.passed)
        self.assertEqual(run.note, "")
        self.assertTrue(os.path.isfile(run.lcov_path))
        self.assertTrue(os.path.isfile(run.effect_log_path))
        self.assertIn("SF:a.py", Path(run.lcov_path).read_text(encoding="utf-8"))
        self.assertEqual(Path(run.effect_log_path).read_text(encoding="utf-8").strip(), "[]")
        for path in (run.lcov_path, run.effect_log_path):
            self.assertFalse(Path(path).resolve().is_relative_to(self.cwd.resolve()))

    def test_env_vars_name_the_returned_paths(self):
        setting = Setting(
            "printf '%s' \"$BEHAVIOR_LCOV\" > seen_lcov.txt; printf '%s' \"$EFFECT_LOG\" > seen_log.txt"
        )
        run = run_feature(setting, "features/x.feature", str(self.cwd))
        self._forget(run)
        self.assertEqual(self._read_in_cwd("seen_lcov.txt"), run.lcov_path)
        self.assertEqual(self._read_in_cwd("seen_log.txt"), run.effect_log_path)

    def test_feature_token_is_replaced_in_command(self):
        setting = Setting("printf '%s' {selector} > seen.txt")
        run = run_feature(setting, "features/x.feature", str(self.cwd))
        self._forget(run)
        self.assertEqual(self._read_in_cwd("seen.txt"), "features/x.feature")

    def test_command_without_token_still_runs(self):
        setting = Setting("touch ran.txt")
        run = run_feature(setting, "features/x.feature", str(self.cwd))
        self._forget(run)
        self.assertTrue((self.cwd / "ran.txt").is_file())
        self.assertTrue(run.passed)

    def test_nonzero_exit_reports_exit_code_in_note(self):
        setting = Setting("exit 3")
        run = run_feature(setting, "features/x.feature", str(self.cwd))
        self._forget(run)
        self.assertFalse(run.passed)
        self.assertIn("exit 3", run.note)
        self.assertTrue(run.lcov_path)
        self.assertTrue(run.effect_log_path)

    def test_timeout_returns_quickly_with_timed_out_note(self):
        setting = Setting("sleep 5")
        started = time.monotonic()
        run = run_feature(setting, "features/x.feature", str(self.cwd), timeout=1)
        elapsed = time.monotonic() - started
        self._forget(run)
        self.assertLess(elapsed, 4)
        self.assertFalse(run.passed)
        self.assertIn("timed out", run.note)
        self.assertTrue(run.lcov_path)
        self.assertTrue(run.effect_log_path)

    def test_end_to_end_miniapp_coverage_attributes_b1_and_b2(self):
        setting = Setting(
            "cp %s \"$BEHAVIOR_LCOV\" && cp %s \"$EFFECT_LOG\""
            % (shlex.quote(str(EXPECTED_LCOV)), shlex.quote(str(EXPECTED_ALL_CLAIMED)))
        )
        run = run_feature(setting, "features/pricing.feature", str(self.cwd))
        self._forget(run)
        self.assertTrue(run.passed)
        result = attribute("features/pricing.feature", _miniapp_behaviors(), run)
        self.assertIn("B1", result)
        self.assertIn("B2", result)
        self.assertTrue(result["B1"]["intended"])
        self.assertTrue(result["B2"]["intended"])


if __name__ == "__main__":
    unittest.main()
