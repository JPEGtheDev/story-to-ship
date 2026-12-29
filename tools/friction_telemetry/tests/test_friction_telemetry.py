from __future__ import annotations

import contextlib
import importlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
TOOL_DIR = os.path.dirname(TESTS_DIR)
sys.path.insert(0, TOOL_DIR)

SCRIPT_PATH = os.path.join(TOOL_DIR, "friction_telemetry.py")
ENV_LOG_NAME = "STS_TELEMETRY_LOG"


class FrictionTelemetryTestCase(unittest.TestCase):
    """Base class: imports the modules under test at run time.

    setUp clears STS_TELEMETRY_LOG and creates a temporary directory.
    tearDown removes that directory and restores STS_TELEMETRY_LOG. Helpers
    import a module by name (failing the test if it cannot be imported),
    make directories and write byte files inside the temporary directory.
    """

    def setUp(self) -> None:
        self._saved_env = os.environ.pop(ENV_LOG_NAME, None)
        self._tmp_root = tempfile.mkdtemp(prefix="ft test ")

    def tearDown(self) -> None:
        shutil.rmtree(self._tmp_root, ignore_errors=True)
        if self._saved_env is not None:
            os.environ[ENV_LOG_NAME] = self._saved_env

    def load_module(self, name: str):
        try:
            return importlib.import_module(name)
        except ImportError as exc:
            self.fail(f"module {name} is missing: {exc}")

    def schema(self):
        return self.load_module("ft_schema")

    def cli(self):
        return self.load_module("friction_telemetry")

    def make_dir(self, *parts: str) -> str:
        path = os.path.join(self._tmp_root, *parts)
        os.makedirs(path, exist_ok=True)
        return path

    def write_bytes(self, name: str, data: bytes) -> str:
        path = os.path.join(self._tmp_root, name)
        with open(path, "wb") as handle:
            handle.write(data)
        return path


def valid_event() -> dict:
    return {
        "schema_version": "1",
        "event_id": "evt-1",
        "ts": "2026-12-17T18:00:00Z",
        "harness": "claude",
        "session_id": "sess-1",
        "kind": "skill_load",
        "source": "hook",
        "detail": "",
    }


def valid_claim() -> dict:
    return {
        "schema_version": "1",
        "claim_id": "claim-1",
        "session_id": "sess-1",
        "polarity": "hurt",
        "restriction_level": "mild",
        "friction_kind": "extra_turns",
        "skill": "testing",
        "summary": "Extra turn before the test ran.",
        "evidence_ids": ["evt-1"],
    }


class CliSkeletonTests(FrictionTelemetryTestCase):
    def test_main_unknown_subcommand_returns_two_with_ascii_stderr(self) -> None:
        # Arrange
        cli = self.cli()
        out = io.StringIO()
        err = io.StringIO()
        # Act
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(["bogus"])
        # Assert
        self.assertEqual(code, 2)
        self.assertEqual(out.getvalue(), "")
        text = err.getvalue()
        self.assertTrue(text, "stderr must not be empty")
        self.assertTrue(text.isascii(), "stderr must be plain ASCII")
        self.assertTrue(
            text.startswith("usage") or text.startswith("friction-telemetry:"),
            text,
        )

    def test_main_no_subcommand_returns_two_with_ascii_stderr(self) -> None:
        # Arrange
        cli = self.cli()
        out = io.StringIO()
        err = io.StringIO()
        # Act
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main([])
        # Assert
        self.assertEqual(code, 2)
        self.assertEqual(out.getvalue(), "")
        text = err.getvalue()
        self.assertTrue(text, "stderr must not be empty")
        self.assertTrue(text.isascii(), "stderr must be plain ASCII")
        self.assertTrue(
            text.startswith("usage") or text.startswith("friction-telemetry:"),
            text,
        )

    def test_script_run_from_other_directory_exits_two_with_ascii_stderr(
        self,
    ) -> None:
        # Arrange
        self.assertTrue(
            os.path.exists(SCRIPT_PATH),
            f"script is missing: {SCRIPT_PATH}",
        )
        cwd = self.make_dir("elsewhere")
        # Act
        result = subprocess.run(
            [sys.executable, "-B", SCRIPT_PATH, "bogus"],
            cwd=cwd,
            capture_output=True,
            timeout=60,
            env={k: v for k, v in os.environ.items() if k != ENV_LOG_NAME},
        )
        # Assert
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, b"")
        self.assertTrue(result.stderr, "stderr must not be empty")
        self.assertTrue(result.stderr.isascii(), "stderr must be ASCII")


