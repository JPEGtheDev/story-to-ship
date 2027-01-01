from __future__ import annotations

import contextlib
import io
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
TOOL_DIR = os.path.dirname(TESTS_DIR)
sys.path.insert(0, TOOL_DIR)

SCRIPT_PATH = os.path.join(TOOL_DIR, "friction_telemetry.py")
ENV_LOG_NAME = "STS_TELEMETRY_LOG"
TEMP_PREFIX = "ft sp\u00e4ce "
SKILL_NON_ASCII = "t\u00e9sting"
DEFAULT_TS = "2026-01-01T00:00:00Z"

SESSION_A = "sess-A"
SESSION_B = "sess-B"
SESSION_C = "sess-C"

RESTRICTION_KEYS = ("none", "mild", "moderate", "severe")
FRICTION_KEYS = (
    "helped_catch_defect",
    "extra_turns",
    "false_positive_gate",
    "context_bloat",
    "conflicting_rules",
    "blocked_shortcut",
    "reload_interruption",
    "unclear_rule",
    "other",
)
COUNT_KEYS = (
    "compaction",
    "restart",
    "gate_denied",
    "gate_allowed",
    "skill_load",
    "tool_error",
    "quota_exhausted",
)

# Hand-computed expectations for the main scenario.
# Session A: 12 events from minute 0 to minute 11 (span 660 s). Gate denials
# sit at zero-based positions 6 and 8. Early half = first 6 events (0 denials,
# rate 0.0); late half = last 6 events (2 denials, rate 2/6 = 0.3333).
# Session B: 3 events from 01:00:00Z to 01:01:00Z (span 60 s), no denials.
SPAN_A = 660
SPAN_B = 60
DRIFT_A = 0.3333


def escaped(text: str) -> str:
    """Return text as the stderr diagnostic shows it (ASCII-escaped)."""
    return text.encode("ascii", "backslashreplace").decode("ascii")


def minute_ts(minute: int) -> str:
    return f"2026-01-01T00:{minute:02d}:00Z"


def make_event(
    event_id: str,
    session_id: str,
    kind: str,
    ts: str = DEFAULT_TS,
    harness: str = "claude",
    tier: str | None = None,
) -> dict:
    """Build a valid event object; tier is omitted when None."""
    obj = {
        "schema_version": "1",
        "event_id": event_id,
        "session_id": session_id,
        "source": "hook",
        "ts": ts,
        "harness": harness,
        "kind": kind,
        "detail": "",
    }
    if tier is not None:
        obj["model_tier"] = tier
    return obj


def make_claim(
    claim_id: str,
    session_id: str,
    evidence: list[str],
    skill: str = "testing",
    polarity: str = "hurt",
    restriction: str = "mild",
    friction: str = "extra_turns",
) -> dict:
    """Build a valid claim object for the claims file."""
    return {
        "schema_version": "1",
        "claim_id": claim_id,
        "session_id": session_id,
        "skill": skill,
        "summary": "Observed while the skill ran.",
        "polarity": polarity,
        "restriction_level": restriction,
        "friction_kind": friction,
        "evidence_ids": list(evidence),
    }


def jsonl_bytes(objects: list[dict]) -> bytes:
    """Serialize objects one per line with the documented JSON style."""
    lines = [
        json.dumps(
            obj, ensure_ascii=True, separators=(",", ":"), sort_keys=True
        )
        for obj in objects
    ]
    return "".join(line + "\n" for line in lines).encode("ascii")


def canonical_json(obj: dict) -> str:
    return json.dumps(
        obj, ensure_ascii=True, separators=(",", ":"), sort_keys=True
    )


def tally(keys: tuple[str, ...], nonzero: dict | None = None) -> dict:
    """Return a count per key, 0 for every key not named in nonzero."""
    given = nonzero or {}
    return {key: given.get(key, 0) for key in keys}


def kv(keys: tuple[str, ...], counts: dict) -> str:
    return " ".join(f"{key}={counts[key]}" for key in keys)


def rate_text(value: float | None) -> str:
    return "n/a" if value is None else str(value)


def verified_block(
    helped: int = 0,
    hurt: int = 0,
    neutral: int = 0,
    restriction: dict | None = None,
    friction: dict | None = None,
    evidence: tuple[str, ...] = (),
) -> dict:
    return {
        "helped": helped,
        "hurt": hurt,
        "neutral": neutral,
        "restriction_counts": tally(RESTRICTION_KEYS, restriction),
        "friction_kind_counts": tally(FRICTION_KEYS, friction),
        "evidence_ids": list(evidence),
    }


def subjective_block(
    count: int = 0,
    restriction: dict | None = None,
    friction: dict | None = None,
) -> dict:
    return {
        "count": count,
        "restriction_counts": tally(RESTRICTION_KEYS, restriction),
        "friction_kind_counts": tally(FRICTION_KEYS, friction),
    }


def rejected_block(count: int = 0) -> dict:
    return {"invalid_evidence_claims": count}


def session_object(
    session_id: str,
    harness: str,
    event_count: int,
    span: int | float,
    counts: dict,
    tiers: dict,
    early: float | None,
    late: float | None,
    drift: float | None,
) -> dict:
    obj = {
        "session_id": session_id,
        "harness": harness,
        "event_count": event_count,
        "span_seconds": span,
    }
    obj.update(tally(COUNT_KEYS, counts))
    obj["quota_exhausted_by_tier"] = tiers
    obj["early_gate_denial_rate"] = early
    obj["late_gate_denial_rate"] = late
    obj["drift_delta"] = drift
    return obj


def session_text_lines(obj: dict) -> list[str]:
    tiers = obj["quota_exhausted_by_tier"]
    tier_text = " ".join(f"{tier}={tiers[tier]}" for tier in sorted(tiers))
    return [
        f"session {obj['session_id']} harness={obj['harness']} "
        f"events={obj['event_count']} span_seconds={obj['span_seconds']}",
        kv(COUNT_KEYS, obj),
        f"quota_exhausted_by_tier: {tier_text or 'none'}",
        "gate_denial_rate "
        f"early={rate_text(obj['early_gate_denial_rate'])} "
        f"late={rate_text(obj['late_gate_denial_rate'])} "
        f"drift_delta={rate_text(obj['drift_delta'])}",
    ]


def skill_text_lines(display_name: str, skill: dict) -> list[str]:
    verified = skill["verified"]
    subjective = skill["subjective"]
    rejected = skill["rejected"]
    evidence = ",".join(verified["evidence_ids"]) or "none"
    return [
        f"skill {display_name}",
        f"verified helped={verified['helped']} hurt={verified['hurt']} "
        f"neutral={verified['neutral']}",
        "verified restriction "
        + kv(RESTRICTION_KEYS, verified["restriction_counts"]),
        "verified friction_kinds "
        + kv(FRICTION_KEYS, verified["friction_kind_counts"]),
        f"verified evidence_ids {evidence}",
        f"subjective count={subjective['count']}",
        "subjective restriction "
        + kv(RESTRICTION_KEYS, subjective["restriction_counts"]),
        "subjective friction_kinds "
        + kv(FRICTION_KEYS, subjective["friction_kind_counts"]),
        "rejected invalid_evidence_claims="
        f"{rejected['invalid_evidence_claims']}",
    ]


def main_events() -> list[dict]:
    """Session B (opencode) is written first; output must still sort A, B."""
    session_b = [
        make_event("b1", SESSION_B, "skill_load", "2026-01-01T01:00:00Z",
                   "opencode"),
        make_event("b2", SESSION_B, "tool_error", "2026-01-01T01:00:30Z",
                   "opencode"),
        make_event("b3", SESSION_B, "gate_allowed", "2026-01-01T01:01:00Z",
                   "opencode"),
    ]
    session_a = [
        make_event("a1", SESSION_A, "session_start", minute_ts(0)),
        make_event("a2", SESSION_A, "skill_load", minute_ts(1)),
        make_event("a3", SESSION_A, "compaction", minute_ts(2)),
        make_event("a4", SESSION_A, "gate_allowed", minute_ts(3)),
        make_event("a5", SESSION_A, "restart", minute_ts(4)),
        make_event("a6", SESSION_A, "gate_allowed", minute_ts(5)),
        make_event("a7", SESSION_A, "gate_denied", minute_ts(6)),
        make_event("a8", SESSION_A, "quota_exhausted", minute_ts(7),
                   tier="large"),
        make_event("a9", SESSION_A, "gate_denied", minute_ts(8)),
        make_event("a10", SESSION_A, "quota_exhausted", minute_ts(9),
                   tier="small"),
        make_event("a11", SESSION_A, "quota_exhausted", minute_ts(10)),
        make_event("a12", SESSION_A, "quota_exhausted", minute_ts(11),
                   tier="medium"),
    ]
    return session_b + session_a


