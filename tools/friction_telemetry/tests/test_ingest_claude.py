from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
TOOL_DIR = os.path.dirname(TESTS_DIR)
REPO_ROOT = os.path.dirname(os.path.dirname(TOOL_DIR))
sys.path.insert(0, TOOL_DIR)

import ft_schema  # noqa: E402

SCRIPT_PATH = os.path.join(TOOL_DIR, "friction_telemetry.py")
CONVERTER_PATH = os.path.join(
    REPO_ROOT, "tools", "session_events", "session_to_events.py"
)
ENV_LOG_NAME = "STS_TELEMETRY_LOG"
TEMP_PREFIX = "ft sp\u00e4ce "
PROG_PREFIX = "friction-telemetry: "
DIAG = (
    "friction-telemetry: error: --session-id is required with --source claude"
)
HARNESS = "claude"
SOURCE = "session-events"
SESSION = "ses-claude-1"
OTHER_SESSION = "ses-claude-2"
TS = "2026-01-01T00:00:00Z"
BLANK = ""
SYNTHETIC = "<synthetic>"
REAL_MODEL = "claude-sonnet-4"
LIMIT_5H = (
    "You've hit your 5-hour limit \u00b7 resets 2:10pm (America/Chicago)"
)
LIMIT_WEEKLY = "You've hit your weekly limit"
LIMIT_SESSION = "You've hit your session limit"
RATE_TEXT = "The API returned 429 Too Many Requests, retrying"


def escaped(text: str) -> str:
    """Return text as the stderr diagnostic shows it (ASCII-escaped)."""
    return text.encode("ascii", "backslashreplace").decode("ascii")


def canonical(obj: dict) -> str:
    """Serialize one object in the documented JSONL style (no newline)."""
    return json.dumps(
        obj, ensure_ascii=True, separators=(",", ":"), sort_keys=True
    )


def physical(items: list) -> bytes:
    """Build file bytes: dicts become canonical lines, strings UTF-8 lines."""
    data = b""
    for item in items:
        if isinstance(item, dict):
            raw = canonical(item).encode("ascii")
        else:
            raw = item.encode("utf-8")
        data += raw + b"\n"
    return data


def without(record: dict, key: str) -> dict:
    copy = dict(record)
    copy.pop(key, None)
    return copy


def skill_record(skill: object = "testing", ts: object = TS) -> dict:
    """Build one converter skill.invoked record."""
    return {"ts": ts, "event": "skill.invoked", "skill": skill}


def quota_record(
    text: object = LIMIT_5H, model: object = SYNTHETIC, ts: object = TS
) -> dict:
    """Build one converter assistant.message record."""
    return {
        "ts": ts,
        "event": "assistant.message",
        "model": model,
        "text": text,
    }


def compacted_record(trigger: object = "auto", ts: object = TS) -> dict:
    """Build one converter session.compacted record."""
    return {"ts": ts, "event": "session.compacted", "trigger": trigger}


def tool_error_record(tool: object = "Bash", ts: object = TS) -> dict:
    """Build one converter tool.error record."""
    return {
        "ts": ts,
        "event": "tool.error",
        "tool_use_id": "toolu_1",
        "tool": tool,
    }


def quota_exhausted_record(status: object = 429, ts: object = TS) -> dict:
    """Build one converter quota.exhausted record."""
    return {"ts": ts, "event": "quota.exhausted", "status": status}


def resumed_record(ts: object = TS) -> dict:
    """Build one converter session.resumed record."""
    return {"ts": ts, "event": "session.resumed"}


def build_compact_boundary(ts: str, trigger: str = "auto") -> dict:
    """Copy of the converter test builder: a compact_boundary record."""
    return {
        "type": "system",
        "subtype": "compact_boundary",
        "timestamp": ts,
        "compactMetadata": {"trigger": trigger},
    }


def build_attachment(ts: str, hook_name: str) -> dict:
    """Copy of the converter test builder: a hook attachment record."""
    return {
        "type": "attachment",
        "timestamp": ts,
        "attachment": {"hookName": hook_name},
    }


def build_tool_use_record(
    ts: str, tool_use_id: str, name: str, tool_input: dict
) -> dict:
    """Copy of the converter test builder: one tool_use block."""
    block = {
        "type": "tool_use",
        "id": tool_use_id,
        "name": name,
        "input": tool_input,
    }
    return {
        "type": "assistant",
        "timestamp": ts,
        "message": {"model": REAL_MODEL, "content": [block]},
    }