class ValidateEventTests(FrictionTelemetryTestCase):
    def test_validate_event_full_optional_fields_is_valid(self) -> None:
        # Arrange
        schema = self.schema()
        event = valid_event()
        event.update(
            {
                "duration_ms": 12.5,
                "tokens_in": 10,
                "tokens_out": 20,
                "model_tier": "fast",
            }
        )
        # Act
        problems = schema.validate_event(event)
        # Assert
        self.assertEqual(problems, [])

    def test_validate_event_null_optional_fields_is_valid(self) -> None:
        # Arrange
        schema = self.schema()
        event = valid_event()
        event.update(
            {
                "duration_ms": None,
                "tokens_in": None,
                "tokens_out": None,
                "model_tier": None,
            }
        )
        # Act
        problems = schema.validate_event(event)
        # Assert
        self.assertEqual(problems, [])

    def test_validate_event_bad_kind_names_kind_field(self) -> None:
        # Arrange
        schema = self.schema()
        event = valid_event()
        event["kind"] = "bogus"
        # Act
        problems = schema.validate_event(event)
        # Assert
        self.assertTrue(any(p.startswith("kind:") for p in problems), problems)

    def test_validate_event_empty_session_id_names_session_id_field(self) -> None:
        # Arrange
        schema = self.schema()
        event = valid_event()
        event["session_id"] = ""
        # Act
        problems = schema.validate_event(event)
        # Assert
        self.assertTrue(
            any(p.startswith("session_id:") for p in problems), problems
        )

    def test_validate_event_bad_ts_names_ts_field(self) -> None:
        # Arrange
        schema = self.schema()
        event = valid_event()
        event["ts"] = "2026-12-17T18:00:00"
        # Act
        problems = schema.validate_event(event)
        # Assert
        self.assertTrue(any(p.startswith("ts:") for p in problems), problems)

    def test_validate_event_negative_duration_names_duration_field(self) -> None:
        # Arrange
        schema = self.schema()
        event = valid_event()
        event["duration_ms"] = -1
        # Act
        problems = schema.validate_event(event)
        # Assert
        self.assertTrue(
            any(p.startswith("duration_ms:") for p in problems), problems
        )

    def test_validate_event_bool_tokens_in_names_tokens_in_field(self) -> None:
        # Arrange
        schema = self.schema()
        event = valid_event()
        event["tokens_in"] = True
        # Act
        problems = schema.validate_event(event)
        # Assert
        self.assertTrue(
            any(p.startswith("tokens_in:") for p in problems), problems
        )

    def test_validate_event_wrong_schema_version_names_field(self) -> None:
        # Arrange
        schema = self.schema()
        event = valid_event()
        event["schema_version"] = "2"
        # Act
        problems = schema.validate_event(event)
        # Assert
        self.assertTrue(
            any(p.startswith("schema_version:") for p in problems), problems
        )

    def assert_event_field_rejected(self, field: str, value: object) -> None:
        # Arrange
        schema = self.schema()
        event = valid_event()
        event[field] = value
        # Act
        problems = schema.validate_event(event)
        # Assert
        self.assertEqual(problems, [f"{field}: bad value {value!r}"])

    def test_validate_event_bad_harness_names_harness_field(self) -> None:
        self.assert_event_field_rejected("harness", "vim")

    def test_validate_event_non_string_detail_names_detail_field(self) -> None:
        self.assert_event_field_rejected("detail", 5)

    def test_validate_event_non_string_model_tier_names_field(self) -> None:
        self.assert_event_field_rejected("model_tier", 3)

    def test_validate_event_json_non_finite_tokens_name_duration_field(
        self,
    ) -> None:
        for token in ("Infinity", "-Infinity", "NaN"):
            with self.subTest(token=token):
                # Arrange
                schema = self.schema()
                event = valid_event()
                event["duration_ms"] = json.loads(token)
                # Act
                problems = schema.validate_event(event)
                # Assert
                self.assertEqual(
                    problems,
                    [f"duration_ms: bad value {event['duration_ms']!r}"],
                )

    def test_validate_event_unreprable_value_names_field_and_type(
        self,
    ) -> None:
        # Arrange
        class Unreprable(list):
            def __repr__(self) -> str:
                raise RecursionError("stub")

        schema = self.schema()
        event = valid_event()
        event["detail"] = Unreprable()
        # Act
        try:
            problems = schema.validate_event(event)
        except RecursionError:
            self.fail("RecursionError escaped validate_event")
        # Assert
        self.assertEqual(problems, ["detail: bad value <Unreprable>"])

    def test_validate_event_bad_value_keeps_its_repr_in_message(self) -> None:
        # Arrange
        schema = self.schema()
        event = valid_event()
        event["kind"] = ["x", 1]
        # Act
        problems = schema.validate_event(event)
        # Assert
        self.assertEqual(problems, ["kind: bad value ['x', 1]"])

    def test_validate_event_huge_integer_duration_is_valid(self) -> None:
        # Arrange
        schema = self.schema()
        event = valid_event()
        event["duration_ms"] = 10**400
        # Act
        problems = schema.validate_event(event)
        # Assert
        self.assertEqual(problems, [])

    def test_validate_event_non_dict_reports_not_an_object(self) -> None:
        # Arrange
        schema = self.schema()
        event = ["not", "an", "object"]
        # Act
        problems = schema.validate_event(event)
        # Assert
        self.assertIn("event is not an object", problems)

    def test_validate_event_review_fields_enforce_schema_contract(
        self,
    ) -> None:
        cases: list[tuple[str, dict[str, object], list[str]]] = [
            ("omitted_optional_fields", {}, []),
            (
                "valid_populated_fields",
                {"skill": "testing", "review_round": 1, "review_passed": True},
                [],
            ),
            (
                "valid_empty_skill_round_two_failed",
                {"skill": "", "review_round": 2, "review_passed": False},
                [],
            ),
            (
                "valid_null_fields",
                {"skill": None, "review_round": None, "review_passed": None},
                [],
            ),
        ]
        invalid_fields: list[tuple[str, object]] = [
            ("skill", 123),
            ("review_round", True),
            ("review_round", False),
            ("review_round", 0),
            ("review_round", -1),
            ("review_round", 1.5),
            ("review_round", "1"),
            ("review_passed", 0),
            ("review_passed", 1),
            ("review_passed", "true"),
            ("review_passed", []),
        ]
        for field, value in invalid_fields:
            cases.append(
                (
                    f"invalid_{field}_{value!r}",
                    {field: value},
                    [f"{field}: bad value {value!r}"],
                )
            )
        for label, fields, expected_problems in cases:
            with self.subTest(case=label):
                # Arrange
                schema = self.schema()
                event = valid_event()
                event["kind"] = "review"
                event.update(fields)
                expected = expected_problems
                # Act
                problems = schema.validate_event(event)
                # Assert
                self.assertEqual(problems, expected)