def main_claims() -> list[dict]:
    return [
        make_claim("c1", SESSION_A, ["a7"], "testing", "helped", "none",
                   "helped_catch_defect"),
        make_claim("c2", SESSION_A, ["a9", "a3"], "testing", "hurt",
                   "moderate", "extra_turns"),
        make_claim("c3", SESSION_A, ["a3"], "testing", "neutral", "mild",
                   "context_bloat"),
        make_claim("c4", SESSION_A, [], "testing", "hurt", "severe",
                   "unclear_rule"),
        make_claim("c5", SESSION_A, ["zz"], "testing", "hurt", "mild",
                   "other"),
        make_claim("c6", SESSION_B, [], "writing-plans", "neutral", "none",
                   "other"),
        make_claim("c7", SESSION_B, ["a1"], "subagents", "hurt", "mild",
                   "conflicting_rules"),
        make_claim("c8", SESSION_A, [], SKILL_NON_ASCII, "hurt", "mild",
                   "false_positive_gate"),
    ]


def expected_main_sessions() -> list[dict]:
    session_a = session_object(
        SESSION_A,
        "claude",
        12,
        SPAN_A,
        {
            "compaction": 1,
            "restart": 1,
            "gate_denied": 2,
            "gate_allowed": 2,
            "skill_load": 1,
            "quota_exhausted": 4,
        },
        {"large": 1, "medium": 1, "small": 1, "unknown": 1},
        0.0,
        0.3333,
        DRIFT_A,
    )
    session_b = session_object(
        SESSION_B,
        "opencode",
        3,
        SPAN_B,
        {"gate_allowed": 1, "skill_load": 1, "tool_error": 1},
        {},
        0.0,
        0.0,
        0.0,
    )
    return [session_a, session_b]


def expected_main_skills() -> dict:
    testing = {
        "verified": verified_block(
            helped=1,
            hurt=1,
            neutral=1,
            restriction={"none": 1, "mild": 1, "moderate": 1},
            friction={
                "helped_catch_defect": 1,
                "extra_turns": 1,
                "context_bloat": 1,
            },
            evidence=("a3", "a7", "a9"),
        ),
        "subjective": subjective_block(
            count=1,
            restriction={"severe": 1},
            friction={"unclear_rule": 1},
        ),
        "rejected": rejected_block(1),
    }
    writing_plans = {
        "verified": verified_block(),
        "subjective": subjective_block(
            count=1, restriction={"none": 1}, friction={"other": 1}
        ),
        "rejected": rejected_block(0),
    }
    subagents = {
        "verified": verified_block(),
        "subjective": subjective_block(),
        "rejected": rejected_block(1),
    }
    non_ascii = {
        "verified": verified_block(),
        "subjective": subjective_block(
            count=1,
            restriction={"mild": 1},
            friction={"false_positive_gate": 1},
        ),
        "rejected": rejected_block(0),
    }
    return {
        "testing": testing,
        "writing-plans": writing_plans,
        "subagents": subagents,
        SKILL_NON_ASCII: non_ascii,
    }


def expected_main_object() -> dict:
    return {
        "sessions": expected_main_sessions(),
        "skills": expected_main_skills(),
    }


ONE_EVENT_TEXT = (
    "sessions: 1\n"
    "session sess-A harness=claude events=1 span_seconds=0\n"
    "compaction=0 restart=0 gate_denied=0 gate_allowed=0 skill_load=1 "
    "tool_error=0 quota_exhausted=0\n"
    "quota_exhausted_by_tier: none\n"
    "gate_denial_rate early=n/a late=n/a drift_delta=n/a\n"
    "skills: 0\n"
)


class SummarizeTestCase(unittest.TestCase):
    """Base class: temp directory, env cleanup and CLI helpers.

    The entry point is imported at run time; a missing module fails the
    test through self.fail instead of an import error.
    """

    def setUp(self) -> None:
        self._saved_env = os.environ.pop(ENV_LOG_NAME, None)
        self._tmp_root = tempfile.mkdtemp(prefix=TEMP_PREFIX)

    def tearDown(self) -> None:
        shutil.rmtree(self._tmp_root, ignore_errors=True)
        if self._saved_env is not None:
            os.environ[ENV_LOG_NAME] = self._saved_env

    def cli(self):
        try:
            __import__("friction_telemetry")
        except ImportError as exc:
            self.fail(f"module friction_telemetry is missing: {exc}")
        return sys.modules["friction_telemetry"]

    def write_bytes(self, name: str, data: bytes) -> str:
        path = os.path.join(self._tmp_root, name)
        with open(path, "wb") as handle:
            handle.write(data)
        return path

    def write_jsonl(self, name: str, objects: list[dict]) -> str:
        return self.write_bytes(name, jsonl_bytes(objects))

    def run_main(self, argv: list[str]) -> tuple[int, str, str]:
        """Drive main(argv) in-process; return (exit code, stdout, stderr)."""
        cli = self.cli()
        out = io.StringIO()
        err = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(argv)
        return code, out.getvalue(), err.getvalue()

    def summarize(
        self,
        events: list[dict],
        claims: list[dict] | None = None,
        as_json: bool = False,
        window: int | None = None,
        floor: float | None = None,
    ) -> tuple[int, str, str]:
        """Write the files and run summarize; return (code, stdout, stderr)."""
        argv = [
            "summarize",
            "--events",
            self.write_jsonl("events.jsonl", events),
        ]
        if claims is not None:
            argv += ["--claims", self.write_jsonl("claims.jsonl", claims)]
        if window is not None:
            argv += ["--window", str(window)]
        if floor is not None:
            argv += ["--floor", str(floor)]
        if as_json:
            argv.append("--json")
        return self.run_main(argv)

    def summary(
        self, events: list[dict], claims: list[dict] | None = None
    ) -> dict:
        """Run summarize in JSON mode and return the parsed object."""
        code, out, err = self.summarize(events, claims, as_json=True)
        self.assertEqual(code, 0, err)
        return json.loads(out)

    def assert_input_error(
        self, code: int, out: str, err: str, diagnostic: str
    ) -> None:
        self.assertEqual(code, 2, err)
        self.assertEqual(out, "")
        self.assertTrue(
            err.startswith("friction-telemetry: error: "), err
        )
        self.assertIn(diagnostic, err)
        self.assertTrue(err.isascii(), "stderr must be plain ASCII")
        self.assertNotIn("Traceback", err)

    def assert_usage_error(
        self, code: int, out: str, err: str, detail: str
    ) -> None:
        self.assertEqual(code, 2, err)
        self.assertEqual(out, "")
        self.assertIn("usage:", err)
        self.assertIn(detail, err)
        self.assertTrue(err.isascii(), "stderr must be plain ASCII")
        self.assertNotIn("Traceback", err)


class MainScenarioTests(SummarizeTestCase):
    def test_text_output_contains_every_required_line(self) -> None:
        # Arrange
        sessions = expected_main_sessions()
        skills = expected_main_skills()
        # Act
        code, out, err = self.summarize(main_events(), main_claims())
        # Assert
        self.assertEqual(code, 0, err)
        lines = out.splitlines()
        self.assertEqual(lines[0], "sessions: 2")
        for session in sessions:
            for line in session_text_lines(session):
                self.assertIn(line, lines)
        self.assertIn("skills: 4", lines)
        for name, skill in skills.items():
            for line in skill_text_lines(escaped(name), skill):
                self.assertIn(line, lines)

    def test_json_output_equals_expected_object(self) -> None:
        # Arrange
        expected = expected_main_object()
        # Act
        code, out, err = self.summarize(
            main_events(), main_claims(), as_json=True
        )
        # Assert
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out), expected)
        self.assertEqual(out, canonical_json(expected) + "\n")

    def test_both_outputs_are_plain_ascii_and_json_is_one_line(self) -> None:
        # Arrange
        # Act
        text_code, text_out, text_err = self.summarize(
            main_events(), main_claims()
        )
        json_code, json_out, json_err = self.summarize(
            main_events(), main_claims(), as_json=True
        )
        # Assert
        self.assertEqual(text_code, 0, text_err)
        self.assertEqual(json_code, 0, json_err)
        self.assertTrue(text_out.isascii())
        self.assertTrue(json_out.isascii())
        self.assertIn(f"skill {escaped(SKILL_NON_ASCII)}", text_out)
        self.assertEqual(json_out.count("\n"), 1)
        self.assertTrue(json_out.endswith("\n"))

    def test_exit_is_zero_in_both_modes(self) -> None:
        # Arrange
        modes = (False, True)
        for as_json in modes:
            with self.subTest(as_json=as_json):
                # Act
                code, _out, err = self.summarize(
                    main_events(), main_claims(), as_json=as_json
                )
                # Assert
                self.assertEqual(code, 0, err)


