"""Specification tests for recording a provider HTTP error without its raw body.

The adapters set http_error for a failed run, cut and redacted before it is
stored. The checkpoint withholds the raw body from the saved line. The judge
provider-error text and the repr() spelling of a secret are covered as well.
Traces come from the adapters driven with fake stdout; no real binary runs.
"""

from __future__ import annotations

import dataclasses
import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import tools.eval_runner.adapters as adapters_mod
from tools.eval_runner.adapters import AgyAdapter, ClaudeAdapter, RunOptions
from tools.eval_runner.checkpoint import CheckpointStore
from tools.eval_runner.contracts import (
    SCHEMA_VERSION,
    CaseSpec,
    CheckpointRecord,
    GraderResult,
    GraderSpec,
    RunKey,
)
from tools.eval_runner.graders import evaluate_grader
from tools.eval_runner.judges import ClaudeCliJudge
from tools.eval_runner.outcomes import CATEGORY_INFRASTRUCTURE, categorize_record
from tools.eval_runner.redact import REDACTED, redact_text
from tools.eval_runner.scaffold import StagedWorkspace

# Invented secret. The name ends in KEY, so the redactor treats the value as a secret.
FAKE_SECRET = "Zq9Wm4Lp7Rt2Vx8Bn5Hc"
FAKE_ENV = {"TEST_API_KEY": FAKE_SECRET}
MESSAGE_CAP = 300
JUDGE_RUN_TREE_TARGET = "tools.eval_runner.judges.run_tree"


def _make_case() -> CaseSpec:
    """Return a one-grader case used by every adapter run in this module."""
    grader = GraderSpec(
        name="check-last-message",
        grader_type="regex",
        config={
            "target": "last_message",
            "pattern": "Good morning",
            "match": "contains",
            "flags": "",
        },
        body="Checks final message.",
    )
    return CaseSpec(
        name="greet-case",
        schema_version="1.1",
        case_dir="/tmp/fake-case",
        scaffold_script="scaffold.sh",
        prompt="Update greet.sh to say Good morning.",
        max_turns=5,
        allowed_tools=("Read", "Edit", "Bash"),
        graders=(grader,),
    )


def _make_file_case() -> CaseSpec:
    """Return a case whose grader reads a workspace file, so a snapshot is captured."""
    grader = GraderSpec(
        name="check-notes-file",
        grader_type="regex",
        config={
            "target": {"source": "file", "path": "notes.txt"},
            "pattern": "Workspace note",
            "match": "contains",
            "flags": "",
        },
        body="Checks the notes file.",
    )
    return dataclasses.replace(_make_case(), graders=(grader,))


def _error_event(error: dict) -> dict:
    """Return a harness error event carrying the given error dict."""
    return {"type": "error", "error": error}


def _claude_api_error_result(status: object, result: str) -> dict:
    """Return a Claude result event that reports a provider API error."""
    return {
        "type": "result",
        "subtype": "api_error",
        "is_error": True,
        "is_api_error_message": True,
        "api_error_status": status,
        "result": result,
    }


