from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
TOOL_DIR = os.path.dirname(TESTS_DIR)
REPO_ROOT = os.path.dirname(os.path.dirname(TOOL_DIR))
sys.path.insert(0, TOOL_DIR)

import ft_schema  # noqa: E402

SCRIPT_PATH = os.path.join(TOOL_DIR, "friction_telemetry.py")
DISPATCH_PATH = os.path.join(REPO_ROOT, "hooks", "agy", "dispatch.py")
ENV_LOG_NAME = "STS_TELEMETRY_LOG"
TEMP_PREFIX = "ft sp\u00e4ce "
SKILL_NON_ASCII = "t\u00e9sting"
PROG_PREFIX = "friction-telemetry: "

SESSION = "ses-1"
OTHER_SESSION = "ses-2"
TS = "2026-01-01T00:00:00Z"
BLANK = ""
AGY_SESSION = "agy-sess-1"
AGY_EVENT_ID = "0123456789abcdef"

UNMAPPED_EVENTS = (
    "compaction_deduped",
    "compaction_skipped_subagent",
    "prompt_skipped_subagent",
    "tool_after_skipped_subagent",
    "setup",
    "idle",
    "shutdown",
    "compaction",
    "provider_retry",
    "usage_limit",
)


def escaped(text: str) -> str:
    """Return text as the stderr diagnostic shows it (ASCII-escaped)."""
    return text.encode("ascii", "backslashreplace").decode("ascii")


def canonical(obj: dict) -> str:
    """Serialize one object in the documented JSONL style (no newline)."""
    return json.dumps(
        obj, ensure_ascii=True, separators=(",", ":"), sort_keys=True
    )


def physical(items: list, eol: bytes = b"\n") -> bytes:
    """Build file bytes: dicts are canonical lines, strings are UTF-8 lines,
    and bytes are written as given before the line end."""
    data = b""
    for item in items:
        if isinstance(item, dict):
            raw = canonical(item).encode("ascii")
        elif isinstance(item, bytes):
            raw = item
        else:
            raw = item.encode("utf-8")
        data += raw + eol
    return data


def opencode(event: str, ts: str = TS, session: str = SESSION, **fields):
    """Build one opencode plugin debug-log record."""
    record = {"ts": ts, "event": event, "sessionID": session}
    record.update(fields)
    return record


def agy_record(kind: str = "gate_denied", **overrides) -> dict:
    """Build one agy telemetry line in the dispatcher's exact form."""
    record = {
        "schema_version": "1",
        "event_id": AGY_EVENT_ID,
        "ts": TS,
        "harness": "agy",
        "session_id": AGY_SESSION,
        "kind": kind,
        "source": "agy-dispatch",
        "detail": "denied tool run_command",
    }
    record.update(overrides)
    return record


def without(record: dict, key: str) -> dict:
    copy = dict(record)
    copy.pop(key, None)
    return copy