class DriftTests(SummarizeTestCase):
    def session_a_only(self, kinds: list[str]) -> dict:
        events = [
            make_event(f"d{i}", SESSION_A, kind, minute_ts(i))
            for i, kind in enumerate(kinds)
        ]
        return self.summary(events)["sessions"][0]

    def test_six_event_worked_example_gives_expected_rates(self) -> None:
        # Arrange: gate_denied at zero-based positions 3 and 4
        kinds = [
            "skill_load",
            "gate_allowed",
            "skill_load",
            "gate_denied",
            "gate_denied",
            "skill_load",
        ]
        expected_early = 0.0
        expected_late = 0.6667
        expected_drift = 0.6667
        # Act
        session = self.session_a_only(kinds)
        # Assert
        self.assertEqual(session["early_gate_denial_rate"], expected_early)
        self.assertEqual(session["late_gate_denial_rate"], expected_late)
        self.assertEqual(session["drift_delta"], expected_drift)

    def test_five_event_odd_example_splits_early_two_late_three(self) -> None:
        # Arrange: one gate_denied at zero-based position 2
        kinds = [
            "skill_load",
            "gate_allowed",
            "gate_denied",
            "gate_allowed",
            "skill_load",
        ]
        expected_early = 0.0
        expected_late = 0.3333
        expected_drift = 0.3333
        # Act
        session = self.session_a_only(kinds)
        # Assert
        self.assertEqual(session["early_gate_denial_rate"], expected_early)
        self.assertEqual(session["late_gate_denial_rate"], expected_late)
        self.assertEqual(session["drift_delta"], expected_drift)

    def test_events_out_of_timestamp_order_are_sorted_by_ts(self) -> None:
        # Arrange: the six-event example written in reverse file order
        kinds = [
            "skill_load",
            "gate_allowed",
            "skill_load",
            "gate_denied",
            "gate_denied",
            "skill_load",
        ]
        events = [
            make_event(f"d{i}", SESSION_A, kind, minute_ts(i))
            for i, kind in enumerate(kinds)
        ]
        events.reverse()
        expected_drift = 0.6667
        # Act
        session = self.summary(events)["sessions"][0]
        # Assert
        self.assertEqual(session["drift_delta"], expected_drift)
        self.assertEqual(session["early_gate_denial_rate"], 0.0)
        self.assertEqual(session["late_gate_denial_rate"], 0.6667)

    def test_equal_timestamps_keep_file_order(self) -> None:
        # Arrange: four events share one ts; denials are the last two in file
        same_ts = DEFAULT_TS
        events = [
            make_event("q1", SESSION_A, "skill_load", same_ts),
            make_event("q2", SESSION_A, "gate_allowed", same_ts),
            make_event("q3", SESSION_A, "gate_denied", same_ts),
            make_event("q4", SESSION_A, "gate_denied", same_ts),
        ]
        expected_early = 0.0
        expected_late = 1.0
        expected_drift = 1.0
        # Act
        session = self.summary(events)["sessions"][0]
        # Assert
        self.assertEqual(session["early_gate_denial_rate"], expected_early)
        self.assertEqual(session["late_gate_denial_rate"], expected_late)
        self.assertEqual(session["drift_delta"], expected_drift)

    def test_timestamps_with_zone_offsets_compare_as_instants(self) -> None:
        # Arrange: as text these sort differently from their instants
        events = [
            make_event("z1", SESSION_A, "skill_load",
                       "2026-01-01T09:00:00+09:00"),
            make_event("z2", SESSION_A, "gate_allowed",
                       "2026-01-01T00:10:00Z"),
            make_event("z3", SESSION_A, "gate_denied",
                       "2026-01-01T00:20:00Z"),
            make_event("z4", SESSION_A, "gate_denied",
                       "2026-01-01T00:30:00Z"),
        ]
        expected_drift = 1.0
        expected_span = 1800
        # Act
        session = self.summary(events)["sessions"][0]
        # Assert
        self.assertEqual(session["early_gate_denial_rate"], 0.0)
        self.assertEqual(session["late_gate_denial_rate"], 1.0)
        self.assertEqual(session["drift_delta"], expected_drift)
        self.assertEqual(session["span_seconds"], expected_span)

    def test_zero_or_one_event_gives_null_drift_and_na_text(self) -> None:
        # Arrange: a one-event session (zero events yields no session at all)
        events = [make_event("s1", SESSION_A, "gate_denied")]
        # Act
        code, out, err = self.summarize(events, as_json=True)
        text_code, text_out, text_err = self.summarize(events)
        # Assert
        self.assertEqual(code, 0, err)
        session = json.loads(out)["sessions"][0]
        self.assertIsNone(session["early_gate_denial_rate"])
        self.assertIsNone(session["late_gate_denial_rate"])
        self.assertIsNone(session["drift_delta"])
        self.assertEqual(session["gate_denied"], 1)
        self.assertEqual(text_code, 0, text_err)
        self.assertIn(
            "gate_denial_rate early=n/a late=n/a drift_delta=n/a",
            text_out.splitlines(),
        )

    def test_exactly_two_events_split_one_and_one(self) -> None:
        # Arrange
        events = [
            make_event("t1", SESSION_A, "skill_load", minute_ts(0)),
            make_event("t2", SESSION_A, "gate_denied", minute_ts(1)),
        ]
        expected_early = 0.0
        expected_late = 1.0
        expected_drift = 1.0
        # Act
        session = self.summary(events)["sessions"][0]
        # Assert
        self.assertEqual(session["early_gate_denial_rate"], expected_early)
        self.assertEqual(session["late_gate_denial_rate"], expected_late)
        self.assertEqual(session["drift_delta"], expected_drift)


class UnroundedDriftTests(SummarizeTestCase):
    def test_drift_delta_is_computed_from_unrounded_rates(self) -> None:
        # Arrange: early 1 of 3 denied, late 2 of 3 denied
        kinds = [
            "gate_denied",
            "gate_allowed",
            "skill_load",
            "gate_denied",
            "gate_denied",
            "skill_load",
        ]
        events = [
            make_event(f"u{i}", SESSION_A, kind, minute_ts(i))
            for i, kind in enumerate(kinds)
        ]
        expected_drift = 0.3333
        # Act
        session = self.summary(events)["sessions"][0]
        code, out, err = self.summarize(events)
        # Assert
        self.assertEqual(session["early_gate_denial_rate"], 0.3333)
        self.assertEqual(session["late_gate_denial_rate"], 0.6667)
        self.assertEqual(session["drift_delta"], expected_drift)
        self.assertEqual(code, 0, err)
        self.assertIn(f"drift_delta={expected_drift}", out.split("\n")[4])


class HarnessTests(SummarizeTestCase):
    def test_session_with_two_harnesses_lists_both_sorted(self) -> None:
        # Arrange: opencode is written first, claude second
        events = [
            make_event("h1", SESSION_A, "skill_load", minute_ts(0),
                       "opencode"),
            make_event("h2", SESSION_A, "skill_load", minute_ts(1),
                       "claude"),
            make_event("h3", SESSION_A, "skill_load", minute_ts(2),
                       "opencode"),
        ]
        expected_harness = "claude,opencode"
        # Act
        sessions = self.summary(events)["sessions"]
        code, out, err = self.summarize(events)
        # Assert
        self.assertEqual(len(sessions), 1)
        self.assertEqual(sessions[0]["harness"], expected_harness)
        self.assertEqual(code, 0, err)
        self.assertIn(
            f"session {SESSION_A} harness={expected_harness} events=3 ",
            out,
        )


class RejectedTallyTests(SummarizeTestCase):
    def test_rejected_claim_counts_only_in_rejected_bucket(self) -> None:
        # Arrange: one invalid-evidence claim and one unbacked claim
        events = [make_event("r1", SESSION_A, "skill_load", minute_ts(0))]
        claims = [
            make_claim("r-bad", SESSION_A, ["zz"], "testing"),
            make_claim("r-sub", SESSION_A, [], "other-skill"),
        ]
        # Act
        skills = self.summary(events, claims)["skills"]
        # Assert
        self.assertEqual(skills["testing"]["rejected"], rejected_block(1))
        self.assertEqual(skills["testing"]["subjective"], subjective_block())
        self.assertEqual(skills["other-skill"]["rejected"], rejected_block(0))
        self.assertEqual(skills["other-skill"]["subjective"]["count"], 1)