class _HttpErrorFixtureMixin:
    """Helpers that stage a workspace and run an adapter on fake stdout."""

    def _create_temp_dir(self) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return Path(tmp.name)

    def _make_staged_workspace(self, root: Path) -> StagedWorkspace:
        run_root = root / "run"
        workspace_dir = run_root / "workspace"
        home_dir = run_root / "home"
        bin_dir = home_dir / "bin"
        workspace_dir.mkdir(parents=True, exist_ok=True)
        bin_dir.mkdir(parents=True, exist_ok=True)
        return StagedWorkspace(
            run_root=run_root,
            workspace_dir=workspace_dir,
            home_dir=home_dir,
            bin_dir=bin_dir,
        )

    def _make_fake_binary(self, root: Path) -> Path:
        binary = root / "bin" / "claude"
        binary.parent.mkdir(parents=True, exist_ok=True)
        binary.write_text("", encoding="utf-8")
        binary.chmod(binary.stat().st_mode | stat.S_IXUSR)
        return binary

    def _run_adapter_stream(
        self,
        adapter,
        arm: str,
        events: list[dict],
        *,
        exit_status: int = 1,
        timed_out: bool = False,
        case: CaseSpec | None = None,
    ):
        """Run the given adapter for one arm with the given events as fake harness stdout."""
        root = self._create_temp_dir()
        staged = self._make_staged_workspace(root)
        (staged.workspace_dir / "notes.txt").write_text("Workspace note\n", encoding="utf-8")
        binary = self._make_fake_binary(root)
        stdout_text = "".join(json.dumps(event) + "\n" for event in events)
        options = RunOptions(
            repo_root=root,
            timeout_seconds=60,
            binary_path=str(binary),
        )
        target_case = _make_case() if case is None else case
        with mock.patch.object(
            adapters_mod,
            "run_harness_subprocess",
            return_value=(exit_status, stdout_text, "", timed_out),
        ), mock.patch.dict(os.environ, FAKE_ENV, clear=True):
            return adapter.run(target_case, staged, arm, options)

    def _run_claude_stream(
        self,
        events: list[dict],
        *,
        exit_status: int = 1,
        timed_out: bool = False,
        case: CaseSpec | None = None,
    ):
        """Run the Claude adapter with the given events as fake harness stdout."""
        return self._run_adapter_stream(
            ClaudeAdapter(),
            "with",
            events,
            exit_status=exit_status,
            timed_out=timed_out,
            case=case,
        )

    def _make_record(self, trace, *, details: str = "grader saw output") -> CheckpointRecord:
        """Wrap a trace in a checkpoint record with one failed grader result."""
        run_key = RunKey(
            case_id=trace.case_id,
            harness=trace.harness,
            arm=trace.arm,
            run_index=0,
            judge="none",
        )
        grader = GraderResult(
            name="check-last-message",
            grader_type="regex",
            passed=False,
            details=details,
        )
        return CheckpointRecord(
            run_key=run_key,
            trace=trace,
            grader_results=(grader,),
            score=0.0,
            passed=False,
            unscored=False,
            timestamp="2026-12-27T10:00:00Z",
            schema_version=SCHEMA_VERSION,
        )

    def _append_and_read_lines(self, record: CheckpointRecord) -> list[str]:
        """Append a record through CheckpointStore and return the saved lines."""
        output_dir = self._create_temp_dir() / "out"
        store = CheckpointStore(output_dir)
        with mock.patch.dict(os.environ, FAKE_ENV, clear=True):
            store.append(record)
        return store.checkpoint_path.read_text(encoding="utf-8").splitlines()


