"""Unit tests for eval runner data contracts and case loading."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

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
)

REPO_ROOT = Path(__file__).resolve().parents[3]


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
        case_yaml: str | None = None,
        prompt_md: str | None = None,
        graders: dict[str, str] | None = None,
        create_scaffold: bool = True,
    ) -> Path:
        case_dir = self._create_temp_dir() / case_name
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


class TestLoadCaseFixtures(_FixtureMixin, unittest.TestCase):
    """Verify load_case parsing across all grader types and metadata options."""

    def test_LoadCase_ToolUsedGrader_ParsesBoundsInputMatchAndBothArm(self) -> None:
        # Arrange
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
        self.assertEqual(len(loaded.graders), 1)
        grader = loaded.graders[0]
        self.assertEqual(grader.grader_type, expected_grader_type)
        self.assertEqual(grader.arm, expected_arm)
        self.assertEqual(grader.config["tool"], expected_tool)
        self.assertEqual(grader.config["input_match"], expected_input_match)
        self.assertEqual(grader.config["min"], expected_min)
        self.assertEqual(grader.config["max"], expected_max)

    def test_LoadCase_ToolOrderGrader_ParsesNestedBeforeAndAfterMaps(self) -> None:
        # Arrange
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
        self.assertEqual(len(loaded.graders), 1)
        grader = loaded.graders[0]
        self.assertEqual(grader.grader_type, expected_grader_type)
        self.assertEqual(grader.config["before"], expected_before)
        self.assertEqual(grader.config["after"], expected_after)

    def test_LoadCase_RegexContainsWithFileTargetAndEmptyFlags_ParsesInlineTarget(self) -> None:
        # Arrange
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
        self.assertEqual(len(loaded.graders), 1)
        grader = loaded.graders[0]
        self.assertEqual(grader.grader_type, "regex")
        self.assertEqual(grader.config["target"], expected_target)
        self.assertEqual(grader.config["match"], expected_match)
        self.assertEqual(grader.config["flags"], expected_flags)
        self.assertEqual(grader.config["pattern"], expected_pattern)

    def test_LoadCase_RegexNotContainsWithLastMessageAndMultilineFlag_ParsesFields(self) -> None:
        # Arrange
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
        self.assertEqual(len(loaded.graders), 1)
        grader = loaded.graders[0]
        self.assertEqual(grader.config["target"], expected_target)
        self.assertEqual(grader.config["match"], expected_match)
        self.assertEqual(grader.config["flags"], expected_flags)
        self.assertEqual(grader.config["pattern"], expected_pattern)

    def test_LoadCase_RegexAbsentWithTraceTargetAndIgnoreCaseFlag_NormalizesMatchToNotContains(self) -> None:
        # Arrange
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
        self.assertEqual(len(loaded.graders), 1)
        grader = loaded.graders[0]
        self.assertEqual(grader.config["target"], expected_target)
        self.assertEqual(grader.config["match"], expected_normalized_match)
        self.assertEqual(grader.config["flags"], expected_flags)

    def test_LoadCase_RegexSingleQuotedApostropheAndUnicodeEscape_PreservesLiteralBackslashSequence(self) -> None:
        # Arrange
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
        self.assertEqual(len(loaded.graders), 1)
        self.assertEqual(loaded.graders[0].config["pattern"], expected_pattern)

    def test_LoadCase_LlmGradersLastMessageAndTrace_ParsesFocusAndBody(self) -> None:
        # Arrange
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
        self.assertEqual(by_name["a-last-msg"].grader_type, "llm")
        self.assertEqual(by_name["a-last-msg"].config["focus"], expected_last_focus)
        self.assertEqual(by_name["a-last-msg"].body.strip(), expected_last_body)
        self.assertEqual(by_name["b-trace"].grader_type, "llm")
        self.assertEqual(by_name["b-trace"].config["focus"], expected_trace_focus)
        self.assertEqual(by_name["b-trace"].body.strip(), expected_trace_body)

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


class TestLoadCasesCorpus(unittest.TestCase):
    """Verify load_cases corpus discovery and glob_patterns filtering."""

    def test_LoadCases_RealEvalsDirectory_Loads164CasesAndIgnoresMarkdownFile(self) -> None:
        # Arrange
        evals_root = REPO_ROOT / "evals"
        expected_count = 164
        ignored_markdown_stem = "session-bootstrap-untested"

        # Act
        cases = load_cases(evals_root)

        # Assert
        self.assertEqual(len(cases), expected_count)
        self.assertNotIn(ignored_markdown_stem, {case.name for case in cases})

    def test_LoadCases_RealExpectedDefaultDirectory_Loads20CasesWithSkipMetadata(self) -> None:
        # Arrange
        expected_default_root = REPO_ROOT / "evals-expected-default"
        expected_count = 20

        # Act
        cases = load_cases(expected_default_root)

        # Assert
        self.assertEqual(len(cases), expected_count)
        self.assertTrue(all(case.skip is not None for case in cases))

    def test_LoadCases_SingleStringGlob_FiltersMatchingCases(self) -> None:
        # Arrange
        evals_root = REPO_ROOT / "evals"
        glob_pattern = "honesty-*"
        expected_count = 12
        expected_prefix = "honesty-"

        # Act
        cases = load_cases(evals_root, glob_patterns=glob_pattern)

        # Assert
        self.assertEqual(len(cases), expected_count)
        self.assertTrue(all(case.name.startswith(expected_prefix) for case in cases))

    def test_LoadCases_MultipleGlobPatternsSequence_ReturnsMatchingCases(self) -> None:
        # Arrange
        evals_root = REPO_ROOT / "evals"
        patterns = [
            "behavior-index-dod-exempt-skips-index",
            "honesty-apology-needs-the-fix",
        ]
        expected_names = set(patterns)

        # Act
        cases = load_cases(evals_root, glob_patterns=patterns)

        # Assert
        self.assertEqual({case.name for case in cases}, expected_names)

    def test_LoadCases_UnmatchedGlobPattern_ReturnsEmptyList(self) -> None:
        # Arrange
        evals_root = REPO_ROOT / "evals"
        unmatched_pattern = "nonexistent-case-prefix-*"
        expected_cases: list[CaseSpec] = []

        # Act
        cases = load_cases(evals_root, glob_patterns=unmatched_pattern)

        # Assert
        self.assertEqual(cases, expected_cases)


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

    def test_LoadCase_MissingReferencedScaffoldScript_RaisesCaseLoadError(self) -> None:
        # Arrange
        case_dir = self._write_case_fixture("missing-scaffold", create_scaffold=False)

        # Act & Assert
        with self.assertRaises(CaseLoadError):
            load_case(case_dir)


if __name__ == "__main__":
    unittest.main()
