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
sys.path.insert(0, TOOL_DIR)

SCRIPT_PATH = os.path.join(TOOL_DIR, "friction_telemetry.py")
ENV_LOG_NAME = "STS_TELEMETRY_LOG"
TEMP_PREFIX = "ft sp\u00e4ce "
SKILL_NON_ASCII = "t\u00e9sting"

SESSION_A = "sess-A"
SESSION_B = "sess-B"
SESSION_C = "sess-C"


def escaped(text: str) -> str:
    """Return text as the stderr diagnostic shows it (ASCII-escaped)."""
    return text.encode("ascii", "backslashreplace").decode("ascii")


def make_event(event_id: str, session_id: str, kind: str) -> dict:
    """Build a valid event object for the events file."""
    return {
        "schema_version": "1",
        "event_id": event_id,
        "session_id": session_id,
        "source": "hook",
        "ts": "2026-01-01T00:00:00Z",
        "harness": "claude",
        "kind": kind,
        "detail": "",
    }


def make_claim(
    claim_id: str,
    session_id: str,
    evidence: list[str],
    skill: str = "testing",
) -> dict:
    """Build a valid claim object for the claims file."""
    return {
        "schema_version": "1",
        "claim_id": claim_id,
        "session_id": session_id,
        "skill": skill,
        "summary": "Extra turn before the test ran.",
        "polarity": "hurt",
        "restriction_level": "mild",
        "friction_kind": "extra_turns",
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


def three_events() -> list[dict]:
    return [
        make_event("e1", SESSION_A, "skill_load"),
        make_event("e2", SESSION_B, "gate_denied"),
        make_event("e3", SESSION_A, "compaction"),
    ]


def six_claims() -> list[dict]:
    return [
        make_claim("c1", SESSION_A, ["e1"]),
        make_claim("c2", SESSION_A, []),
        make_claim("c3", SESSION_A, ["zz"]),
        make_claim("c4", SESSION_A, ["e2"]),
        make_claim("c5", SESSION_A, ["e1", "e3"]),
        make_claim("c6", SESSION_A, ["e1", "zz"]),
    ]


class VerifyTestCase(unittest.TestCase):
    """Base class: temp directory, environment and CLI-driving helpers.

    Modules under test are imported at run time through load_module.
    """

    def setUp(self) -> None:
        self._saved_env = os.environ.pop(ENV_LOG_NAME, None)
        self._tmp_root = tempfile.mkdtemp(prefix=TEMP_PREFIX)

    def tearDown(self) -> None:
        shutil.rmtree(self._tmp_root, ignore_errors=True)
        if self._saved_env is not None:
            os.environ[ENV_LOG_NAME] = self._saved_env

    def load_module(self, name: str):
        try:
            __import__(name)
        except ImportError as exc:
            self.fail(f"module {name} is missing: {exc}")
        return sys.modules[name]

    def verify_module(self):
        return self.load_module("ft_verify")

    def classify_fn(self):
        module = self.verify_module()
        try:
            return module.classify_claims
        except AttributeError as exc:
            self.fail(f"ft_verify.classify_claims is missing: {exc}")

    def cli(self):
        return self.load_module("friction_telemetry")

    def write_jsonl(self, name: str, objects: list[dict]) -> str:
        return self.write_bytes(name, jsonl_bytes(objects))

    def write_bytes(self, name: str, data: bytes) -> str:
        path = os.path.join(self._tmp_root, name)
        with open(path, "wb") as handle:
            handle.write(data)
        return path

    def write_case(
        self, events: list[dict], claims: list[dict]
    ) -> tuple[str, str]:
        """Write events and claims files; return (events, claims) paths."""
        return (
            self.write_jsonl("events.jsonl", events),
            self.write_jsonl("claims.jsonl", claims),
        )

    def run_verify(self, argv: list[str]) -> tuple[int, str, str]:
        """Drive main(["verify", ...]); return (exit code, stdout, stderr)."""
        cli = self.cli()
        out = io.StringIO()
        err = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(["verify", *argv])
        return code, out.getvalue(), err.getvalue()

    def run_case(
        self,
        events: list[dict],
        claims: list[dict],
        extra: list[str] | None = None,
    ) -> tuple[int, str, str]:
        events_path, claims_path = self.write_case(events, claims)
        argv = ["--events", events_path, "--claims", claims_path]
        return self.run_verify(argv + (extra or []))

    def assert_rejected(self, code: int, out: str, err: str) -> None:
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertTrue(err, "stderr must name the problem")
        self.assertTrue(err.isascii(), "stderr must be plain ASCII")
        self.assertTrue(
            err.startswith("usage") or err.startswith("friction-telemetry:"),
            err,
        )
        self.assertNotIn("Traceback", err)


class ClassifyClaimsTests(VerifyTestCase):
    def test_six_claim_case_gets_documented_statuses(self) -> None:
        # Arrange
        classify = self.classify_fn()
        # Act
        result = classify(three_events(), six_claims())
        # Assert
        got = [
            (claim["claim_id"], status, bad)
            for claim, status, bad in result
        ]
        self.assertEqual(
            got,
            [
                ("c1", "VERIFIED", []),
                ("c2", "UNBACKED_SUBJECTIVE", []),
                ("c3", "INVALID_EVIDENCE", ["zz"]),
                ("c4", "INVALID_EVIDENCE", ["e2"]),
                ("c5", "VERIFIED", []),
                ("c6", "INVALID_EVIDENCE", ["zz"]),
            ],
        )

    def test_same_event_id_in_two_sessions_matches_on_the_pair(self) -> None:
        # Arrange: e1 exists in session A and in session B
        classify = self.classify_fn()
        events = [
            make_event("e1", SESSION_A, "skill_load"),
            make_event("e1", SESSION_B, "gate_denied"),
        ]
        claims = [
            make_claim("in-b", SESSION_B, ["e1"]),
            make_claim("in-c", SESSION_C, ["e1"]),
        ]
        # Act
        result = classify(events, claims)
        # Assert
        got = [
            (claim["claim_id"], status, bad)
            for claim, status, bad in result
        ]
        self.assertEqual(
            got,
            [
                ("in-b", "VERIFIED", []),
                ("in-c", "INVALID_EVIDENCE", ["e1"]),
            ],
        )


class VerifyRunTests(VerifyTestCase):
    def test_default_mode_exits_one_when_any_claim_is_invalid(self) -> None:
        # Arrange / Act
        code, _out, err = self.run_case(three_events(), six_claims())
        # Assert
        self.assertEqual(code, 1)
        self.assertEqual(err, "")

    def test_default_mode_exits_zero_when_verified_or_unbacked(self) -> None:
        # Arrange
        claims = [
            make_claim("c1", SESSION_A, ["e1"]),
            make_claim("c2", SESSION_A, []),
        ]
        # Act
        code, _out, _err = self.run_case(three_events(), claims)
        # Assert
        self.assertEqual(code, 0)

    def test_require_backed_exits_one_when_unbacked_and_no_invalid(
        self,
    ) -> None:
        # Arrange
        claims = [
            make_claim("c1", SESSION_A, ["e1"]),
            make_claim("c2", SESSION_A, []),
        ]
        # Act
        code, _out, _err = self.run_case(
            three_events(), claims, extra=["--require-backed"]
        )
        # Assert
        self.assertEqual(code, 1)

    def test_require_backed_exits_zero_when_all_verified(self) -> None:
        # Arrange
        claims = [
            make_claim("c1", SESSION_A, ["e1"]),
            make_claim("c5", SESSION_A, ["e1", "e3"]),
        ]
        # Act
        code, _out, _err = self.run_case(
            three_events(), claims, extra=["--require-backed"]
        )
        # Assert
        self.assertEqual(code, 0)

    def test_require_backed_with_invalid_claim_exits_one(self) -> None:
        # Act
        code, _out, _err = self.run_case(
            three_events(), six_claims(), extra=["--require-backed"]
        )
        # Assert
        self.assertEqual(code, 1)

    def test_text_output_matches_documented_format(self) -> None:
        # Arrange
        events = [make_event("e1", SESSION_A, "skill_load")]
        claims = [
            make_claim("c1", SESSION_A, ["e1"]),
            make_claim("c2", SESSION_A, ["zz"]),
        ]
        # Act
        code, out, err = self.run_case(events, claims)
        # Assert
        self.assertEqual(code, 1)
        self.assertEqual(err, "")
        self.assertEqual(
            out,
            "c1 VERIFIED sess-A testing\n"
            "c2 INVALID_EVIDENCE sess-A testing bad_evidence_ids=zz\n"
            "verified=1 unbacked_subjective=0 invalid_evidence=1\n",
        )

    def test_text_output_escapes_non_ascii_in_skill(self) -> None:
        # Arrange
        events = [make_event("e1", SESSION_A, "skill_load")]
        claims = [make_claim("c1", SESSION_A, ["e1"], skill=SKILL_NON_ASCII)]
        expected_out = (
            "c1 VERIFIED sess-A t\\xe9sting\n"
            "verified=1 unbacked_subjective=0 invalid_evidence=0\n"
        )
        # Act
        code, out, err = self.run_case(events, claims)
        # Assert
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertEqual(out, expected_out)

    def test_text_output_escapes_newline_in_skill(self) -> None:
        # Arrange
        events = [make_event("e1", SESSION_A, "skill_load")]
        claims = [make_claim("c1", SESSION_A, ["e1"], skill="x\nstatus: ok")]
        expected_out = (
            "c1 VERIFIED sess-A x\\nstatus: ok\n"
            "verified=1 unbacked_subjective=0 invalid_evidence=0\n"
        )
        # Act
        code, out, err = self.run_case(events, claims)
        # Assert
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertEqual(out, expected_out)

    def test_text_output_escapes_session_id_text(self) -> None:
        # Arrange
        session = "s\u00e9\nforged"
        events = [make_event("e1", session, "skill_load")]
        claims = [make_claim("c1", session, ["e1"])]
        expected_out = (
            "c1 VERIFIED s\\xe9\\nforged testing\n"
            "verified=1 unbacked_subjective=0 invalid_evidence=0\n"
        )
        # Act
        code, out, err = self.run_case(events, claims)
        # Assert
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertEqual(out, expected_out)

    def test_text_output_escapes_claim_id_text(self) -> None:
        # Arrange
        events = [make_event("e1", SESSION_A, "skill_load")]
        claims = [make_claim("c\u00e9\nforged", SESSION_A, ["e1"])]
        expected_out = (
            "c\\xe9\\nforged VERIFIED sess-A testing\n"
            "verified=1 unbacked_subjective=0 invalid_evidence=0\n"
        )
        # Act
        code, out, err = self.run_case(events, claims)
        # Assert
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertEqual(out, expected_out)

    def test_text_output_escapes_bad_evidence_id_text(self) -> None:
        # Arrange
        events = [make_event("e1", SESSION_A, "skill_load")]
        claims = [make_claim("c1", SESSION_A, ["z\u00e9\nforged"])]
        expected_out = (
            "c1 INVALID_EVIDENCE sess-A testing "
            "bad_evidence_ids=z\\xe9\\nforged\n"
            "verified=0 unbacked_subjective=0 invalid_evidence=1\n"
        )
        # Act
        code, out, err = self.run_case(events, claims)
        # Assert
        self.assertEqual(code, 1)
        self.assertEqual(err, "")
        self.assertEqual(out, expected_out)

    def test_repeated_bad_evidence_id_is_reported_once(self) -> None:
        # Arrange
        events = [make_event("e1", SESSION_A, "skill_load")]
        claims = [make_claim("c1", SESSION_A, ["zz", "zz"])]
        # Act
        code, out, _err = self.run_case(events, claims)
        json_code, json_out, _json_err = self.run_case(
            events, claims, extra=["--json"]
        )
        # Assert
        self.assertEqual(code, 1)
        self.assertEqual(json_code, 1)
        self.assertIn(" bad_evidence_ids=zz\n", out)
        self.assertEqual(
            json.loads(json_out)["claims"][0]["bad_evidence_ids"], ["zz"]
        )

    def test_json_output_is_one_documented_object(self) -> None:
        # Arrange
        events = [make_event("e1", SESSION_A, "skill_load")]
        claims = [
            make_claim("c1", SESSION_A, ["e1"], skill=SKILL_NON_ASCII),
            make_claim("c2", SESSION_A, []),
        ]
        # Act
        code, out, err = self.run_case(events, claims, extra=["--json"])
        # Assert
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertTrue(out.isascii(), "--json output must be plain ASCII")
        self.assertEqual(out.count("\n"), 1)
        self.assertTrue(out.endswith("\n"))
        self.assertIn("t\\u00e9sting", out)
        obj = json.loads(out)
        self.assertEqual(
            obj,
            {
                "claims": [
                    {
                        "claim_id": "c1",
                        "status": "VERIFIED",
                        "session_id": SESSION_A,
                        "skill": SKILL_NON_ASCII,
                        "bad_evidence_ids": [],
                    },
                    {
                        "claim_id": "c2",
                        "status": "UNBACKED_SUBJECTIVE",
                        "session_id": SESSION_A,
                        "skill": "testing",
                        "bad_evidence_ids": [],
                    },
                ],
                "counts": {
                    "VERIFIED": 1,
                    "UNBACKED_SUBJECTIVE": 1,
                    "INVALID_EVIDENCE": 0,
                },
            },
        )

    def test_empty_events_file_with_empty_citation_is_unbacked(self) -> None:
        # Arrange
        claims = [make_claim("c1", SESSION_A, [])]
        # Act
        code, out, _err = self.run_case([], claims)
        # Assert
        self.assertEqual(code, 0)
        self.assertEqual(
            out,
            "c1 UNBACKED_SUBJECTIVE sess-A testing\n"
            "verified=0 unbacked_subjective=1 invalid_evidence=0\n",
        )

    def test_empty_claims_file_exits_zero_with_zero_counts(self) -> None:
        # Act
        code, out, _err = self.run_case(three_events(), [])
        # Assert
        self.assertEqual(code, 0)
        self.assertEqual(
            out, "verified=0 unbacked_subjective=0 invalid_evidence=0\n"
        )


class VerifyRejectionTests(VerifyTestCase):
    def test_missing_events_file_exits_two(self) -> None:
        # Arrange
        claims_path = self.write_jsonl("claims.jsonl", six_claims())
        missing = os.path.join(self._tmp_root, "no-such-events.jsonl")
        # Act
        code, out, err = self.run_verify(
            ["--events", missing, "--claims", claims_path]
        )
        # Assert
        self.assert_rejected(code, out, err)
        self.assertIn(escaped(missing), err)

    def test_missing_claims_file_exits_two(self) -> None:
        # Arrange
        events_path = self.write_jsonl("events.jsonl", three_events())
        missing = os.path.join(self._tmp_root, "no-such-claims.jsonl")
        # Act
        code, out, err = self.run_verify(
            ["--events", events_path, "--claims", missing]
        )
        # Assert
        self.assert_rejected(code, out, err)
        self.assertIn(escaped(missing), err)

    def test_missing_required_argument_exits_two(self) -> None:
        # Arrange
        events_path = self.write_jsonl("events.jsonl", three_events())
        # Act
        code, out, err = self.run_verify(["--events", events_path])
        # Assert
        self.assert_rejected(code, out, err)
        self.assertIn("--claims", err)

    def test_malformed_claims_line_exits_two(self) -> None:
        # Arrange
        events_path = self.write_jsonl("events.jsonl", three_events())
        claims_path = self.write_bytes(
            "claims.jsonl", jsonl_bytes([six_claims()[0]]) + b"{not json\n"
        )
        # Act
        code, out, err = self.run_verify(
            ["--events", events_path, "--claims", claims_path]
        )
        # Assert
        self.assert_rejected(code, out, err)
        self.assertIn(escaped(claims_path) + ":2", err)

    def test_schema_invalid_event_line_names_file_and_line(self) -> None:
        # Arrange
        bad_event = make_event("e9", SESSION_A, "skill_load")
        bad_event["kind"] = "not_a_kind"
        events_path = self.write_jsonl(
            "events.jsonl", [three_events()[0], bad_event]
        )
        claims_path = self.write_jsonl("claims.jsonl", six_claims())
        # Act
        code, out, err = self.run_verify(
            ["--events", events_path, "--claims", claims_path]
        )
        # Assert
        self.assert_rejected(code, out, err)
        self.assertIn(escaped(events_path) + ":2", err)

    def test_deeply_nested_events_line_is_reported_as_malformed(self) -> None:
        # Arrange
        events_path = self.write_bytes("events.jsonl", b"[" * 100000 + b"\n")
        claims_path = self.write_jsonl("claims.jsonl", six_claims())
        # Act
        try:
            code, out, err = self.run_verify(
                ["--events", events_path, "--claims", claims_path]
            )
        except RecursionError:
            self.fail("RecursionError escaped instead of exit code 2")
        # Assert
        self.assert_rejected(code, out, err)
        self.assertIn(escaped(events_path) + ":1", err)
        self.assertIn("malformed JSON", err)
        self.assertEqual(err.count("\n"), 1)

    def test_malformed_claims_line_beats_invalid_evidence_exit(self) -> None:
        # Arrange: an invalid-evidence claim precedes a malformed line
        events_path = self.write_jsonl("events.jsonl", three_events())
        claims_path = self.write_bytes(
            "claims.jsonl",
            jsonl_bytes([make_claim("c3", SESSION_A, ["zz"])])
            + b"{not json\n",
        )
        # Act
        code, out, err = self.run_verify(
            ["--events", events_path, "--claims", claims_path]
        )
        # Assert
        self.assert_rejected(code, out, err)
        self.assertIn(escaped(claims_path) + ":2", err)


class VerifySubprocessTests(VerifyTestCase):
    def test_runs_from_other_directory_with_space_and_non_ascii_path(
        self,
    ) -> None:
        # Arrange: files live in a directory with a space and a non-ASCII
        # letter; the working directory is elsewhere and CDPATH is set
        events_path, claims_path = self.write_case(
            [make_event("e1", SESSION_A, "skill_load")],
            [make_claim("c1", SESSION_A, ["e1"])],
        )
        elsewhere = os.path.join(self._tmp_root, "elsewhere")
        os.makedirs(elsewhere)
        env = dict(os.environ)
        env.pop(ENV_LOG_NAME, None)
        env["CDPATH"] = self._tmp_root
        # Act
        proc = subprocess.run(
            [
                sys.executable,
                "-B",
                SCRIPT_PATH,
                "verify",
                "--events",
                events_path,
                "--claims",
                claims_path,
            ],
            cwd=elsewhere,
            env=env,
            capture_output=True,
            check=False,
        )
        # Assert
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(
            proc.stdout.decode("ascii"),
            "c1 VERIFIED sess-A testing\n"
            "verified=1 unbacked_subjective=0 invalid_evidence=0\n",
        )
        self.assertEqual(proc.stderr, b"")


if __name__ == "__main__":
    unittest.main()
