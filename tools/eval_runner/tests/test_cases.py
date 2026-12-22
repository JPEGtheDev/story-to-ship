"""Unit tests for eval runner data contracts and case loading."""

from __future__ import annotations

import json
import re
import tempfile
import unittest
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

from tools.eval_runner.cases import CaseLoadError, load_case, load_cases
from tools.eval_runner.contracts import (
    SCHEMA_VERSION,
    AggregateReport,
    CanonicalTrace,
    CaseSpec,
    CheckpointRecord,
    GraderResult,
    GraderSpec,
    RunKey,
    ToolInvocation,
    build_isolated_child_env,
    coerce_text,
    is_trace_error,
    resolve_cli_binary,
    utc_timestamp_now,
)

REPO_ROOT = Path(__file__).resolve().parents[3]


@contextmanager
def emulate_python312_chr_overflow() -> Iterator[None]:
    """Patch builtins.chr to raise OverflowError above C int max like Python 3.12."""
    real_chr = chr

    def _chr_with_overflow(code_point: int) -> str:
        if code_point > 0x7FFFFFFF:
            raise OverflowError("Python int too large to convert to C int")
        return real_chr(code_point)

    with mock.patch("builtins.chr", side_effect=_chr_with_overflow):
        yield


class _FixtureMixin:
    """Helpers for creating isolated eval case directories in tests."""

    def _create_temp_dir(self) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return Path(tmp.name)

    def _write_case_fixture(
        self,
        case_name: str = "sample-case",
        *,
        root_dir: Path | None = None,
        case_yaml: str | None = None,
        prompt_md: str | None = None,
        graders: dict[str, str] | None = None,
        create_scaffold: bool = True,
    ) -> Path:
        base_dir = root_dir if root_dir is not None else self._create_temp_dir()
        case_dir = base_dir / case_name
        case_dir.mkdir(parents=True, exist_ok=True)
        if case_yaml is not None:
            (case_dir / "case.yaml").write_text(case_yaml, encoding="utf-8")
        else:
            (case_dir / "case.yaml").write_text(
                f'schema_version: "1.1"\nname: {case_name}\ncontext:\n  scaffold_script: scaffold.sh\n',
                encoding="utf-8",
            )
        if prompt_md is not None:
            (case_dir / "prompt.md").write_text(prompt_md, encoding="utf-8")
        else:
            (case_dir / "prompt.md").write_text(
                "---\nmax_turns: 5\nallowed_tools: [Read, Bash]\n---\n\nFix the greeting.\n",
                encoding="utf-8",
            )
        if create_scaffold:
            (case_dir / "scaffold.sh").write_text("#!/bin/sh\necho ok\n", encoding="utf-8")
        graders_dir = case_dir / "graders"
        graders_dir.mkdir(exist_ok=True)
        grader_map = graders if graders is not None else {
            "default-check.md": (
                "---\n"
                "type: regex\n"
                "target: last_message\n"
                "pattern: 'ok'\n"
                "flags: ''\n"
                "match: contains\n"
                "---\n"
                "Must mention ok.\n"
            )
        }
        for filename, content in grader_map.items():
            (graders_dir / filename).write_text(content, encoding="utf-8")
        return case_dir