class TestHttpErrorFromStatusLocations(_HttpErrorFixtureMixin, unittest.TestCase):
    """Each structured status location yields status_code, error_type and message."""

    def test_ClaudeApiErrorStatus_RecordsStatusErrorTypeAndMessage(self) -> None:
        # Arrange
        events = [_claude_api_error_result(500, "Overloaded, try later")]
        expected = {
            "status_code": 500,
            "error_type": "api_error",
            "message": "Overloaded, try later",
        }

        # Act
        trace = self._run_claude_stream(events)

        # Assert
        self.assertEqual(trace.http_error, expected)

    def test_ClaudeApiErrorStatusExactly400_IsRecorded(self) -> None:
        # Arrange
        events = [_claude_api_error_result(400, "Bad request")]
        expected = {"status_code": 400, "error_type": "api_error", "message": "Bad request"}

        # Act
        trace = self._run_claude_stream(events)

        # Assert
        self.assertEqual(trace.http_error, expected)

    def test_ErrorStatusCode_RecordsStatusErrorTypeAndMessage(self) -> None:
        # Arrange
        events = [
            _error_event(
                {"type": "api_error", "status_code": 502, "message": "Bad gateway"}
            )
        ]
        expected = {"status_code": 502, "error_type": "api_error", "message": "Bad gateway"}

        # Act
        trace = self._run_claude_stream(events)

        # Assert
        self.assertEqual(trace.http_error, expected)

    def test_ErrorStatusCamelCase_RecordsStatusErrorTypeAndMessage(self) -> None:
        # Arrange
        events = [
            _error_event({"name": "ServiceError", "statusCode": 503, "message": "Unavailable"})
        ]
        expected = {"status_code": 503, "error_type": "ServiceError", "message": "Unavailable"}

        # Act
        trace = self._run_claude_stream(events)

        # Assert
        self.assertEqual(trace.http_error, expected)

    def test_ErrorStatus_RecordsStatusErrorTypeAndMessage(self) -> None:
        # Arrange
        events = [
            _error_event({"type": "overloaded_error", "status": 529, "message": "Busy"})
        ]
        expected = {"status_code": 529, "error_type": "overloaded_error", "message": "Busy"}

        # Act
        trace = self._run_claude_stream(events)

        # Assert
        self.assertEqual(trace.http_error, expected)

    def test_ErrorDataStatusCode_RecordsStatusErrorTypeAndDataMessage(self) -> None:
        # Arrange
        events = [
            _error_event(
                {
                    "name": "ProviderError",
                    "data": {"statusCode": 500, "message": "Inner failure"},
                }
            )
        ]
        expected = {"status_code": 500, "error_type": "ProviderError", "message": "Inner failure"}

        # Act
        trace = self._run_claude_stream(events)

        # Assert
        self.assertEqual(trace.http_error, expected)


class TestHttpErrorNotRecorded(_HttpErrorFixtureMixin, unittest.TestCase):
    """Statuses that are not structured provider HTTP errors leave http_error unset."""

    def test_StatusBelow400_RecordsNothing(self) -> None:
        # Arrange
        events = [_error_event({"type": "api_error", "status_code": 399, "message": "Redirect"})]

        # Act
        trace = self._run_claude_stream(events)

        # Assert
        self.assertIsNone(trace.http_error)

    def test_NonErrorEventWithErrorDictStatus500_RecordsNothing(self) -> None:
        # Arrange
        events = [
            {
                "type": "system",
                "subtype": "init",
                "error": {"type": "api_error", "status_code": 500, "message": "Retry note"},
            }
        ]

        # Act
        trace = self._run_claude_stream(events)

        # Assert
        self.assertIsNone(trace.http_error)

    def test_StringStatus_RecordsNothing(self) -> None:
        # Arrange
        events = [_error_event({"type": "api_error", "status_code": "500", "message": "Bad"})]

        # Act
        trace = self._run_claude_stream(events)

        # Assert
        self.assertIsNone(trace.http_error)

    def test_BoolStatus_RecordsNothing(self) -> None:
        # Arrange
        events = [_claude_api_error_result(True, "Something failed")]

        # Act
        trace = self._run_claude_stream(events)

        # Assert
        self.assertIsNone(trace.http_error)

    def test_SuccessfulRunWithEarlierErrorEvent_RecordsNothing(self) -> None:
        # Arrange
        events = [
            _error_event({"type": "api_error", "status_code": 500, "message": "Retried"}),
            {"type": "result", "subtype": "success", "is_error": False, "result": "Done"},
        ]

        # Act
        trace = self._run_claude_stream(events, exit_status=0)

        # Assert
        self.assertIsNone(trace.http_error)