class ForeignTextTests(SummarizeTestCase):
    def test_control_characters_cannot_forge_or_break_report_lines(
        self,
    ) -> None:
        # Arrange
        nasty_session = "s\nskills: 9\x1b[0m"
        nasty_tier = "t\nforged\x1b"
        nasty_skill = "k\nskills: 8\x1b"
        nasty_evidence = "e\n1\x1b"
        events = [
            make_event(nasty_evidence, nasty_session, "quota_exhausted",
                       minute_ts(0), tier=nasty_tier),
        ]
        claims = [
            make_claim("f1", nasty_session, [nasty_evidence], nasty_skill),
        ]
        expected_lines = 1 + 4 + 1 + 9
        # Act
        code, out, err = self.summarize(events, claims)
        # Assert
        self.assertEqual(code, 0, err)
        self.assertTrue(out.endswith("\n"))
        lines = out[:-1].split("\n")
        self.assertEqual(len(lines), expected_lines)
        self.assertEqual(
            [c for c in out if (c < " " or c == "\x7f") and c != "\n"], []
        )
        self.assertEqual(lines[5], "skills: 1")


class OutOfRangeTimestampTests(SummarizeTestCase):
    def test_overflowing_utc_timestamp_exits_two_without_traceback(
        self,
    ) -> None:
        # Arrange
        events = [
            make_event("o1", SESSION_A, "skill_load",
                       "0001-01-01T00:00:00+01:00"),
        ]
        # Act
        try:
            code, out, err = self.summarize(events)
        except Exception as exc:
            self.fail(f"summarize raised {type(exc).__name__}: {exc}")
        # Assert
        self.assert_input_error(code, out, err, "ts: bad value")
        self.assertEqual(len(err.splitlines()), 1, err)


class SpanTests(SummarizeTestCase):
    def test_whole_seconds_are_written_as_int(self) -> None:
        # Arrange
        events = [
            make_event("p1", SESSION_A, "skill_load", minute_ts(0)),
            make_event("p2", SESSION_A, "skill_load", "2026-01-01T00:01:30Z"),
        ]
        expected_span = 90
        # Act
        span = self.summary(events)["sessions"][0]["span_seconds"]
        # Assert
        self.assertEqual(span, expected_span)
        self.assertIs(type(span), int)

    def test_fractional_seconds_are_rounded_to_three_decimals(self) -> None:
        # Arrange: a span of 1.23456 seconds
        events = [
            make_event("f1", SESSION_A, "skill_load", DEFAULT_TS),
            make_event("f2", SESSION_A, "skill_load",
                       "2026-01-01T00:00:01.23456Z"),
        ]
        expected_span = 1.235
        # Act
        span = self.summary(events)["sessions"][0]["span_seconds"]
        # Assert
        self.assertEqual(span, expected_span)
        self.assertIs(type(span), float)

    def test_one_event_span_is_zero(self) -> None:
        # Arrange
        events = [make_event("o1", SESSION_A, "skill_load")]
        expected_span = 0
        # Act
        span = self.summary(events)["sessions"][0]["span_seconds"]
        # Assert
        self.assertEqual(span, expected_span)


class RepeatedEventTests(SummarizeTestCase):
    def test_duplicated_line_counts_once_for_counts_and_drift(self) -> None:
        # Arrange: e1 appears twice in the file
        events = [
            make_event("e1", SESSION_A, "skill_load", minute_ts(0)),
            make_event("e1", SESSION_A, "skill_load", minute_ts(0)),
            make_event("e2", SESSION_A, "gate_denied", minute_ts(1)),
            make_event("e3", SESSION_A, "gate_allowed", minute_ts(2)),
        ]
        expected_count = 3
        expected_drift = 0.5
        # Act
        session = self.summary(events)["sessions"][0]
        # Assert
        self.assertEqual(session["event_count"], expected_count)
        self.assertEqual(session["skill_load"], 1)
        self.assertEqual(session["gate_denied"], 1)
        self.assertEqual(session["gate_allowed"], 1)
        self.assertEqual(session["drift_delta"], expected_drift)

    def test_first_occurrence_of_a_repeated_pair_wins(self) -> None:
        # Arrange: the duplicate carries a different kind
        events = [
            make_event("r1", SESSION_A, "gate_denied", minute_ts(0)),
            make_event("r1", SESSION_A, "gate_allowed", minute_ts(0)),
        ]
        # Act
        session = self.summary(events)["sessions"][0]
        # Assert
        self.assertEqual(session["event_count"], 1)
        self.assertEqual(session["gate_denied"], 1)
        self.assertEqual(session["gate_allowed"], 0)

    def test_same_event_id_in_two_sessions_counts_in_both(self) -> None:
        # Arrange
        events = [
            make_event("x1", SESSION_A, "gate_denied", minute_ts(0)),
            make_event("x1", SESSION_B, "skill_load", minute_ts(0),
                       harness="opencode"),
        ]
        # Act
        sessions = self.summary(events)["sessions"]
        # Assert
        self.assertEqual([s["session_id"] for s in sessions],
                         [SESSION_A, SESSION_B])
        self.assertEqual(sessions[0]["event_count"], 1)
        self.assertEqual(sessions[0]["gate_denied"], 1)
        self.assertEqual(sessions[1]["event_count"], 1)
        self.assertEqual(sessions[1]["skill_load"], 1)


class ClaimTests(SummarizeTestCase):
    def events_for_a(self) -> list[dict]:
        return [
            make_event("a1", SESSION_A, "skill_load", minute_ts(0)),
            make_event("a2", SESSION_A, "gate_allowed", minute_ts(1)),
            make_event("a3", SESSION_A, "gate_denied", minute_ts(2)),
            make_event("a4", SESSION_A, "compaction", minute_ts(3)),
        ]

    def test_skill_with_only_subjective_claims_shows_all_sections(
        self,
    ) -> None:
        # Arrange
        claims = [make_claim("s1", SESSION_A, [], "writing-plans",
                             "neutral", "none", "other")]
        expected = {
            "verified": verified_block(),
            "subjective": subjective_block(
                count=1, restriction={"none": 1}, friction={"other": 1}
            ),
            "rejected": rejected_block(0),
        }
        # Act
        skills = self.summary(self.events_for_a(), claims)["skills"]
        # Assert
        self.assertEqual(skills, {"writing-plans": expected})

    def test_skill_with_only_invalid_claims_has_zero_other_sections(
        self,
    ) -> None:
        # Arrange: the claim cites a1 from session A but names session B
        events = self.events_for_a()
        claims = [
            make_claim("i1", SESSION_B, ["a1"], "subagents", "helped",
                       "mild", "conflicting_rules"),
        ]
        expected = {
            "verified": verified_block(),
            "subjective": subjective_block(),
            "rejected": rejected_block(1),
        }
        # Act
        skills = self.summary(events, claims)["skills"]
        # Assert
        self.assertEqual(skills, {"subagents": expected})

    def test_invalid_claim_is_excluded_from_verified_and_subjective(
        self,
    ) -> None:
        # Arrange: a helpful claim that cites an unknown id
        claims = [make_claim("x1", SESSION_A, ["zz"], "testing",
                             "helped", "none", "helped_catch_defect")]
        expected_rejected = 1
        # Act
        skills = self.summary(self.events_for_a(), claims)["skills"]
        # Assert
        self.assertEqual(skills["testing"]["verified"]["helped"], 0)
        self.assertEqual(skills["testing"]["subjective"]["count"], 0)
        self.assertEqual(
            skills["testing"]["rejected"]["invalid_evidence_claims"],
            expected_rejected,
        )

    def test_claim_with_no_events_in_its_session(self) -> None:
        # Arrange: sess-Z has no events; one claim cites none, one cites q1
        events = self.events_for_a()
        claims = [
            make_claim("n1", "sess-Z", [], "orphan-plain"),
            make_claim("n2", "sess-Z", ["q1"], "orphan-cited"),
        ]
        expected_plain_count = 1
        expected_cited_rejected = 1
        # Act
        skills = self.summary(events, claims)["skills"]
        # Assert
        self.assertEqual(
            skills["orphan-plain"]["subjective"]["count"],
            expected_plain_count,
        )
        self.assertEqual(
            skills["orphan-cited"]["rejected"]["invalid_evidence_claims"],
            expected_cited_rejected,
        )

    def test_evidence_ids_are_sorted_and_unique_across_claims(self) -> None:
        # Arrange
        events = [
            make_event(eid, SESSION_A, "skill_load", minute_ts(i))
            for i, eid in enumerate(["a1", "a2", "a3", "a4"])
        ]
        claims = [
            make_claim("v1", SESSION_A, ["a4", "a2"], "testing", "helped"),
            make_claim("v2", SESSION_A, ["a2", "a1"], "testing", "hurt"),
            make_claim("v3", SESSION_A, ["a4"], "testing", "neutral"),
        ]
        expected_ids = ["a1", "a2", "a4"]
        # Act
        verified = self.summary(events, claims)["skills"]["testing"]
        # Assert
        self.assertEqual(verified["verified"]["evidence_ids"], expected_ids)

    def test_without_claims_skills_object_is_empty(self) -> None:
        # Arrange
        events = self.events_for_a()
        # Act
        code, out, err = self.summarize(events, as_json=True)
        text_code, text_out, text_err = self.summarize(events)
        # Assert
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["skills"], {})
        self.assertEqual(text_code, 0, text_err)
        lines = text_out.splitlines()
        self.assertIn("skills: 0", lines)
        self.assertFalse([line for line in lines if line.startswith("skill ")])

    def test_session_metrics_are_the_same_with_and_without_claims(
        self,
    ) -> None:
        # Arrange
        events = main_events()
        # Act
        without = self.summary(events)["sessions"]
        with_claims = self.summary(events, main_claims())["sessions"]
        # Assert
        self.assertEqual(with_claims, without)