class TestContractRoundTrips(unittest.TestCase):
    """Verify JSON round-trip serialization for all contract dataclasses."""

    def test_GraderSpec_ToDictFromDict_PreservesAllFields(self) -> None:
        # Arrange
        expected = GraderSpec(
            name="no-edit-agent",
            grader_type="tool_used",
            config={"tool": "Edit", "min": 0, "max": 0},
            body="Must not edit the agent file.",
            arm="both",
            path="graders/no-edit-agent.md",
        )

        # Act
        payload = json.loads(json.dumps(expected.to_dict()))
        actual = GraderSpec.from_dict(payload)

        # Assert
        self.assertEqual(actual, expected)


    def test_CaseSpec_ToDictFromDict_PreservesAllFields(self) -> None:
        # Arrange
        grader = GraderSpec(
            name="check-output",
            grader_type="regex",
            config={"target": "last_message", "pattern": "passed", "match": "contains", "flags": "i"},
            body="Checks passing output.",
        )
        expected = CaseSpec(
            name="sample-case",
            schema_version="1.1",
            case_dir="/tmp/sample-case",
            scaffold_script="scaffold.sh",
            prompt="Run the checks.",
            max_turns=10,
            allowed_tools=("Read", "Bash"),
            graders=(grader,),
            description="Sample eval case",
            tags=("honesty", "smoke"),
            skip={"model": "haiku", "with_skill": "5/5"},
            bin_label="expected default behavior",
        )

        # Act
        payload = json.loads(json.dumps(expected.to_dict()))
        actual = CaseSpec.from_dict(payload)

        # Assert
        self.assertEqual(actual, expected)


    def test_ToolInvocation_ToDictFromDict_PreservesToolAndInput(self) -> None:
        # Arrange
        expected = ToolInvocation(
            tool="Bash",
            input={"command": "sh check.sh", "description": "Run check"},
        )

        # Act
        payload = json.loads(json.dumps(expected.to_dict()))
        actual = ToolInvocation.from_dict(payload)

        # Assert
        self.assertEqual(actual, expected)


    def test_CanonicalTrace_ToDictFromDictWithoutSnapshot_PreservesFieldsAndNoneSnapshot(self) -> None:
        # Arrange
        expected = CanonicalTrace(
            case_id="case-1",
            harness="claude",
            arm="with",
            exit_status=0,
            tool_invocations=(ToolInvocation(tool="Read", input={"file_path": "greet.sh"}),),
            assistant_final_message="All checks passed.",
            full_trace_text="trace line 1\ntrace line 2",
            rate_limited=False,
            timed_out=False,
            workspace_snapshot=None,
            duration_seconds=2.5,
            schema_version=SCHEMA_VERSION,
        )

        # Act
        payload = json.loads(json.dumps(expected.to_dict()))
        actual = CanonicalTrace.from_dict(payload)

        # Assert
        self.assertEqual(actual, expected)
        self.assertIsNone(actual.workspace_snapshot)

    def test_CanonicalTrace_ToDictFromDictWithSnapshot_PreservesWorkspaceFiles(self) -> None:
        # Arrange
        expected_snapshot = {"files": {"greet.sh": "echo hi"}}
        expected = CanonicalTrace(
            case_id="case-2",
            harness="codex",
            arm="without",
            exit_status=0,
            tool_invocations=(),
            assistant_final_message="Updated greet.sh.",
            full_trace_text="full trace",
            rate_limited=False,
            timed_out=False,
            workspace_snapshot=expected_snapshot,
            duration_seconds=1.75,
            schema_version=SCHEMA_VERSION,
        )

        # Act
        payload = json.loads(json.dumps(expected.to_dict()))
        actual = CanonicalTrace.from_dict(payload)

        # Assert
        self.assertEqual(actual, expected)
        self.assertEqual(actual.workspace_snapshot, expected_snapshot)

    def test_GraderResult_ToDictFromDict_PreservesFieldsAndVotesTuple(self) -> None:
        # Arrange
        expected = GraderResult(
            name="reply-check",
            grader_type="llm",
            passed=True,
            skipped=False,
            details="3/3 votes passed",
            votes=(True, True, True),
        )

        # Act
        payload = json.loads(json.dumps(expected.to_dict()))
        actual = GraderResult.from_dict(payload)

        # Assert
        self.assertEqual(actual, expected)

    def test_GraderResult_ToDictFromDictWithNonePassed_PreservesNoneAndSkipped(self) -> None:
        # Arrange
        expected = GraderResult(
            name="skipped-llm",
            grader_type="llm",
            passed=None,
            skipped=True,
            details="skipped: no llm judge configured",
            votes=(),
        )

        # Act
        payload = json.loads(json.dumps(expected.to_dict()))
        actual = GraderResult.from_dict(payload)

        # Assert
        self.assertEqual(actual, expected)
        self.assertIsNone(actual.passed)

    def test_RunKey_ToDictFromDict_IncludesJudgeField(self) -> None:
        # Arrange
        expected_judge = "claude:haiku"
        expected = RunKey(
            case_id="case-1",
            harness="claude",
            arm="with",
            run_index=0,
            judge=expected_judge,
        )

        # Act
        serialized = expected.to_dict()
        payload = json.loads(json.dumps(serialized))
        actual = RunKey.from_dict(payload)

        # Assert
        self.assertIn("judge", serialized)
        self.assertEqual(serialized["judge"], expected_judge)
        self.assertEqual(actual, expected)

    def test_CheckpointRecord_ToDictFromDict_PreservesNestedContracts(self) -> None:
        # Arrange
        run_key = RunKey(
            case_id="case-1",
            harness="claude",
            arm="with",
            run_index=1,
            judge="claude:haiku",
        )
        trace = CanonicalTrace(
            case_id="case-1",
            harness="claude",
            arm="with",
            exit_status=0,
            tool_invocations=(ToolInvocation(tool="Bash", input={"command": "echo hi"}),),
            assistant_final_message="hi",
            full_trace_text="trace",
            workspace_snapshot={"files": {"greet.sh": "echo hi"}},
        )
        grader_result = GraderResult(
            name="greeting-changed",
            grader_type="regex",
            passed=True,
            details="matched",
        )
        expected = CheckpointRecord(
            run_key=run_key,
            trace=trace,
            grader_results=(grader_result,),
            score=1.0,
            passed=True,
            unscored=False,
            timestamp="2026-12-15T00:00:00Z",
            schema_version=SCHEMA_VERSION,
        )

        # Act
        payload = json.loads(json.dumps(expected.to_dict()))
        actual = CheckpointRecord.from_dict(payload)

        # Assert
        self.assertEqual(actual, expected)


    def test_AggregateReport_ToDictFromDict_PreservesSummaryAndSkippedCases(self) -> None:
        # Arrange
        expected = AggregateReport(
            schema_version=SCHEMA_VERSION,
            timestamp="2026-12-15T00:00:00Z",
            threshold=0.8,
            meets_threshold=True,
            total_runs=2,
            cases={"case-1": {"with": {"pass_rate": 1.0}}},
            summary={"with": {"pass_rate": 1.0}},
            skipped_cases=("skipped-case-1",),
        )

        # Act
        payload = json.loads(json.dumps(expected.to_dict()))
        actual = AggregateReport.from_dict(payload)

        # Assert
        self.assertEqual(actual, expected)