class ValidateClaimTests(FrictionTelemetryTestCase):
    def test_validate_claim_empty_evidence_list_is_valid(self) -> None:
        # Arrange
        schema = self.schema()
        claim = valid_claim()
        claim["evidence_ids"] = []
        # Act
        problems = schema.validate_claim(claim)
        # Assert
        self.assertEqual(problems, [])

    def test_validate_claim_with_evidence_ids_is_valid(self) -> None:
        # Arrange
        schema = self.schema()
        claim = valid_claim()
        # Act
        problems = schema.validate_claim(claim)
        # Assert
        self.assertEqual(problems, [])

    def test_validate_claim_bad_polarity_names_polarity_field(self) -> None:
        # Arrange
        schema = self.schema()
        claim = valid_claim()
        claim["polarity"] = "great"
        # Act
        problems = schema.validate_claim(claim)
        # Assert
        self.assertTrue(
            any(p.startswith("polarity:") for p in problems), problems
        )

    def test_validate_claim_bad_restriction_names_restriction_field(self) -> None:
        # Arrange
        schema = self.schema()
        claim = valid_claim()
        claim["restriction_level"] = "extreme"
        # Act
        problems = schema.validate_claim(claim)
        # Assert
        self.assertTrue(
            any(p.startswith("restriction_level:") for p in problems), problems
        )

    def test_validate_claim_bad_friction_kind_names_friction_field(self) -> None:
        # Arrange
        schema = self.schema()
        claim = valid_claim()
        claim["friction_kind"] = "bogus"
        # Act
        problems = schema.validate_claim(claim)
        # Assert
        self.assertTrue(
            any(p.startswith("friction_kind:") for p in problems), problems
        )

    def test_validate_claim_evidence_not_list_names_evidence_field(self) -> None:
        # Arrange
        schema = self.schema()
        claim = valid_claim()
        claim["evidence_ids"] = "evt-1"
        # Act
        problems = schema.validate_claim(claim)
        # Assert
        self.assertTrue(
            any(p.startswith("evidence_ids:") for p in problems), problems
        )

    def test_validate_claim_empty_string_evidence_id_names_evidence_field(
        self,
    ) -> None:
        # Arrange
        schema = self.schema()
        claim = valid_claim()
        claim["evidence_ids"] = [""]
        # Act
        problems = schema.validate_claim(claim)
        # Assert
        self.assertTrue(
            any(p.startswith("evidence_ids") for p in problems), problems
        )

    def test_validate_claim_empty_summary_names_summary_field(self) -> None:
        # Arrange
        schema = self.schema()
        claim = valid_claim()
        claim["summary"] = ""
        # Act
        problems = schema.validate_claim(claim)
        # Assert
        self.assertTrue(any(p.startswith("summary:") for p in problems), problems)

    def test_validate_claim_array_is_not_an_object(self) -> None:
        # Arrange
        schema = self.schema()
        # Act
        problems = schema.validate_claim([valid_claim()])
        # Assert
        self.assertEqual(problems, ["claim is not an object"])

    def test_validate_claim_non_string_suggested_change_names_field(
        self,
    ) -> None:
        # Arrange
        schema = self.schema()
        claim = valid_claim()
        claim["suggested_change"] = 7
        # Act
        problems = schema.validate_claim(claim)
        # Assert
        self.assertEqual(problems, ["suggested_change: bad value 7"])

    def test_validate_claim_string_and_empty_suggested_change_are_valid(
        self,
    ) -> None:
        for change in ("Drop the gate.", ""):
            with self.subTest(change=change):
                # Arrange
                schema = self.schema()
                claim = valid_claim()
                claim["suggested_change"] = change
                # Act
                problems = schema.validate_claim(claim)
                # Assert
                self.assertEqual(problems, [])