class EmptyInputTests(SummarizeTestCase):
    def test_empty_events_file_exits_zero_with_no_sessions(self) -> None:
        # Arrange
        events_path = self.write_bytes("events.jsonl", b"")
        # Act
        text = self.run_main(["summarize", "--events", events_path])
        as_json = self.run_main(
            ["summarize", "--events", events_path, "--json"]
        )
        # Assert
        self.assertEqual(text[0], 0, text[2])
        self.assertEqual(text[1], "sessions: 0\nskills: 0\n")
        self.assertEqual(as_json[0], 0, as_json[2])
        self.assertEqual(
            as_json[1], '{"sessions":[],"skills":{}}\n'
        )

    def test_events_file_with_only_blank_lines_exits_zero_with_no_sessions(
        self,
    ) -> None:
        # Arrange
        events_path = self.write_bytes("events.jsonl", b"\n   \n\n\t\n")
        # Act
        text = self.run_main(["summarize", "--events", events_path])
        as_json = self.run_main(
            ["summarize", "--events", events_path, "--json"]
        )
        # Assert
        self.assertEqual(text[0], 0, text[2])
        self.assertEqual(text[1], "sessions: 0\nskills: 0\n")
        self.assertEqual(as_json[0], 0, as_json[2])
        self.assertEqual(
            as_json[1], '{"sessions":[],"skills":{}}\n'
        )


class RejectionTests(SummarizeTestCase):
    def test_missing_events_file_exits_two_naming_path(self) -> None:
        # Arrange
        missing = os.path.join(self._tmp_root, "absent.jsonl")
        # Act
        code, out, err = self.run_main(
            ["summarize", "--events", missing]
        )
        # Assert
        self.assert_input_error(
            code, out, err, f"{escaped(missing)}: cannot read file"
        )

    def test_missing_claims_file_exits_two_naming_path(self) -> None:
        # Arrange
        events_path = self.write_jsonl(
            "events.jsonl", [make_event("e1", SESSION_A, "skill_load")]
        )
        missing = os.path.join(self._tmp_root, "no-claims.jsonl")
        # Act
        code, out, err = self.run_main(
            ["summarize", "--events", events_path, "--claims", missing]
        )
        # Assert
        self.assert_input_error(
            code, out, err, f"{escaped(missing)}: cannot read file"
        )

    def test_malformed_json_line_in_events_names_file_and_line(self) -> None:
        # Arrange
        good = jsonl_bytes([make_event("e1", SESSION_A, "skill_load")])
        events_path = self.write_bytes("events.jsonl", good + b"{not json\n")
        # Act
        code, out, err = self.run_main(
            ["summarize", "--events", events_path]
        )
        # Assert
        self.assert_input_error(
            code, out, err, f"{escaped(events_path)}:2: malformed JSON"
        )

    def test_schema_invalid_event_line_names_file_and_line(self) -> None:
        # Arrange
        bad = make_event("e2", SESSION_A, "skill_load")
        bad["kind"] = "bogus"
        events_path = self.write_jsonl(
            "events.jsonl",
            [make_event("e1", SESSION_A, "skill_load"), bad],
        )
        # Act
        code, out, err = self.run_main(
            ["summarize", "--events", events_path]
        )
        # Assert
        self.assert_input_error(
            code, out, err, f"{escaped(events_path)}:2: kind: bad value"
        )

    def test_malformed_claims_line_names_file_and_line(self) -> None:
        # Arrange
        events_path = self.write_jsonl(
            "events.jsonl", [make_event("e1", SESSION_A, "skill_load")]
        )
        claims_path = self.write_bytes("claims.jsonl", b"{broken\n")
        # Act
        code, out, err = self.run_main(
            ["summarize", "--events", events_path, "--claims", claims_path]
        )
        # Assert
        self.assert_input_error(
            code, out, err, f"{escaped(claims_path)}:1: malformed JSON"
        )

    def test_non_ascii_path_in_diagnostic_is_escaped(self) -> None:
        # Arrange
        missing = os.path.join(self._tmp_root, "mis\u00e9.jsonl")
        # Act
        code, out, err = self.run_main(
            ["summarize", "--events", missing]
        )
        # Assert
        self.assert_input_error(
            code, out, err, escaped(missing)
        )
        self.assertNotIn(missing, err)

    def test_unknown_option_exits_two_with_usage_error(self) -> None:
        # Arrange
        events_path = self.write_jsonl("events.jsonl", [])
        # Act
        code, out, err = self.run_main(
            ["summarize", "--events", events_path, "--bogus"]
        )
        # Assert
        self.assert_usage_error(code, out, err, "unrecognized arguments")
        self.assertIn("--bogus", err)

    def test_missing_events_option_exits_two_with_usage_error(self) -> None:
        # Arrange
        claims_path = self.write_jsonl("claims.jsonl", [])
        # Act
        code, out, err = self.run_main(
            ["summarize", "--claims", claims_path]
        )
        # Assert
        self.assert_usage_error(
            code, out, err, "the following arguments are required: --events"
        )


class SubprocessTests(SummarizeTestCase):
    def run_script(
        self,
        events_path: str,
        cwd: str,
        extra_env: dict | None = None,
    ) -> subprocess.CompletedProcess:
        env = dict(os.environ)
        env.pop(ENV_LOG_NAME, None)
        env.update(extra_env or {})
        return subprocess.run(
            [
                sys.executable,
                "-B",
                SCRIPT_PATH,
                "summarize",
                "--events",
                events_path,
            ],
            cwd=cwd,
            env=env,
            capture_output=True,
            check=False,
        )

    def assert_one_event_output(
        self, proc: subprocess.CompletedProcess
    ) -> None:
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stderr, b"")
        self.assertEqual(proc.stdout.decode("ascii"), ONE_EVENT_TEXT)

    def one_event_file(self) -> str:
        return self.write_jsonl(
            "events.jsonl", [make_event("e1", SESSION_A, "skill_load")]
        )

    def test_runs_from_other_directory_with_space_and_non_ascii_path(
        self,
    ) -> None:
        # Arrange: files in a space and non-ASCII directory; cwd elsewhere
        events_path = self.one_event_file()
        elsewhere = os.path.join(self._tmp_root, "elsewhere")
        os.makedirs(elsewhere)
        # Act
        proc = self.run_script(events_path, elsewhere)
        # Assert
        self.assert_one_event_output(proc)

    def test_runs_from_a_subfolder_of_the_tool(self) -> None:
        # Arrange
        events_path = self.one_event_file()
        # Act
        proc = self.run_script(events_path, TESTS_DIR)
        # Assert
        self.assert_one_event_output(proc)

    def test_exported_cdpath_does_not_change_output(self) -> None:
        # Arrange
        events_path = self.one_event_file()
        elsewhere = os.path.join(self._tmp_root, "elsewhere")
        os.makedirs(elsewhere)
        # Act
        proc = self.run_script(
            events_path, elsewhere, {"CDPATH": self._tmp_root}
        )
        # Assert
        self.assert_one_event_output(proc)

    def test_symlinked_events_file_gives_same_output(self) -> None:
        # Arrange
        events_path = self.one_event_file()
        link_path = os.path.join(self._tmp_root, "link events.jsonl")
        os.symlink(events_path, link_path)
        # Act
        proc = self.run_script(link_path, self._tmp_root)
        # Assert
        self.assert_one_event_output(proc)