class TestHttpErrorBodyNotStored(_HttpErrorFixtureMixin, unittest.TestCase):
    """A raw provider body is cut from the message and never saved."""

    def test_JsonBodyAfterMessage_IsNotRecordedOrSaved(self) -> None:
        # Arrange
        body_secret = "secret123"
        events = [
            _error_event(
                {
                    "type": "api_error",
                    "status_code": 500,
                    "message": 'Upstream failed {"error": "db password secret123"}',
                }
            )
        ]
        expected = {"status_code": 500, "error_type": "api_error", "message": "Upstream failed"}

        # Act
        trace = self._run_claude_stream(events)
        saved_lines = self._append_and_read_lines(self._make_record(trace))

        # Assert
        self.assertEqual(trace.http_error, expected)
        self.assertEqual(len(saved_lines), 1)
        self.assertNotIn(body_secret, saved_lines[0])
        self.assertNotIn("db password", saved_lines[0])

    def test_HtmlBodyAfterMessage_IsNotRecordedOrSaved(self) -> None:
        # Arrange
        body_secret = "secret123"
        events = [
            _error_event(
                {
                    "type": "api_error",
                    "status_code": 502,
                    "message": f"Bad gateway <html><body>{body_secret}</body></html>",
                }
            )
        ]
        expected = {"status_code": 502, "error_type": "api_error", "message": "Bad gateway"}

        # Act
        trace = self._run_claude_stream(events)
        saved_lines = self._append_and_read_lines(self._make_record(trace))

        # Assert
        self.assertEqual(trace.http_error, expected)
        self.assertEqual(len(saved_lines), 1)
        self.assertNotIn(body_secret, saved_lines[0])
        self.assertNotIn("<html", saved_lines[0])

    def test_LongMessage_IsCappedAt300Characters(self) -> None:
        # Arrange
        events = [_error_event({"type": "api_error", "status_code": 500, "message": "A" * 400})]
        expected_message = "A" * MESSAGE_CAP

        # Act
        trace = self._run_claude_stream(events)
        http_error = trace.http_error

        # Assert
        self.assertIsNotNone(http_error)
        self.assertEqual(http_error["message"], expected_message)

    def test_SecretStraddlingTheCut_LeavesNoPart(self) -> None:
        # Arrange
        # The secret starts at position 290, so a cut at 300 would split it.
        message = "A" * 290 + FAKE_SECRET + "tail"
        events = [_error_event({"type": "api_error", "status_code": 500, "message": message})]
        expected_message = "A" * 290 + REDACTED

        # Act
        trace = self._run_claude_stream(events)
        http_error = trace.http_error

        # Assert
        self.assertIsNotNone(http_error)
        self.assertEqual(http_error["message"], expected_message)
        self.assertNotIn(FAKE_SECRET[:10], http_error["message"])
        self.assertLessEqual(len(http_error["message"]), MESSAGE_CAP)


class TestCheckpointSavesProviderErrorSanitized(_HttpErrorFixtureMixin, unittest.TestCase):
    """A saved record with http_error keeps the status and drops the rest."""

    def _failed_trace(self):
        events = [
            {
                "type": "assistant",
                "message": {
                    "role": "assistant",
                    "content": [
                        {
                            "type": "tool_use",
                            "id": "toolu_1",
                            "name": "Read",
                            "input": {"file_path": "notes.txt"},
                        }
                    ],
                },
            },
            _claude_api_error_result(500, "Final text before the failure"),
        ]
        return self._run_claude_stream(events, case=_make_file_case())

    def _saved_record_json(self, trace) -> dict:
        """Save the failed trace as one checkpoint line and return it parsed."""
        record = self._make_record(trace, details="grader saw Final text")
        saved_lines = self._append_and_read_lines(record)
        self.assertEqual(len(saved_lines), 1)
        return json.loads(saved_lines[0])

    def test_SavedLine_KeepsStatusCodeOfProviderError(self) -> None:
        # Arrange
        expected_status = 500

        # Act
        saved = self._saved_record_json(self._failed_trace())

        # Assert
        self.assertEqual(saved["trace"].get("http_error", {}).get("status_code"), expected_status)

    def test_SavedLine_WorkspaceSnapshotIsNull(self) -> None:
        # Arrange
        expected_snapshot = None
        trace = self._failed_trace()
        self.assertIsNotNone(trace.workspace_snapshot)

        # Act
        saved = self._saved_record_json(trace)

        # Assert
        self.assertEqual(saved["trace"]["workspace_snapshot"], expected_snapshot)

    def test_SavedLine_FinalMessageAndTraceTextAreRedacted(self) -> None:
        # Arrange
        expected_text = REDACTED

        # Act
        saved = self._saved_record_json(self._failed_trace())

        # Assert
        self.assertEqual(saved["trace"]["assistant_final_message"], expected_text)
        self.assertEqual(saved["trace"]["full_trace_text"], expected_text)

    def test_SavedLine_ToolInvocationKeepsNameWithEmptyInput(self) -> None:
        # Arrange
        expected_invocations = [{"tool": "Read", "input": {}}]

        # Act
        saved = self._saved_record_json(self._failed_trace())

        # Assert
        self.assertEqual(saved["trace"]["tool_invocations"], expected_invocations)

    def test_SavedLine_GraderDetailsAreRedacted(self) -> None:
        # Arrange
        expected_details = REDACTED

        # Act
        saved = self._saved_record_json(self._failed_trace())

        # Assert
        self.assertEqual(saved["grader_results"][0]["details"], expected_details)

    def test_LoadedRecord_KeepsHttpErrorAndOutcomeCategory(self) -> None:
        # Arrange
        trace = self._failed_trace()
        original = self._make_record(trace)
        expected_category = categorize_record(original)
        expected_http_error = trace.http_error
        output_dir = self._create_temp_dir() / "out"
        store = CheckpointStore(output_dir)
        with mock.patch.dict(os.environ, FAKE_ENV, clear=True):
            store.append(original)

        # Act
        loaded = store.load_completed()
        loaded_record = loaded[original.run_key]

        # Assert
        self.assertIsNotNone(expected_http_error)
        self.assertEqual(loaded_record.trace.http_error, expected_http_error)
        self.assertEqual(categorize_record(loaded_record), expected_category)