class ParseTsTests(FrictionTelemetryTestCase):
    def test_parse_ts_zulu_gives_utc_instant(self) -> None:
        # Arrange
        schema = self.schema()
        expected = datetime(2026, 12, 17, 18, 0, 0, tzinfo=timezone.utc)
        # Act
        parsed = schema.parse_ts("2026-12-17T18:00:00Z")
        # Assert
        self.assertEqual(parsed, expected)

    def test_parse_ts_fraction_gives_microsecond_precision(self) -> None:
        # Arrange
        schema = self.schema()
        expected = datetime(
            2026, 12, 17, 18, 0, 0, 123000, tzinfo=timezone.utc
        )
        # Act
        parsed = schema.parse_ts("2026-12-17T18:00:00.123Z")
        # Assert
        self.assertEqual(parsed, expected)

    def test_parse_ts_positive_offset_gives_utc_instant(self) -> None:
        # Arrange
        schema = self.schema()
        expected = datetime(2026, 12, 17, 18, 0, 0, tzinfo=timezone.utc)
        # Act
        parsed = schema.parse_ts("2026-12-17T19:00:00+01:00")
        # Assert
        self.assertEqual(parsed, expected)
        self.assertEqual(parsed.utcoffset(), timedelta(0))

    def test_parse_ts_negative_offset_gives_utc_instant(self) -> None:
        # Arrange
        schema = self.schema()
        expected = datetime(2026, 1, 1, 5, 0, 0, tzinfo=timezone.utc)
        # Act
        parsed = schema.parse_ts("2026-01-01T00:00:00-05:00")
        # Assert
        self.assertEqual(parsed, expected)

    def test_parse_ts_offset_out_of_range_raises_value_error(self) -> None:
        # Arrange
        schema = self.schema()
        # Act and Assert
        with self.assertRaises(ValueError) as ctx:
            schema.parse_ts("2026-12-17T18:00:00+24:00")
        self.assertEqual(
            str(ctx.exception), "timestamp zone offset out of range"
        )

    def test_parse_ts_overflow_below_year_one_raises_value_error(self) -> None:
        # Arrange
        schema = self.schema()
        # Act and Assert
        with self.assertRaises(ValueError):
            schema.parse_ts("0001-01-01T00:00:00+01:00")

    def test_parse_ts_overflow_above_year_9999_raises_value_error(
        self,
    ) -> None:
        # Arrange
        schema = self.schema()
        # Act and Assert
        with self.assertRaises(ValueError):
            schema.parse_ts("9999-12-31T23:59:59-01:00")

    def test_parse_ts_without_zone_raises_value_error(self) -> None:
        # Arrange
        schema = self.schema()
        text = "2026-12-17T18:00:00"
        # Act and Assert
        with self.assertRaises(ValueError):
            schema.parse_ts(text)

    def test_parse_ts_empty_string_raises_value_error(self) -> None:
        # Arrange
        schema = self.schema()
        text = ""
        # Act and Assert
        with self.assertRaises(ValueError):
            schema.parse_ts(text)

    def test_parse_ts_non_string_raises_value_error(self) -> None:
        # Arrange
        schema = self.schema()
        value = 5
        # Act and Assert
        with self.assertRaises(ValueError):
            schema.parse_ts(value)