class DeterminismTests(SummarizeTestCase):
    def test_two_runs_give_byte_identical_output(self) -> None:
        # Arrange
        events = main_events()
        claims = main_claims()
        # Act
        first_text = self.summarize(events, claims)
        second_text = self.summarize(events, claims)
        first_json = self.summarize(events, claims, as_json=True)
        second_json = self.summarize(events, claims, as_json=True)
        # Assert
        self.assertEqual(first_text[0], 0, first_text[2])
        self.assertEqual(first_text[1], second_text[1])
        self.assertEqual(first_json[0], 0, first_json[2])
        self.assertEqual(first_json[1], second_json[1])

    def test_sessions_and_skills_are_listed_in_sorted_order(self) -> None:
        # Arrange: sessions and skills are written out of sorted order
        events = [
            make_event("c1", SESSION_C, "skill_load", minute_ts(0)),
            make_event("a1", SESSION_A, "skill_load", minute_ts(0)),
            make_event("b1", SESSION_B, "skill_load", minute_ts(0),
                       harness="opencode"),
        ]
        claims = [
            make_claim("k1", SESSION_C, [], "zeta"),
            make_claim("k2", SESSION_A, [], "alpha"),
            make_claim("k3", SESSION_B, [], "mid"),
        ]
        expected_sessions = [SESSION_A, SESSION_B, SESSION_C]
        expected_skills = ["alpha", "mid", "zeta"]
        # Act
        code, out, err = self.summarize(events, claims, as_json=True)
        # Assert
        self.assertEqual(code, 0, err)
        parsed = json.loads(out)
        self.assertEqual(
            [s["session_id"] for s in parsed["sessions"]], expected_sessions
        )
        self.assertEqual(list(parsed["skills"]), expected_skills)