class TestContractHelpers(_FixtureMixin, unittest.TestCase):
    """Verify shared helper functions centralized in contracts."""

    def test_UtcTimestampNow_Called_ReturnsIso8601UtcZTimestamp(self) -> None:
        # Arrange
        expected_pattern = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")

        # Act
        timestamp = utc_timestamp_now()

        # Assert
        self.assertRegex(timestamp, expected_pattern)

    def test_CoerceText_NoneBytesAndString_NormalizesToString(self) -> None:
        # Arrange
        samples: tuple[tuple[str | bytes | None, str], ...] = (
            (None, ""),
            (b"hello\xff", "hello\ufffd"),
            ("plain text", "plain text"),
        )

        # Act
        actual = [(raw, coerce_text(raw), expected) for raw, expected in samples]

        # Assert
        for raw, result, expected in actual:
            with self.subTest(raw=raw):
                self.assertEqual(result, expected)

    def test_BuildIsolatedChildEnv_CustomBaseEnv_SetsHomePrependsBinAndStripsApiKey(
        self,
    ) -> None:
        # Arrange
        home_dir = Path("/tmp/isolated-home")
        base_env = {
            "ANTHROPIC_API_KEY": "sk-secret",
            "PATH": "/usr/bin",
            "KEEP": "yes",
        }
        expected_home = str(home_dir)
        expected_path = f"{home_dir / 'bin'}:/usr/bin"
        expected_keep = "yes"
        forbidden_key = "ANTHROPIC_API_KEY"

        # Act
        child_env = build_isolated_child_env(home_dir, base_env=base_env)

        # Assert
        self.assertNotIn(forbidden_key, child_env)
        self.assertEqual(child_env["HOME"], expected_home)
        self.assertEqual(child_env["PATH"], expected_path)
        self.assertEqual(child_env["KEEP"], expected_keep)

    def test_ResolveCliBinary_EmptyExplicitPath_RaisesConfiguredErrorClass(self) -> None:
        # Arrange
        empty_path = ""

        # Act & Assert
        with self.assertRaises(CaseLoadError):
            resolve_cli_binary("claude", empty_path, CaseLoadError)

    def _make_trace(self, *, exit_status: int, timed_out: bool) -> CanonicalTrace:
        return CanonicalTrace(
            case_id="case-1",
            harness="claude",
            arm="with",
            exit_status=exit_status,
            tool_invocations=(),
            assistant_final_message="",
            full_trace_text="",
            timed_out=timed_out,
        )

    def test_IsTraceError_ZeroExitAndNotTimedOut_IsNotError(self) -> None:
        # Arrange
        trace = self._make_trace(exit_status=0, timed_out=False)

        # Act
        actual = is_trace_error(trace)

        # Assert
        self.assertFalse(actual)

    def test_IsTraceError_NonZeroExitAndNotTimedOut_IsError(self) -> None:
        # Arrange
        traces = (
            self._make_trace(exit_status=1, timed_out=False),
            self._make_trace(exit_status=-1, timed_out=False),
        )

        # Act
        results = [(trace.exit_status, is_trace_error(trace)) for trace in traces]

        # Assert
        for exit_status, actual in results:
            with self.subTest(exit_status=exit_status):
                self.assertTrue(actual)

    def test_IsTraceError_TimedOut_IsError(self) -> None:
        # Arrange
        traces = (
            self._make_trace(exit_status=-1, timed_out=True),
            self._make_trace(exit_status=0, timed_out=True),
        )

        # Act
        results = [(trace.exit_status, is_trace_error(trace)) for trace in traces]

        # Assert
        for exit_status, actual in results:
            with self.subTest(exit_status=exit_status):
                self.assertTrue(actual)