class MakeEventIdTests(FrictionTelemetryTestCase):
    def test_make_event_id_same_inputs_give_same_id(self) -> None:
        # Arrange
        schema = self.schema()
        args = (
            "claude",
            "sess-1",
            "2026-12-17T18:00:00Z",
            "skill_load",
            "hook",
            "detail",
            0,
        )
        # Act
        first = schema.make_event_id(*args)
        second = schema.make_event_id(*args)
        # Assert
        self.assertEqual(first, second)

    def test_make_event_id_returns_sixteen_lowercase_hex_characters(self) -> None:
        # Arrange
        schema = self.schema()
        expected_length = 16
        hex_digits = set("0123456789abcdef")
        # Act
        event_id = schema.make_event_id(
            "claude", "sess-1", "2026-12-17T18:00:00Z", "skill_load", "hook", "", 0
        )
        # Assert
        self.assertEqual(len(event_id), expected_length)
        self.assertTrue(set(event_id) <= hex_digits, event_id)

    def test_make_event_id_different_line_index_gives_different_id(self) -> None:
        # Arrange
        schema = self.schema()
        base = ("claude", "sess-1", "2026-12-17T18:00:00Z", "skill_load", "hook", "")
        # Act
        first = schema.make_event_id(*base, 0)
        second = schema.make_event_id(*base, 1)
        # Assert
        self.assertNotEqual(first, second)