class ReviewCalibrationTests(SummarizeTestCase):
    def _review_event(
        self,
        event_id: str,
        session_id: str = SESSION_A,
        ts: str = DEFAULT_TS,
        review_round: int | None = 1,
        review_passed: bool | None = True,
        tier: str | None = None,
        skill: str | None = None,
        kind: str = "review",
    ) -> dict:
        event = make_event(event_id, session_id, kind, ts, tier=tier)
        if review_round is not None:
            event["review_round"] = review_round
        if review_passed is not None:
            event["review_passed"] = review_passed
        if skill is not None:
            event["skill"] = skill
        return event

    def _summarize_reviews_json(
        self,
        events: list[dict],
        window: int | None = None,
        floor: float | None = None,
    ) -> dict:
        code, out, err = self.summarize(
            events, window=window, floor=floor, as_json=True
        )
        self.assertEqual(code, 0, err)
        parsed = json.loads(out)
        self.assertIn("reviews", parsed)
        return parsed["reviews"]

    def test_invalid_cli_flags_reject_with_exit_two(self) -> None:
        # Arrange
        events_path = self.write_jsonl(
            "events.jsonl", [self._review_event("r1")]
        )
        invalid_flags = (
            (["--window", "0"], "--window must be >= 1"),
            (["--window", "-1"], "--window must be >= 1"),
            (["--floor", "-0.1"], "--floor must be between 0.0 and 1.0"),
            (["--floor", "1.1"], "--floor must be between 0.0 and 1.0"),
            (["--floor", "nan"], "--floor must be between 0.0 and 1.0"),
            (["--floor", "inf"], "--floor must be between 0.0 and 1.0"),
            (["--floor=-inf"], "--floor must be between 0.0 and 1.0"),
        )
        for flag_args, diag in invalid_flags:
            with self.subTest(flag_args=flag_args):
                # Act
                code, out, err = self.run_main(
                    ["summarize", "--events", events_path, *flag_args]
                )
                # Assert
                self.assert_input_error(code, out, err, diag)
        with self.subTest(flag_args=["--floor", "-inf"]):
            # Act
            code, out, err = self.run_main(
                ["summarize", "--events", events_path, "--floor", "-inf"]
            )
            # Assert
            self.assert_usage_error(
                code, out, err, "friction-telemetry: error:"
            )
            self.assertIn("--floor", err)

    def test_valid_boundary_flags_and_negative_zero_floor(self) -> None:
        # Arrange
        events_one = [
            self._review_event(
                "b1", SESSION_A, minute_ts(0), 1, False, "haiku"
            )
        ]
        events_two = events_one + [
            self._review_event("b2", SESSION_A, minute_ts(1), 1, True, "haiku")
        ]
        # Act
        j_neg_code, j_neg_out, j_neg_err = self.summarize(
            events_one, window=1, floor=-0.0, as_json=True
        )
        t_neg_code, t_neg_out, t_neg_err = self.summarize(
            events_one, window=1, floor=-0.0, as_json=False
        )
        reviews_zero = self._summarize_reviews_json(
            events_one, window=1, floor=0.0
        )
        reviews_one_alert = self._summarize_reviews_json(
            events_two, window=2, floor=1.0
        )
        reviews_one_pass = self._summarize_reviews_json(
            [
                self._review_event(
                    "p1", SESSION_A, minute_ts(0), 1, True, "haiku"
                )
            ],
            window=1,
            floor=1.0,
        )
        # Assert
        self.assertEqual(j_neg_code, 0, j_neg_err)
        self.assertEqual(t_neg_code, 0, t_neg_err)
        neg_reviews = json.loads(j_neg_out)["reviews"]
        self.assertEqual(neg_reviews["window"], 1)
        self.assertEqual(neg_reviews["floor"], 0.0)
        self.assertEqual(math.copysign(1.0, neg_reviews["floor"]), 1.0)
        self.assertNotIn("-0.0", j_neg_out)
        self.assertIn("reviews: window=1 floor=0.0", t_neg_out.splitlines())
        self.assertNotIn("floor=-0.0", t_neg_out)
        self.assertFalse(reviews_zero["by_model_tier"]["haiku"]["alert"])
        self.assertTrue(reviews_one_alert["by_model_tier"]["haiku"]["alert"])
        self.assertEqual(reviews_one_alert["floor"], 1.0)
        self.assertFalse(reviews_one_pass["by_model_tier"]["haiku"]["alert"])

    def test_eligibility_and_deduplication(self) -> None:
        # Arrange
        events = [
            self._review_event(
                "r1", SESSION_A, minute_ts(0), 1, True, "sonnet", "testing"
            ),
            self._review_event(
                "r1", SESSION_A, minute_ts(1), 1, False, "opus", "other"
            ),
            self._review_event(
                "r1", SESSION_B, minute_ts(2), 1, False, "sonnet", "testing"
            ),
            self._review_event(
                "r2", SESSION_A, minute_ts(3), 2, False, "sonnet", "testing"
            ),
            self._review_event(
                "r3", SESSION_A, minute_ts(4), 1, None, "sonnet", "testing"
            ),
            self._review_event(
                "r4", SESSION_A, minute_ts(5), None, True, "sonnet", "testing"
            ),
            self._review_event(
                "s1",
                SESSION_A,
                minute_ts(6),
                1,
                False,
                "sonnet",
                "testing",
                kind="skill_load",
            ),
        ]
        expected_group = {
            "total_count": 2,
            "window_count": 2,
            "passed_count": 1,
            "accept_rate": 0.5,
            "cold_start": False,
            "alert": False,
        }
        # Act
        reviews = self._summarize_reviews_json(events, window=2, floor=0.5)
        # Assert
        self.assertEqual(reviews["by_model_tier"], {"sonnet": expected_group})
        self.assertEqual(reviews["by_skill"], {"testing": expected_group})

    def test_grouping_by_tier_skill_and_unknown_fallback(self) -> None:
        # Arrange
        events = [
            self._review_event(
                "g1", SESSION_A, minute_ts(0), 1, True, "opus", "planning"
            ),
            self._review_event(
                "g2", SESSION_A, minute_ts(1), 1, False, "", "planning"
            ),
            self._review_event(
                "g3", SESSION_A, minute_ts(2), 1, True, None, "testing"
            ),
            self._review_event(
                "g4", SESSION_A, minute_ts(3), 1, False, None, None
            ),
            self._review_event("g5", SESSION_A, minute_ts(4), 1, True, "", ""),
        ]
        expected_tiers = {
            "opus": {
                "total_count": 1,
                "window_count": 1,
                "passed_count": 1,
                "accept_rate": 1.0,
                "cold_start": True,
                "alert": False,
            },
            "unknown": {
                "total_count": 2,
                "window_count": 2,
                "passed_count": 1,
                "accept_rate": 0.5,
                "cold_start": True,
                "alert": False,
            },
        }
        expected_skills = {
            "planning": {
                "total_count": 2,
                "window_count": 2,
                "passed_count": 1,
                "accept_rate": 0.5,
                "cold_start": True,
                "alert": False,
            },
            "testing": {
                "total_count": 1,
                "window_count": 1,
                "passed_count": 1,
                "accept_rate": 1.0,
                "cold_start": True,
                "alert": False,
            },
        }
        # Act
        reviews = self._summarize_reviews_json(events, window=5, floor=0.5)
        # Assert
        self.assertEqual(reviews["by_model_tier"], expected_tiers)
        self.assertEqual(reviews["by_skill"], expected_skills)

    def test_chronological_timezone_sorting_before_window_slice(self) -> None:
        # Arrange: file order is [00:00Z, 01:30+02:00, 03:00+02:00];
        # UTC chronological order is [23:30Z(-1d), 00:00Z, 01:00Z].
        # Latest 2 in UTC order are [t1(False), t3(False)] -> 0 passes,
        # whereas UTC [:2] and file-order [-2:] each include t2(True) -> 1 pass.
        events = [
            self._review_event(
                "t1", SESSION_A, "2026-01-01T00:00:00Z", 1, False, "sonnet"
            ),
            self._review_event(
                "t2",
                SESSION_A,
                "2026-01-01T01:30:00+02:00",
                1,
                True,
                "sonnet",
            ),
            self._review_event(
                "t3",
                SESSION_A,
                "2026-01-01T03:00:00+02:00",
                1,
                False,
                "sonnet",
            ),
        ]
        expected_group = {
            "total_count": 3,
            "window_count": 2,
            "passed_count": 0,
            "accept_rate": 0.0,
            "cold_start": False,
            "alert": True,
        }
        expected_alerts = [
            {
                "dimension": "model_tier",
                "name": "sonnet",
                "window_count": 2,
                "passed_count": 0,
                "accept_rate": 0.0,
                "floor": 0.5,
            }
        ]
        # Act
        reviews = self._summarize_reviews_json(events, window=2, floor=0.5)
        # Assert
        self.assertEqual(reviews["by_model_tier"]["sonnet"], expected_group)
        self.assertEqual(reviews["calibration_alerts"], expected_alerts)

    def test_equal_timestamp_tie_breaking_preserves_file_order(self) -> None:
        # Arrange: identical UTC instants (Z and +02:00) keep file order.
        events_last_true = [
            self._review_event(
                "e1", SESSION_A, "2026-01-01T00:00:00Z", 1, False, "sonnet"
            ),
            self._review_event(
                "e2", SESSION_A, "2026-01-01T02:00:00+02:00", 1, True, "sonnet"
            ),
        ]
        events_last_false = [
            self._review_event(
                "e3", SESSION_A, "2026-01-01T00:00:00Z", 1, True, "sonnet"
            ),
            self._review_event(
                "e4",
                SESSION_A,
                "2026-01-01T02:00:00+02:00",
                1,
                False,
                "sonnet",
            ),
        ]
        # Act
        reviews_true = self._summarize_reviews_json(
            events_last_true, window=1, floor=0.5
        )
        reviews_false = self._summarize_reviews_json(
            events_last_false, window=1, floor=0.5
        )
        # Assert
        self.assertEqual(
            reviews_true["by_model_tier"]["sonnet"]["accept_rate"], 1.0
        )
        self.assertFalse(reviews_true["by_model_tier"]["sonnet"]["alert"])
        self.assertEqual(
            reviews_false["by_model_tier"]["sonnet"]["accept_rate"], 0.0
        )
        self.assertTrue(reviews_false["by_model_tier"]["sonnet"]["alert"])

    def test_default_window_20_and_floor_0_25_alerts(self) -> None:
        # Arrange
        events = [
            self._review_event(
                f"d{i}", SESSION_A, minute_ts(i), 1, i < 3, "haiku"
            )
            for i in range(20)
        ]
        expected_group = {
            "total_count": 20,
            "window_count": 20,
            "passed_count": 3,
            "accept_rate": 0.15,
            "cold_start": False,
            "alert": True,
        }
        expected_alerts = [
            {
                "dimension": "model_tier",
                "name": "haiku",
                "window_count": 20,
                "passed_count": 3,
                "accept_rate": 0.15,
                "floor": 0.25,
            }
        ]
        expected_alert_line = (
            "calibration_alert model_tier=haiku accept_rate=0.15 "
            "floor=0.25 window_count=20 passed=3"
        )
        # Act
        reviews = self._summarize_reviews_json(events)
        t_code, t_out, t_err = self.summarize(events, as_json=False)
        # Assert
        self.assertEqual(t_code, 0, t_err)
        self.assertEqual(reviews["window"], 20)
        self.assertEqual(reviews["floor"], 0.25)
        self.assertEqual(reviews["by_model_tier"]["haiku"], expected_group)
        self.assertEqual(reviews["calibration_alerts"], expected_alerts)
        lines = t_out.splitlines()
        self.assertIn("calibration_alerts: 1", lines)
        self.assertIn(expected_alert_line, lines)

    def test_rolling_window_slices_latest_20_of_25(self) -> None:
        # Arrange
        events = [
            self._review_event(
                f"w{i}", SESSION_A, minute_ts(i), 1, i >= 15, "sonnet"
            )
            for i in range(25)
        ]
        expected_group = {
            "total_count": 25,
            "window_count": 20,
            "passed_count": 10,
            "accept_rate": 0.5,
            "cold_start": False,
            "alert": False,
        }
        # Act
        reviews = self._summarize_reviews_json(events)
        # Assert
        self.assertEqual(reviews["by_model_tier"]["sonnet"], expected_group)
        self.assertEqual(reviews["calibration_alerts"], [])

    def test_exact_floor_boundary_does_not_alert(self) -> None:
        # Arrange
        events = [
            self._review_event(
                f"f{i}", SESSION_A, minute_ts(i), 1, i < 5, "sonnet"
            )
            for i in range(20)
        ]
        expected_group = {
            "total_count": 20,
            "window_count": 20,
            "passed_count": 5,
            "accept_rate": 0.25,
            "cold_start": False,
            "alert": False,
        }
        # Act
        reviews = self._summarize_reviews_json(events, window=20, floor=0.25)
        # Assert
        self.assertEqual(reviews["by_model_tier"]["sonnet"], expected_group)
        self.assertEqual(reviews["calibration_alerts"], [])

    def test_unrounded_raw_rate_below_floor_triggers_alert(self) -> None:
        # Arrange: raw_rate = 2/3 (0.6666...) < 0.6667; rounded rate is 0.6667
        events = [
            self._review_event(
                f"u{i}", SESSION_A, minute_ts(i), 1, i < 2, "sonnet"
            )
            for i in range(3)
        ]
        expected_group = {
            "total_count": 3,
            "window_count": 3,
            "passed_count": 2,
            "accept_rate": 0.6667,
            "cold_start": False,
            "alert": True,
        }
        # Act
        reviews = self._summarize_reviews_json(events, window=3, floor=0.6667)
        # Assert
        self.assertEqual(reviews["by_model_tier"]["sonnet"], expected_group)
        self.assertEqual(len(reviews["calibration_alerts"]), 1)

    def test_cold_start_suppression(self) -> None:
        # Arrange
        events = [
            self._review_event(
                f"c{i}", SESSION_A, minute_ts(i), 1, False, "haiku"
            )
            for i in range(5)
        ]
        expected_group = {
            "total_count": 5,
            "window_count": 5,
            "passed_count": 0,
            "accept_rate": 0.0,
            "cold_start": True,
            "alert": False,
        }
        # Act
        reviews = self._summarize_reviews_json(events)
        t_code, t_out, t_err = self.summarize(events, as_json=False)
        # Assert
        self.assertEqual(t_code, 0, t_err)
        self.assertEqual(reviews["by_model_tier"]["haiku"], expected_group)
        self.assertEqual(reviews["calibration_alerts"], [])
        self.assertIn("calibration_alerts: 0", t_out.splitlines())

    def test_mixed_log_alerting_and_cold_start(self) -> None:
        # Arrange
        events = [
            self._review_event(
                f"ma{i}", SESSION_A, minute_ts(i), 1, i == 0, "tier-alert"
            )
            for i in range(4)
        ] + [
            self._review_event(
                f"mc{i}", SESSION_A, minute_ts(10 + i), 1, False, "tier-cold"
            )
            for i in range(3)
        ]
        expected_alert_group = {
            "total_count": 4,
            "window_count": 4,
            "passed_count": 1,
            "accept_rate": 0.25,
            "cold_start": False,
            "alert": True,
        }
        expected_cold_group = {
            "total_count": 3,
            "window_count": 3,
            "passed_count": 0,
            "accept_rate": 0.0,
            "cold_start": True,
            "alert": False,
        }
        expected_alerts = [
            {
                "dimension": "model_tier",
                "name": "tier-alert",
                "window_count": 4,
                "passed_count": 1,
                "accept_rate": 0.25,
                "floor": 0.5,
            }
        ]
        # Act
        reviews = self._summarize_reviews_json(events, window=4, floor=0.5)
        # Assert
        self.assertEqual(
            reviews["by_model_tier"]["tier-alert"], expected_alert_group
        )
        self.assertEqual(
            reviews["by_model_tier"]["tier-cold"], expected_cold_group
        )
        self.assertEqual(reviews["calibration_alerts"], expected_alerts)

    def test_zero_round_1_omits_reviews_key_and_lines(self) -> None:
        # Arrange
        zero_cases = (
            ("empty", []),
            (
                "non_review_with_round1_fields",
                [
                    self._review_event(
                        "e1",
                        SESSION_A,
                        minute_ts(0),
                        1,
                        False,
                        "sonnet",
                        "testing",
                        kind="skill_load",
                    )
                ],
            ),
            (
                "round_2_and_missing_passed",
                [
                    self._review_event(
                        "r2", SESSION_A, minute_ts(0), 2, False, "sonnet"
                    ),
                    self._review_event(
                        "rn", SESSION_A, minute_ts(1), 1, None, "sonnet"
                    ),
                ],
            ),
            (
                "omitted_review_round",
                [
                    self._review_event(
                        "rm", SESSION_A, minute_ts(0), None, True, "sonnet"
                    ),
                ],
            ),
        )
        for label, events in zero_cases:
            with self.subTest(zero_case=label):
                # Act
                j_code, j_out, j_err = self.summarize(
                    events, window=5, floor=0.5, as_json=True
                )
                t_code, t_out, t_err = self.summarize(
                    events, window=5, floor=0.5, as_json=False
                )
                # Assert
                self.assertEqual(j_code, 0, j_err)
                self.assertEqual(t_code, 0, t_err)
                self.assertNotIn("reviews", json.loads(j_out))
                for line in t_out.splitlines():
                    self.assertFalse(line.startswith("reviews:"))
                    self.assertFalse(line.startswith("review "))
                    self.assertFalse(line.startswith("calibration_alert"))

    def test_malformed_json_and_nan_exit_two(self) -> None:
        # Arrange
        good_line = jsonl_bytes([self._review_event("ok1")])
        nan_line = (
            b'{"schema_version":"1","event_id":"nan1","session_id":'
            b'"sess-A","source":"hook","ts":"2026-01-01T00:01:00Z",'
            b'"harness":"claude","kind":"review","detail":"",'
            b'"review_round":1,"review_passed":true,"duration_ms":NaN}\n'
        )
        bad_lines = (
            ("malformed", b"{not json\n"),
            ("nan", nan_line),
        )
        for label, bad_line in bad_lines:
            with self.subTest(bad_case=label):
                events_path = self.write_bytes(
                    "events.jsonl", good_line + bad_line
                )
                expected_diag = f"{escaped(events_path)}:2: malformed JSON"
                # Act
                code, out, err = self.run_main(
                    ["summarize", "--events", events_path]
                )
                # Assert
                self.assert_input_error(code, out, err, expected_diag)

    def test_exact_output_contracts_and_escaping(self) -> None:
        # Arrange
        adv_tier = "alpha\n\x00\u00e9"
        adv_tier_esc = r"alpha\n\x00\xe9"
        adv_skill = "sk\r\t\x7f\u00e9"
        adv_skill_esc = r"sk\r\t\x7f\xe9"
        events = [
            self._review_event(
                "x1", SESSION_A, minute_ts(0), 1, False, adv_tier, adv_tier
            ),
            self._review_event(
                "x2", SESSION_A, minute_ts(1), 1, False, adv_tier, adv_tier
            ),
            self._review_event(
                "x3", SESSION_A, minute_ts(2), 1, False, "zeta-tier", None
            ),
            self._review_event(
                "x4", SESSION_A, minute_ts(3), 1, False, "zeta-tier", None
            ),
            self._review_event(
                "x5", SESSION_A, minute_ts(4), 1, True, "", adv_skill
            ),
            self._review_event(
                "x6", SESSION_A, minute_ts(5), 1, False, "", adv_skill
            ),
        ]
        claims = [make_claim("cl1", SESSION_A, [], "testing")]
        expected_reviews = {
            "window": 2,
            "floor": 0.5,
            "by_model_tier": {
                adv_tier: {
                    "total_count": 2,
                    "window_count": 2,
                    "passed_count": 0,
                    "accept_rate": 0.0,
                    "cold_start": False,
                    "alert": True,
                },
                "zeta-tier": {
                    "total_count": 2,
                    "window_count": 2,
                    "passed_count": 0,
                    "accept_rate": 0.0,
                    "cold_start": False,
                    "alert": True,
                },
            },
            "by_skill": {
                adv_tier: {
                    "total_count": 2,
                    "window_count": 2,
                    "passed_count": 0,
                    "accept_rate": 0.0,
                    "cold_start": False,
                    "alert": True,
                },
                adv_skill: {
                    "total_count": 2,
                    "window_count": 2,
                    "passed_count": 1,
                    "accept_rate": 0.5,
                    "cold_start": False,
                    "alert": False,
                },
            },
            "calibration_alerts": [
                {
                    "dimension": "model_tier",
                    "name": adv_tier,
                    "window_count": 2,
                    "passed_count": 0,
                    "accept_rate": 0.0,
                    "floor": 0.5,
                },
                {
                    "dimension": "model_tier",
                    "name": "zeta-tier",
                    "window_count": 2,
                    "passed_count": 0,
                    "accept_rate": 0.0,
                    "floor": 0.5,
                },
                {
                    "dimension": "skill",
                    "name": adv_tier,
                    "window_count": 2,
                    "passed_count": 0,
                    "accept_rate": 0.0,
                    "floor": 0.5,
                },
            ],
        }
        expected_tail = [
            "reviews: window=2 floor=0.5",
            (
                f"review model_tier {adv_tier_esc} total=2 window_count=2 "
                "passed=0 accept_rate=0.0 cold_start=false alert=true"
            ),
            (
                "review model_tier zeta-tier total=2 window_count=2 "
                "passed=0 accept_rate=0.0 cold_start=false alert=true"
            ),
            (
                f"review skill {adv_tier_esc} total=2 window_count=2 "
                "passed=0 accept_rate=0.0 cold_start=false alert=true"
            ),
            (
                f"review skill {adv_skill_esc} total=2 window_count=2 "
                "passed=1 accept_rate=0.5 cold_start=false alert=false"
            ),
            "calibration_alerts: 3",
            (
                f"calibration_alert model_tier={adv_tier_esc} "
                "accept_rate=0.0 floor=0.5 window_count=2 passed=0"
            ),
            (
                "calibration_alert model_tier=zeta-tier "
                "accept_rate=0.0 floor=0.5 window_count=2 passed=0"
            ),
            (
                f"calibration_alert skill={adv_tier_esc} "
                "accept_rate=0.0 floor=0.5 window_count=2 passed=0"
            ),
        ]
        # Act
        j_code, j_out, j_err = self.summarize(
            events, claims=claims, window=2, floor=0.5, as_json=True
        )
        t_code, t_out, t_err = self.summarize(
            events, claims=claims, window=2, floor=0.5, as_json=False
        )
        # Assert
        self.assertEqual(j_code, 0, j_err)
        self.assertEqual(t_code, 0, t_err)
        self.assertTrue(j_out.isascii())
        self.assertTrue(t_out.isascii())
        parsed = json.loads(j_out)
        self.assertIn("reviews", parsed)
        self.assertEqual(parsed["reviews"], expected_reviews)
        lines = t_out.splitlines()
        skills_idx = lines.index("skills: 1")
        reviews_idx = lines.index("reviews: window=2 floor=0.5")
        self.assertGreater(reviews_idx, skills_idx)
        self.assertEqual(lines[reviews_idx:], expected_tail)


if __name__ == "__main__":
    unittest.main()