class IngestTestCase(unittest.TestCase):
    """Base class: modules under test are imported at run time.

    setUp clears STS_TELEMETRY_LOG and creates a temporary directory.
    tearDown removes that directory and restores the saved value of
    STS_TELEMETRY_LOG. Helpers import a module by name (failing the
    test if it cannot be imported), load the agy dispatch script as a
    module, and write byte or item files inside the temporary
    directory.
    """

    def setUp(self) -> None:
        self._saved_env = os.environ.pop(ENV_LOG_NAME, None)
        self._root = tempfile.mkdtemp(prefix=TEMP_PREFIX)

    def tearDown(self) -> None:
        shutil.rmtree(self._root, ignore_errors=True)
        if self._saved_env is not None:
            os.environ[ENV_LOG_NAME] = self._saved_env

    def load_module(self, name: str):
        try:
            __import__(name)
        except ImportError as exc:
            self.fail(f"module {name} is missing: {exc}")
        return sys.modules[name]

    def cli(self):
        return self.load_module("friction_telemetry")

    def dispatch_module(self):
        spec = importlib.util.spec_from_file_location(
            "agy_dispatch_under_test", DISPATCH_PATH
        )
        if spec is None or spec.loader is None:
            self.fail(f"cannot load {DISPATCH_PATH}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        return module

    def write_bytes(self, name: str, data: bytes) -> str:
        path = os.path.join(self._root, name)
        with open(path, "wb") as handle:
            handle.write(data)
        return path

    def write_file(self, name: str, items: list, eol: bytes = b"\n") -> str:
        return self.write_bytes(name, physical(items, eol))

    def run_cli(self, argv: list[str]) -> tuple[int, str, str]:
        cli = self.cli()
        out = io.StringIO()
        err = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(argv)
        return code, out.getvalue(), err.getvalue()

    def run_ingest(self, argv: list[str]) -> tuple[int, str, str]:
        return self.run_cli(["ingest", *argv])

    def run_script(
        self,
        argv: list[str],
        cwd: str,
        env: dict[str, str] | None = None,
    ) -> tuple[int, str, str]:
        proc = subprocess.run(
            [sys.executable, "-B", SCRIPT_PATH, *argv],
            cwd=cwd,
            env=env,
            capture_output=True,
            check=False,
        )
        return (
            proc.returncode,
            proc.stdout.decode("utf-8", "replace"),
            proc.stderr.decode("utf-8", "replace"),
        )

    def ingest_opencode(self, path: str, extra: list[str] | None = None):
        return self.run_ingest(
            ["--source", "opencode", "--input", path, *(extra or [])]
        )

    def ingest_agy(self, path: str, extra: list[str] | None = None):
        return self.run_ingest(
            ["--source", "agy", "--input", path, *(extra or [])]
        )

    def assert_clean(self, out: str, err: str) -> None:
        self.assertTrue(out.isascii(), "stdout must be plain ASCII")
        self.assertTrue(err.isascii(), "stderr must be plain ASCII")
        self.assertNotIn("Traceback", err)

    @staticmethod
    def parse_out(out: str) -> list[dict]:
        return [json.loads(line) for line in out.splitlines()]


class OpencodeMappingTests(IngestTestCase):
    def assert_mapped(
        self,
        record: dict,
        *,
        kind: str,
        source: str,
        detail: str,
    ) -> None:
        """Ingest one record at physical line 2 and check the mapped event."""
        path = self.write_file("oc.jsonl", [BLANK, record])
        code, out, err = self.ingest_opencode(path)
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        lines = out.splitlines()
        self.assertEqual(len(lines), 1, out)
        obj = json.loads(lines[0])
        self.assertEqual(lines[0], canonical(obj))
        self.assertEqual(obj["kind"], kind)
        self.assertEqual(obj["source"], source)
        self.assertEqual(obj["detail"], detail)
        self.assertEqual(obj["harness"], "opencode")
        self.assertEqual(obj["session_id"], record["sessionID"])
        self.assertEqual(obj["ts"], record["ts"])
        self.assertEqual(obj["schema_version"], "1")
        for absent in ("model_tier", "tokens_in", "tokens_out", "duration_ms"):
            self.assertNotIn(absent, obj)
        self.assertEqual(
            obj["event_id"],
            ft_schema.make_event_id(
                "opencode",
                record["sessionID"],
                record["ts"],
                kind,
                source,
                detail,
                2,
            ),
        )
        self.assertEqual(ft_schema.validate_event(obj), [])

    def test_tool_error_with_tool_maps_to_tool_error(self) -> None:
        self.assert_mapped(
            opencode("tool_error", tool="bash"),
            kind="tool_error",
            source="opencode-plugin",
            detail="tool error: bash",
        )

    def test_tool_error_without_tool_has_bare_detail(self) -> None:
        self.assert_mapped(
            opencode("tool_error"),
            kind="tool_error",
            source="opencode-plugin",
            detail="tool error",
        )

    def test_tool_error_with_non_string_tool_has_bare_detail(self) -> None:
        self.assert_mapped(
            opencode("tool_error", tool=7),
            kind="tool_error",
            source="opencode-plugin",
            detail="tool error",
        )

    def test_session_start_compact_maps_to_compaction(self) -> None:
        self.assert_mapped(
            opencode("session_start", source="compact"),
            kind="compaction",
            source="opencode-plugin",
            detail="session_start source=compact",
        )

    def test_session_start_other_source_maps_to_session_start(self) -> None:
        self.assert_mapped(
            opencode("session_start", source="startup"),
            kind="session_start",
            source="opencode-plugin",
            detail="session_start source=startup",
        )

    def test_session_start_without_string_source_shows_unknown(self) -> None:
        for label, record in (
            ("absent", opencode("session_start")),
            ("non-string", opencode("session_start", source=5)),
        ):
            with self.subTest(label=label):
                self.assert_mapped(
                    record,
                    kind="session_start",
                    source="opencode-plugin",
                    detail="session_start source=unknown",
                )

    def test_tool_denied_with_hook_uses_hook_as_source(self) -> None:
        self.assert_mapped(
            opencode("tool_denied", tool="bash", hook="guard.sh"),
            kind="gate_denied",
            source="guard.sh",
            detail="denied tool bash",
        )

    def test_tool_denied_without_usable_hook_uses_plugin_source(self) -> None:
        for label, record in (
            ("absent", opencode("tool_denied", tool="edit")),
            ("empty", opencode("tool_denied", tool="edit", hook="")),
        ):
            with self.subTest(label=label):
                self.assert_mapped(
                    record,
                    kind="gate_denied",
                    source="opencode-plugin",
                    detail="denied tool edit",
                )

    def test_tool_denied_without_string_tool_shows_unknown(self) -> None:
        self.assert_mapped(
            opencode("tool_denied", tool=None),
            kind="gate_denied",
            source="opencode-plugin",
            detail="denied tool unknown",
        )

    def test_tool_after_skill_maps_to_skill_load(self) -> None:
        self.assert_mapped(
            opencode("tool_after_skill", skill="testing"),
            kind="skill_load",
            source="opencode-plugin",
            detail="skill loaded: testing",
        )

    def test_prompt_with_zero_gate_count_maps_to_gate_allowed(self) -> None:
        self.assert_mapped(
            opencode("prompt", gateCount=0),
            kind="gate_allowed",
            source="opencode-plugin",
            detail="prompt allowed with no pending gates",
        )

    def test_prompt_with_positive_gate_count_writes_nothing(self) -> None:
        path = self.write_file(
            "p.jsonl", [BLANK, opencode("prompt", gateCount=2)]
        )
        code, out, err = self.ingest_opencode(path)
        self.assertEqual(code, 0)
        self.assertEqual(out, "")
        self.assertEqual(err, "")

    def test_prompt_gate_count_not_integer_zero_writes_nothing(self) -> None:
        for label, value in (
            ("false", False),
            ("string", "0"),
            ("null", None),
            ("absent", "absent"),
        ):
            with self.subTest(label=label):
                if value == "absent":
                    record = opencode("prompt")
                else:
                    record = opencode("prompt", gateCount=value)
                path = self.write_file("pg.jsonl", [BLANK, record])
                code, out, err = self.ingest_opencode(path)
                self.assertEqual(code, 0)
                self.assertEqual(out, "")
                self.assertEqual(err, "")

    def test_session_deleted_maps_to_session_end(self) -> None:
        self.assert_mapped(
            opencode("session_deleted"),
            kind="session_end",
            source="opencode-plugin",
            detail="session deleted",
        )


class UnmappedAndWarningTests(IngestTestCase):
    def assert_warning(self, items: list, reason: str, line_no: int) -> None:
        path = self.write_file("w.jsonl", items)
        code, out, err = self.ingest_opencode(path)
        self.assertEqual(code, 0)
        self.assertEqual(out, "")
        self.assertEqual(
            err,
            f"{PROG_PREFIX}warning: {escaped(path)}:{line_no}: {reason}\n",
        )

    def test_known_unmapped_events_are_silent(self) -> None:
        for name in UNMAPPED_EVENTS:
            with self.subTest(event=name):
                path = self.write_file(
                    "u.jsonl", [BLANK, opencode(name)]
                )
                code, out, err = self.ingest_opencode(path)
                self.assertEqual(code, 0)
                self.assertEqual(out, "")
                self.assertEqual(err, "")

    def test_unrecognized_event_warns_and_exits_zero(self) -> None:
        self.assert_warning(
            [BLANK, opencode("mystery")], "unrecognized event mystery", 2
        )

    def test_missing_event_name_warns_and_exits_zero(self) -> None:
        record = without(opencode("idle"), "event")
        self.assert_warning([BLANK, record], "missing event name", 2)

    def test_missing_empty_or_non_string_session_id_warns(self) -> None:
        cases = (
            without(opencode("tool_after_skill", skill="x"), "sessionID"),
            opencode("tool_after_skill", skill="x", session=""),
            opencode("tool_after_skill", skill="x", session=7),
        )
        for record in cases:
            with self.subTest(record=record):
                self.assert_warning([BLANK, record], "missing session id", 2)

    def test_invalid_or_missing_timestamp_warns(self) -> None:
        cases = (
            opencode("tool_denied", tool="x", ts="2026-13-45T00:00:00Z"),
            opencode("tool_denied", tool="x", ts="yesterday"),
            without(opencode("tool_denied", tool="x"), "ts"),
        )
        for record in cases:
            with self.subTest(record=record):
                self.assert_warning([BLANK, record], "invalid timestamp", 2)


class EdgeCaseTests(IngestTestCase):
    def test_empty_file_exits_zero_with_no_output(self) -> None:
        path = self.write_bytes("empty.jsonl", b"")
        code, out, err = self.ingest_opencode(path)
        self.assertEqual(code, 0)
        self.assertEqual(out, "")
        self.assertEqual(err, "")

    def test_only_blank_lines_exit_zero_with_no_output(self) -> None:
        path = self.write_bytes("blank.jsonl", b"\n\n   \n\n")
        code, out, err = self.ingest_opencode(path)
        self.assertEqual(code, 0)
        self.assertEqual(out, "")
        self.assertEqual(err, "")

    def test_bom_is_dropped_and_line_numbers_start_at_one(self) -> None:
        rec1 = opencode("idle")
        rec2 = opencode("session_deleted")
        data = b"\xef\xbb\xbf" + physical([rec1, rec2])
        path = self.write_bytes("bom.jsonl", data)
        code, out, err = self.ingest_opencode(path)
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        objs = self.parse_out(out)
        self.assertEqual(len(objs), 1)
        self.assertEqual(objs[0]["kind"], "session_end")
        self.assertEqual(
            objs[0]["event_id"],
            ft_schema.make_event_id(
                "opencode", SESSION, TS, "session_end",
                "opencode-plugin", "session deleted", 2,
            ),
        )

    def test_crlf_line_endings_are_accepted(self) -> None:
        rec1 = opencode("tool_after_skill", skill="testing")
        rec2 = opencode("session_deleted")
        path = self.write_file(
            "crlf.jsonl", [BLANK, rec1, rec2], eol=b"\r\n"
        )
        code, out, err = self.ingest_opencode(path)
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        objs = self.parse_out(out)
        self.assertEqual(
            [obj["event_id"] for obj in objs],
            [
                ft_schema.make_event_id(
                    "opencode", SESSION, TS, "skill_load",
                    "opencode-plugin", "skill loaded: testing", 2,
                ),
                ft_schema.make_event_id(
                    "opencode", SESSION, TS, "session_end",
                    "opencode-plugin", "session deleted", 3,
                ),
            ],
        )

    def test_non_object_json_lines_warn_each_and_exit_zero(self) -> None:
        path = self.write_file("nonobj.jsonl", ["[1,2]", "42", '"text"'])
        code, out, err = self.ingest_opencode(path)
        self.assertEqual(code, 0)
        self.assertEqual(out, "")
        self.assertEqual(
            err,
            "".join(
                f"{PROG_PREFIX}warning: {escaped(path)}:{n}: "
                "not a JSON object\n"
                for n in (1, 2, 3)
            ),
        )

    def test_truncated_trailing_line_warns_malformed_json(self) -> None:
        good = physical([opencode("session_deleted")])
        data = good + b'{"event":"tool_denied","sessionID":"ses-1"'
        path = self.write_bytes("trunc.jsonl", data)
        code, out, err = self.ingest_opencode(path)
        self.assertEqual(code, 0)
        self.assertEqual(
            err,
            f"{PROG_PREFIX}warning: {escaped(path)}:2: malformed JSON\n",
        )
        self.assertEqual(len(self.parse_out(out)), 1)

    def test_invalid_utf8_line_warns_and_processing_continues(self) -> None:
        path = self.write_file(
            "badutf.jsonl",
            [opencode("session_deleted"), b"\xff\xfe", opencode("idle")],
        )
        code, out, err = self.ingest_opencode(path)
        self.assertEqual(code, 0)
        self.assertEqual(
            err,
            f"{PROG_PREFIX}warning: {escaped(path)}:2: not valid UTF-8\n",
        )
        self.assertEqual(len(self.parse_out(out)), 1)

    def test_very_long_tool_name_is_cut_to_200_characters(self) -> None:
        tool = "x" * 500
        path = self.write_file(
            "long.jsonl", [BLANK, opencode("tool_denied", tool=tool)]
        )
        code, out, err = self.ingest_opencode(path)
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        obj = json.loads(out.splitlines()[0])
        detail = ("denied tool " + tool)[:200]
        self.assertEqual(len(detail), 200)
        self.assertEqual(obj["detail"], detail)
        self.assertEqual(ft_schema.validate_event(obj), [])

    def test_duplicate_lines_get_distinct_stable_ids(self) -> None:
        record = opencode("session_deleted")
        path = self.write_file("dup.jsonl", [BLANK, record, record])
        code, first, err = self.ingest_opencode(path)
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        ids = [obj["event_id"] for obj in self.parse_out(first)]
        self.assertEqual(len(ids), 2)
        self.assertNotEqual(ids[0], ids[1])
        self.assertEqual(
            ids,
            [
                ft_schema.make_event_id(
                    "opencode", SESSION, TS, "session_end",
                    "opencode-plugin", "session deleted", 2,
                ),
                ft_schema.make_event_id(
                    "opencode", SESSION, TS, "session_end",
                    "opencode-plugin", "session deleted", 3,
                ),
            ],
        )
        code, second, _err = self.ingest_opencode(path)
        self.assertEqual(code, 0)
        self.assertEqual(first, second)

    def test_non_ascii_skill_name_is_written_as_ascii_escapes(self) -> None:
        path = self.write_file(
            "skill.jsonl",
            [BLANK, opencode("tool_after_skill", skill=SKILL_NON_ASCII)],
        )
        code, out, err = self.ingest_opencode(path)
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertTrue(out.isascii(), "output file must be plain ASCII")
        obj = json.loads(out.splitlines()[0])
        self.assertTrue(obj["detail"].startswith("skill loaded: t"))
        self.assertIn(
            obj["detail"],
            (
                "skill loaded: t\\xe9sting",
                "skill loaded: t\\u00e9sting",
            ),
        )
        self.assertEqual(ft_schema.validate_event(obj), [])

    def test_idempotent_output_is_byte_identical_across_runs(self) -> None:
        path = self.write_file(
            "idem.jsonl",
            [
                BLANK,
                opencode("tool_after_skill", skill="testing"),
                opencode("prompt", gateCount=0),
                opencode("session_start", source="compact"),
            ],
        )
        code1, out1, err1 = self.ingest_opencode(path)
        code2, out2, err2 = self.ingest_opencode(path)
        self.assertEqual((code1, code2), (0, 0))
        self.assertEqual(err1, "")
        self.assertEqual(err2, "")
        self.assertEqual(out1.encode("ascii"), out2.encode("ascii"))
        self.assertEqual(len(out1.splitlines()), 3)


class AgyTests(IngestTestCase):
    def test_valid_agy_line_passes_through_with_same_event_id(self) -> None:
        record = agy_record(kind="skill_load", detail="skill loaded: testing")
        record["extra"] = "kept"
        path = self.write_file("agy.jsonl", [record])
        code, out, err = self.ingest_agy(path)
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertEqual(out, canonical(record) + "\n")

    def test_invalid_agy_line_warns_with_first_problem(self) -> None:
        cases = (
            (agy_record(kind="bogus"), 1),
            (without(agy_record(), "session_id"), 1),
            (agy_record(ts="yesterday"), 1),
        )
        for record, line_no in cases:
            with self.subTest(record=record):
                path = self.write_file("agybad.jsonl", [record])
                code, out, err = self.ingest_agy(path)
                reason = ft_schema.validate_event(record)[0]
                self.assertEqual(code, 0)
                self.assertEqual(out, "")
                self.assertEqual(
                    err,
                    f"{PROG_PREFIX}warning: {escaped(path)}:"
                    f"{line_no}: {reason}\n",
                )

    def test_agy_wrong_harness_warns_not_agy(self) -> None:
        path = self.write_file(
            "agyharness.jsonl", [agy_record(harness="claude")]
        )
        code, out, err = self.ingest_agy(path)
        self.assertEqual(code, 0)
        self.assertEqual(out, "")
        self.assertEqual(
            err,
            f"{PROG_PREFIX}warning: {escaped(path)}:1: harness is not agy\n",
        )

    def test_mixed_agy_file_keeps_valid_lines_in_order(self) -> None:
        first = agy_record(kind="session_start", event_id="1111111111111111")
        bad = agy_record(kind="bogus")
        last = agy_record(kind="gate_allowed", event_id="fedcba9876543210")
        path = self.write_file("agymix.jsonl", [first, bad, last])
        code, out, err = self.ingest_agy(path)
        self.assertEqual(code, 0)
        self.assertEqual(
            err,
            f"{PROG_PREFIX}warning: {escaped(path)}:2: "
            f"{ft_schema.validate_event(bad)[0]}\n",
        )
        objs = self.parse_out(out)
        self.assertEqual(
            [obj["event_id"] for obj in objs],
            ["1111111111111111", "fedcba9876543210"],
        )


class OutAndSessionTests(IngestTestCase):
    def test_session_id_filter_keeps_only_that_session(self) -> None:
        path = self.write_file(
            "sess.jsonl",
            [
                BLANK,
                opencode("session_deleted", session=SESSION),
                opencode("session_deleted", session=OTHER_SESSION),
                opencode("idle", session=OTHER_SESSION),
                opencode("session_deleted", session=OTHER_SESSION),
            ],
        )
        code, out, err = self.ingest_opencode(
            path, ["--session-id", OTHER_SESSION]
        )
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        objs = self.parse_out(out)
        self.assertEqual([obj["session_id"] for obj in objs],
                         [OTHER_SESSION, OTHER_SESSION])
        self.assertEqual(
            [obj["event_id"] for obj in objs],
            [
                ft_schema.make_event_id(
                    "opencode", OTHER_SESSION, TS, "session_end",
                    "opencode-plugin", "session deleted", 3,
                ),
                ft_schema.make_event_id(
                    "opencode", OTHER_SESSION, TS, "session_end",
                    "opencode-plugin", "session deleted", 5,
                ),
            ],
        )

    def test_out_overwrites_an_existing_longer_file(self) -> None:
        out_path = os.path.join(self._root, "events.jsonl")
        self.write_bytes("events.jsonl", b"STALE-CONTENT\n")
        long_input = self.write_file(
            "long-in.jsonl",
            [
                BLANK,
                opencode("session_deleted"),
                opencode("idle"),
                opencode("tool_after_skill", skill="testing"),
            ],
        )
        short_input = self.write_file(
            "short-in.jsonl", [BLANK, opencode("session_deleted")]
        )
        code, out, err = self.ingest_opencode(
            long_input, ["--out", out_path]
        )
        self.assertEqual((code, out, err), (0, "", ""))
        with open(out_path, encoding="ascii") as handle:
            self.assertNotIn("STALE-CONTENT", handle.read())
        code, out, err = self.ingest_opencode(
            short_input, ["--out", out_path]
        )
        self.assertEqual((code, out, err), (0, "", ""))
        with open(out_path, encoding="ascii") as handle:
            lines = handle.read().splitlines()
        self.assertEqual(len(lines), 1)
        self.assertEqual(
            json.loads(lines[0])["event_id"],
            ft_schema.make_event_id(
                "opencode", SESSION, TS, "session_end",
                "opencode-plugin", "session deleted", 2,
            ),
        )

    def test_out_under_regular_file_exits_two_naming_path(self) -> None:
        parent = self.write_bytes("afile", b"not a directory\n")
        out_path = os.path.join(parent, "out.jsonl")
        path = self.write_file(
            "in.jsonl", [BLANK, opencode("session_deleted")]
        )
        code, out, err = self.ingest_opencode(path, ["--out", out_path])
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertTrue(err.startswith(PROG_PREFIX), err)
        self.assertIn(escaped(out_path), err)
        self.assertTrue(err.isascii())

    def test_unwritable_out_wins_over_skipped_lines(self) -> None:
        parent = self.write_bytes("afile2", b"x\n")
        out_path = os.path.join(parent, "out.jsonl")
        path = self.write_file(
            "mix.jsonl", ["[1]", opencode("session_deleted")]
        )
        code, out, err = self.ingest_opencode(path, ["--out", out_path])
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn(escaped(out_path), err)

    def test_without_out_nothing_is_written_next_to_input(self) -> None:
        path = self.write_file(
            "nowrite.jsonl", [BLANK, opencode("session_deleted")]
        )
        before = sorted(os.listdir(self._root))
        code, out, err = self.ingest_opencode(path)
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertEqual(len(out.splitlines()), 1)
        self.assertEqual(sorted(os.listdir(self._root)), before)


class ExitTwoTests(IngestTestCase):
    def assert_usage_or_input_error(
        self, code: int, out: str, err: str
    ) -> None:
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("friction-telemetry: ", err)
        self.assertTrue(err.isascii(), "stderr must be plain ASCII")
        self.assertNotIn("Traceback", err)

    def test_missing_input_file_exits_two(self) -> None:
        path = os.path.join(self._root, "nope.jsonl")
        code, out, err = self.ingest_opencode(path)
        self.assert_usage_or_input_error(code, out, err)
        self.assertTrue(err.startswith(PROG_PREFIX), err)
        self.assertIn(escaped(path), err)

    def test_directory_as_input_exits_two(self) -> None:
        code, out, err = self.ingest_opencode(self._root)
        self.assert_usage_or_input_error(code, out, err)
        self.assertTrue(err.startswith(PROG_PREFIX), err)

    def test_unknown_source_exits_two(self) -> None:
        path = self.write_file("s.jsonl", [BLANK])
        code, out, err = self.run_ingest(
            ["--source", "nosuchsource", "--input", path]
        )
        self.assert_usage_or_input_error(code, out, err)

    def test_missing_input_option_exits_two(self) -> None:
        code, out, err = self.run_ingest(["--source", "opencode"])
        self.assert_usage_or_input_error(code, out, err)

    def test_missing_source_option_exits_two(self) -> None:
        path = self.write_file("s2.jsonl", [BLANK])
        code, out, err = self.run_ingest(["--input", path])
        self.assert_usage_or_input_error(code, out, err)

    def test_unknown_option_exits_two(self) -> None:
        path = self.write_file("s3.jsonl", [BLANK])
        code, out, err = self.ingest_opencode(path, ["--bogus"])
        self.assert_usage_or_input_error(code, out, err)

    def test_non_ascii_missing_input_path_is_escaped(self) -> None:
        path = os.path.join(self._root, "missing-\u00e9.jsonl")
        code, out, err = self.ingest_opencode(path)
        self.assert_usage_or_input_error(code, out, err)
        self.assertIn(escaped(path), err)
        self.assertNotIn("\u00e9", err)


class InputHardeningTests(IngestTestCase):
    def test_deeply_nested_line_is_malformed_json_warning(self) -> None:
        # Arrange
        deep = b"[" * 100000
        first = opencode("tool_after_skill", skill="a")
        last = opencode("tool_after_skill", skill="b")
        path = self.write_file("deep.jsonl", [first, deep, last])
        # Act
        code, out, err = self.ingest_opencode(path)
        # Assert
        self.assertEqual(code, 0)
        self.assertEqual(
            err,
            f"{PROG_PREFIX}warning: {escaped(path)}:2: malformed JSON\n",
        )
        details = [obj["detail"] for obj in self.parse_out(out)]
        self.assertEqual(details, ["skill loaded: a", "skill loaded: b"])

    def test_event_name_with_newline_cannot_forge_a_warning(self) -> None:
        # Arrange
        path = self.write_file("nl.jsonl", [opencode("x\nwarning: forged")])
        # Act
        code, out, err = self.ingest_opencode(path)
        # Assert
        self.assertEqual(code, 0)
        self.assertEqual(out, "")
        self.assertEqual(err.count("\n"), 1, err)
        self.assertNotIn("\nwarning: forged", err)
        self.assertIn("\\n", err)
        self.assert_clean(out, err)

    def test_overflowing_timestamp_warns_without_traceback(self) -> None:
        # Arrange
        record = opencode("tool_denied", tool="x", ts="0001-01-01T00:00:00+01:00")
        path = self.write_file("ovf.jsonl", [record])
        # Act
        code, out, err = self.ingest_opencode(path)
        # Assert
        self.assertEqual(code, 0)
        self.assertEqual(out, "")
        self.assertEqual(
            err,
            f"{PROG_PREFIX}warning: {escaped(path)}:1: invalid timestamp\n",
        )

    def test_agy_infinite_duration_is_skipped_with_warning(self) -> None:
        # Arrange
        line = canonical(agy_record(duration_ms=1)).replace(
            '"duration_ms":1', '"duration_ms":Infinity'
        )
        self.assertIn("Infinity", line)
        path = self.write_bytes("inf.jsonl", line.encode("ascii") + b"\n")
        # Act
        code, out, err = self.ingest_agy(path)
        # Assert
        self.assertEqual(code, 0)
        self.assertEqual(out, "")
        self.assertIn(f"warning: {escaped(path)}:1: ", err)
        self.assert_clean(out, err)

    def test_unserializable_line_is_skipped_and_others_written(self) -> None:
        # Arrange
        depth = sys.getrecursionlimit() + 50
        marker = "too deep to write"
        deep = canonical(agy_record(detail=marker))[:-1].encode("ascii")
        deep += b',"extra":' + b"[" * depth + b"]" * depth + b"}"
        first = agy_record(detail="first")
        last = agy_record(detail="last")
        path = self.write_file("ser.jsonl", [first, deep, last])
        ingest = self.load_module("ft_ingest")
        real_dumps = json.dumps

        def dumps_failing_on_marker(obj, *args, **kwargs) -> str:
            # Interpreter limits differ per version; force the failure
            # that a deep field causes in the C encoder of 3.12 and 3.13.
            if isinstance(obj, dict) and obj.get("detail") == marker:
                raise RecursionError("maximum recursion depth exceeded")
            return real_dumps(obj, *args, **kwargs)

        # Act
        with mock.patch.object(ingest.json, "dumps", dumps_failing_on_marker):
            code, out, err = self.ingest_agy(path)
        # Assert
        self.assertEqual(code, 0)
        self.assertEqual(
            err,
            f"{PROG_PREFIX}warning: {escaped(path)}:2: "
            "line is nested too deeply to write\n",
        )
        details = [obj["detail"] for obj in self.parse_out(out)]
        self.assertEqual(details, ["first", "last"])

    def test_non_finite_constants_are_malformed_json(self) -> None:
        # Arrange
        agy_line = canonical(agy_record(extra=0)).replace(
            '"extra":0', '"extra":Infinity'
        )
        cases = (
            ("agy", agy_line.encode("ascii"), "Infinity"),
            (
                "opencode",
                b'{"event":"tool_error","sessionID":"s","tool":NaN,'
                b'"ts":"2026-01-01T00:00:00Z"}',
                "NaN",
            ),
        )
        for source, line, constant in cases:
            with self.subTest(source=source, constant=constant):
                self.assertIn(constant.encode("ascii"), line)
                path = self.write_bytes("const.jsonl", line + b"\n")
                # Act
                code, out, err = self.run_ingest(
                    ["--source", source, "--input", path]
                )
                # Assert
                self.assertEqual(code, 0)
                self.assertEqual(out, "")
                self.assertEqual(
                    err,
                    f"{PROG_PREFIX}warning: {escaped(path)}:1: "
                    "malformed JSON\n",
                )

    def test_overflowing_number_is_skipped_and_others_written(self) -> None:
        # Arrange
        bad = canonical(agy_record(detail="bad", extra=0)).replace(
            '"extra":0', '"extra":1e999'
        )
        self.assertIn("1e999", bad)
        first = canonical(agy_record(detail="first"))
        last = canonical(agy_record(detail="last"))
        data = "\n".join([first, bad, last]).encode("ascii") + b"\n"
        path = self.write_bytes("big.jsonl", data)
        # Act
        code, out, err = self.ingest_agy(path)
        # Assert
        self.assertEqual(code, 0)
        self.assertEqual(
            err,
            f"{PROG_PREFIX}warning: {escaped(path)}:2: "
            "line holds a number too large to write\n",
        )
        details = [obj["detail"] for obj in self.parse_out(out)]
        self.assertEqual(details, ["first", "last"])


class OutEqualsInputTests(IngestTestCase):
    def assert_refused(self, input_path: str, out_path: str) -> None:
        before = Path(input_path).read_bytes()
        code, out, err = self.ingest_opencode(
            input_path, ["--out", out_path]
        )
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertTrue(err.startswith(PROG_PREFIX), err)
        self.assertEqual(err.count("\n"), 1, err)
        self.assertTrue(err.isascii())
        self.assertEqual(Path(input_path).read_bytes(), before)

    def make_input(self) -> str:
        return self.write_file(
            "same.jsonl", [opencode("tool_after_skill", skill="testing")]
        )

    def test_same_path_is_refused_and_input_untouched(self) -> None:
        path = self.make_input()
        self.assert_refused(path, path)

    def test_relative_spelling_of_input_is_refused(self) -> None:
        path = self.make_input()
        relative = os.path.relpath(path)
        self.assertNotEqual(relative, path)
        self.assert_refused(path, relative)

    def test_symlink_to_input_is_refused(self) -> None:
        path = self.make_input()
        link = os.path.join(self._root, "alias.jsonl")
        os.symlink(path, link)
        self.assert_refused(path, link)

    def test_hard_link_to_input_is_refused_and_input_untouched(self) -> None:
        # Arrange
        path = self.make_input()
        link = os.path.join(self._root, "hard.jsonl")
        try:
            os.link(path, link)
        except OSError as exc:
            self.skipTest(f"hard links are not available here: {exc}")
        # Act and Assert
        self.assert_refused(path, link)

    def test_different_out_file_still_works(self) -> None:
        path = self.make_input()
        target = os.path.join(self._root, "other.jsonl")
        code, out, err = self.ingest_opencode(path, ["--out", target])
        self.assertEqual(code, 0)
        self.assertEqual(out, "")
        self.assertEqual(err, "")
        written = Path(target).read_text(encoding="ascii")
        self.assertEqual(len(written.splitlines()), 1)


class SubprocessTests(IngestTestCase):
    def make_input(self) -> str:
        return self.write_file(
            "sub.jsonl", [BLANK, opencode("tool_after_skill", skill="testing")]
        )

    def assert_subprocess_ingest(
        self,
        cwd: str,
        input_path: str,
        env: dict[str, str] | None = None,
    ) -> None:
        code, out, err = self.run_script(
            ["ingest", "--source", "opencode", "--input", input_path],
            cwd=cwd,
            env=env,
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(err, "")
        self.assertTrue(out.isascii())
        objs = self.parse_out(out)
        self.assertEqual(len(objs), 1)
        self.assertEqual(objs[0]["kind"], "skill_load")
        self.assertEqual(
            objs[0]["event_id"],
            ft_schema.make_event_id(
                "opencode", SESSION, TS, "skill_load",
                "opencode-plugin", "skill loaded: testing", 2,
            ),
        )

    def test_runs_from_another_working_directory(self) -> None:
        self.assert_subprocess_ingest(self._root, self.make_input())

    def test_runs_from_a_subfolder_of_the_tool_directory(self) -> None:
        self.assert_subprocess_ingest(TESTS_DIR, self.make_input())

    def test_space_and_non_ascii_directory_name_works(self) -> None:
        self.assertIn("\u00e4", os.path.basename(self._root))
        self.assertIn(" ", os.path.basename(self._root))
        self.assert_subprocess_ingest(self._root, self.make_input())

    def test_symlinked_input_file_works(self) -> None:
        target = self.make_input()
        link = os.path.join(self._root, "link.jsonl")
        os.symlink(target, link)
        self.assert_subprocess_ingest(self._root, link)


class RoundTripTests(IngestTestCase):
    def emit_session_start(self, log_path: str) -> None:
        """Run the real Antigravity dispatcher for one SessionStart payload."""
        dispatch = self.dispatch_module()
        work = os.path.join(self._root, "work")
        os.makedirs(work, exist_ok=True)
        hooks = os.path.join(self._root, "hooks")
        os.makedirs(hooks, exist_ok=True)
        payload = {
            "hookEventName": "SessionStart",
            "conversationId": AGY_SESSION,
            "rootConversationId": AGY_SESSION,
            "artifactDirectoryPath": os.path.join(self._root, "artifacts"),
            "cwd": work,
        }

        def runner(cmd, cwd, env, stdin_text, timeout):
            return (0, "{}", "")

        with mock.patch.dict(os.environ, {ENV_LOG_NAME: log_path}):
            dispatch.handle_event(
                payload, hooks_dir=Path(hooks), runner=runner
            )

    def read_lines(self, path: str) -> list[dict]:
        with open(path, encoding="ascii") as handle:
            return [json.loads(line) for line in handle.read().splitlines()]

    def test_emitter_log_ingests_and_verifies(self) -> None:
        log = os.path.join(self._root, "telemetry.jsonl")
        self.emit_session_start(log)
        emitted = self.read_lines(log)
        self.assertEqual(len(emitted), 1)
        self.assertEqual(emitted[0]["kind"], "session_start")
        emitted_id = emitted[0]["event_id"]

        ingested = os.path.join(self._root, "ingested.jsonl")
        code, out, err = self.run_ingest(
            ["--source", "agy", "--input", log, "--out", ingested]
        )
        self.assertEqual((code, out, err), (0, "", ""))
        events = self.read_lines(ingested)
        self.assertIn(emitted_id, [obj["event_id"] for obj in events])
        for obj in events:
            self.assertEqual(ft_schema.validate_event(obj), [])

        claims = os.path.join(self._root, "claims.jsonl")
        code, _out, err = self.run_cli(
            [
                "claim", "--out", claims,
                "--session-id", AGY_SESSION,
                "--skill", "testing",
                "--polarity", "helped",
                "--restriction", "none",
                "--kind", "helped_catch_defect",
                "--summary", "Session start context was loaded.",
                "--evidence-id", emitted_id,
            ]
        )
        self.assertEqual(code, 0, err)
        code, out, err = self.run_cli(
            ["verify", "--events", ingested, "--claims", claims]
        )
        self.assertEqual(code, 0, err)
        self.assertIn(" VERIFIED ", out)

        other = os.path.join(self._root, "claims-other.jsonl")
        code, _out, err = self.run_cli(
            [
                "claim", "--out", other,
                "--session-id", "other-sess",
                "--skill", "testing",
                "--polarity", "helped",
                "--restriction", "none",
                "--kind", "helped_catch_defect",
                "--summary", "Same claim, different session.",
                "--evidence-id", emitted_id,
            ]
        )
        self.assertEqual(code, 0, err)
        code, out, err = self.run_cli(
            ["verify", "--events", ingested, "--claims", other]
        )
        self.assertEqual(code, 1)
        self.assertIn("INVALID_EVIDENCE", out)

    def test_schema_drift_every_kind_validates_after_ingest(self) -> None:
        log = os.path.join(self._root, "drift.jsonl")
        self.emit_session_start(log)
        kinds = [
            ("compaction", "SessionStart compact"),
            ("skill_load", "skill loaded: testing"),
            ("gate_denied", "denied tool run_command"),
            ("gate_allowed", "prompt allowed with no pending gates"),
        ]
        extra = [
            agy_record(
                kind=kind,
                event_id=format(index + 1, "016x"),
                source="agy-dispatch",
                detail=detail,
            )
            for index, (kind, detail) in enumerate(kinds)
        ]
        with open(log, "ab") as handle:
            handle.write(physical(extra))
        path = os.path.join(self._root, "drift-out.jsonl")
        code, out, err = self.ingest_agy(log, ["--out", path])
        self.assertEqual((code, out, err), (0, "", ""))
        events = self.read_lines(path)
        self.assertEqual(
            sorted(obj["kind"] for obj in events),
            sorted(
                ["session_start", "compaction", "skill_load",
                 "gate_denied", "gate_allowed"]
            ),
        )
        for obj in events:
            self.assertEqual(ft_schema.validate_event(obj), [], obj)


if __name__ == "__main__":
    unittest.main()