class ReadJsonlTests(FrictionTelemetryTestCase):
    def accept_all(self, obj: dict) -> list[str]:
        return []

    def test_read_jsonl_ignores_leading_bom(self) -> None:
        # Arrange
        schema = self.schema()
        path = self.write_bytes("bom.jsonl", b'\xef\xbb\xbf{"a":1}\n')
        # Act
        rows = schema.read_jsonl(path, self.accept_all)
        # Assert
        self.assertEqual(rows, [(1, {"a": 1})])

    def test_read_jsonl_accepts_crlf_line_ends(self) -> None:
        # Arrange
        schema = self.schema()
        path = self.write_bytes("crlf.jsonl", b'{"a":1}\r\n{"b":2}\r\n')
        # Act
        rows = schema.read_jsonl(path, self.accept_all)
        # Assert
        self.assertEqual(rows, [(1, {"a": 1}), (2, {"b": 2})])

    def test_read_jsonl_skips_blank_lines_keeping_physical_numbers(self) -> None:
        # Arrange
        schema = self.schema()
        path = self.write_bytes(
            "blank.jsonl", b'\n   \n{"a":1}\n\t\n{"b":2}\n'
        )
        # Act
        rows = schema.read_jsonl(path, self.accept_all)
        # Assert
        self.assertEqual(rows, [(3, {"a": 1}), (5, {"b": 2})])

    def test_read_jsonl_array_line_raises_input_error_naming_line(self) -> None:
        # Arrange
        schema = self.schema()
        path = self.write_bytes("array.jsonl", b'{"a":1}\n[1,2]\n')
        # Act and Assert
        with self.assertRaises(schema.InputError) as ctx:
            schema.read_jsonl(path, self.accept_all)
        self.assertTrue(
            str(ctx.exception).startswith(f"{path}:2:"), str(ctx.exception)
        )

    def test_read_jsonl_malformed_json_raises_input_error_naming_file_line(
        self,
    ) -> None:
        # Arrange
        schema = self.schema()
        path = self.write_bytes("bad.jsonl", b'{"a":1}\n{"b":\n')
        # Act and Assert
        with self.assertRaises(schema.InputError) as ctx:
            schema.read_jsonl(path, self.accept_all)
        self.assertTrue(
            str(ctx.exception).startswith(f"{path}:2:"), str(ctx.exception)
        )

    def test_read_jsonl_validator_problem_raises_input_error_naming_line(
        self,
    ) -> None:
        # Arrange
        schema = self.schema()
        path = self.write_bytes("invalid.jsonl", b'{"a":1}\n{"bad":true}\n')

        def reject_bad(obj: dict) -> list[str]:
            return ["kind: bad value 'bogus'"] if "bad" in obj else []

        # Act and Assert
        with self.assertRaises(schema.InputError) as ctx:
            schema.read_jsonl(path, reject_bad)
        self.assertTrue(
            str(ctx.exception).startswith(f"{path}:2:"), str(ctx.exception)
        )

    def test_read_jsonl_invalid_utf8_raises_input_error_naming_line(
        self,
    ) -> None:
        # Arrange
        schema = self.schema()
        path = self.write_bytes("utf8.jsonl", b'{"a":1}\n{"b":"\xff"}\n')
        # Act and Assert
        with self.assertRaises(schema.InputError) as ctx:
            schema.read_jsonl(path, self.accept_all)
        self.assertEqual(str(ctx.exception), f"{path}:2: not valid UTF-8")

    def test_read_jsonl_error_on_third_line_names_line_three(self) -> None:
        # Arrange
        schema = self.schema()
        path = self.write_bytes("third.jsonl", b'{"a":1}\n{"b":2}\n{"c":\n')
        # Act and Assert
        with self.assertRaises(schema.InputError) as ctx:
            schema.read_jsonl(path, self.accept_all)
        self.assertEqual(str(ctx.exception), f"{path}:3: malformed JSON")

    def test_read_jsonl_deeply_nested_array_is_malformed_json(self) -> None:
        # Arrange
        schema = self.schema()
        path = self.write_bytes("deep-array.jsonl", b"[" * 100000 + b"\n")
        # Act and Assert
        with self.assertRaises(schema.InputError) as ctx:
            schema.read_jsonl(path, self.accept_all)
        self.assertEqual(str(ctx.exception), f"{path}:1: malformed JSON")

    def test_read_jsonl_deeply_nested_object_is_malformed_json(self) -> None:
        # Arrange
        schema = self.schema()
        path = self.write_bytes(
            "deep-object.jsonl", b'{"a":' * 100000 + b"\n"
        )
        # Act and Assert
        with self.assertRaises(schema.InputError) as ctx:
            schema.read_jsonl(path, self.accept_all)
        self.assertEqual(str(ctx.exception), f"{path}:1: malformed JSON")

    def test_read_jsonl_missing_file_raises_cannot_read_file(self) -> None:
        # Arrange
        schema = self.schema()
        path = os.path.join(self._tmp_root, "does-not-exist.jsonl")
        # Act and Assert
        with self.assertRaises(schema.InputError) as ctx:
            schema.read_jsonl(path, self.accept_all)
        self.assertEqual(str(ctx.exception), f"{path}: cannot read file")

    def test_read_jsonl_empty_file_returns_empty_list(self) -> None:
        # Arrange
        schema = self.schema()
        path = self.write_bytes("empty.jsonl", b"")
        # Act
        rows = schema.read_jsonl(path, self.accept_all)
        # Assert
        self.assertEqual(rows, [])

    def test_read_jsonl_file_in_spaced_unicode_directory_reads_rows(self) -> None:
        # Arrange
        schema = self.schema()
        directory = self.make_dir("ft sp\u00e4ce")
        path = os.path.join(directory, "rows.jsonl")
        with open(path, "wb") as handle:
            handle.write(json.dumps({"a": 1}).encode("ascii") + b"\n")
        # Act
        rows = schema.read_jsonl(path, self.accept_all)
        # Assert
        self.assertEqual(rows, [(1, {"a": 1})])

    def test_read_jsonl_non_finite_literals_raise_malformed_json(
        self,
    ) -> None:
        shapes = (
            ("extra_field", b'\n   \n{"extra": %b}\n'),
            ("nested_array", b'\n\n{"a": {"nested": [%b]}}\n'),
        )
        for token in ("Infinity", "-Infinity", "NaN"):
            for shape, template in shapes:
                with self.subTest(token=token, shape=shape):
                    # Arrange
                    schema = self.schema()
                    payload = template % token.encode("ascii")
                    path = self.write_bytes(
                        f"non-finite-{shape}-{token}.jsonl", payload
                    )
                    expected_message = f"{path}:3: malformed JSON"
                    # Act and Assert
                    with self.assertRaises(schema.InputError) as ctx:
                        schema.read_jsonl(path, self.accept_all)
                    self.assertEqual(str(ctx.exception), expected_message)


class ErrorTextTests(FrictionTelemetryTestCase):
    def test_error_text_escapes_control_characters(self) -> None:
        # Arrange
        schema = self.schema()
        message = "a\nb\rc\x1bd\x7fe\tf\x00g"
        # Act
        text = schema.error_text(message)
        # Assert
        self.assertEqual(text, "a\\nb\\rc\\x1bd\\x7fe\\tf\\x00g")
        for char in text:
            self.assertTrue(32 <= ord(char) < 127, repr(char))

    def test_error_text_escapes_non_ascii_and_keeps_plain_text(self) -> None:
        # Arrange
        schema = self.schema()
        # Act
        text = schema.error_text("sp\u00e4ce ok-1")
        # Assert
        self.assertEqual(text, "sp\\xe4ce ok-1")


if __name__ == "__main__":
    unittest.main()
