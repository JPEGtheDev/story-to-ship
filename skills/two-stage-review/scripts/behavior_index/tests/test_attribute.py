"""Tests for behavior_index attribute.py: attribute behaviors to a coverage run, and run one feature.

Every test builds its own temporary folder, writes the lcov file and effect log
it needs, calls the seam, and checks the returned dict or FeatureRun. No git is
needed. The mini app fixture supplies the end-to-end inputs.
"""

import contextlib
import errno
import importlib.util
import io
import json
import os
import shlex
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from collections import namedtuple
from unittest import mock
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
        result = attribute([_behavior("B1"), _behavior("B2", line=8)], run)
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
        result = attribute([_behavior("B1")], run)
        entry = self._entry(result, "B1")
        self.assertFalse(entry["intended"])
        self.assertIn("run failed", entry["reason"])
        self.assertNotIn("unclaimed", entry["reason"])

    def test_passed_run_with_missing_lcov_file_is_not_intended(self):
        folder = self._tmp()
        log = self._write(folder, "effects.json", "[]")
        run = FeatureRun(True, str(folder / "missing.lcov"), log, "")
        result = attribute([_behavior("B1")], run)
        entry = self._entry(result, "B1")
        self.assertFalse(entry["intended"])
        self.assertIn("lcov", entry["reason"])

    def test_passed_run_with_missing_effect_log_is_not_intended(self):
        folder = self._tmp()
        lcov = self._write(folder, "behavior.lcov", _lcov([(PRICING, [(7, 1)])]))
        run = FeatureRun(True, lcov, str(folder / "missing.json"), "")
        result = attribute([_behavior("B1")], run)
        entry = self._entry(result, "B1")
        self.assertFalse(entry["intended"])
        self.assertIn("effect log", entry["reason"])

    def test_effect_log_that_is_not_json_is_not_intended(self):
        folder = self._tmp()
        run = self._run(folder, _lcov([(PRICING, [(7, 1)])]), "this is not json")
        result = attribute([_behavior("B1")], run)
        entry = self._entry(result, "B1")
        self.assertFalse(entry["intended"])
        self.assertIn("effect log", entry["reason"])


class AttributeUnclaimedEffectTests(_AttributeCase):
    def test_unclaimed_effect_marks_every_behavior_not_intended_despite_coverage(self):
        folder = self._tmp()
        log = '[{"effect": "%s", "claimed": false}]' % NOTIFY_EFFECT
        run = self._run(folder, _lcov([(PRICING, [(7, 1), (8, 1)])]), log)
        result = attribute([_behavior("B1"), _behavior("B2", line=8)], run)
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
        result = attribute([_behavior("B1")], run)
        entry = self._entry(result, "B1")
        self.assertFalse(entry["intended"])
        self.assertIn(NOTIFY_EFFECT, entry["reason"])
        self.assertIn("store.write last_price", entry["reason"])
        self.assertNotIn("store.write audit", entry["reason"])


class AttributeCoverageTests(_AttributeCase):
    def test_behavior_on_line_with_positive_count_is_intended_with_reason(self):
        folder = self._tmp()
        run = self._run(folder, _lcov([(PRICING, [(7, 3)])]), "[]")
        result = attribute([_behavior("B1")], run)
        entry = self._entry(result, "B1")
        self.assertTrue(entry["intended"])
        self.assertTrue(entry["reason"].strip())

    def test_behavior_on_line_with_zero_count_is_not_executed(self):
        folder = self._tmp()
        run = self._run(folder, _lcov([(PRICING, [(7, 0)])]), "[]")
        result = attribute([_behavior("B1")], run)
        entry = self._entry(result, "B1")
        self.assertFalse(entry["intended"])
        self.assertIn("not executed", entry["reason"])

    def test_line_with_no_da_record_is_not_executed(self):
        folder = self._tmp()
        run = self._run(folder, _lcov([(PRICING, [(6, 1), (8, 1)])]), "[]")
        result = attribute([_behavior("B1", line=7)], run)
        entry = self._entry(result, "B1")
        self.assertFalse(entry["intended"])
        self.assertIn("not executed", entry["reason"])

    def test_file_with_no_sf_record_is_not_executed(self):
        folder = self._tmp()
        run = self._run(folder, _lcov([("app/other.py", [(7, 1)])]), "[]")
        result = attribute([_behavior("B1")], run)
        entry = self._entry(result, "B1")
        self.assertFalse(entry["intended"])
        self.assertIn("not executed", entry["reason"])

    def test_record_for_another_file_does_not_mark_behavior_intended(self):
        folder = self._tmp()
        lcov = _lcov([("app/other.py", [(7, 4)]), (PRICING, [(8, 2)])])
        run = self._run(folder, lcov, "[]")
        result = attribute([_behavior("B1", line=7)], run)
        entry = self._entry(result, "B1")
        self.assertFalse(entry["intended"])

    def test_empty_behaviors_list_gives_empty_dict(self):
        folder = self._tmp()
        run = self._run(folder, _lcov([(PRICING, [(7, 1)])]), "[]")
        self.assertEqual(attribute([], run), {})


class AttributeMiniAppTests(_AttributeCase):
    def test_miniapp_all_claimed_log_intends_b1_b2_and_b3(self):
        run = FeatureRun(True, str(EXPECTED_LCOV), str(EXPECTED_ALL_CLAIMED), "")
        result = attribute(_miniapp_behaviors(), run)
        self.assertEqual(set(result), {"B1", "B2", "B3"})
        for bid in ("B1", "B2", "B3"):
            entry = self._entry(result, bid)
            self.assertTrue(entry["intended"], bid)
            self.assertTrue(entry["reason"].strip(), bid)

    def test_miniapp_unclaimed_notify_marks_all_three_not_intended(self):
        run = FeatureRun(True, str(EXPECTED_LCOV), str(EXPECTED_UNCLAIMED), "")
        result = attribute(_miniapp_behaviors(), run)
        self.assertEqual(set(result), {"B1", "B2", "B3"})
        for bid in ("B1", "B2", "B3"):
            entry = self._entry(result, bid)
            self.assertFalse(entry["intended"], bid)
            self.assertIn(NOTIFY_EFFECT, entry["reason"], bid)