def build_tool_result_record(
    ts: str, tool_use_id: str, content: str, is_error: bool
) -> dict:
    """Copy of the converter test builder: one tool_result block."""
    block = {
        "type": "tool_result",
        "tool_use_id": tool_use_id,
        "content": content,
        "is_error": is_error,
    }
    return {
        "type": "user",
        "timestamp": ts,
        "message": {"content": [block]},
    }


def build_api_error_record(ts: str, text: str) -> dict:
    """Copy of the converter test builder: an API error (rate_limit)."""
    return {
        "type": "assistant",
        "timestamp": ts,
        "isApiErrorMessage": True,
        "error": "rate_limit",
        "apiErrorStatus": 429,
        "message": {
            "model": SYNTHETIC,
            "content": [{"type": "text", "text": text}],
        },
    }


def build_ordinary_assistant_record(ts: str, text: str) -> dict:
    """Copy of the converter test builder: an ordinary assistant text."""
    return {
        "type": "assistant",
        "timestamp": ts,
        "message": {
            "model": REAL_MODEL,
            "content": [{"type": "text", "text": text}],
        },
    }


class ClaudeTestCase(unittest.TestCase):
    """Base class: modules under test are imported at run time.

    While ft_ingest is missing or the claude source is not accepted, each
    test fails through self.fail or an assertion (a run-time FAIL, not an
    import ERROR).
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

    def require_ingest(self) -> None:
        self.load_module("ft_ingest")
        self.assertIn(
            "ft_ingest",
            self.cli().COMMAND_MODULES,
            "ingest subcommand is not registered",
        )

    def write_file(self, name: str, items: list) -> str:
        path = os.path.join(self._root, name)
        with open(path, "wb") as handle:
            handle.write(physical(items))
        return path

    def run_cli(self, argv: list[str]) -> tuple[int, str, str]:
        cli = self.cli()
        out = io.StringIO()
        err = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(argv)
        return code, out.getvalue(), err.getvalue()

    def ingest_claude(
        self, path: str, session: str = SESSION, extra: list[str] | None = None
    ) -> tuple[int, str, str]:
        self.require_ingest()
        argv = ["ingest", "--source", "claude", "--input", path]
        argv += ["--session-id", session, *(extra or [])]
        return self.run_cli(argv)

    def run_script(
        self,
        argv: list[str],
        cwd: str,
        env: dict[str, str] | None = None,
    ) -> tuple[int, str, str]:
        self.require_ingest()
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

    @staticmethod
    def parse_out(out: str) -> list[dict]:
        return [json.loads(line) for line in out.splitlines()]

    def expected_event_id(
        self, kind: str, detail: str, line_no: int
    ) -> str:
        return ft_schema.make_event_id(
            HARNESS, SESSION, TS, kind, SOURCE, detail, line_no
        )

    def assert_single_mapped(
        self, record: dict, kind: str, detail: str
    ) -> None:
        """The record at line 2 maps to exactly one event with these fields."""
        path = self.write_file("m.jsonl", [BLANK, record])
        code, out, err = self.ingest_claude(path)
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertTrue(out.isascii(), "stdout must be plain ASCII")
        events = self.parse_out(out)
        self.assertEqual(len(events), 1, out)
        obj = events[0]
        self.assertEqual(out, canonical(obj) + "\n")
        self.assertEqual(
            set(obj),
            {
                "event_id",
                "harness",
                "kind",
                "detail",
                "session_id",
                "source",
                "ts",
                "schema_version",
            },
        )
        self.assertEqual(obj["kind"], kind)
        self.assertEqual(obj["source"], SOURCE)
        self.assertEqual(obj["detail"], detail)
        self.assertEqual(obj["harness"], HARNESS)
        self.assertEqual(obj["session_id"], SESSION)
        self.assertEqual(obj["ts"], TS)
        self.assertEqual(obj["schema_version"], "1")
        self.assertEqual(
            obj["event_id"], self.expected_event_id(kind, detail, 2)
        )
        self.assertEqual(ft_schema.validate_event(obj), [])


class SkillInvokedTests(ClaudeTestCase):
    def test_skill_invoked_maps_to_skill_load(self) -> None:
        path = self.write_file("s.jsonl", [BLANK, skill_record("testing")])
        code, out, err = self.ingest_claude(path)
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertTrue(out.isascii(), "stdout must be plain ASCII")
        lines = out.splitlines()
        self.assertEqual(len(lines), 1, out)
        obj = json.loads(lines[0])
        self.assertEqual(lines[0], canonical(obj))
        self.assertEqual(
            set(obj),
            {
                "event_id",
                "harness",
                "kind",
                "detail",
                "session_id",
                "source",
                "ts",
                "schema_version",
            },
        )
        self.assertEqual(obj["kind"], "skill_load")
        self.assertEqual(obj["source"], SOURCE)
        self.assertEqual(obj["detail"], "skill loaded: testing")
        self.assertEqual(obj["harness"], HARNESS)
        self.assertEqual(obj["session_id"], SESSION)
        self.assertEqual(obj["ts"], TS)
        self.assertEqual(obj["schema_version"], "1")
        self.assertEqual(
            obj["event_id"],
            self.expected_event_id("skill_load", "skill loaded: testing", 2),
        )
        self.assertEqual(ft_schema.validate_event(obj), [])


class AssistantMessageTests(ClaudeTestCase):
    def test_non_quota_assistant_messages_write_nothing(self) -> None:
        # The text of an assistant.message is no longer a signal: even a
        # synthetic usage-limit sentence writes nothing (quota.exhausted
        # carries the usage limit instead).
        cases = (
            ("synthetic 5-hour limit text", quota_record(text=LIMIT_5H)),
            ("synthetic weekly limit text", quota_record(text=LIMIT_WEEKLY)),
            ("synthetic session limit text", quota_record(text=LIMIT_SESSION)),
            (
                "429 in ordinary text",
                quota_record(text=RATE_TEXT, model=REAL_MODEL),
            ),
            (
                "limit sentence in the middle",
                quota_record(
                    text="Note: You've hit your 5-hour limit earlier"
                ),
            ),
            (
                "real model name",
                quota_record(text=LIMIT_5H, model=REAL_MODEL),
            ),
            (
                "model missing",
                without(quota_record(text=LIMIT_5H), "model"),
            ),
            (
                "model null",
                quota_record(text=LIMIT_5H, model=None),
            ),
            (
                "RESOURCE_EXHAUSTED wording",
                quota_record(text="RESOURCE_EXHAUSTED: quota exceeded"),
            ),
            (
                "API 429 wording",
                quota_record(text="API Error: 429 rate_limit_error"),
            ),
        )
        for label, record in cases:
            with self.subTest(label=label):
                path = self.write_file("n.jsonl", [BLANK, record])
                code, out, err = self.ingest_claude(path)
                self.assertEqual(code, 0)
                self.assertEqual(out, "")
                self.assertEqual(err, "")


class UnmappedEventTests(ClaudeTestCase):
    def test_known_unmapped_events_are_silent(self) -> None:
        records = (
            {"ts": TS, "event": "user.message", "text": "hello"},
            {
                "ts": TS,
                "event": "subagent.started",
                "tool_use_id": "t1",
                "agent_type": "general-purpose",
                "model": "sonnet",
            },
            {
                "ts": TS,
                "event": "subagent.completed",
                "tool_use_id": "t1",
                "text": "done",
            },
            quota_record(text="hello there", model=REAL_MODEL),
            quota_record(text=LIMIT_5H),
        )
        for record in records:
            with self.subTest(event=record["event"]):
                path = self.write_file("u.jsonl", [BLANK, record])
                code, out, err = self.ingest_claude(path)
                self.assertEqual(code, 0)
                self.assertEqual(out, "")
                self.assertEqual(err, "")


class WarningTests(ClaudeTestCase):
    def assert_warned_and_good_line_kept(
        self, bad: object, reason: str
    ) -> None:
        """Bad record at line 2 warns; the good skill at line 3 still maps."""
        path = self.write_file(
            "w.jsonl", [BLANK, bad, skill_record("testing")]
        )
        code, out, err = self.ingest_claude(path)
        self.assertEqual(code, 0)
        self.assertEqual(
            err,
            f"{PROG_PREFIX}warning: {escaped(path)}:2: {reason}\n",
        )
        events = self.parse_out(out)
        self.assertEqual(len(events), 1, out)
        self.assertEqual(events[0]["kind"], "skill_load")
        self.assertEqual(
            events[0]["event_id"],
            self.expected_event_id("skill_load", "skill loaded: testing", 3),
        )

    def test_unrecognized_event_warns(self) -> None:
        self.assert_warned_and_good_line_kept(
            {"ts": TS, "event": "tool.start"},
            "unrecognized event tool.start",
        )

    def test_missing_event_name_warns(self) -> None:
        self.assert_warned_and_good_line_kept(
            without(skill_record(), "event"), "missing event name"
        )

    def test_skill_without_usable_name_warns(self) -> None:
        cases = (
            without(skill_record(), "skill"),
            skill_record(skill=""),
            skill_record(skill=5),
        )
        for record in cases:
            with self.subTest(record=record):
                self.assert_warned_and_good_line_kept(
                    record, "missing skill name"
                )

    def test_mappable_record_with_bad_timestamp_warns(self) -> None:
        cases = (
            skill_record(ts=None),
            without(skill_record(), "ts"),
            skill_record(ts="not a time"),
            compacted_record(ts=None),
            without(tool_error_record(), "ts"),
            quota_exhausted_record(ts="not a time"),
            resumed_record(ts=None),
        )
        for record in cases:
            with self.subTest(record=record):
                self.assert_warned_and_good_line_kept(
                    record, "invalid timestamp"
                )


class CompactedTests(ClaudeTestCase):
    def test_compacted_with_trigger_maps_to_compaction(self) -> None:
        cases = (
            ("auto", "context compacted: auto"),
            ("manual", "context compacted: manual"),
        )
        for trigger, detail in cases:
            with self.subTest(trigger=trigger):
                self.assert_single_mapped(
                    compacted_record(trigger), "compaction", detail
                )

    def test_compacted_without_usable_trigger_has_bare_detail(self) -> None:
        cases = (
            compacted_record(trigger=None),
            without(compacted_record(), "trigger"),
            compacted_record(trigger=""),
            compacted_record(trigger=3),
        )
        for record in cases:
            with self.subTest(record=record):
                self.assert_single_mapped(
                    record, "compaction", "context compacted"
                )


class ToolErrorTests(ClaudeTestCase):
    def test_tool_error_with_tool_name_maps_to_named_detail(self) -> None:
        self.assert_single_mapped(
            tool_error_record(tool="Bash"), "tool_error", "tool error: Bash"
        )

    def test_tool_error_without_usable_tool_has_bare_detail(self) -> None:
        cases = (
            tool_error_record(tool=None),
            without(tool_error_record(), "tool"),
            tool_error_record(tool=""),
            tool_error_record(tool=7),
        )
        for record in cases:
            with self.subTest(record=record):
                self.assert_single_mapped(record, "tool_error", "tool error")

    def test_tool_error_non_ascii_tool_name_is_escaped(self) -> None:
        # The detail is ASCII-escaped: u00e4 is written as the text \xe4.
        self.assert_single_mapped(
            tool_error_record(tool="B\u00e4sh"),
            "tool_error",
            "tool error: B\\xe4sh",
        )


class QuotaExhaustedTests(ClaudeTestCase):
    def test_quota_status_int_or_string_maps_to_status_detail(self) -> None:
        cases = (
            (429, "usage limit reached: status 429"),
            ("429", "usage limit reached: status 429"),
        )
        for status, detail in cases:
            with self.subTest(status=status):
                self.assert_single_mapped(
                    quota_exhausted_record(status=status),
                    "quota_exhausted",
                    detail,
                )

    def test_quota_unusable_status_has_bare_detail(self) -> None:
        cases = (
            quota_exhausted_record(status=None),
            without(quota_exhausted_record(), "status"),
            quota_exhausted_record(status=True),
            quota_exhausted_record(status=[429]),
            quota_exhausted_record(status=""),
        )
        for record in cases:
            with self.subTest(record=record):
                self.assert_single_mapped(
                    record, "quota_exhausted", "usage limit reached"
                )


class RestartTests(ClaudeTestCase):
    def test_session_resumed_maps_to_restart(self) -> None:
        self.assert_single_mapped(
            resumed_record(), "restart", "session resumed"
        )


class ConverterNewEventsTests(ClaudeTestCase):
    def convert_transcript(self, records: list) -> str:
        transcript = os.path.join(self._root, "new-transcript.jsonl")
        with open(transcript, "wb") as handle:
            handle.write(physical(records))
        events_path = os.path.join(self._root, "new-events.jsonl")
        proc = subprocess.run(
            [
                sys.executable,
                "-B",
                CONVERTER_PATH,
                transcript,
                "--out",
                events_path,
            ],
            cwd=self._root,
            capture_output=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return events_path

    def test_converter_new_events_ingest_once_in_file_order(self) -> None:
        self.require_ingest()
        records = [
            build_tool_use_record(TS, "t1", "Skill", {"skill": "testing"}),
            build_compact_boundary(TS, trigger="auto"),
            build_tool_use_record(TS, "toolu_E1", "Bash", {"command": "x"}),
            build_tool_result_record(TS, "toolu_E1", "Made-up failure.", True),
            build_api_error_record(TS, "Made-up limit notice."),
            build_ordinary_assistant_record(TS, "Error 429 in this log."),
            build_attachment(TS, "SessionStart:resume"),
        ]
        events_path = self.convert_transcript(records)
        ingested = os.path.join(self._root, "new-ingested.jsonl")
        code, out, err = self.ingest_claude(
            events_path, extra=["--out", ingested]
        )
        self.assertEqual(code, 0)
        self.assertEqual(out, "")
        self.assertEqual(err, "")
        with open(ingested, encoding="ascii") as handle:
            events = [json.loads(line) for line in handle]
        self.assertEqual(
            [event["kind"] for event in events],
            ["skill_load", "compaction", "tool_error", "quota_exhausted",
             "restart"],
        )
        self.assertEqual(
            [event["detail"] for event in events],
            [
                "skill loaded: testing",
                "context compacted: auto",
                "tool error: Bash",
                "usage limit reached: status 429",
                "session resumed",
            ],
        )

        claims = os.path.join(self._root, "no-claims.jsonl")
        with open(claims, "wb"):
            pass
        code, _out, err = self.run_cli(
            ["verify", "--events", ingested, "--claims", claims]
        )
        self.assertEqual(code, 0, err)
        code, out, err = self.run_cli(
            ["summarize", "--events", ingested]
        )
        self.assertEqual(code, 0, err)
        for fragment in (
            "compaction=1",
            "tool_error=1",
            "quota_exhausted=1",
            "restart=1",
        ):
            self.assertIn(fragment, out)


class SessionIdTests(ClaudeTestCase):
    def test_missing_or_empty_session_id_exits_two(self) -> None:
        self.require_ingest()
        path = self.write_file("s.jsonl", [BLANK, skill_record()])
        cases = (
            ("absent", []),
            ("empty", ["--session-id", ""]),
        )
        for label, extra in cases:
            with self.subTest(label=label):
                out_path = os.path.join(self._root, f"none-{label}.jsonl")
                argv = [
                    "ingest",
                    "--source",
                    "claude",
                    "--input",
                    path,
                    "--out",
                    out_path,
                    *extra,
                ]
                code, out, err = self.run_cli(argv)
                self.assertEqual(code, 2)
                self.assertEqual(out, "")
                self.assertEqual(err, DIAG + "\n")
                self.assertFalse(os.path.exists(out_path))


class ConverterEndToEndTests(ClaudeTestCase):
    def test_converter_output_ingests_and_verifies(self) -> None:
        self.require_ingest()
        transcript = os.path.join(self._root, "transcript.jsonl")
        records = [
            {
                "type": "user",
                "timestamp": TS,
                "message": {"content": "please audit"},
            },
            {
                "type": "assistant",
                "timestamp": TS,
                "message": {
                    "model": REAL_MODEL,
                    "content": [
                        {
                            "type": "tool_use",
                            "id": "t1",
                            "name": "Skill",
                            "input": {"skill": "testing"},
                        }
                    ],
                },
            },
            build_api_error_record(TS, LIMIT_5H),
            {
                "type": "assistant",
                "timestamp": TS,
                "message": {
                    "model": REAL_MODEL,
                    "content": [{"type": "text", "text": RATE_TEXT}],
                },
            },
        ]
        with open(transcript, "wb") as handle:
            handle.write(physical(records))
        events_path = os.path.join(self._root, "events.jsonl")
        proc = subprocess.run(
            [
                sys.executable,
                "-B",
                CONVERTER_PATH,
                transcript,
                "--out",
                events_path,
            ],
            cwd=self._root,
            capture_output=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)

        ingested = os.path.join(self._root, "ingested.jsonl")
        code, out, err = self.ingest_claude(
            events_path, extra=["--out", ingested]
        )
        self.assertEqual(code, 0)
        self.assertEqual(out, "")
        self.assertEqual(err, "")
        with open(ingested, encoding="ascii") as handle:
            events = [json.loads(line) for line in handle]
        self.assertEqual(
            [event["kind"] for event in events],
            ["skill_load", "quota_exhausted"],
        )
        skill_id = events[0]["event_id"]

        claim_ok = os.path.join(self._root, "claim-ok.jsonl")
        claim_other = os.path.join(self._root, "claim-other.jsonl")
        for path, session in (
            (claim_ok, SESSION),
            (claim_other, OTHER_SESSION),
        ):
            code, _out, err = self.run_cli(
                [
                    "claim",
                    "--out",
                    path,
                    "--session-id",
                    session,
                    "--skill",
                    "testing",
                    "--polarity",
                    "helped",
                    "--restriction",
                    "none",
                    "--kind",
                    "helped_catch_defect",
                    "--summary",
                    "loaded the testing skill",
                    "--evidence-id",
                    skill_id,
                ]
            )
            self.assertEqual(code, 0, err)
            self.assertEqual(err, "")

        code, _out, err = self.run_cli(
            ["verify", "--events", ingested, "--claims", claim_ok]
        )
        self.assertEqual(code, 0, err)
        code, _out, err = self.run_cli(
            ["verify", "--events", ingested, "--claims", claim_other]
        )
        self.assertEqual(code, 1, err)


class EntryPathTests(ClaudeTestCase):
    def input_file(self) -> str:
        return self.write_file(
            "entry.jsonl", [BLANK, skill_record(), quota_exhausted_record()]
        )

    def expected_out(self, path: str) -> str:
        code, out, err = self.ingest_claude(path)
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertEqual(len(out.splitlines()), 2, out)
        return out

    def assert_script_matches(
        self,
        path: str,
        cwd: str,
        env: dict[str, str] | None = None,
    ) -> None:
        argv = [
            "ingest",
            "--source",
            "claude",
            "--input",
            path,
            "--session-id",
            SESSION,
        ]
        code, out, err = self.run_script(argv, cwd=cwd, env=env)
        self.assertEqual(code, 0, err)
        self.assertEqual(err, "")
        self.assertEqual(out, self.expected_out(path))

    def test_ingest_from_other_directory(self) -> None:
        path = self.input_file()
        other = os.path.join(self._root, "elsewhere")
        os.mkdir(other)
        self.assert_script_matches(path, cwd=other)

    def test_ingest_from_subfolder(self) -> None:
        path = self.input_file()
        sub = os.path.join(self._root, "sub", "deeper")
        os.makedirs(sub)
        self.assert_script_matches(path, cwd=sub)

    def test_ingest_with_exported_cdpath(self) -> None:
        path = self.input_file()
        env = dict(os.environ)
        env.pop(ENV_LOG_NAME, None)
        env["CDPATH"] = self._root
        self.assert_script_matches(path, cwd=self._root, env=env)

    def test_ingest_in_space_and_non_ascii_directory(self) -> None:
        path = self.input_file()
        self.assertIn(" ", os.path.basename(self._root))
        self.assert_script_matches(path, cwd=self._root)

    def test_ingest_through_symlink(self) -> None:
        path = self.input_file()
        link = os.path.join(self._root, "linked input.jsonl")
        os.symlink(path, link)
        self.assert_script_matches(link, cwd=self._root)


class IdempotenceTests(ClaudeTestCase):
    def test_two_runs_are_byte_identical(self) -> None:
        self.require_ingest()
        path = self.write_file(
            "i.jsonl", [BLANK, skill_record(), quota_record()]
        )
        outputs = []
        for name in ("first.jsonl", "second.jsonl"):
            out_path = os.path.join(self._root, name)
            code, _out, err = self.ingest_claude(
                path, extra=["--out", out_path]
            )
            self.assertEqual(code, 0)
            self.assertEqual(err, "")
            with open(out_path, "rb") as handle:
                outputs.append(handle.read())
        self.assertTrue(outputs[0], "output must not be empty")
        self.assertEqual(outputs[0], outputs[1])

    def test_same_record_at_other_line_gets_other_id(self) -> None:
        self.require_ingest()
        path = self.write_file(
            "d.jsonl", [skill_record(), BLANK, skill_record()]
        )
        code, out, err = self.ingest_claude(path)
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        events = self.parse_out(out)
        self.assertEqual(len(events), 2, out)
        first, third = events[0]["event_id"], events[1]["event_id"]
        self.assertNotEqual(first, third)
        self.assertEqual(
            first,
            self.expected_event_id("skill_load", "skill loaded: testing", 1),
        )
        self.assertEqual(
            third,
            self.expected_event_id("skill_load", "skill loaded: testing", 3),
        )


if __name__ == "__main__":
    unittest.main()
