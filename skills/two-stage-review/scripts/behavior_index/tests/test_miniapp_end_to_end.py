"""End-to-end tests for the mini app: attribute.py runs the setting's own coverage command.

Each test copies the mini app fixture into a temporary folder, runs attribute.py
on features/pricing.feature through the command line, and checks the verdicts.
The coverage command in the fixture's setting file runs the repo's own feature
test under arc_tracer.py and finds the tracer through the ARC_TRACER variable
that these tests set. Nothing is left behind in the temporary folder tree.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

BEHAVIOR_INDEX = Path(__file__).resolve().parent.parent
ATTRIBUTE_PATH = BEHAVIOR_INDEX / "attribute.py"
ARC_TRACER_PATH = BEHAVIOR_INDEX / "arc_tracer.py"
FIXTURE_MINIAPP = Path(__file__).resolve().parent / "fixtures" / "miniapp"
EXPECTED_UNCLAIMED = FIXTURE_MINIAPP / "expected" / "effect_log_unclaimed.json"
FEATURE = "features/pricing.feature"
FEATURE_TEST = Path("head") / "tests" / "test_pricing_features.py"
FAKES = Path("head") / "app" / "fakes.py"
STORE_CLAIM = 'claim(log, "store.write last_price")\n'
NOTIFY_CLAIM = 'claim(log, "notifier.notify priced")\n'
LOG_SWITCH = 'os.environ.get("EFFECT_LOG")'
NOTIFY_RECORD = (
    '        self._log.append({"effect": "notifier.notify " + event, "claimed": False})\n'
)
UNCLAIMED_REASON = "unclaimed effect: notifier.notify priced"
LOG_MISSING_REASON = "effect log missing or unreadable"
INTENDED_REASON = "executed by a passing feature run"
TIMEOUT_SECONDS = 60


class MiniappEndToEndTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="miniapp-e2e-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.repo = self.root / "repo"
        shutil.copytree(
            FIXTURE_MINIAPP, self.repo, ignore=shutil.ignore_patterns("__pycache__")
        )
        answer = json.loads((FIXTURE_MINIAPP / "answer.json").read_text(encoding="utf-8"))
        self.behaviors = self.root / "behaviors.json"
        self.behaviors.write_text(json.dumps(answer["behaviors"]), encoding="utf-8")

    def _edit_copy(self, relative, old, new):
        """Replace old with new in one file of the copied repo; fail if old is absent."""
        path = self.repo / relative
        text = path.read_text(encoding="utf-8")
        self.assertIn(old, text)
        path.write_text(text.replace(old, new, 1), encoding="utf-8")

    def _env(self, **extra):
        env = dict(os.environ, ARC_TRACER=str(ARC_TRACER_PATH), PYTHONDONTWRITEBYTECODE="1")
        env.update(extra)
        return env

    def _forget_run_folder(self, stderr):
        """Delete the folder that attribute.py names on its 'lcov: <path>' stderr line."""
        for line in stderr.splitlines():
            if line.startswith("lcov: "):
                self.addCleanup(shutil.rmtree, str(Path(line[len("lcov: "):]).parent), True)

    def _attribute(self):
        """Run attribute.py on the copied repo and return the parsed verdicts."""
        proc = subprocess.run(
            [sys.executable, str(ATTRIBUTE_PATH), str(self.repo), FEATURE,
             str(self.behaviors), str(TIMEOUT_SECONDS)],
            cwd=str(self.root),
            env=self._env(),
            capture_output=True,
            text=True,
            timeout=TIMEOUT_SECONDS + 30,
        )
        self._forget_run_folder(proc.stderr)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.count("\n"), 1, proc.stdout)
        return json.loads(proc.stdout)

    def test_feature_test_claiming_every_effect_marks_b1_b2_and_b3_intended(self):
        self._edit_copy(FEATURE_TEST, STORE_CLAIM, STORE_CLAIM + "        " + NOTIFY_CLAIM)
        result = self._attribute()
        self.assertEqual(sorted(result), ["B1", "B2", "B3"])
        for behavior_id in ("B1", "B2", "B3"):
            self.assertEqual(
                result[behavior_id], {"intended": True, "reason": INTENDED_REASON}
            )

    def test_unclaimed_notify_effect_marks_every_behavior_not_intended(self):
        result = self._attribute()
        self.assertEqual(sorted(result), ["B1", "B2", "B3"])
        for behavior_id in ("B1", "B2", "B3"):
            self.assertEqual(
                result[behavior_id], {"intended": False, "reason": UNCLAIMED_REASON}
            )

    def test_feature_test_that_writes_no_effect_log_marks_every_behavior_not_intended(self):
        self._edit_copy(FEATURE_TEST, LOG_SWITCH, "None")
        result = self._attribute()
        for behavior_id in ("B1", "B2", "B3"):
            self.assertEqual(
                result[behavior_id], {"intended": False, "reason": LOG_MISSING_REASON}
            )

    def test_feature_test_log_equals_the_expected_unclaimed_log(self):
        log_path = self.root / "effects.json"
        proc = subprocess.run(
            [sys.executable, "-m", "unittest", "tests.test_pricing_features"],
            cwd=str(self.repo / "head"),
            env=self._env(EFFECT_LOG=str(log_path)),
            capture_output=True,
            text=True,
            timeout=TIMEOUT_SECONDS,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        actual = json.loads(log_path.read_text(encoding="utf-8"))
        expected = json.loads(EXPECTED_UNCLAIMED.read_text(encoding="utf-8"))
        self.assertEqual(actual, expected)

    def test_fake_notifier_that_stops_recording_changes_the_feature_log(self):
        self._edit_copy(FAKES, NOTIFY_RECORD, "        pass\n")
        log_path = self.root / "effects.json"
        subprocess.run(
            [sys.executable, "-m", "unittest", "tests.test_pricing_features"],
            cwd=str(self.repo / "head"),
            env=self._env(EFFECT_LOG=str(log_path)),
            capture_output=True,
            text=True,
            timeout=TIMEOUT_SECONDS,
            check=True,
        )
        actual = json.loads(log_path.read_text(encoding="utf-8"))
        expected = json.loads(EXPECTED_UNCLAIMED.read_text(encoding="utf-8"))
        self.assertNotEqual(actual, expected)
        self.assertEqual([entry["effect"] for entry in actual], ["store.write last_price"])


if __name__ == "__main__":
    unittest.main()
