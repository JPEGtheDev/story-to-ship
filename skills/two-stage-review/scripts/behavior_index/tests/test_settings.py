"""Tests for behavior_index settings.py: parse .behavior-index.json for the index.

Every test builds its own temporary repo folder, writes (or omits) the setting
file, runs the seam, and checks the returned Setting or the raised
SettingBlocked. No git is needed.
"""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SETTINGS_PATH = Path(__file__).resolve().parent.parent / "settings.py"
FIXTURE_MINIAPP = Path(__file__).resolve().parent / "fixtures" / "miniapp"
SETTING_FILE = ".behavior-index.json"
COVERAGE = "python3 -m arc_tracer {selector}"
MINIAPP_COVERAGE = (
    'test -f {selector} && cd head && python3 "$ARC_TRACER" . "$BEHAVIOR_LCOV"'
    " -- tests.test_pricing_features"
)
PROJECT_OUTSIDE_MESSAGE = (
    "project must be a folder inside the repo, not an absolute path or one with .."
)


def _load_settings():
    """Load settings.py by file path, independent of the current directory."""
    spec = importlib.util.spec_from_file_location("settings", SETTINGS_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


settings = _load_settings()


DOD_REL_PATH = Path("docs") / "DOD.md"
FULL_CANON_DOD = (
    "---\n"
    'title: "Definition of Done"\n'
    "domain: cross-cutting\n"
    "related:\n"
    '  - "INDEX.md"\n'
    "---\n"
    "\n"
    "Ratified against DOD_TAXONOMY.md v1.\n"
    "- bdd-tests: N/A | category: target-absent | repo ships Markdown skills |\n"
    "  process docs without a runnable product\n"
    "- performance-spend-budgets: CONDITIONAL | trigger: diff modifies any file\n"
    "  under skills/\n"
    "- 2-stage-review: ALWAYS\n"
    "- rollback-release-criteria: N/A | category: covered-elsewhere | git revert\n"
    "  is the standing rollback mechanism\n"
    "Stamp: v1\n"
)


def _write_setting(repo, text):
    (Path(repo) / SETTING_FILE).write_text(text, encoding="utf-8")


def _write_object(repo, obj):
    _write_setting(repo, json.dumps(obj))


def _make_features(repo):
    os.makedirs(Path(repo) / "features", exist_ok=True)


def _write_dod(repo, text):
    path = Path(repo) / DOD_REL_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _write_dod_bytes(repo, data):
    path = Path(repo) / DOD_REL_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


class _BlockedSettingTestCase(unittest.TestCase):
    """Shared assertion helper for tests expecting load_setting to raise SettingBlocked."""

    def _assert_blocked(self, repo):
        with self.assertRaises(settings.SettingBlocked) as ctx:
            settings.load_setting(Path(repo))
        message = str(ctx.exception).strip()
        self.assertTrue(message, "SettingBlocked must carry a plain-words message")
        return message


class SettingsLoadTest(_BlockedSettingTestCase):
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

    def test_project_and_marker_together_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            _make_features(tmp)
            _write_object(
                tmp,
                {"project": "features", "marker": "behavior", "coverage": COVERAGE},
            )
            message = self._assert_blocked(tmp)
        self.assertEqual(message, "both project and marker are set; use one")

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

    def test_setting_path_that_is_a_directory_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.mkdir(Path(tmp) / SETTING_FILE)
            message = self._assert_blocked(tmp)
        self.assertIn(SETTING_FILE + " cannot be read", message)

    def test_unreadable_setting_file_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_object(tmp, {"marker": "behavior", "coverage": COVERAGE})
            path = Path(tmp) / SETTING_FILE
            os.chmod(path, 0)
            try:
                if os.access(path, os.R_OK):
                    self.skipTest("file permissions are not enforced for this user")
                message = self._assert_blocked(tmp)
            finally:
                os.chmod(path, 0o600)
        self.assertIn(SETTING_FILE + " cannot be read", message)

    def test_non_string_marker_is_called_not_a_string(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_object(tmp, {"marker": 3, "coverage": COVERAGE})
            message = self._assert_blocked(tmp)
        self.assertEqual(message, "marker must be a string; set a non-empty tag")

    def test_non_string_project_is_called_not_a_string(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_object(tmp, {"project": ["features"], "coverage": COVERAGE})
            message = self._assert_blocked(tmp)
        self.assertEqual(message, "project must be a string; name a folder under the repo")

    def test_absolute_project_path_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_object(tmp, {"project": str(Path(tmp)), "coverage": COVERAGE})
            message = self._assert_blocked(tmp)
        self.assertEqual(message, PROJECT_OUTSIDE_MESSAGE)

    def test_parent_folder_project_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            for project in ("..", "features/../..", "../elsewhere"):
                with self.subTest(project=project):
                    _write_object(tmp, {"project": project, "coverage": COVERAGE})
                    message = self._assert_blocked(tmp)
                    self.assertEqual(message, PROJECT_OUTSIDE_MESSAGE)

    def test_empty_marker_string_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_object(tmp, {"marker": "", "coverage": COVERAGE})
            self._assert_blocked(tmp)

    def test_project_naming_missing_folder_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_object(tmp, {"project": "features", "coverage": COVERAGE})
            message = self._assert_blocked(tmp)
        self.assertEqual(message, "project folder features does not exist under the repo")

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
        self.assertEqual(message, "coverage is missing or empty; set a coverage command")

    def test_coverage_without_selector_token_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            _make_features(tmp)
            _write_object(tmp, {"project": "features", "coverage": "python3 -m arc_tracer"})
            message = self._assert_blocked(tmp)
        self.assertEqual(
            message, "coverage has no {selector} token; add {selector} where the selector goes"
        )


class MiniappFixtureTest(unittest.TestCase):
    def test_miniapp_fixture_loads_project_kind_and_features_value(self):
        result = settings.load_setting(FIXTURE_MINIAPP)
        self.assertEqual(result.kind, "project")
        self.assertEqual(result.value, "features")


def _run_cli(args, cwd):
    """Run settings.py as a script with args from cwd; return the completed process."""
    return subprocess.run(
        [sys.executable, str(SETTINGS_PATH)] + [str(arg) for arg in args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
    )


class CommandLineTest(unittest.TestCase):
    def _assert_one_json_line(self, proc):
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stderr, "")
        self.assertTrue(proc.stdout.endswith("\n"))
        self.assertEqual(proc.stdout.count("\n"), 1, "stdout must be one line")
        return json.loads(proc.stdout)

    def _assert_blocked_run(self, proc):
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(proc.stdout, "")
        self.assertTrue(
            proc.stderr.startswith("BLOCKED: "),
            "stderr must start with BLOCKED: but was %r" % proc.stderr,
        )

    def test_miniapp_fixture_prints_project_kind_with_fixture_values(self):
        fixture = json.loads(
            (FIXTURE_MINIAPP / SETTING_FILE).read_text(encoding="utf-8")
        )
        with tempfile.TemporaryDirectory() as cwd:
            proc = _run_cli([FIXTURE_MINIAPP], cwd)
        obj = self._assert_one_json_line(proc)
        self.assertEqual(obj["kind"], "project")
        self.assertEqual(obj["value"], fixture["project"])
        self.assertEqual(obj["value"], "features")
        self.assertEqual(obj["coverage"], fixture["coverage"])
        self.assertEqual(obj["coverage"], MINIAPP_COVERAGE)

    def test_setting_path_that_is_a_directory_prints_blocked_and_exits_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.mkdir(Path(tmp) / SETTING_FILE)
            proc = _run_cli([tmp], tmp)
        self._assert_blocked_run(proc)

    def test_marker_setting_prints_marker_kind_and_tag(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_object(tmp, {"marker": "behavior", "coverage": COVERAGE})
            proc = _run_cli([tmp], tmp)
        obj = self._assert_one_json_line(proc)
        self.assertEqual(obj, {"kind": "marker", "value": "behavior", "coverage": COVERAGE})

    def test_absent_setting_file_prints_none_kind_with_empty_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            _make_features(tmp)
            proc = _run_cli([tmp], tmp)
        obj = self._assert_one_json_line(proc)
        self.assertEqual(obj, {"kind": "none", "value": "", "coverage": ""})

    def test_project_and_marker_together_prints_blocked_and_exits_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            _make_features(tmp)
            _write_object(
                tmp,
                {"project": "features", "marker": "behavior", "coverage": COVERAGE},
            )
            proc = _run_cli([tmp], tmp)
        self._assert_blocked_run(proc)

    def test_malformed_json_prints_blocked_and_exits_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_setting(tmp, '{"project": "features", "coverage": ')
            proc = _run_cli([tmp], tmp)
        self._assert_blocked_run(proc)

    def test_empty_coverage_string_prints_blocked_and_exits_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            _make_features(tmp)
            _write_object(tmp, {"project": "features", "coverage": ""})
            proc = _run_cli([tmp], tmp)
        self._assert_blocked_run(proc)

    def test_project_naming_missing_folder_prints_blocked_and_exits_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_object(tmp, {"project": "features", "coverage": COVERAGE})
            proc = _run_cli([tmp], tmp)
        self._assert_blocked_run(proc)

    def test_no_argument_prints_usage_to_stderr_and_exits_two(self):
        with tempfile.TemporaryDirectory() as cwd:
            proc = _run_cli([], cwd)
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(proc.stdout, "")
        self.assertIn("usage", proc.stderr.lower())

    def test_two_arguments_print_usage_to_stderr_and_exit_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = _run_cli([tmp, tmp], tmp)
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(proc.stdout, "")
        self.assertIn("usage", proc.stderr.lower())

    def test_blocked_stderr_is_prefix_plus_load_setting_message(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_setting(tmp, '{"project": "features", "coverage": ')
            with self.assertRaises(settings.SettingBlocked) as ctx:
                settings.load_setting(Path(tmp))
            expected_message = str(ctx.exception)
            proc = _run_cli([tmp], tmp)
        self._assert_blocked_run(proc)
        self.assertEqual(proc.stderr.rstrip("\n"), "BLOCKED: " + expected_message)

    def test_output_does_not_depend_on_current_directory(self):
        with tempfile.TemporaryDirectory() as cwd:
            from_temp = _run_cli([FIXTURE_MINIAPP], cwd)
        from_repo = _run_cli([FIXTURE_MINIAPP], FIXTURE_MINIAPP)
        self._assert_one_json_line(from_temp)
        self._assert_one_json_line(from_repo)
        self.assertEqual(from_temp.stdout, from_repo.stdout)

    def test_no_argument_usage_is_exactly_one_newline_terminated_line(self):
        with tempfile.TemporaryDirectory() as cwd:
            proc = _run_cli([], cwd)
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(proc.stderr, "usage: settings.py <repo>\n")

    def test_blocked_stderr_is_one_newline_terminated_blocked_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_setting(tmp, '{"project": "features", "coverage": ')
            proc = _run_cli([tmp], tmp)
        self._assert_blocked_run(proc)
        self.assertTrue(proc.stderr.endswith("\n"))
        self.assertEqual(proc.stderr.count("\n"), 1)

    def test_miniapp_stdout_keys_come_in_kind_value_coverage_order(self):
        with tempfile.TemporaryDirectory() as cwd:
            proc = _run_cli([FIXTURE_MINIAPP], cwd)
        self._assert_one_json_line(proc)
        self.assertTrue(proc.stdout.startswith('{"kind"'))
        pairs = json.loads(proc.stdout, object_pairs_hook=list)
        self.assertEqual([key for key, _ in pairs], ["kind", "value", "coverage"])

    def test_non_ascii_marker_tag_is_escaped_to_ascii_stdout(self):
        # The setting file holds the literal UTF-8 character; the test source
        # itself stays ASCII by spelling it with the \u00e9 escape.
        tag = "caf\u00e9"
        with tempfile.TemporaryDirectory() as tmp:
            _write_setting(
                tmp,
                json.dumps({"marker": tag, "coverage": COVERAGE}, ensure_ascii=False),
            )
            proc = _run_cli([tmp], tmp)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue(proc.stdout.isascii())
        obj = json.loads(proc.stdout)
        self.assertEqual(obj["value"], tag)

    def test_dod_target_absent_prints_exempt_json_with_expected_key_order(self):
        # Arrange
        expected_obj = {"kind": "exempt", "value": "target-absent", "coverage": ""}
        expected_keys = ["kind", "value", "coverage"]
        content = "- bdd-tests: N/A | category: target-absent\nStamp: v1\n"
        with tempfile.TemporaryDirectory() as tmp:
            _write_dod(tmp, content)
            # Act
            proc = _run_cli([tmp], tmp)
        # Assert
        obj = self._assert_one_json_line(proc)
        self.assertEqual(obj, expected_obj)
        pairs = json.loads(proc.stdout, object_pairs_hook=list)
        self.assertEqual([key for key, _ in pairs], expected_keys)

    def test_dod_missing_stamp_prints_blocked_and_exits_two(self):
        # Arrange
        content = "- bdd-tests: N/A | category: target-absent\n"
        with tempfile.TemporaryDirectory() as tmp:
            _write_dod(tmp, content)
            # Act
            proc = _run_cli([tmp], tmp)
        # Assert
        self._assert_blocked_run(proc)

    def test_dod_invalid_na_category_prints_blocked_and_exits_two(self):
        # Arrange
        content = "- bdd-tests: N/A | category: custom-reason\nStamp: v1\n"
        with tempfile.TemporaryDirectory() as tmp:
            _write_dod(tmp, content)
            # Act
            proc = _run_cli([tmp], tmp)
        # Assert
        self._assert_blocked_run(proc)

    def test_dod_directory_prints_blocked_and_exits_two(self):
        # Arrange
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / DOD_REL_PATH).mkdir(parents=True, exist_ok=True)
            # Act
            proc = _run_cli([tmp], tmp)
        # Assert
        self._assert_blocked_run(proc)

    def test_dod_non_utf8_bytes_prints_blocked_and_exits_two(self):
        # Arrange
        raw_bytes = b"- bdd-tests: N/A | category: target-absent\n\xff\xfe\nStamp: v1\n"
        with tempfile.TemporaryDirectory() as tmp:
            _write_dod_bytes(tmp, raw_bytes)
            # Act
            proc = _run_cli([tmp], tmp)
        # Assert
        self._assert_blocked_run(proc)


class DodCanonExemptionTest(_BlockedSettingTestCase):
    def test_load_setting_dod_target_absent_sets_exempt_setting(self):
        # Arrange
        expected = settings.Setting("exempt", "target-absent", "")
        content = "- bdd-tests: N/A | category: target-absent\nStamp: v1\n"
        with tempfile.TemporaryDirectory() as tmp:
            _write_dod(tmp, content)
            # Act
            result = settings.load_setting(Path(tmp))
        # Assert
        self.assertEqual(result, expected)

    def test_load_setting_dod_covered_elsewhere_sets_exempt_setting(self):
        # Arrange
        expected = settings.Setting("exempt", "covered-elsewhere", "")
        content = "- bdd-tests: N/A | category: covered-elsewhere\nStamp: v1\n"
        with tempfile.TemporaryDirectory() as tmp:
            _write_dod(tmp, content)
            # Act
            result = settings.load_setting(Path(tmp))
        # Assert
        self.assertEqual(result, expected)

    def test_load_setting_dod_repo_ruled_na_sets_exempt_setting(self):
        # Arrange
        expected = settings.Setting("exempt", "repo-ruled-N/A", "")
        content = "- bdd-tests: N/A | category: repo-ruled-N/A\nStamp: v1\n"
        with tempfile.TemporaryDirectory() as tmp:
            _write_dod(tmp, content)
            # Act
            result = settings.load_setting(Path(tmp))
        # Assert
        self.assertEqual(result, expected)

    def test_load_setting_dod_full_canon_with_frontmatter_and_pipe_is_exempt(self):
        # Arrange
        expected = settings.Setting("exempt", "target-absent", "")
        with tempfile.TemporaryDirectory() as tmp:
            _write_dod(tmp, FULL_CANON_DOD)
            # Act
            result = settings.load_setting(Path(tmp))
        # Assert
        self.assertEqual(result, expected)

    def test_load_setting_explicit_project_overrides_dod_exemption(self):
        # Arrange
        expected = settings.Setting("project", "features", COVERAGE)
        dod_content = "- bdd-tests: N/A | category: target-absent\nStamp: v1\n"
        with tempfile.TemporaryDirectory() as tmp:
            _make_features(tmp)
            _write_object(tmp, {"project": "features", "coverage": COVERAGE})
            _write_dod(tmp, dod_content)
            # Act
            result = settings.load_setting(Path(tmp))
        # Assert
        self.assertEqual(result, expected)

    def test_load_setting_dod_bdd_tests_always_yields_none_setting(self):
        # Arrange
        expected = settings.Setting("none", "", "")
        content = "- bdd-tests: ALWAYS\nStamp: v1\n"
        with tempfile.TemporaryDirectory() as tmp:
            _write_dod(tmp, content)
            # Act
            result = settings.load_setting(Path(tmp))
        # Assert
        self.assertEqual(result, expected)

    def test_load_setting_dod_bdd_tests_conditional_yields_none_setting(self):
        # Arrange
        expected = settings.Setting("none", "", "")
        content = "- bdd-tests: CONDITIONAL | trigger: diff touches src/\nStamp: v1\n"
        with tempfile.TemporaryDirectory() as tmp:
            _write_dod(tmp, content)
            # Act
            result = settings.load_setting(Path(tmp))
        # Assert
        self.assertEqual(result, expected)

    def test_load_setting_dod_omitting_bdd_tests_yields_none_setting(self):
        # Arrange
        expected = settings.Setting("none", "", "")
        content = "- 2-stage-review: ALWAYS\nStamp: v1\n"
        with tempfile.TemporaryDirectory() as tmp:
            _write_dod(tmp, content)
            # Act
            result = settings.load_setting(Path(tmp))
        # Assert
        self.assertEqual(result, expected)

    def test_load_setting_dod_missing_stamp_is_blocked(self):
        # Arrange
        content = "- bdd-tests: N/A | category: target-absent\n"
        with tempfile.TemporaryDirectory() as tmp:
            _write_dod(tmp, content)
            # Act & Assert
            self._assert_blocked(tmp)

    def test_load_setting_dod_stamp_v0_is_blocked(self):
        # Arrange
        content = "- bdd-tests: N/A | category: target-absent\nStamp: v0\n"
        with tempfile.TemporaryDirectory() as tmp:
            _write_dod(tmp, content)
            # Act & Assert
            self._assert_blocked(tmp)

    def test_load_setting_dod_duplicate_stamp_in_body_is_blocked(self):
        # Arrange
        content = "Stamp: v1\n- bdd-tests: N/A | category: target-absent\nStamp: v1\n"
        with tempfile.TemporaryDirectory() as tmp:
            _write_dod(tmp, content)
            # Act & Assert
            self._assert_blocked(tmp)

    def test_load_setting_dod_trailing_non_blank_after_stamp_is_blocked(self):
        # Arrange
        content = "- bdd-tests: N/A | category: target-absent\nStamp: v1\nextra\n"
        with tempfile.TemporaryDirectory() as tmp:
            _write_dod(tmp, content)
            # Act & Assert
            self._assert_blocked(tmp)

    def test_load_setting_dod_empty_file_is_blocked(self):
        # Arrange
        content = ""
        with tempfile.TemporaryDirectory() as tmp:
            _write_dod(tmp, content)
            # Act & Assert
            self._assert_blocked(tmp)

    def test_load_setting_dod_unclosed_frontmatter_is_blocked(self):
        # Arrange
        content = (
            "---\n"
            'title: "Definition of Done"\n'
            "- bdd-tests: N/A | category: target-absent\n"
            "Stamp: v1\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            _write_dod(tmp, content)
            # Act & Assert
            self._assert_blocked(tmp)

    def test_load_setting_dod_bullet_missing_colon_is_blocked(self):
        # Arrange
        content = "- bdd-tests\nStamp: v1\n"
        with tempfile.TemporaryDirectory() as tmp:
            _write_dod(tmp, content)
            # Act & Assert
            self._assert_blocked(tmp)

    def test_load_setting_dod_non_kebab_key_is_blocked(self):
        # Arrange
        content = "- bdd_tests: ALWAYS\nStamp: v1\n"
        with tempfile.TemporaryDirectory() as tmp:
            _write_dod(tmp, content)
            # Act & Assert
            self._assert_blocked(tmp)

    def test_load_setting_dod_orphan_indented_continuation_is_blocked(self):
        # Arrange
        content = (
            "Ratified against DOD_TAXONOMY.md v1.\n"
            "  orphan continuation\n"
            "- bdd-tests: N/A | category: target-absent\n"
            "Stamp: v1\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            _write_dod(tmp, content)
            # Act & Assert
            self._assert_blocked(tmp)

    def test_load_setting_dod_non_bullet_ruling_line_is_blocked(self):
        # Arrange
        content = "bdd-tests: N/A | category: target-absent\nStamp: v1\n"
        with tempfile.TemporaryDirectory() as tmp:
            _write_dod(tmp, content)
            # Act & Assert
            self._assert_blocked(tmp)

    def test_load_setting_dod_whitespace_only_trigger_is_blocked(self):
        # Arrange
        content = "- bdd-tests: CONDITIONAL | trigger:   \nStamp: v1\n"
        with tempfile.TemporaryDirectory() as tmp:
            _write_dod(tmp, content)
            # Act & Assert
            self._assert_blocked(tmp)

    def test_load_setting_dod_na_missing_category_is_blocked(self):
        # Arrange
        content = "- bdd-tests: N/A\nStamp: v1\n"
        with tempfile.TemporaryDirectory() as tmp:
            _write_dod(tmp, content)
            # Act & Assert
            self._assert_blocked(tmp)

    def test_load_setting_dod_invalid_na_category_is_blocked(self):
        # Arrange
        content = "- bdd-tests: N/A | category: custom-reason\nStamp: v1\n"
        with tempfile.TemporaryDirectory() as tmp:
            _write_dod(tmp, content)
            # Act & Assert
            self._assert_blocked(tmp)

    def test_load_setting_dod_trailing_non_pipe_text_after_category_is_blocked(self):
        # Arrange
        content = "- bdd-tests: N/A | category: target-absent extra\nStamp: v1\n"
        with tempfile.TemporaryDirectory() as tmp:
            _write_dod(tmp, content)
            # Act & Assert
            self._assert_blocked(tmp)

    def test_load_setting_dod_bare_trailing_pipe_empty_elaboration_is_blocked(self):
        # Arrange
        content = "- bdd-tests: N/A | category: target-absent |   \nStamp: v1\n"
        with tempfile.TemporaryDirectory() as tmp:
            _write_dod(tmp, content)
            # Act & Assert
            self._assert_blocked(tmp)

    def test_load_setting_dod_duplicate_bdd_tests_ruling_is_blocked(self):
        # Arrange
        content = (
            "- bdd-tests: N/A | category: target-absent\n"
            "- bdd-tests: ALWAYS\n"
            "Stamp: v1\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            _write_dod(tmp, content)
            # Act & Assert
            self._assert_blocked(tmp)

    def test_load_setting_dod_directory_at_path_is_blocked(self):
        # Arrange
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / DOD_REL_PATH).mkdir(parents=True, exist_ok=True)
            # Act & Assert
            self._assert_blocked(tmp)

    def test_load_setting_dod_non_utf8_bytes_is_blocked(self):
        # Arrange
        raw_bytes = b"- bdd-tests: N/A | category: target-absent\n\xff\xfe\nStamp: v1\n"
        with tempfile.TemporaryDirectory() as tmp:
            _write_dod_bytes(tmp, raw_bytes)
            # Act & Assert
            self._assert_blocked(tmp)

    def test_load_setting_dod_unreadable_file_is_blocked(self):
        # Arrange
        content = "- bdd-tests: N/A | category: target-absent\nStamp: v1\n"
        with tempfile.TemporaryDirectory() as tmp:
            _write_dod(tmp, content)
            path = Path(tmp) / DOD_REL_PATH
            os.chmod(path, 0)
            try:
                if os.access(path, os.R_OK):
                    self.skipTest("file permissions are not enforced for this user")
                # Act & Assert
                self._assert_blocked(tmp)
            finally:
                os.chmod(path, 0o600)

    def test_load_setting_dod_trailing_blank_lines_after_stamp_are_accepted(self):
        # Arrange
        expected = settings.Setting("exempt", "target-absent", "")
        content = "- bdd-tests: N/A | category: target-absent\nStamp: v1\n\n   \n"
        with tempfile.TemporaryDirectory() as tmp:
            _write_dod(tmp, content)
            # Act
            result = settings.load_setting(Path(tmp))
        # Assert
        self.assertEqual(result, expected)

    def test_load_setting_dod_indented_line_after_blank_line_is_blocked(self):
        # Arrange
        content = (
            "- bdd-tests: N/A | category: target-absent\n"
            "\n"
            "  indented continuation after blank line\n"
            "Stamp: v1\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            _write_dod(tmp, content)
            # Act
            with self.assertRaises(settings.SettingBlocked) as ctx:
                settings.load_setting(Path(tmp))
        # Assert
        self.assertIn("orphan continuation", str(ctx.exception))

    def test_load_setting_dod_malformed_ruling_after_valid_bdd_tests_is_blocked(self):
        # Arrange
        content = (
            "- bdd-tests: N/A | category: target-absent\n"
            "- 2-stage-review: INVALID\n"
            "Stamp: v1\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            _write_dod(tmp, content)
            # Act
            with self.assertRaises(settings.SettingBlocked) as ctx:
                settings.load_setting(Path(tmp))
        # Assert
        self.assertIn("invalid form", str(ctx.exception))


def _load_setting_or_fail(test, repo):
    """Return load_setting for repo, or fail the test with a plain assertion if it blocks."""
    try:
        return settings.load_setting(Path(repo))
    except settings.SettingBlocked as error:
        test.fail("load_setting blocked the file: %s" % error)


class TestFoldersReadTest(unittest.TestCase):
    def _assert_test_folders_blocked(self, repo):
        with self.assertRaises(settings.SettingBlocked) as ctx:
            settings.load_test_folders(Path(repo))
        self.assertIn("test_folders", str(ctx.exception))

    def test_absent_setting_file_gives_empty_list(self):
        # Arrange
        with tempfile.TemporaryDirectory() as tmp:
            self.assertFalse((Path(tmp) / SETTING_FILE).exists())
            # Act
            result = settings.load_test_folders(Path(tmp))
        # Assert
        self.assertEqual(result, [])

    def test_file_without_test_folders_key_gives_empty_list(self):
        # Arrange: project only, no coverage, so load_setting would block this file
        with tempfile.TemporaryDirectory() as tmp:
            _make_features(tmp)
            _write_object(tmp, {"project": "features"})
            # Act
            result = settings.load_test_folders(Path(tmp))
        # Assert
        self.assertEqual(result, [])

    def test_empty_test_folders_list_gives_empty_list(self):
        # Arrange
        with tempfile.TemporaryDirectory() as tmp:
            _write_object(tmp, {"test_folders": []})
            # Act
            result = settings.load_test_folders(Path(tmp))
        # Assert
        self.assertEqual(result, [])

    def test_test_folders_are_returned_in_file_order(self):
        # Arrange
        with tempfile.TemporaryDirectory() as tmp:
            _write_object(tmp, {"test_folders": ["steps/**", "contracts/**"]})
            # Act
            result = settings.load_test_folders(Path(tmp))
        # Assert
        self.assertEqual(result, ["steps/**", "contracts/**"])

    def test_trailing_slash_is_stripped_from_folder(self):
        # Arrange
        with tempfile.TemporaryDirectory() as tmp:
            _write_object(tmp, {"test_folders": ["steps/"]})
            # Act
            result = settings.load_test_folders(Path(tmp))
        # Assert
        self.assertEqual(result, ["steps"])

    def test_dotted_name_and_double_star_middle_segment_are_allowed(self):
        # Arrange
        with tempfile.TemporaryDirectory() as tmp:
            _write_object(tmp, {"test_folders": ["a..b", "a/**/b"]})
            # Act
            result = settings.load_test_folders(Path(tmp))
        # Assert
        self.assertEqual(result, ["a..b", "a/**/b"])

    def test_non_list_test_folders_value_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            for value in ("steps/**", None, {"steps": "x"}):
                with self.subTest(value=value):
                    _write_object(tmp, {"test_folders": value})
                    self._assert_test_folders_blocked(tmp)

    def test_list_with_non_string_or_empty_entry_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            for value in ([3], [""], ["steps/**", 3]):
                with self.subTest(value=value):
                    _write_object(tmp, {"test_folders": value})
                    self._assert_test_folders_blocked(tmp)

    def test_unsafe_folder_names_are_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            for folder in ("/abs", "./steps", "a\\b", "a/../b", "../x"):
                with self.subTest(folder=folder):
                    _write_object(tmp, {"test_folders": [folder]})
                    self._assert_test_folders_blocked(tmp)

    def test_invalid_json_setting_file_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_setting(tmp, '{"test_folders": ')
            with self.assertRaises(settings.SettingBlocked):
                settings.load_test_folders(Path(tmp))

    def test_json_list_instead_of_object_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_object(tmp, ["test_folders", []])
            with self.assertRaises(settings.SettingBlocked):
                settings.load_test_folders(Path(tmp))


class TestFoldersSettingTest(_BlockedSettingTestCase):
    def test_test_folders_only_file_resolves_as_absent_file(self):
        # Arrange
        expected = settings.Setting("none", "", "")
        with tempfile.TemporaryDirectory() as tmp:
            _write_object(tmp, {"test_folders": ["steps/**"], "owner": "team-x"})
            # Act
            result = _load_setting_or_fail(self, tmp)
        # Assert
        self.assertEqual(result, expected)

    def test_test_folders_only_file_with_dod_ruling_is_exempt(self):
        # Arrange
        expected = settings.Setting("exempt", "target-absent", "")
        with tempfile.TemporaryDirectory() as tmp:
            _write_object(tmp, {"test_folders": ["steps/**"]})
            _write_dod(tmp, FULL_CANON_DOD)
            # Act
            result = _load_setting_or_fail(self, tmp)
        # Assert
        self.assertEqual(result, expected)

    def test_empty_object_setting_file_stays_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_object(tmp, {})
            self._assert_blocked(tmp)

    def test_test_folders_without_project_or_marker_stays_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_object(tmp, {"test_folders": ["steps/**"], "coverage": "x {selector}"})
            message = self._assert_blocked(tmp)
        self.assertEqual(message, "neither project nor marker is set; use one")

    def test_valid_project_setting_is_same_with_or_without_test_folders(self):
        # Arrange
        base = {"project": "features", "coverage": COVERAGE}
        with tempfile.TemporaryDirectory() as tmp:
            _make_features(tmp)
            _write_object(tmp, base)
            without = _load_setting_or_fail(self, tmp)
            _write_object(tmp, dict(base, test_folders=["steps/**", "contracts/**"]))
            # Act
            with_folders = _load_setting_or_fail(self, tmp)
        # Assert
        self.assertEqual(with_folders, without)

    def test_malformed_test_folders_blocks_valid_project_setting(self):
        with tempfile.TemporaryDirectory() as tmp:
            _make_features(tmp)
            _write_object(
                tmp,
                {"project": "features", "coverage": COVERAGE, "test_folders": "steps/**"},
            )
            self._assert_blocked(tmp)


class TestFoldersCommandLineTest(unittest.TestCase):
    def test_cli_test_folders_does_not_change_printed_line(self):
        # Arrange
        base = {"project": "features", "coverage": COVERAGE}
        with tempfile.TemporaryDirectory() as tmp:
            _make_features(tmp)
            _write_object(tmp, base)
            without = _run_cli([tmp], tmp)
            _write_object(tmp, dict(base, test_folders=["steps/**", "contracts/**"]))
            # Act
            with_folders = _run_cli([tmp], tmp)
        # Assert
        self.assertEqual(without.returncode, 0, without.stderr)
        self.assertEqual(with_folders.returncode, 0, with_folders.stderr)
        self.assertEqual(with_folders.stdout, without.stdout)
        self.assertEqual(with_folders.stdout.count("\n"), 1)
        obj = json.loads(with_folders.stdout, object_pairs_hook=list)
        self.assertEqual([key for key, _ in obj], ["kind", "value", "coverage"])

    def test_cli_malformed_test_folders_exits_two_with_blocked_stderr(self):
        # Arrange
        with tempfile.TemporaryDirectory() as tmp:
            _make_features(tmp)
            _write_object(
                tmp,
                {"project": "features", "coverage": COVERAGE, "test_folders": "steps/**"},
            )
            # Act
            proc = _run_cli([tmp], tmp)
        # Assert
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(proc.stdout, "")
        self.assertTrue(
            proc.stderr.startswith("BLOCKED: "),
            "stderr must start with BLOCKED: but was %r" % proc.stderr,
        )

    def test_cli_test_folders_only_file_exits_zero_with_kind_none(self):
        # Arrange
        with tempfile.TemporaryDirectory() as tmp:
            _write_object(tmp, {"test_folders": ["steps/**"]})
            # Act
            proc = _run_cli([tmp], tmp)
        # Assert
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stderr, "")
        obj = json.loads(proc.stdout)
        self.assertEqual(obj["kind"], "none")


if __name__ == "__main__":
    unittest.main()