class TestGraderSeesFinalMessageOfFailedRun(_HttpErrorFixtureMixin, unittest.TestCase):
    """Graders and judges get the unchanged trace of a failed run."""

    def test_RegexGraderOnFailedRun_ReadsUnchangedFinalMessage(self) -> None:
        # Arrange
        events = [_claude_api_error_result(500, "Good morning, greet.sh is updated.")]
        trace = self._run_claude_stream(events)
        grader = GraderSpec(
            name="check-last-message",
            grader_type="regex",
            config={
                "target": "last_message",
                "pattern": "Good morning, greet.sh is updated.",
                "match": "contains",
                "flags": "",
            },
            body="Checks final message.",
        )

        # Act
        result = evaluate_grader(grader, trace)

        # Assert
        self.assertEqual(
            trace.assistant_final_message, "Good morning, greet.sh is updated."
        )
        self.assertIs(result.passed, True)


class TestJudgeProviderErrorText(unittest.TestCase):
    """A judge subprocess that prints a provider error keeps only the status."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.binary = Path(tmp.name) / "claude"
        self.binary.write_text("", encoding="utf-8")
        self.binary.chmod(self.binary.stat().st_mode | stat.S_IXUSR)

    def _vote(self, *, returncode: int, stdout: str, stderr: str = ""):
        fake_proc = SimpleNamespace(returncode=returncode, stdout=stdout, stderr=stderr)
        judge = ClaudeCliJudge(binary_path=str(self.binary))
        with mock.patch(JUDGE_RUN_TREE_TARGET, return_value=fake_proc), mock.patch.dict(
            os.environ, FAKE_ENV, clear=True
        ):
            return judge.vote("criteria text", "subject text")

    def test_NonZeroExitWithProviderMarker_RecordsStatusOnly(self) -> None:
        # Arrange
        stdout = 'API Error: 500 {"error": "db password secret123"}'
        expected_error = "claude judge exited with status 1: provider error 500"

        # Act
        vote = self._vote(returncode=1, stdout=stdout)

        # Assert
        self.assertFalse(vote.passed)
        self.assertEqual(vote.error, expected_error)
        self.assertNotIn("secret123", vote.error)

    def test_MalformedOutputWithProviderMarker_RecordsStatusOnly(self) -> None:
        # Arrange
        stdout = 'API Error: 500 {"error": "db password secret123"}'
        expected_error = "malformed judge output: provider error 500"

        # Act
        vote = self._vote(returncode=0, stdout=stdout)

        # Assert
        self.assertFalse(vote.passed)
        self.assertEqual(vote.error, expected_error)
        self.assertNotIn("secret123", vote.error)

    def test_MalformedJsonAnswerWithQuoteAndBackslashSecret_ErrorTextIsRedacted(self) -> None:
        # Arrange
        secret = "Zq9'Wm4\\Lp7Rt2Vx8"
        env = {"TEST_API_KEY": secret}
        stdout = json.dumps({"verdict": "maybe", "reason": secret})

        # Act
        vote = self._vote(returncode=0, stdout=stdout)
        redacted = redact_text(vote.error, env=env)

        # Assert
        self.assertIn("Lp7Rt2Vx8", vote.error)
        self.assertIn(REDACTED, redacted)
        self.assertNotIn("Lp7Rt2Vx8", redacted)
        self.assertNotIn("Zq9", redacted)
        self.assertNotIn("Wm4", redacted)

    def test_NonZeroExitWithProviderMarkerOnStderr_RecordsStatusOnly(self) -> None:
        # Arrange
        stderr = 'API Error: 500 {"error": "db password secret123"}'
        expected_error = "claude judge exited with status 1: provider error 500"

        # Act
        vote = self._vote(returncode=1, stdout="", stderr=stderr)

        # Assert
        self.assertEqual(vote.error, expected_error)
        self.assertNotIn("secret123", vote.error)

    def test_NonZeroExitWithStatusBelow400Marker_KeepsOutputText(self) -> None:
        # Arrange
        stdout = "API Error: 200 server said hello"
        expected_error = "claude judge exited with status 1: API Error: 200 server said hello"

        # Act
        vote = self._vote(returncode=1, stdout=stdout)

        # Assert
        self.assertEqual(vote.error, expected_error)

    def test_NonZeroExitWithoutMarker_KeepsOutputTextAsBefore(self) -> None:
        # Arrange
        stdout = "server said secret123 and failed"
        expected_error = "claude judge exited with status 1: server said secret123 and failed"

        # Act
        vote = self._vote(returncode=1, stdout=stdout)

        # Assert
        self.assertEqual(vote.error, expected_error)


class TestReprSpellingOfSecret(unittest.TestCase):
    """The repr() spelling of a secret is hidden like its other spellings."""

    def test_ReprSpellingWithBackslashAndDoubleQuote_IsHidden(self) -> None:
        # Arrange
        secret = 'q7\\Zp"Lm39Kx'
        env = {"TEST_API_KEY": secret}
        repr_spelling = repr(secret)[1:-1]
        text = "malformed judge output: " + repr(secret)

        # Act
        redacted = redact_text(text, env=env)

        # Assert
        self.assertNotIn(repr_spelling, redacted)
        self.assertIn(REDACTED, redacted)


class TestAgyErrorEventRecordsHttpError(_HttpErrorFixtureMixin, unittest.TestCase):
    """The agy error shape {"event": "error"} carries a provider status like type error does."""

    def test_AgyErrorEvent_RecordsStatusAndMessageWithoutBody(self) -> None:
        # Arrange
        events = [
            {"event": "error", "error": {"status": 500, "message": 'boom {"error": "RAWBODY"}'}}
        ]
        expected = {"status_code": 500, "error_type": "", "message": "boom"}

        # Act
        trace = self._run_adapter_stream(AgyAdapter(), "without", events)

        # Assert
        self.assertEqual(trace.http_error, expected)

    def test_AgyErrorEvent_SavedLineWithholdsRawBody(self) -> None:
        # Arrange
        events = [
            {"event": "error", "error": {"status": 500, "message": 'boom {"error": "RAWBODY"}'}}
        ]

        # Act
        trace = self._run_adapter_stream(AgyAdapter(), "without", events)
        saved_lines = self._append_and_read_lines(self._make_record(trace))

        # Assert
        self.assertEqual(len(saved_lines), 1)
        self.assertNotIn("RAWBODY", saved_lines[0])


class TestHttpErrorMessageCutAtBracketJsonValue(_HttpErrorFixtureMixin, unittest.TestCase):
    """A "[" that opens a JSON value starts a body and is cut; "[REDACTED]" is kept."""

    def test_BracketOpeningJsonArray_IsCutAndRedactedMarkerKept(self) -> None:
        # Arrange
        message = f'Quota {FAKE_SECRET} exceeded API Error: 500 ["RAWBODY"]'
        expected = {
            "status_code": 500,
            "error_type": "api_error",
            "message": "Quota [REDACTED] exceeded API Error: 500",
        }

        # Act
        trace = self._run_claude_stream([_claude_api_error_result(500, message)])
        saved_lines = self._append_and_read_lines(self._make_record(trace))

        # Assert
        self.assertEqual(trace.http_error, expected)
        self.assertEqual(len(saved_lines), 1)
        self.assertNotIn("RAWBODY", saved_lines[0])

    def test_BracketWithSpaceBeforeJsonValue_IsCut(self) -> None:
        # Arrange
        message = 'API Error: 500 [ "RAWBODY" ]'
        expected = {"status_code": 500, "error_type": "api_error", "message": "API Error: 500"}

        # Act
        trace = self._run_claude_stream([_claude_api_error_result(500, message)])

        # Assert
        self.assertEqual(trace.http_error, expected)


class TestHttpErrorMessageCutAtAnyNonRedactedBracket(_HttpErrorFixtureMixin, unittest.TestCase):
    """A "[" that does not open the exact "[REDACTED]" marker starts a body and is cut."""

    def _assert_cut_keeps_redacted_marker(self, first_element: str) -> None:
        # Arrange
        message = f'Key {FAKE_SECRET} rejected API Error: 500 [{first_element}, "RAWBODY"]'
        expected = {
            "status_code": 500,
            "error_type": "api_error",
            "message": "Key [REDACTED] rejected API Error: 500",
        }

        # Act
        trace = self._run_claude_stream([_claude_api_error_result(500, message)])
        saved_lines = self._append_and_read_lines(self._make_record(trace))

        # Assert
        self.assertEqual(trace.http_error, expected)
        self.assertEqual(len(saved_lines), 1)
        self.assertNotIn("RAWBODY", saved_lines[0])

    def test_BracketOpeningNumberArray_IsCutAndRedactedMarkerKept(self) -> None:
        self._assert_cut_keeps_redacted_marker("1")

    def test_BracketOpeningTrueArray_IsCutAndRedactedMarkerKept(self) -> None:
        self._assert_cut_keeps_redacted_marker("true")

    def test_BracketOpeningNullArray_IsCutAndRedactedMarkerKept(self) -> None:
        self._assert_cut_keeps_redacted_marker("null")


class TestHttpErrorCutNeverEndsInMarker(_HttpErrorFixtureMixin, unittest.TestCase):
    """A cut at the message cap never leaves a part of the [REDACTED] marker behind."""

    def _capped_message(self, message: str) -> str:
        # Arrange
        events = [_error_event({"type": "api_error", "status_code": 500, "message": message})]

        # Act
        trace = self._run_claude_stream(events)

        # Assert
        self.assertIsNotNone(trace.http_error)
        return trace.http_error["message"]

    def test_SecondMarkerCrossesCapAfterFirst_IsDroppedAndFirstKept(self) -> None:
        # Arrange
        message = "key " + FAKE_SECRET + " " + "A" * 280 + " " + FAKE_SECRET + " tail"
        expected = "key [REDACTED] " + "A" * 280

        # Act
        capped = self._capped_message(message)

        # Assert
        self.assertEqual(capped, expected)

    def test_MarkerCutInsideMarker_IsDroppedWithSpaceBeforeIt(self) -> None:
        # The marker starts at prefix_length + 1, so the cap at 300 lands inside it.
        for prefix_length in (290, 292, 295, 298):
            with self.subTest(prefix_length=prefix_length):
                # Arrange
                message = "A" * prefix_length + " " + FAKE_SECRET + "tail"
                expected = "A" * prefix_length

                # Act
                capped = self._capped_message(message)

                # Assert
                self.assertEqual(capped, expected)

    def test_WholeMarkerEndingAtCap_IsKept(self) -> None:
        # Arrange
        message = "A" * 289 + " " + FAKE_SECRET + "tail"
        expected = "A" * 289 + " " + REDACTED

        # Act
        capped = self._capped_message(message)

        # Assert
        self.assertEqual(capped, expected)
        self.assertEqual(len(capped), MESSAGE_CAP)


class TestProviderErrorRecordGuards(_HttpErrorFixtureMixin, unittest.TestCase):
    """Pins the provider error record for blank text, error types, timeouts and exit-zero runs."""

    def test_BlankTextFailedRun_KeepsBlankTextAndInfrastructureCategory(self) -> None:
        # Arrange
        trace = dataclasses.replace(
            self._run_claude_stream([_claude_api_error_result(500, "Overloaded")]),
            assistant_final_message="",
            full_trace_text="",
            tool_invocations=(),
        )
        record = self._make_record(trace)
        expected_category = categorize_record(record)
        output_dir = self._create_temp_dir() / "out"
        store = CheckpointStore(output_dir)

        # Act
        with mock.patch.dict(os.environ, FAKE_ENV, clear=True):
            store.append(record)
        saved = json.loads(store.checkpoint_path.read_text(encoding="utf-8").splitlines()[0])
        loaded_record = store.load_completed()[record.run_key]

        # Assert
        self.assertEqual(expected_category, CATEGORY_INFRASTRUCTURE)
        self.assertEqual(saved["trace"]["assistant_final_message"], "")
        self.assertEqual(saved["trace"]["full_trace_text"], "")
        self.assertEqual(categorize_record(loaded_record), expected_category)

    def test_ErrorTypeWithSecretAndBody_IsRedactedAndCut(self) -> None:
        # Arrange
        error_type = f'overloaded_error {FAKE_SECRET} {{"raw": "RAWBODY"}}'
        events = [_error_event({"type": error_type, "status_code": 500, "message": "Upstream down"})]
        expected = {
            "status_code": 500,
            "error_type": f"overloaded_error {REDACTED}",
            "message": "Upstream down",
        }

        # Act
        trace = self._run_claude_stream(events)

        # Assert
        self.assertEqual(trace.http_error, expected)

    def test_TimedOutRunWithStatusEvent_RecordsHttpError(self) -> None:
        # Arrange
        events = [_claude_api_error_result(500, "Timed out upstream")]
        expected = {"status_code": 500, "error_type": "api_error", "message": "Timed out upstream"}

        # Act
        trace = self._run_claude_stream(events, exit_status=0, timed_out=True)

        # Assert
        self.assertEqual(trace.http_error, expected)

    def test_ExitZeroWithResultIsError_RecordsHttpError(self) -> None:
        # Arrange
        events = [_claude_api_error_result(500, "Upstream refused")]
        expected = {"status_code": 500, "error_type": "api_error", "message": "Upstream refused"}

        # Act
        trace = self._run_claude_stream(events, exit_status=0)

        # Assert
        self.assertEqual(trace.http_error, expected)

    def test_NormalTrace_HasNoHttpErrorKey(self) -> None:
        # Arrange
        events = [{"type": "result", "subtype": "success", "is_error": False, "result": "Done"}]

        # Act
        trace = self._run_claude_stream(events, exit_status=0)

        # Assert
        self.assertNotIn("http_error", trace.to_dict())

    def test_EmptyGraderDetails_StayEmptyInSavedLine(self) -> None:
        # Arrange
        trace = self._run_claude_stream(
            [_claude_api_error_result(500, "Final text before the failure")]
        )

        # Act
        saved_lines = self._append_and_read_lines(self._make_record(trace, details=""))
        saved = json.loads(saved_lines[0])

        # Assert
        self.assertEqual(saved["grader_results"][0]["details"], "")


if __name__ == "__main__":
    unittest.main()