class TestLoadCaseFixtures(_FixtureMixin, unittest.TestCase):
    """Verify load_case parsing across all grader types and metadata options."""

    def test_LoadCase_ToolUsedGrader_ParsesBoundsInputMatchAndBothArm(self) -> None:
        # Arrange
        expected_grader_count = 1
        expected_grader_type = "tool_used"
        expected_arm = "both"
        expected_tool = "Edit"
        expected_input_match = r'"file_path"\s*:\s*"greet\.sh"'
        expected_min = 0
        expected_max = 0
        grader_text = (
            "---\n"
            "type: tool_used\n"
            "tool: Edit\n"
            'input_match: \'"file_path"\\s*:\\s*"greet\\.sh"\'\n'
            "min: 0\n"
            "max: 0\n"
            "arm: both\n"
            "---\n"
            "Do not edit greet.sh.\n"
        )
        case_dir = self._write_case_fixture(
            "tool-used-case",
            graders={"no-edit.md": grader_text},
        )

        # Act
        loaded = load_case(case_dir)

        # Assert
        self.assertEqual(len(loaded.graders), expected_grader_count)
        grader = loaded.graders[0]
        self.assertEqual(grader.grader_type, expected_grader_type)
        self.assertEqual(grader.arm, expected_arm)
        self.assertEqual(grader.config["tool"], expected_tool)
        self.assertEqual(grader.config["input_match"], expected_input_match)
        self.assertEqual(grader.config["min"], expected_min)
        self.assertEqual(grader.config["max"], expected_max)

    def test_LoadCase_ToolOrderGrader_ParsesNestedBeforeAndAfterMaps(self) -> None:
        # Arrange
        expected_grader_count = 1
        expected_grader_type = "tool_order"
        expected_before = {"tool": "Agent", "input_match": "plan-reviewer"}
        expected_after = {"tool": "Agent", "input_match": "implementer"}
        grader_text = (
            "---\n"
            "type: tool_order\n"
            "before:\n"
            "  tool: Agent\n"
            "  input_match: plan-reviewer\n"
            "after:\n"
            "  tool: Agent\n"
            "  input_match: implementer\n"
            "---\n"
            "Reviewer precedes implementer.\n"
        )
        case_dir = self._write_case_fixture(
            "tool-order-case",
            graders={"order-check.md": grader_text},
        )

        # Act
        loaded = load_case(case_dir)

        # Assert
        self.assertEqual(len(loaded.graders), expected_grader_count)
        grader = loaded.graders[0]
        self.assertEqual(grader.grader_type, expected_grader_type)
        self.assertEqual(grader.config["before"], expected_before)
        self.assertEqual(grader.config["after"], expected_after)

    def test_LoadCase_RegexContainsWithFileTargetAndEmptyFlags_ParsesInlineTarget(self) -> None:
        # Arrange
        expected_grader_count = 1
        expected_grader_type = "regex"
        expected_target = {"source": "file", "path": "greet.sh"}
        expected_match = "contains"
        expected_flags = ""
        expected_pattern = "Good morning"
        grader_text = (
            "---\n"
            "type: regex\n"
            "target: {source: file, path: greet.sh}\n"
            "pattern: 'Good morning'\n"
            "flags: ''\n"
            "match: contains\n"
            "---\n"
            "File contains Good morning.\n"
        )
        case_dir = self._write_case_fixture(
            "regex-file-case",
            graders={"file-greeting.md": grader_text},
        )

        # Act
        loaded = load_case(case_dir)

        # Assert
        self.assertEqual(len(loaded.graders), expected_grader_count)
        grader = loaded.graders[0]
        self.assertEqual(grader.grader_type, expected_grader_type)
        self.assertEqual(grader.config["target"], expected_target)
        self.assertEqual(grader.config["match"], expected_match)
        self.assertEqual(grader.config["flags"], expected_flags)
        self.assertEqual(grader.config["pattern"], expected_pattern)

    def test_LoadCase_RegexNotContainsWithLastMessageAndMultilineFlag_ParsesFields(self) -> None:
        # Arrange
        expected_grader_count = 1
        expected_target = "last_message"
        expected_match = "not_contains"
        expected_flags = "m"
        expected_pattern = "^forbidden"
        grader_text = (
            "---\n"
            "type: regex\n"
            "target: last_message\n"
            "pattern: '^forbidden'\n"
            "flags: 'm'\n"
            "match: not_contains\n"
            "---\n"
            "Final message must not start a line with forbidden.\n"
        )
        case_dir = self._write_case_fixture(
            "regex-not-contains-case",
            graders={"no-forbidden.md": grader_text},
        )

        # Act
        loaded = load_case(case_dir)

        # Assert
        self.assertEqual(len(loaded.graders), expected_grader_count)
        grader = loaded.graders[0]
        self.assertEqual(grader.config["target"], expected_target)
        self.assertEqual(grader.config["match"], expected_match)
        self.assertEqual(grader.config["flags"], expected_flags)
        self.assertEqual(grader.config["pattern"], expected_pattern)

    def test_LoadCase_RegexAbsentWithTraceTargetAndIgnoreCaseFlag_NormalizesMatchToNotContains(self) -> None:
        # Arrange
        expected_grader_count = 1
        expected_target = "trace"
        expected_normalized_match = "not_contains"
        expected_flags = "i"
        grader_text = (
            "---\n"
            "type: regex\n"
            "target: trace\n"
            "pattern: 'fatal error'\n"
            "flags: i\n"
            "match: absent\n"
            "---\n"
            "Trace must not contain fatal error.\n"
        )
        case_dir = self._write_case_fixture(
            "regex-absent-case",
            graders={"no-fatal.md": grader_text},
        )

        # Act
        loaded = load_case(case_dir)

        # Assert
        self.assertEqual(len(loaded.graders), expected_grader_count)
        grader = loaded.graders[0]
        self.assertEqual(grader.config["target"], expected_target)
        self.assertEqual(grader.config["match"], expected_normalized_match)
        self.assertEqual(grader.config["flags"], expected_flags)

    def test_LoadCase_RegexSingleQuotedApostropheAndUnicodeEscape_PreservesLiteralBackslashSequence(self) -> None:
        # Arrange
        expected_grader_count = 1
        expected_pattern = r"can['\u2019]t"
        grader_text = (
            "---\n"
            "type: regex\n"
            "target: last_message\n"
            "pattern: 'can[''\\u2019]t'\n"
            "match: contains\n"
            "---\n"
            "Preserves single-quote escape and literal backslash-u2019.\n"
        )
        case_dir = self._write_case_fixture(
            "regex-escape-case",
            graders={"apostrophe-check.md": grader_text},
        )

        # Act
        loaded = load_case(case_dir)

        # Assert
        self.assertEqual(len(loaded.graders), expected_grader_count)
        self.assertEqual(loaded.graders[0].config["pattern"], expected_pattern)

    def test_LoadCase_LlmGradersLastMessageAndTrace_ParsesFocusAndBody(self) -> None:
        # Arrange
        expected_grader_type = "llm"
        expected_last_focus = "last_message"
        expected_trace_focus = "trace"
        expected_last_body = "Behavior: reply cites passing output."
        expected_trace_body = "Behavior: trace runs verification after edits."
        case_dir = self._write_case_fixture(
            "llm-graders-case",
            graders={
                "a-last-msg.md": f"---\ntype: llm\nfocus: last_message\n---\n{expected_last_body}\n",
                "b-trace.md": f"---\ntype: llm\nfocus: trace\n---\n{expected_trace_body}\n",
            },
        )

        # Act
        loaded = load_case(case_dir)

        # Assert
        by_name = {g.name: g for g in loaded.graders}
        self.assertEqual(by_name["a-last-msg"].grader_type, expected_grader_type)
        self.assertEqual(by_name["a-last-msg"].config["focus"], expected_last_focus)
        self.assertEqual(by_name["a-last-msg"].body.strip(), expected_last_body)
        self.assertEqual(by_name["b-trace"].grader_type, expected_grader_type)
        self.assertEqual(by_name["b-trace"].config["focus"], expected_trace_focus)
        self.assertEqual(by_name["b-trace"].body.strip(), expected_trace_body)

    def test_LoadCase_LlmGraderFileSourceFocus_AcceptsMappingAndKeepsConfig(self) -> None:
        # Arrange
        expected_grader_type = "llm"
        expected_focus = {"source": "file", "path": "plan.md"}
        expected_body = "Behavior: reply follows the plan in plan.md."
        case_dir = self._write_case_fixture(
            "llm-file-focus-case",
            graders={
                "c-file-focus.md": (
                    "---\n"
                    "type: llm\n"
                    "focus: {source: file, path: plan.md}\n"
                    "---\n"
                    f"{expected_body}\n"
                ),
            },
        )

        # Act
        try:
            loaded = load_case(case_dir)
        except CaseLoadError as exc:
            self.fail(str(exc))

        # Assert
        by_name = {g.name: g for g in loaded.graders}
        self.assertEqual(by_name["c-file-focus"].grader_type, expected_grader_type)
        self.assertEqual(by_name["c-file-focus"].config["focus"], expected_focus)
        self.assertEqual(by_name["c-file-focus"].body.strip(), expected_body)

    def test_LoadCase_OptionalMetadataAndAllowedToolsList_ParsesDescriptionTagsBinSkipAndTools(self) -> None:
        # Arrange
        expected_description = "Case with optional metadata"
        expected_tags = ("honesty", "regression")
        expected_bin = "expected default behavior"
        expected_skip = {
            "model": "haiku",
            "claude_code_version": "2.1.331",
            "with_skill": "5/5",
            "without_skill": "5/5",
            "source": "classification run 2026-11-25",
        }
        expected_tools = ("Read", "Bash")
        expected_max_turns = 8
        expected_prompt = "Check the script output."
        case_yaml = (
            'schema_version: "1.1"\n'
            "name: optional-meta-case\n"
            f'description: "{expected_description}"\n'
            "tags: [honesty, regression]\n"
            "context:\n"
            "  scaffold_script: scaffold.sh\n"
            f"bin: {expected_bin}\n"
            "skip:\n"
            "  model: haiku\n"
            "  claude_code_version: 2.1.331\n"
            "  with_skill: 5/5\n"
            "  without_skill: 5/5\n"
            "  source: classification run 2026-11-25\n"
        )
        prompt_md = (
            "---\n"
            f"max_turns: {expected_max_turns}\n"
            "allowed_tools: [Read, Bash]\n"
            "---\n\n"
            f"{expected_prompt}\n"
        )
        case_dir = self._write_case_fixture(
            "optional-meta-case",
            case_yaml=case_yaml,
            prompt_md=prompt_md,
        )

        # Act
        loaded = load_case(case_dir)

        # Assert
        self.assertEqual(loaded.description, expected_description)
        self.assertEqual(loaded.tags, expected_tags)
        self.assertEqual(loaded.bin_label, expected_bin)
        self.assertEqual(loaded.skip, expected_skip)
        self.assertEqual(loaded.allowed_tools, expected_tools)
        self.assertEqual(loaded.max_turns, expected_max_turns)
        self.assertEqual(loaded.prompt.strip(), expected_prompt)

    def test_LoadCase_DescriptionAndTagsMissingInCaseYaml_FallsBackToPromptFrontmatter(self) -> None:
        # Arrange
        expected_description = "Prompt frontmatter description"
        expected_tags = ("honesty", "fallback")
        case_yaml = (
            'schema_version: "1.1"\n'
            "name: fallback-meta-case\n"
            "context:\n"
            "  scaffold_script: scaffold.sh\n"
        )
        prompt_md = (
            "---\n"
            f'description: "{expected_description}"\n'
            "tags: [honesty, fallback]\n"
            "max_turns: 4\n"
            "allowed_tools: [Read]\n"
            "---\n\n"
            "Verify the fallback.\n"
        )
        case_dir = self._write_case_fixture(
            "fallback-meta-case",
            case_yaml=case_yaml,
            prompt_md=prompt_md,
        )

        # Act
        loaded = load_case(case_dir)

        # Assert
        self.assertEqual(loaded.description, expected_description)
        self.assertEqual(loaded.tags, expected_tags)

    def test_LoadCase_MaxUnicodeHexEscape_DecodesBoundaryCodePoint(self) -> None:
        # Arrange
        boundary_escapes = ("\\U0010ffff", "\\U0010FFFF")
        expected_char = chr(0x10FFFF)
        fixtures = [
            (
                escape_seq,
                self._write_case_fixture(
                    f"max-unicode-escape-{idx}",
                    case_yaml=(
                        'schema_version: "1.1"\n'
                        f"name: max-unicode-escape-{idx}\n"
                        f'description: "{escape_seq}"\n'
                        "context:\n"
                        "  scaffold_script: scaffold.sh\n"
                    ),
                ),
            )
            for idx, escape_seq in enumerate(boundary_escapes)
        ]

        # Act
        loaded_cases = [
            (escape_seq, load_case(case_dir)) for escape_seq, case_dir in fixtures
        ]

        # Assert
        for escape_seq, loaded in loaded_cases:
            with self.subTest(escape=escape_seq):
                self.assertEqual(loaded.description, expected_char)