def _is_running(pid):
    """True when the process exists and is not dead or a zombie waiting to be reaped."""
    try:
        stat = Path("/proc/%d/stat" % pid).read_text(encoding="utf-8")
    except (FileNotFoundError, ProcessLookupError):
        return False
    except OSError:
        return True
    return stat.rsplit(")", 1)[1].split()[0] not in ("Z", "X", "x")


def _wait_until_stopped(pid, attempts=50, interval=0.1):
    """Poll until pid is no longer running, returning True on stop without rechecking."""
    for _ in range(attempts):
        if not _is_running(pid):
            return True
        time.sleep(interval)
    return False


def _stop_process(pid):
    """Kill a process a test started, if it is still there."""
    try:
        os.kill(pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


class IsRunningTests(unittest.TestCase):
    """_is_running: handles /proc/<pid>/stat states and procfs reap races."""

    def test_IsRunning_ProcessLookupErrorDuringProcRead_ReportsProcessStopped(self):
        # Arrange
        pid = 12345
        expected_running = False
        error = ProcessLookupError(errno.ESRCH, "No such process")

        # Act
        with mock.patch.object(Path, "read_text", side_effect=error):
            actual_running = _is_running(pid)

        # Assert
        self.assertIs(actual_running, expected_running)

    def test_IsRunning_DeadOrZombieProcState_ReportsProcessStopped(self):
        # Arrange
        pid = 123
        expected_running = False
        stat_lines = (
            "123 (sleep) Z 1 123 123 0 -1 4194304 0 0 0 0 0 0 0 0 20 0 1 0 1 0 0",
            "123 (sleep (1)) X 1 123 123 0 -1 4194304 0 0 0 0 0 0 0 0 20 0 1 0 1 0 0",
            "123 (sleep (1)) x 1 123 123 0 -1 4194304 0 0 0 0 0 0 0 0 20 0 1 0 1 0 0",
        )
        for stat_line in stat_lines:
            with self.subTest(stat_line=stat_line):
                # Act
                with mock.patch.object(Path, "read_text", return_value=stat_line):
                    actual_running = _is_running(pid)

                # Assert
                self.assertIs(actual_running, expected_running)

    def test_IsRunning_FileNotFoundError_ReportsProcessStopped(self):
        # Arrange
        pid = 12345
        expected_running = False

        # Act
        with mock.patch.object(Path, "read_text", side_effect=FileNotFoundError):
            actual_running = _is_running(pid)

        # Assert
        self.assertIs(actual_running, expected_running)

    def test_IsRunning_RunningStateAndNonMissingOsError_ReportsProcessRunning(self):
        # Arrange
        pid = 123
        expected_running = True
        outcomes = (
            "123 (sleep) S 1 123 123 0 -1 4194304 0 0 0 0 0 0 0 0 20 0 1 0 1 0 0",
            "123 (sleep (1)) R 1 123 123 0 -1 4194304 0 0 0 0 0 0 0 0 20 0 1 0 1 0 0",
            PermissionError(errno.EACCES, "Permission denied"),
        )
        for outcome in outcomes:
            with self.subTest(outcome=outcome):
                patch_kwargs = (
                    {"side_effect": outcome}
                    if isinstance(outcome, BaseException)
                    else {"return_value": outcome}
                )

                # Act
                with mock.patch.object(Path, "read_text", **patch_kwargs):
                    actual_running = _is_running(pid)

                # Assert
                self.assertIs(actual_running, expected_running)


class WaitUntilStoppedTests(unittest.TestCase):
    """_wait_until_stopped: stops polling immediately once _is_running returns False."""

    def test_WaitUntilStopped_ProcReapRaceAfterZombie_StopsWithoutRechecking(self):
        # Arrange
        pid = 12345
        expected_stopped = True
        expected_call_count = 1
        poll_sequence = [False, True]

        # Act
        with mock.patch(f"{__name__}._is_running", side_effect=poll_sequence) as is_running_mock, mock.patch.object(
            time, "sleep"
        ) as sleep_mock:
            actual_stopped = _wait_until_stopped(pid, attempts=2, interval=0.1)

        # Assert
        self.assertIs(actual_stopped, expected_stopped)
        self.assertEqual(is_running_mock.call_count, expected_call_count)
        is_running_mock.assert_called_once_with(pid)
        sleep_mock.assert_not_called()

    def test_WaitUntilStopped_ProcessStaysRunning_ReportsStillRunningAfterAttempts(self):
        # Arrange
        pid = 12345
        interval = 0.1
        expected_stopped = False
        expected_is_running_calls = [mock.call(pid), mock.call(pid)]
        expected_sleep_calls = [mock.call(interval), mock.call(interval)]
        poll_sequence = [True, True]

        # Act
        with mock.patch(f"{__name__}._is_running", side_effect=poll_sequence) as is_running_mock, mock.patch.object(
            time, "sleep"
        ) as sleep_mock:
            actual_stopped = _wait_until_stopped(pid, attempts=2, interval=interval)

        # Assert
        self.assertIs(actual_stopped, expected_stopped)
        self.assertEqual(is_running_mock.mock_calls, expected_is_running_calls)
        self.assertEqual(sleep_mock.mock_calls, expected_sleep_calls)


class RunFeatureTests(unittest.TestCase):
    """run_feature: the command runs in cwd, gets two fresh paths, and reports exit and timeout."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.cwd = root / "cwd"
        self.cwd.mkdir()
        self.run_folders = _own_temp_folder(self, root)

    def _read_in_cwd(self, name):
        """Return the text a command wrote into cwd, asserting the file exists first."""
        path = self.cwd / name
        self.assertTrue(path.is_file(), name)
        return path.read_text(encoding="utf-8")

    def test_command_runs_exactly_once_per_call(self):
        setting = Setting("echo x >> counter.txt # {selector}")
        run = run_feature(setting, "features/x.feature", str(self.cwd))
        lines = self._read_in_cwd("counter.txt").splitlines()
        self.assertEqual(len(lines), 1)

    def test_env_vars_point_to_fresh_folder_outside_cwd_and_files_are_returned(self):
        setting = Setting(
            "printf '%s\\n' 'SF:a.py' > \"$BEHAVIOR_LCOV\" && printf '%s\\n' '[]' > \"$EFFECT_LOG\""
        )
        run = run_feature(setting, "features/x.feature", str(self.cwd))
        self.assertTrue(run.passed)
        self.assertEqual(run.note, "")
        self.assertTrue(os.path.isfile(run.lcov_path))
        self.assertTrue(os.path.isfile(run.effect_log_path))
        self.assertEqual(Path(run.lcov_path).read_text(encoding="utf-8"), "SF:a.py\n")
        self.assertEqual(Path(run.effect_log_path).read_text(encoding="utf-8").strip(), "[]")
        for path in (run.lcov_path, run.effect_log_path):
            self.assertFalse(Path(path).resolve().is_relative_to(self.cwd.resolve()))

    def test_env_vars_name_the_returned_paths(self):
        setting = Setting(
            "printf '%s' \"$BEHAVIOR_LCOV\" > seen_lcov.txt; printf '%s' \"$EFFECT_LOG\" > seen_log.txt"
        )
        run = run_feature(setting, "features/x.feature", str(self.cwd))
        self.assertEqual(self._read_in_cwd("seen_lcov.txt"), run.lcov_path)
        self.assertEqual(self._read_in_cwd("seen_log.txt"), run.effect_log_path)

    def test_feature_token_is_replaced_in_command(self):
        setting = Setting("printf '%s' {selector} > seen.txt")
        run = run_feature(setting, "features/x.feature", str(self.cwd))
        self.assertEqual(self._read_in_cwd("seen.txt"), "features/x.feature")

    def test_command_without_token_still_runs(self):
        setting = Setting("touch ran.txt")
        run = run_feature(setting, "features/x.feature", str(self.cwd))
        self.assertTrue((self.cwd / "ran.txt").is_file())
        self.assertTrue(run.passed)

    def test_nonzero_exit_reports_exit_code_in_note(self):
        setting = Setting("exit 3")
        run = run_feature(setting, "features/x.feature", str(self.cwd))
        self.assertFalse(run.passed)
        self.assertIn("exit 3", run.note)
        self.assertTrue(run.lcov_path)
        self.assertTrue(run.effect_log_path)

    # Real timeout: this test waits a real 0.3 seconds, because the command must actually run past its limit
    def test_timeout_gives_failed_run_with_timed_out_note(self):
        setting = Setting("sleep 5")
        run = run_feature(setting, "features/x.feature", str(self.cwd), timeout=0.3)
        self.assertFalse(run.passed)
        self.assertIn("timed out", run.note)
        self.assertTrue(run.lcov_path)
        self.assertTrue(run.effect_log_path)

    def test_feature_token_is_replaced_at_every_occurrence(self):
        setting = Setting("printf '%s|%s' {selector} {selector} > seen.txt")
        run = run_feature(setting, "features/x.feature", str(self.cwd))
        self.assertEqual(self._read_in_cwd("seen.txt"), "features/x.feature|features/x.feature")

    def test_command_inherits_parent_environment_variable(self):
        name = "BEHAVIOR_TEST_INHERITED_VALUE"
        previous = os.environ.get(name)

        def restore():
            if previous is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = previous

        self.addCleanup(restore)
        os.environ[name] = "inherited-value"
        setting = Setting("printf '%s' \"$" + name + "\" > seen_env.txt")
        run = run_feature(setting, "features/x.feature", str(self.cwd))
        self.assertEqual(self._read_in_cwd("seen_env.txt"), "inherited-value")

    def test_timeout_note_names_the_seconds(self):
        setting = Setting("sleep 5")
        run = run_feature(setting, "features/x.feature", str(self.cwd), timeout=1)
        self.assertFalse(run.passed)
        self.assertIn("timed out after 1s", run.note)

    def test_feature_with_a_space_reaches_the_command_as_one_word(self):
        setting = Setting("printf '%s' {selector} > seen.txt")
        run_feature(setting, "features/a b.feature", str(self.cwd))
        self.assertEqual(self._read_in_cwd("seen.txt"), "features/a b.feature")

    def test_timeout_stops_the_processes_the_command_started(self):
        setting = Setting("sleep 30 & echo $! > child.pid; wait")
        run = run_feature(setting, "features/x.feature", str(self.cwd), timeout=0.3)
        self.assertFalse(run.passed)
        pid = int(self._read_in_cwd("child.pid"))
        self.addCleanup(_stop_process, pid)
        self.assertTrue(_wait_until_stopped(pid), "the command's child is still running after the timeout")

    def test_timeout_returns_promptly_when_the_group_is_killed(self):
        setting = Setting("sleep 30 & echo $! > child.pid; wait")
        started = time.monotonic()
        run = run_feature(setting, "features/x.feature", str(self.cwd), timeout=0.3)
        elapsed = time.monotonic() - started
        pid = int(self._read_in_cwd("child.pid"))
        self.addCleanup(_stop_process, pid)
        self.assertFalse(run.passed)
        self.assertLess(elapsed, 10, "the timeout waited for the command's child to exit on its own")
        self.assertTrue(_wait_until_stopped(pid), "the command's child is still running after the timeout")

    def test_timeout_returns_promptly_when_a_child_leaves_the_process_group(self):
        setting = Setting("setsid sleep 8 & echo $! > child.pid; wait")
        started = time.monotonic()
        run = run_feature(setting, "features/x.feature", str(self.cwd), timeout=0.3)
        elapsed = time.monotonic() - started
        pid = int(self._read_in_cwd("child.pid"))
        self.addCleanup(_stop_process, pid)
        self.assertFalse(run.passed)
        self.assertLess(elapsed, 4, "the timeout waited for a child that left the process group")
        self.assertTrue(run.note.startswith("timed out after 0.3s"), run.note)

    def test_command_killed_by_signal_reports_negative_exit_code(self):
        setting = Setting("kill -9 $$")
        run = run_feature(setting, "features/x.feature", str(self.cwd))
        self.assertFalse(run.passed)
        self.assertIn("exit -9", run.note)

    def test_end_to_end_miniapp_coverage_attributes_b1_and_b2(self):
        setting = Setting(
            "cp %s \"$BEHAVIOR_LCOV\" && cp %s \"$EFFECT_LOG\""
            % (shlex.quote(str(EXPECTED_LCOV)), shlex.quote(str(EXPECTED_ALL_CLAIMED)))
        )
        run = run_feature(setting, "features/pricing.feature", str(self.cwd))
        self.assertTrue(run.passed)
        result = attribute(_miniapp_behaviors(), run)
        self.assertIn("B1", result)
        self.assertIn("B2", result)
        self.assertTrue(result["B1"]["intended"])
        self.assertTrue(result["B2"]["intended"])


class AttributeLcovRecordTests(_AttributeCase):
    def test_duplicate_sf_records_sum_counts_zero_then_one(self):
        folder = self._tmp()
        lcov = _lcov([(PRICING, [(7, 0)]), (PRICING, [(7, 1)])])
        run = self._run(folder, lcov, "[]")
        result = attribute([_behavior("B1")], run)
        self.assertTrue(self._entry(result, "B1")["intended"])

    def test_duplicate_sf_records_sum_counts_one_then_zero(self):
        folder = self._tmp()
        lcov = _lcov([(PRICING, [(7, 1)]), (PRICING, [(7, 0)])])
        run = self._run(folder, lcov, "[]")
        result = attribute([_behavior("B1")], run)
        self.assertTrue(self._entry(result, "B1")["intended"])

    def test_malformed_da_payloads_are_skipped_and_good_line_is_kept(self):
        folder = self._tmp()
        lcov = "SF:%s\nDA:abc,1\nDA:7\nDA:7,x\nDA:8,2\nend_of_record\n" % PRICING
        run = self._run(folder, lcov, "[]")
        result = attribute([_behavior("B1", line=7), _behavior("B2", line=8)], run)
        bad = self._entry(result, "B1")
        self.assertFalse(bad["intended"])
        self.assertIn("not executed", bad["reason"])
        self.assertTrue(self._entry(result, "B2")["intended"])

    def test_non_da_record_with_numeric_fields_is_not_a_hit(self):
        folder = self._tmp()
        lcov = "SF:%s\nFN:7,4\nend_of_record\n" % PRICING
        run = self._run(folder, lcov, "[]")
        result = attribute([_behavior("B1", line=7)], run)
        entry = self._entry(result, "B1")
        self.assertFalse(entry["intended"])
        self.assertIn("not executed", entry["reason"])

    def test_da_before_any_sf_does_not_mark_later_file_intended(self):
        folder = self._tmp()
        lcov = "DA:7,5\nSF:%s\nend_of_record\n" % PRICING
        run = self._run(folder, lcov, "[]")
        result = attribute([_behavior("B1")], run)
        entry = self._entry(result, "B1")
        self.assertFalse(entry["intended"])
        self.assertIn("not executed", entry["reason"])

    def test_da_before_any_sf_is_attributed_to_no_file(self):
        folder = self._tmp()
        lcov = "DA:7,5\nSF:%s\nend_of_record\n" % PRICING
        run = self._run(folder, lcov, "[]")
        result = attribute([_behavior("B1", file=None, line=7)], run)
        entry = self._entry(result, "B1")
        self.assertFalse(entry["intended"])
        self.assertIn("not executed", entry["reason"])

    def test_non_utf8_lcov_is_not_intended_with_lcov_reason(self):
        folder = self._tmp()
        lcov_path = folder / "behavior.lcov"
        lcov_path.write_bytes(b"\xff\xfe")
        log = self._write(folder, "effects.json", "[]")
        run = FeatureRun(True, str(lcov_path), log, "")
        result = attribute([_behavior("B1")], run)
        entry = self._entry(result, "B1")
        self.assertFalse(entry["intended"])
        self.assertIn("lcov", entry["reason"])


class AttributeEffectLogShapeTests(_AttributeCase):
    def _assert_bad_log(self, log_text):
        """A log that is valid JSON but not a list of effect objects is not intended with an effect-log reason."""
        folder = self._tmp()
        run = self._run(folder, _lcov([(PRICING, [(7, 1)])]), log_text)
        result = attribute([_behavior("B1")], run)
        entry = self._entry(result, "B1")
        self.assertFalse(entry["intended"])
        self.assertIn("effect log", entry["reason"])

    def test_claimed_that_is_not_a_boolean_is_not_intended(self):
        for claimed in ("false", 0, None, "true"):
            with self.subTest(claimed=claimed):
                self._assert_bad_log(json.dumps([{"effect": "x", "claimed": claimed}]))

    def test_effect_that_is_not_text_is_not_intended(self):
        for effect in (5, None, ["x"], {"a": 1}):
            with self.subTest(effect=effect):
                self._assert_bad_log(json.dumps([{"effect": effect, "claimed": False}]))

    def test_effect_log_that_is_a_json_object_is_not_intended(self):
        self._assert_bad_log('{"effect": "x"}')

    def test_effect_log_that_is_a_list_of_strings_is_not_intended(self):
        self._assert_bad_log('["a"]')

    def test_effect_log_list_of_strings_naming_both_keys_is_not_intended(self):
        self._assert_bad_log('["effect claimed"]')

    def test_effect_log_that_is_a_json_number_is_not_intended(self):
        self._assert_bad_log("5")

    def test_effect_log_with_one_bad_entry_among_good_ones_is_not_intended(self):
        self._assert_bad_log('[{"effect": "x", "claimed": true}, {"claimed": true}]')

    def test_effect_entry_without_claimed_is_not_intended(self):
        self._assert_bad_log('[{"effect": "x"}]')

    def test_effect_entry_without_effect_is_not_intended(self):
        self._assert_bad_log('[{"claimed": true}]')

    def test_non_utf8_effect_log_is_not_intended_with_effect_log_reason(self):
        folder = self._tmp()
        log_path = folder / "effects.json"
        log_path.write_bytes(b"\xff\xfe")
        lcov = self._write(folder, "behavior.lcov", _lcov([(PRICING, [(7, 1)])]))
        run = FeatureRun(True, lcov, str(log_path), "")
        result = attribute([_behavior("B1")], run)
        entry = self._entry(result, "B1")
        self.assertFalse(entry["intended"])
        self.assertIn("effect log", entry["reason"])


class AttributeCheckOrderTests(_AttributeCase):
    def test_both_files_missing_reports_lcov_first(self):
        folder = self._tmp()
        run = FeatureRun(True, str(folder / "missing.lcov"), str(folder / "missing.json"), "")
        result = attribute([_behavior("B1")], run)
        entry = self._entry(result, "B1")
        self.assertFalse(entry["intended"])
        self.assertIn("lcov", entry["reason"])

    def test_missing_lcov_with_unclaimed_effect_reports_lcov_not_unclaimed(self):
        folder = self._tmp()
        log = self._write(folder, "effects.json", '[{"effect": "%s", "claimed": false}]' % NOTIFY_EFFECT)
        run = FeatureRun(True, str(folder / "missing.lcov"), log, "")
        result = attribute([_behavior("B1")], run)
        entry = self._entry(result, "B1")
        self.assertIn("lcov", entry["reason"])
        self.assertNotIn("unclaimed", entry["reason"])

    def test_failed_run_with_both_files_missing_reports_run_failed(self):
        folder = self._tmp()
        run = FeatureRun(False, str(folder / "missing.lcov"), str(folder / "missing.json"), "exit 2")
        result = attribute([_behavior("B1")], run)
        entry = self._entry(result, "B1")
        self.assertFalse(entry["intended"])
        self.assertIn("run failed", entry["reason"])


PRICING_FEATURE = "features/pricing.feature"
OTHER_FEATURE = "features/other.feature"


def _tree(root):
    """Return every path under root, relative and sorted, so a new file or folder shows as a change."""
    return sorted(str(path.relative_to(root)) for path in root.rglob("*"))


def _own_temp_folder(case, root):
    """Point the system temp folder at root/tmp for one test, so run folders land inside root and go with it."""
    folder = root / "tmp"
    folder.mkdir()
    patcher = mock.patch.dict(os.environ, {"TMPDIR": str(folder)})
    patcher.start()
    case.addCleanup(patcher.stop)
    case.enterContext(mock.patch.object(tempfile, "tempdir", str(folder)))
    return folder


def _copy_coverage(log=EXPECTED_ALL_CLAIMED):
    """The passing coverage command: copy the mini app lcov and effect log to the two env paths."""
    return "cp %s \"$BEHAVIOR_LCOV\" && cp %s \"$EFFECT_LOG\"" % (
        shlex.quote(str(EXPECTED_LCOV)),
        shlex.quote(str(log)),
    )


class AttributeCommandLineTests(unittest.TestCase):
    """The command line: python3 attribute.py <repo> <feature> <behaviors.json> [timeout seconds]."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.run_folders = _own_temp_folder(self, self.root)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        (self.repo / "features").mkdir()
        self.elsewhere = self.root / "elsewhere"
        self.elsewhere.mkdir()
        self.behaviors = self.root / "behaviors.json"
        self.behaviors.write_text(json.dumps(_miniapp_behaviors()), encoding="utf-8")

    def _setting(self, obj):
        (self.repo / ".behavior-index.json").write_text(json.dumps(obj), encoding="utf-8")

    def _passing_setting(self, log=EXPECTED_ALL_CLAIMED):
        self._setting({"project": "features", "coverage": _copy_coverage(log) + " # {selector}"})

    def _cli(self, *args, timeout=60, env=None):
        """Run attribute.py as a script from a folder that is not the repo."""
        return subprocess.run(
            [sys.executable, str(ATTRIBUTE_PATH), *args],
            cwd=str(self.elsewhere),
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
        )

    def _assert_exit_two_silent_stdout(self, done):
        self.assertEqual(done.returncode, 2, done.stdout)
        self.assertEqual(done.stdout, "")
        self.assertTrue(done.stderr.strip(), "stderr must carry the message")

    def test_passing_run_prints_one_json_line_with_three_intended_verdicts(self):
        self._passing_setting()
        done = self._cli(str(self.repo), PRICING_FEATURE, str(self.behaviors))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.count("\n"), 1)
        result = json.loads(done.stdout)
        self.assertEqual(set(result), {"B1", "B2", "B3"})
        for bid in ("B1", "B2", "B3"):
            self.assertTrue(result[bid]["intended"], bid)
            self.assertTrue(result[bid]["reason"].strip(), bid)

    def test_unclaimed_effect_run_prints_all_three_not_intended_naming_the_effect(self):
        self._passing_setting(log=EXPECTED_UNCLAIMED)
        done = self._cli(str(self.repo), PRICING_FEATURE, str(self.behaviors))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.count("\n"), 1)
        result = json.loads(done.stdout)
        self.assertEqual(set(result), {"B1", "B2", "B3"})
        for bid in ("B1", "B2", "B3"):
            self.assertFalse(result[bid]["intended"], bid)
            self.assertIn(NOTIFY_EFFECT, result[bid]["reason"], bid)
            self.assertIn("unclaimed", result[bid]["reason"], bid)

    def test_failed_coverage_command_exits_zero_with_run_failed_reasons(self):
        self._setting({"project": "features", "coverage": "exit 3 # {selector}"})
        done = self._cli(str(self.repo), PRICING_FEATURE, str(self.behaviors))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.count("\n"), 1)
        result = json.loads(done.stdout)
        self.assertEqual(set(result), {"B1", "B2", "B3"})
        for bid in ("B1", "B2", "B3"):
            self.assertFalse(result[bid]["intended"], bid)
            self.assertTrue(result[bid]["reason"].startswith("run failed: exit 3"), bid)

    def test_feature_token_is_substituted_so_matching_feature_passes(self):
        coverage = 'test "{selector}" = "features/pricing.feature" && ' + _copy_coverage()
        self._setting({"project": "features", "coverage": coverage})
        done = self._cli(str(self.repo), PRICING_FEATURE, str(self.behaviors))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.count("\n"), 1)
        result = json.loads(done.stdout)
        self.assertTrue(result["B1"]["intended"])

    def test_feature_token_is_substituted_so_other_feature_fails_the_run(self):
        coverage = 'test "{selector}" = "features/pricing.feature" && ' + _copy_coverage()
        self._setting({"project": "features", "coverage": coverage})
        done = self._cli(str(self.repo), OTHER_FEATURE, str(self.behaviors))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.count("\n"), 1)
        result = json.loads(done.stdout)
        self.assertFalse(result["B1"]["intended"])
        self.assertTrue(result["B1"]["reason"].startswith("run failed"), result["B1"]["reason"])

    def test_timeout_argument_stops_the_run_and_names_the_seconds(self):
        self._setting({"project": "features", "coverage": "sleep 5 # {selector}"})
        done = self._cli(str(self.repo), PRICING_FEATURE, str(self.behaviors), "1")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.count("\n"), 1)
        result = json.loads(done.stdout)
        for bid in ("B1", "B2", "B3"):
            self.assertFalse(result[bid]["intended"], bid)
            self.assertIn("timed out after 1s", result[bid]["reason"], bid)

    def test_repo_without_setting_file_exits_two(self):
        done = self._cli(str(self.repo), PRICING_FEATURE, str(self.behaviors))
        self._assert_exit_two_silent_stdout(done)
        self.assertIn(".behavior-index.json", done.stderr)
        self.assertIn("in the repo", done.stderr)

    def test_blocked_setting_with_project_and_marker_exits_two_with_blocked(self):
        self._setting({"project": "features", "marker": "behavior", "coverage": _copy_coverage() + " # {selector}"})
        done = self._cli(str(self.repo), PRICING_FEATURE, str(self.behaviors))
        self._assert_exit_two_silent_stdout(done)
        self.assertIn("BLOCKED", done.stderr)

    def test_missing_behaviors_file_exits_two_and_names_the_file(self):
        self._passing_setting()
        missing = self.root / "missing.json"
        done = self._cli(str(self.repo), PRICING_FEATURE, str(missing))
        self._assert_exit_two_silent_stdout(done)
        self.assertIn("missing.json", done.stderr)

    def test_behaviors_file_with_invalid_json_exits_two(self):
        self._passing_setting()
        bad = self.root / "bad.json"
        bad.write_text("[", encoding="utf-8")
        done = self._cli(str(self.repo), PRICING_FEATURE, str(bad))
        self._assert_exit_two_silent_stdout(done)
        self.assertIn(str(bad), done.stderr)
        self.assertIn("cannot read behaviors file", done.stderr)

    def test_behaviors_file_that_is_an_object_not_a_list_exits_two(self):
        self._passing_setting()
        obj = self.root / "object.json"
        obj.write_text('{"id": "B1", "file": "app/pricing.py", "line": 7}', encoding="utf-8")
        done = self._cli(str(self.repo), PRICING_FEATURE, str(obj))
        self._assert_exit_two_silent_stdout(done)
        self.assertIn(str(obj), done.stderr)
        self.assertIn("must hold a JSON list", done.stderr)

    def test_behaviors_entry_that_is_incomplete_exits_two_naming_the_file_before_any_run(self):
        ran = self.repo / "ran.txt"
        self._setting({"project": "features", "coverage": "touch ran.txt && " + _copy_coverage() + " # {selector}"})
        good = {"id": "B1", "file": PRICING, "line": 7}
        bad_entries = {
            "no file": {"id": "B1", "line": 7},
            "no line": {"id": "B1", "file": PRICING},
            "no id": {"file": PRICING, "line": 7},
            "text line": {"id": "B1", "file": PRICING, "line": "7"},
            "true line": {"id": "B1", "file": PRICING, "line": True},
            "number file": {"id": "B1", "file": 5, "line": 7},
            "not an object": "B1",
        }
        for name, entry in bad_entries.items():
            with self.subTest(entry=name):
                if ran.exists():
                    ran.unlink()
                path = self.root / "incomplete.json"
                path.write_text(json.dumps([good, entry]), encoding="utf-8")
                done = self._cli(str(self.repo), PRICING_FEATURE, str(path))
                self._assert_exit_two_silent_stdout(done)
                self.assertNotIn("Traceback", done.stderr)
                self.assertIn(str(path), done.stderr)
                self.assertIn("entry 1", done.stderr)
                self.assertFalse(ran.exists(), "the coverage command must not run for a refused file")

    def test_wrong_argument_count_exits_two_with_usage(self):
        self._passing_setting()
        for args in (
            (str(self.repo), PRICING_FEATURE),
            (str(self.repo), PRICING_FEATURE, str(self.behaviors), "60", "extra"),
        ):
            with self.subTest(args=args):
                done = self._cli(*args)
                self._assert_exit_two_silent_stdout(done)
                self.assertIn("usage", done.stderr.lower())

    def test_non_positive_or_non_whole_timeout_exits_two(self):
        self._passing_setting()
        for value in ("abc", "0", "-5", "1.5", "", "+5"):
            with self.subTest(timeout=value):
                done = self._cli(str(self.repo), PRICING_FEATURE, str(self.behaviors), value)
                self._assert_exit_two_silent_stdout(done)
                self.assertNotIn("Traceback", done.stderr)
                self.assertIn(repr(value), done.stderr)
                self.assertIn("positive whole number", done.stderr)

    def test_run_leaves_behaviors_file_and_repo_folder_unchanged(self):
        self._passing_setting()
        before_bytes = self.behaviors.read_bytes()
        before_tree = _tree(self.repo)
        done = self._cli(str(self.repo), PRICING_FEATURE, str(self.behaviors))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.count("\n"), 1)
        self.assertEqual(set(json.loads(done.stdout)), {"B1", "B2", "B3"})
        self.assertEqual(self.behaviors.read_bytes(), before_bytes)
        self.assertEqual(_tree(self.repo), before_tree)

    def _ensure_settings_importable(self):
        """Put behavior_index on sys.path for in-process attribute_module.main imports, restored on cleanup."""
        saved_path = list(sys.path)
        self.addCleanup(sys.path.__setitem__, slice(None), saved_path)
        sys.path.insert(0, str(ATTRIBUTE_PATH.parent))
        if "settings" not in sys.modules:
            self.addCleanup(sys.modules.pop, "settings", None)

    def _main_with_stub_run(self, *args):
        """Call attribute.main in process with run_feature replaced by a recorder; return (status, stdout, calls)."""
        calls = []

        def stub_run_feature(setting, feature, cwd, timeout):
            calls.append({"feature": feature, "cwd": cwd, "timeout": timeout})
            return FeatureRun(False, "", "", "stub")

        self._passing_setting()
        self._ensure_settings_importable()
        out = io.StringIO()
        with mock.patch.object(attribute_module, "run_feature", stub_run_feature), contextlib.redirect_stdout(
            out
        ), contextlib.redirect_stderr(io.StringIO()):
            status = attribute_module.main(list(args))
        return status, out.getvalue(), calls

    def test_run_feature_gets_default_timeout_600_when_no_timeout_argument(self):
        status, out, calls = self._main_with_stub_run(str(self.repo), PRICING_FEATURE, str(self.behaviors))
        self.assertEqual(status, 0)
        self.assertEqual(out.count("\n"), 1)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["timeout"], 600)

    def test_run_feature_runs_in_the_repo_directory_for_the_given_feature(self):
        status, _, calls = self._main_with_stub_run(str(self.repo), PRICING_FEATURE, str(self.behaviors))
        self.assertEqual(status, 0)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["cwd"], str(self.repo))
        self.assertEqual(calls[0]["feature"], PRICING_FEATURE)

    def test_timeout_argument_is_passed_to_run_feature_as_int(self):
        status, _, calls = self._main_with_stub_run(str(self.repo), PRICING_FEATURE, str(self.behaviors), "7")
        self.assertEqual(status, 0)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["timeout"], 7)
        self.assertIsInstance(calls[0]["timeout"], int)

    def test_multi_digit_timeout_arguments_reach_run_feature_as_ints(self):
        for value, expected in (("600", 600), ("10", 10)):
            with self.subTest(timeout=value):
                status, _, calls = self._main_with_stub_run(
                    str(self.repo), PRICING_FEATURE, str(self.behaviors), value
                )
                self.assertEqual(status, 0)
                self.assertEqual(len(calls), 1)
                self.assertEqual(calls[0]["timeout"], expected)
                self.assertIsInstance(calls[0]["timeout"], int)

    def test_behaviors_file_with_non_ascii_id_is_read_as_utf8_under_c_locale(self):
        self._passing_setting()
        behavior = _miniapp_behaviors()[0]
        behavior["id"] = "caf\u00e9"
        path = self.root / "utf8-behaviors.json"
        path.write_bytes(json.dumps([behavior], ensure_ascii=False).encode("utf-8"))
        env = dict(os.environ, LC_ALL="C", PYTHONUTF8="0", PYTHONCOERCECLOCALE="0")
        done = self._cli(str(self.repo), PRICING_FEATURE, str(path), env=env)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.count("\n"), 1)
        self.assertIn("caf\u00e9", json.loads(done.stdout))

    def _lcov_path_from_stderr(self, done):
        """Return the path after the one lcov line on stderr, asserting the line shape."""
        lines = done.stderr.splitlines()
        self.assertEqual(len(lines), 1, done.stderr)
        self.assertTrue(lines[0].startswith("lcov: "), lines[0])
        path = lines[0][len("lcov: "):]
        return path

    def test_passing_run_names_the_lcov_file_on_stderr_with_fixture_text(self):
        self._passing_setting()
        done = self._cli(str(self.repo), PRICING_FEATURE, str(self.behaviors))
        self.assertEqual(done.returncode, 0, done.stderr)
        path = self._lcov_path_from_stderr(done)
        self.assertTrue(os.path.isabs(path), path)
        self.assertTrue(os.path.isfile(path), path)
        self.assertEqual(Path(path).read_text(encoding="utf-8"), EXPECTED_LCOV.read_text(encoding="utf-8"))
        self.assertEqual(done.stdout.count("\n"), 1)
        self.assertEqual(set(json.loads(done.stdout)), {"B1", "B2", "B3"})

    def test_lcov_path_on_stderr_is_the_path_the_command_saw(self):
        coverage = 'printf "%s" "$BEHAVIOR_LCOV" > seen_lcov.txt && ' + _copy_coverage() + " # {selector}"
        self._setting({"project": "features", "coverage": coverage})
        done = self._cli(str(self.repo), PRICING_FEATURE, str(self.behaviors))
        self.assertEqual(done.returncode, 0, done.stderr)
        path = self._lcov_path_from_stderr(done)
        seen = (self.repo / "seen_lcov.txt").read_text(encoding="utf-8")
        self.assertEqual(seen, path)

    def test_failed_run_names_a_lcov_path_that_does_not_exist(self):
        self._setting({"project": "features", "coverage": "exit 3 # {selector}"})
        done = self._cli(str(self.repo), PRICING_FEATURE, str(self.behaviors))
        self.assertEqual(done.returncode, 0, done.stderr)
        path = self._lcov_path_from_stderr(done)
        self.assertFalse(os.path.exists(path), path)
        self.assertEqual(done.stdout.count("\n"), 1)
        result = json.loads(done.stdout)
        self.assertEqual(set(result), {"B1", "B2", "B3"})
        for bid in ("B1", "B2", "B3"):
            self.assertFalse(result[bid]["intended"], bid)
            self.assertEqual(result[bid]["reason"], "run failed: exit 3", bid)

    def test_timed_out_run_still_names_one_lcov_path_on_stderr(self):
        self._setting({"project": "features", "coverage": "sleep 5 # {selector}"})
        done = self._cli(str(self.repo), PRICING_FEATURE, str(self.behaviors), "1")
        self.assertEqual(done.returncode, 0, done.stderr)
        self._lcov_path_from_stderr(done)
        self.assertEqual(done.stdout.count("\n"), 1)
        self.assertEqual(set(json.loads(done.stdout)), {"B1", "B2", "B3"})

    def test_refusals_exit_two_with_no_lcov_line_and_empty_stdout(self):
        passing = {"project": "features", "coverage": _copy_coverage() + " # {selector}"}
        blocked = {"project": "features", "marker": "behavior", "coverage": _copy_coverage() + " # {selector}"}
        bad_json = self.root / "bad.json"
        bad_json.write_text("[", encoding="utf-8")
        not_list = self.root / "object.json"
        not_list.write_text('{"id": "B1", "file": "app/pricing.py", "line": 7}', encoding="utf-8")
        missing = self.root / "missing.json"
        repo, feature, behaviors = str(self.repo), PRICING_FEATURE, str(self.behaviors)
        cases = [
            ("no setting file", None, (repo, feature, behaviors)),
            ("blocked setting", blocked, (repo, feature, behaviors)),
            ("missing behaviors file", passing, (repo, feature, str(missing))),
            ("invalid JSON behaviors file", passing, (repo, feature, str(bad_json))),
            ("behaviors file not a list", passing, (repo, feature, str(not_list))),
            ("one argument", passing, (repo, feature)),
            ("five arguments", passing, (repo, feature, behaviors, "60", "extra")),
        ]
        for value in ("abc", "0", "-5", "1.5", "", "+5"):
            cases.append(("timeout %r" % value, passing, (repo, feature, behaviors, value)))
        setting_path = self.repo / ".behavior-index.json"
        for label, obj, args in cases:
            with self.subTest(label):
                if obj is None:
                    setting_path.unlink(missing_ok=True)
                else:
                    self._setting(obj)
                done = self._cli(*args)
                self._assert_exit_two_silent_stdout(done)
                self._assert_no_lcov_line(done.stderr)

    def _write_dod(self, content):
        """Write <repo>/docs/DOD.md with the given text."""
        dod_path = self.repo / "docs" / "DOD.md"
        dod_path.parent.mkdir(parents=True, exist_ok=True)
        dod_path.write_text(content, encoding="utf-8")

    def _assert_no_lcov_line(self, stderr):
        """Assert stderr contains no lcov: diagnostic line."""
        lcov_lines = [line for line in stderr.splitlines() if line.startswith("lcov:")]
        self.assertEqual(lcov_lines, [], stderr)

    def _assert_exempt_dod_refusal(self, returncode, stdout, stderr, category):
        """Assert exempt docs/DOD.md refusal status, silent stdout, diagnostics, and no coverage run."""
        self.assertEqual(returncode, 2, stdout)
        self.assertEqual(stdout, "")
        self.assertIn("docs/DOD.md", stderr)
        self.assertIn("bdd-tests: N/A", stderr)
        self.assertIn(category, stderr)
        self._assert_no_lcov_line(stderr)
        self.assertEqual(list(self.run_folders.iterdir()), [], "coverage subprocess must not run for exempt repo")

    def test_main_refuses_all_exempt_dod_categories_without_calling_run_feature(self):
        # Arrange
        self._ensure_settings_importable()
        for category in ("target-absent", "covered-elsewhere", "repo-ruled-N/A"):
            with self.subTest(category=category):
                self._write_dod("- bdd-tests: N/A | category: %s\nStamp: v1\n" % category)
                calls = []
                out = io.StringIO()
                err = io.StringIO()

                def stub_run_feature(*args, **kwargs):
                    calls.append((args, kwargs))
                    return FeatureRun(False, "", "", "stub")

                # Act
                with mock.patch.object(attribute_module, "run_feature", stub_run_feature), contextlib.redirect_stdout(
                    out
                ), contextlib.redirect_stderr(err):
                    status = attribute_module.main([str(self.repo), PRICING_FEATURE, str(self.behaviors)])

                # Assert
                self._assert_exempt_dod_refusal(status, out.getvalue(), err.getvalue(), category)
                self.assertEqual(calls, [], "run_feature must not be called for exempt repo")

    def test_exempt_dod_repo_cli_refuses_without_running_coverage(self):
        # Arrange
        category = "target-absent"
        self._write_dod("- bdd-tests: N/A | category: %s\nStamp: v1\n" % category)

        # Act
        done = self._cli(str(self.repo), PRICING_FEATURE, str(self.behaviors))

        # Assert
        self._assert_exempt_dod_refusal(done.returncode, done.stdout, done.stderr, category)

    def test_exempt_dod_repo_cli_refuses_other_closed_na_category(self):
        # Arrange
        for category in ("covered-elsewhere", "repo-ruled-N/A"):
            with self.subTest(category=category):
                self._write_dod("- bdd-tests: N/A | category: %s\nStamp: v1\n" % category)

                # Act
                done = self._cli(str(self.repo), PRICING_FEATURE, str(self.behaviors))

                # Assert
                self._assert_exempt_dod_refusal(done.returncode, done.stdout, done.stderr, category)

    def test_malformed_dod_without_stamp_cli_exits_two_with_blocked(self):
        # Arrange
        self._write_dod("- bdd-tests: N/A | category: target-absent\n")

        # Act
        done = self._cli(str(self.repo), PRICING_FEATURE, str(self.behaviors))

        # Assert
        self._assert_exit_two_silent_stdout(done)
        self.assertTrue(done.stderr.startswith("BLOCKED:"), done.stderr)
        self._assert_no_lcov_line(done.stderr)

    def test_explicit_behavior_index_takes_precedence_over_exempt_dod(self):
        # Arrange
        self._write_dod("- bdd-tests: N/A | category: target-absent\nStamp: v1\n")
        self._passing_setting()

        # Act
        done = self._cli(str(self.repo), PRICING_FEATURE, str(self.behaviors))

        # Assert
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.count("\n"), 1)
        result = json.loads(done.stdout)
        self.assertEqual(set(result), {"B1", "B2", "B3"})
        for bid in ("B1", "B2", "B3"):
            self.assertTrue(result[bid]["intended"], bid)


if __name__ == "__main__":
    unittest.main()
