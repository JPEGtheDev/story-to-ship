"""Tests for behavior_index settings.py: parse .behavior-index.json for the index.

Every test builds its own temporary repo folder, writes (or omits) the setting
file, runs the seam, and checks the returned Setting or the raised
SettingBlocked. No git is needed.
"""

import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path

SETTINGS_PATH = Path(__file__).resolve().parent.parent / "settings.py"
FIXTURE_MINIAPP = Path(__file__).resolve().parent / "fixtures" / "miniapp"
SETTING_FILE = ".behavior-index.json"
COVERAGE = "python3 -m arc_tracer {selector}"


def _load_settings():
    """Load settings.py by file path, independent of the current directory."""
    spec = importlib.util.spec_from_file_location("settings", SETTINGS_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


settings = _load_settings()


def _write_setting(repo, text):
    (Path(repo) / SETTING_FILE).write_text(text, encoding="utf-8")


def _write_object(repo, obj):
    _write_setting(repo, json.dumps(obj))


def _make_features(repo):
    os.makedirs(Path(repo) / "features", exist_ok=True)


class SettingsLoadTest(unittest.TestCase):
    def test_project_setting_loads_kind_value_and_coverage(self):
        with tempfile.TemporaryDirectory() as tmp:
            _make_features(tmp)
            _write_object(tmp, {"project": "features", "coverage": COVERAGE})
            result = settings.load_setting(Path(tmp))
        self.assertEqual(result.kind, "project")
        self.assertEqual(result.value, "features")
        self.assertEqual(result.coverage, COVERAGE)

    def test_marker_setting_loads_marker_kind_and_tag(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_object(tmp, {"marker": "behavior", "coverage": COVERAGE})
            result = settings.load_setting(Path(tmp))
        self.assertEqual(result.kind, "marker")
        self.assertEqual(result.value, "behavior")
        self.assertEqual(result.coverage, COVERAGE)

    def test_absent_setting_file_gives_none_setting_without_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            _make_features(tmp)
            self.assertFalse((Path(tmp) / SETTING_FILE).exists())
            result = settings.load_setting(Path(tmp))
        self.assertEqual(result.kind, "none")
        self.assertEqual(result.value, "")
        self.assertEqual(result.coverage, "")

    def test_unknown_extra_keys_are_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            _make_features(tmp)
            _write_object(
                tmp,
                {"project": "features", "coverage": COVERAGE, "owner": "team-x", "retries": 3},
            )
            result = settings.load_setting(Path(tmp))
        self.assertEqual(result.kind, "project")
        self.assertEqual(result.value, "features")
        self.assertEqual(result.coverage, COVERAGE)

    def _assert_blocked(self, repo):
        with self.assertRaises(settings.SettingBlocked) as ctx:
            settings.load_setting(Path(repo))
        message = str(ctx.exception).strip()
        self.assertTrue(message, "SettingBlocked must carry a plain-words message")
        return message

    def test_project_and_marker_together_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            _make_features(tmp)
            _write_object(
                tmp,
                {"project": "features", "marker": "behavior", "coverage": COVERAGE},
            )
            message = self._assert_blocked(tmp)
        self.assertIn("project", message.lower())
        self.assertIn("marker", message.lower())

    def test_neither_project_nor_marker_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_object(tmp, {"coverage": COVERAGE})
            self._assert_blocked(tmp)

    def test_malformed_json_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_setting(tmp, '{"project": "features", "coverage": ')
            self._assert_blocked(tmp)

    def test_json_list_instead_of_object_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_object(tmp, ["project", "features", COVERAGE])
            self._assert_blocked(tmp)

    def test_json_string_instead_of_object_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_object(tmp, "features")
            self._assert_blocked(tmp)

    def test_empty_marker_string_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_object(tmp, {"marker": "", "coverage": COVERAGE})
            self._assert_blocked(tmp)

    def test_project_naming_missing_folder_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_object(tmp, {"project": "features", "coverage": COVERAGE})
            message = self._assert_blocked(tmp)
        self.assertIn("features", message)

    def test_empty_project_string_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            _make_features(tmp)
            _write_object(tmp, {"project": "", "coverage": COVERAGE})
            self._assert_blocked(tmp)

    def test_empty_coverage_string_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            _make_features(tmp)
            _write_object(tmp, {"project": "features", "coverage": ""})
            self._assert_blocked(tmp)

    def test_missing_coverage_key_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            _make_features(tmp)
            _write_object(tmp, {"project": "features"})
            message = self._assert_blocked(tmp)
        self.assertIn("coverage", message.lower())

    def test_coverage_without_selector_token_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            _make_features(tmp)
            _write_object(tmp, {"project": "features", "coverage": "python3 -m arc_tracer"})
            message = self._assert_blocked(tmp)
        self.assertIn("selector", message.lower())


class SelectorTest(unittest.TestCase):
    def test_selector_of_project_setting_replaces_token_with_folder_path(self):
        setting = settings.Setting("project", "features", COVERAGE)
        self.assertEqual(settings.selector(setting), "python3 -m arc_tracer features")

    def test_selector_of_marker_setting_replaces_token_with_tag(self):
        setting = settings.Setting("marker", "behavior", "run-tagged {selector}")
        self.assertEqual(settings.selector(setting), "run-tagged behavior")

    def test_selector_replaces_every_occurrence_of_token(self):
        setting = settings.Setting(
            "project", "features", "cov {selector} --also {selector}"
        )
        self.assertEqual(settings.selector(setting), "cov features --also features")

    def test_selector_of_none_setting_is_empty_string(self):
        setting = settings.Setting("none", "", "")
        self.assertEqual(settings.selector(setting), "")
        with tempfile.TemporaryDirectory() as tmp:
            loaded = settings.load_setting(Path(tmp))
        self.assertEqual(loaded.kind, "none")
        self.assertEqual(settings.selector(loaded), "")


class MiniappFixtureTest(unittest.TestCase):
    def test_miniapp_fixture_loads_project_features_and_arc_tracer_selector(self):
        result = settings.load_setting(FIXTURE_MINIAPP)
        self.assertEqual(result.kind, "project")
        self.assertEqual(result.value, "features")
        self.assertEqual(settings.selector(result), "python3 -m arc_tracer features")


if __name__ == "__main__":
    unittest.main()