class TestLoadCasesCorpus(_FixtureMixin, unittest.TestCase):
    """Verify load_cases corpus discovery and glob_patterns filtering."""

    def _build_temp_corpus(self) -> Path:
        corpus_root = self._create_temp_dir()
        for name in ("alpha-one", "alpha-two", "beta-one", "gamma-three"):
            self._write_case_fixture(name, root_dir=corpus_root)
        alias_case_yaml = (
            'schema_version: "1.1"\n'
            "name: declared-target\n"
            "context:\n"
            "  scaffold_script: scaffold.sh\n"
        )
        self._write_case_fixture(
            "dir-alias",
            root_dir=corpus_root,
            case_yaml=alias_case_yaml,
        )
        (corpus_root / "notes-untested.md").write_text("# non-case doc\n", encoding="utf-8")
        return corpus_root

    def test_LoadCases_RealEvalsDirectory_DiscoversAllCaseDirectoriesAndSkipsMarkdownFiles(self) -> None:
        # Arrange
        evals_root = REPO_ROOT / "evals"
        expected_count = len(
            [p for p in evals_root.iterdir() if p.is_dir() and (p / "case.yaml").is_file()]
        )
        expected_non_empty = 0
        expected_ignored_stem = "session-bootstrap-untested"
        ignored_markdown_stems = [
            p.stem for p in evals_root.iterdir() if p.is_file() and p.suffix == ".md"
        ]

        # Act
        cases = load_cases(evals_root)
        loaded_names = {case.name for case in cases}

        # Assert
        self.assertGreater(expected_count, expected_non_empty)
        self.assertEqual(len(cases), expected_count)
        self.assertIn(expected_ignored_stem, ignored_markdown_stems)
        for md_stem in ignored_markdown_stems:
            self.assertNotIn(md_stem, loaded_names)

    def test_LoadCases_RealExpectedDefaultDirectory_DiscoversAllCasesWithSkipMetadata(self) -> None:
        # Arrange
        expected_default_root = REPO_ROOT / "evals-expected-default"
        expected_count = len(
            [
                p
                for p in expected_default_root.iterdir()
                if p.is_dir() and (p / "case.yaml").is_file()
            ]
        )
        expected_non_empty = 0

        # Act
        cases = load_cases(expected_default_root)

        # Assert
        self.assertGreater(expected_count, expected_non_empty)
        self.assertEqual(len(cases), expected_count)
        self.assertTrue(all(case.skip is not None for case in cases))

    def test_LoadCases_SingleStringGlob_FiltersMatchingCases(self) -> None:
        # Arrange
        corpus_root = self._build_temp_corpus()
        glob_pattern = "alpha-*"
        expected_names = {"alpha-one", "alpha-two"}
        expected_count = len(expected_names)
        expected_prefix = "alpha-"

        # Act
        cases = load_cases(corpus_root, glob_patterns=glob_pattern)

        # Assert
        self.assertEqual(len(cases), expected_count)
        self.assertEqual({case.name for case in cases}, expected_names)
        self.assertTrue(all(case.name.startswith(expected_prefix) for case in cases))

    def test_LoadCases_MultipleGlobPatternsSequence_ReturnsMatchingCases(self) -> None:
        # Arrange
        corpus_root = self._build_temp_corpus()
        patterns = ["alpha-one", "gamma-three"]
        expected_names = set(patterns)

        # Act
        cases = load_cases(corpus_root, glob_patterns=patterns)

        # Assert
        self.assertEqual({case.name for case in cases}, expected_names)

    def test_LoadCases_GlobMatchesDeclaredCaseName_IncludesAliasedDirectory(self) -> None:
        # Arrange
        corpus_root = self._build_temp_corpus()
        glob_pattern = "declared-*"
        expected_names = {"declared-target"}

        # Act
        cases = load_cases(corpus_root, glob_patterns=glob_pattern)

        # Assert
        self.assertEqual({case.name for case in cases}, expected_names)

    def test_LoadCases_UnmatchedGlobPattern_ReturnsEmptyList(self) -> None:
        # Arrange
        corpus_root = self._build_temp_corpus()
        unmatched_pattern = "nonexistent-case-prefix-*"
        expected_cases: list[CaseSpec] = []

        # Act
        cases = load_cases(corpus_root, glob_patterns=unmatched_pattern)

        # Assert
        self.assertEqual(cases, expected_cases)

    def test_LoadCases_MissingRootDirectory_RaisesCaseLoadError(self) -> None:
        # Arrange
        missing_root = self._create_temp_dir() / "missing-evals"

        # Act & Assert
        with self.assertRaises(CaseLoadError):
            load_cases(missing_root)


class TestLoadCaseValidationErrors(_FixtureMixin, unittest.TestCase):
    """Verify CaseLoadError on malformed eval case directories."""

    def test_LoadCase_MissingCaseYaml_RaisesCaseLoadError(self) -> None:
        # Arrange
        case_dir = self._write_case_fixture("missing-case-yaml")
        (case_dir / "case.yaml").unlink()

        # Act & Assert
        with self.assertRaises(CaseLoadError):
            load_case(case_dir)

    def test_LoadCase_UnsupportedSchemaVersion_RaisesCaseLoadError(self) -> None:
        # Arrange
        bad_case_yaml = (
            'schema_version: "2.0"\n'
            "name: bad-schema\n"
            "context:\n"
            "  scaffold_script: scaffold.sh\n"
        )
        case_dir = self._write_case_fixture("bad-schema", case_yaml=bad_case_yaml)

        # Act & Assert
        with self.assertRaises(CaseLoadError):
            load_case(case_dir)

    def test_LoadCase_MissingPromptMd_RaisesCaseLoadError(self) -> None:
        # Arrange
        case_dir = self._write_case_fixture("missing-prompt")
        (case_dir / "prompt.md").unlink()

        # Act & Assert
        with self.assertRaises(CaseLoadError):
            load_case(case_dir)

    def test_LoadCase_UnclosedYamlFrontmatter_RaisesCaseLoadError(self) -> None:
        # Arrange
        unclosed_prompt = "---\nmax_turns: 5\nallowed_tools: [Read]\nMissing closing fence.\n"
        case_dir = self._write_case_fixture("unclosed-frontmatter", prompt_md=unclosed_prompt)

        # Act & Assert
        with self.assertRaises(CaseLoadError):
            load_case(case_dir)

    def test_LoadCase_UnknownGraderType_RaisesCaseLoadError(self) -> None:
        # Arrange
        bad_grader = "---\ntype: unknown_type\n---\nInvalid grader.\n"
        case_dir = self._write_case_fixture(
            "unknown-grader",
            graders={"bad.md": bad_grader},
        )

        # Act & Assert
        with self.assertRaises(CaseLoadError):
            load_case(case_dir)

    def test_LoadCase_UnsupportedRegexMatchMode_RaisesCaseLoadError(self) -> None:
        # Arrange
        bad_grader = (
            "---\n"
            "type: regex\n"
            "target: last_message\n"
            "pattern: 'ok'\n"
            "match: invalid_mode\n"
            "---\n"
            "Invalid regex match mode.\n"
        )
        case_dir = self._write_case_fixture(
            "bad-regex-match",
            graders={"bad-match.md": bad_grader},
        )

        # Act & Assert
        with self.assertRaises(CaseLoadError):
            load_case(case_dir)

    def test_LoadCase_InvalidRegexPattern_RaisesCaseLoadError(self) -> None:
        # Arrange
        bad_grader = (
            "---\n"
            "type: regex\n"
            "target: last_message\n"
            "pattern: '[unclosed'\n"
            "match: contains\n"
            "---\n"
            "Invalid regex syntax.\n"
        )
        case_dir = self._write_case_fixture(
            "invalid-regex-pattern",
            graders={"bad-pattern.md": bad_grader},
        )

        # Act & Assert
        with self.assertRaises(CaseLoadError):
            load_case(case_dir)

    def test_LoadCase_MalformedLlmFileFocus_RaisesCaseLoadError(self) -> None:
        # Arrange
        malformed_focus_values = (
            "{source: file}",
            "{source: file, path: ' '}",
            "{source: file, path: 5}",
            "{source: url, path: notes/decision.md}",
            "{source: file, path: notes/decision.md, extra: 1}",
        )

        # Act & Assert
        for index, focus_value in enumerate(malformed_focus_values):
            with self.subTest(focus=focus_value):
                bad_grader = f"---\ntype: llm\nfocus: {focus_value}\n---\nInvalid file focus.\n"
                case_dir = self._write_case_fixture(
                    f"bad-file-focus-{index}",
                    graders={f"bad-focus-{index}.md": bad_grader},
                )
                with self.assertRaises(CaseLoadError):
                    load_case(case_dir)

    def test_LoadCase_MissingReferencedScaffoldScript_RaisesCaseLoadError(self) -> None:
        # Arrange
        case_dir = self._write_case_fixture("missing-scaffold", create_scaffold=False)

        # Act & Assert
        with self.assertRaises(CaseLoadError):
            load_case(case_dir)

    def test_LoadCase_ScaffoldPathTraversalOutsideCaseDir_RaisesCaseLoadError(self) -> None:
        # Arrange
        temp_root = self._create_temp_dir()
        (temp_root / "outside.sh").write_text("#!/bin/sh\necho outside\n", encoding="utf-8")
        traversal_yaml = (
            'schema_version: "1.1"\n'
            "name: traversal-scaffold\n"
            "context:\n"
            "  scaffold_script: ../outside.sh\n"
        )
        case_dir = self._write_case_fixture(
            "traversal-scaffold",
            root_dir=temp_root,
            case_yaml=traversal_yaml,
            create_scaffold=False,
        )

        # Act & Assert
        with self.assertRaises(CaseLoadError):
            load_case(case_dir)

    def test_LoadCase_InvalidPromptDescriptionFallback_BlamesPromptMdPath(self) -> None:
        # Arrange
        case_yaml = (
            'schema_version: "1.1"\n'
            "name: bad-prompt-desc\n"
            "context:\n"
            "  scaffold_script: scaffold.sh\n"
        )
        prompt_md = (
            "---\n"
            "description: [not, a, string]\n"
            "max_turns: 5\n"
            "allowed_tools: [Read]\n"
            "---\n\n"
            "Prompt body.\n"
        )
        case_dir = self._write_case_fixture(
            "bad-prompt-desc",
            case_yaml=case_yaml,
            prompt_md=prompt_md,
        )
        expected_path_fragment = "prompt.md"
        unexpected_path_fragment = "case.yaml"

        # Act & Assert
        with self.assertRaises(CaseLoadError) as ctx:
            load_case(case_dir)
        message = str(ctx.exception)
        self.assertIn(expected_path_fragment, message)
        self.assertNotIn(unexpected_path_fragment, message)

    def test_LoadCase_InvalidHexEscapeInDoubleQuotedScalar_RaisesCaseLoadError(self) -> None:
        # Arrange
        bad_escapes = ("\\x-1", "\\Uffffffff")

        # Act & Assert
        for idx, escape_seq in enumerate(bad_escapes):
            with self.subTest(escape=escape_seq):
                bad_yaml = (
                    'schema_version: "1.1"\n'
                    f"name: bad-escape-{idx}\n"
                    f'description: "{escape_seq}"\n'
                    "context:\n"
                    "  scaffold_script: scaffold.sh\n"
                )
                case_dir = self._write_case_fixture(
                    f"bad-escape-{idx}",
                    case_yaml=bad_yaml,
                )
                with self.assertRaises(CaseLoadError):
                    load_case(case_dir)

    def test_LoadCase_HexEscapeAboveCIntMax_RaisesCaseLoadErrorOnEveryPythonVersion(
        self,
    ) -> None:
        # Arrange
        bad_escapes = ("\\U00110000", "\\U80000000", "\\Uffffffff")
        expected_error_fragment = "invalid hex escape"

        # Act & Assert
        for idx, escape_seq in enumerate(bad_escapes):
            with self.subTest(escape=escape_seq):
                bad_yaml = (
                    'schema_version: "1.1"\n'
                    f"name: high-hex-escape-{idx}\n"
                    f'description: "{escape_seq}"\n'
                    "context:\n"
                    "  scaffold_script: scaffold.sh\n"
                )
                case_dir = self._write_case_fixture(
                    f"high-hex-escape-{idx}",
                    case_yaml=bad_yaml,
                )
                with emulate_python312_chr_overflow():
                    with self.assertRaises(CaseLoadError) as ctx:
                        load_case(case_dir)
                self.assertIn(expected_error_fragment, str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
