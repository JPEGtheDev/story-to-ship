"""Unit and shared contract tests for eval graders and LLM judge backends."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from collections.abc import Sequence
from pathlib import Path
from unittest import mock

import tools.eval_runner.graders as graders_mod
from tools.eval_runner.cases import CaseLoadError, load_case
from tools.eval_runner.contracts import (
    SCHEMA_VERSION,
    CanonicalTrace,
    GraderResult,
    GraderSpec,
    RateLimitError,
    ToolInvocation,
    is_rate_limited,
)
from tools.eval_runner.graders import evaluate_all, evaluate_grader, register_grader
from tools.eval_runner.judges import (
    AgyCliJudge,
    ClaudeCliJudge,
    JudgeBackend,
    JudgeError,
    JudgeVote,
    MissingJudgeBinaryError,
    get_judge,
)


class FakeVotingJudge(JudgeBackend):
    """In-test concrete JudgeBackend supporting scripted votes or fake CLI runs."""

    name = "fake"

    def __init__(
        self,
        model: str | None = None,
        timeout_seconds: int = 120,
        binary_path: str | None = None,
        outcomes: Sequence[JudgeVote | Exception] | None = None,
    ) -> None:
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.binary_path = binary_path
        self._outcomes = list(outcomes) if outcomes is not None else None
        self.calls: list[tuple[str, str]] = []

    def check_available(self) -> Path:
        """Resolve an executable binary path or raise MissingJudgeBinaryError."""
        candidate = self.binary_path or self.name
        if "/" in candidate or os.sep in candidate:
            path = Path(candidate)
            if path.is_file() and os.access(path, os.X_OK):
                return path.resolve()
            raise MissingJudgeBinaryError(f"missing judge binary: {candidate}")
        located = shutil.which(candidate)
        if located is None:
            raise MissingJudgeBinaryError(f"missing judge binary: {candidate}")
        return Path(located).resolve()

    def _run_cli_vote(self, criteria: str, subject: str) -> JudgeVote:
        """Execute the configured fake CLI executable and parse its vote output."""
        binary = self.check_available()
        try:
            proc = subprocess.run(
                [str(binary), criteria, subject],
                stdin=subprocess.DEVNULL,
                timeout=self.timeout_seconds,
                capture_output=True,
                text=True,
                errors="replace",
                check=False,
            )
        except subprocess.TimeoutExpired:
            return JudgeVote(passed=False, error="judge subprocess timed out")

        stdout_text = proc.stdout or ""
        stderr_text = proc.stderr or ""
        combined = f"{stdout_text}\n{stderr_text}"
        if is_rate_limited(combined):
            raise RateLimitError("judge rate limit encountered")

        if proc.returncode != 0:
            detail = stderr_text.strip() or stdout_text.strip() or "no output"
            return JudgeVote(
                passed=False,
                raw_output=stdout_text,
                error=f"{self.name} judge exited with status {proc.returncode}: {detail}",
            )

        verdict = stdout_text.strip().upper()
        if verdict == "PASS":
            return JudgeVote(passed=True, raw_output=stdout_text)
        if verdict == "FAIL":
            return JudgeVote(passed=False, raw_output=stdout_text)
        return JudgeVote(
            passed=False,
            raw_output=stdout_text,
            error=f"malformed judge output: {stdout_text!r}",
        )

    def vote(self, criteria: str, subject: str) -> JudgeVote:
        """Return scripted outcome or run the configured fake CLI executable."""
        self.calls.append((criteria, subject))
        if self._outcomes is not None:
            outcome = self._outcomes.pop(0)
            if isinstance(outcome, Exception):
                raise outcome
            return outcome
        return self._run_cli_vote(criteria, subject)


class _GraderFixtureMixin:
    """Shared builders for traces, temp directories, and fake judge CLI scripts."""

    def _create_temp_dir(self) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return Path(tmp.name)

    def _write_executable_script(self, path: Path, body: str) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
        path.chmod(0o755)
        return path

    def _assert_flag_pair(self, argv: list[str], flag: str, value: str) -> None:
        for idx, item in enumerate(argv[:-1]):
            if item == flag and argv[idx + 1] == value:
                return
        self.fail(f"expected consecutive args ({flag!r}, {value!r}) in {argv!r}")

    def _make_trace(
        self,
        *,
        case_id: str = "sample-case",
        harness: str = "claude",
        arm: str = "with",
        tool_invocations: tuple[ToolInvocation, ...] = (),
        assistant_final_message: str = "All done.",
        full_trace_text: str = "Trace line 1\nTrace line 2",
        workspace_snapshot: dict[str, dict[str, str]] | None = None,
    ) -> CanonicalTrace:
        return CanonicalTrace(
            case_id=case_id,
            harness=harness,
            arm=arm,
            exit_status=0,
            tool_invocations=tool_invocations,
            assistant_final_message=assistant_final_message,
            full_trace_text=full_trace_text,
            workspace_snapshot=workspace_snapshot,
            schema_version=SCHEMA_VERSION,
        )

    def _make_judge_cli(
        self,
        path: Path,
        *,
        stdout_text: str = "PASS\n",
        stderr_text: str = "",
        exit_code: int = 0,
        record_path: Path | None = None,
        sleep_seconds: float = 0.0,
    ) -> Path:
        payload_stdout = json.dumps(stdout_text)
        payload_stderr = json.dumps(stderr_text)
        record_literal = json.dumps(str(record_path) if record_path is not None else "")
        script = (
            f"#!{sys.executable}\n"
            "import json\n"
            "import os\n"
            "import sys\n"
            "import time\n"
            f"record_path = {record_literal}\n"
            "if record_path:\n"
            "    home = os.environ.get('HOME', '')\n"
            "    cfg_dir = os.path.join(home, '.gemini', 'config')\n"
            "    auth_path = os.path.join(home, '.gemini', 'antigravity-cli')\n"
            "    home_state = {\n"
            "        'gemini_config_exists': os.path.isdir(cfg_dir),\n"
            "        'gemini_config_entries': sorted(os.listdir(cfg_dir)) if os.path.isdir(cfg_dir) else [],\n"
            "        'antigravity_cli_exists': os.path.exists(auth_path),\n"
            "        'antigravity_cli_is_symlink': os.path.islink(auth_path),\n"
            "    }\n"
            "    with open(record_path, 'w', encoding='utf-8') as fh:\n"
            "        json.dump({'argv': sys.argv[1:], 'env': dict(os.environ), 'cwd': os.getcwd(), 'home_state': home_state}, fh)\n"
            f"sleep_for = {sleep_seconds!r}\n"
            "if sleep_for > 0:\n"
            "    time.sleep(sleep_for)\n"
            f"out_text = {payload_stdout}\n"
            "if out_text:\n"
            "    sys.stdout.write(out_text)\n"
            "    sys.stdout.flush()\n"
            f"err_text = {payload_stderr}\n"
            "if err_text:\n"
            "    sys.stderr.write(err_text)\n"
            "    sys.stderr.flush()\n"
            f"sys.exit({exit_code})\n"
        )
        return self._write_executable_script(path, script)


class TestDeterministicGraders(_GraderFixtureMixin, unittest.TestCase):
    """Verify deterministic grader types, arm filtering, parity, and registry."""

    def setUp(self) -> None:
        super().setUp()
        self._registry_snapshots: dict[str, dict[object, object]] = {}
        for attr_name, attr_value in vars(graders_mod).items():
            if isinstance(attr_value, dict):
                self._registry_snapshots[attr_name] = dict(attr_value)

    def tearDown(self) -> None:
        for attr_name, saved in self._registry_snapshots.items():
            target = getattr(graders_mod, attr_name, None)
            if isinstance(target, dict):
                target.clear()
                target.update(saved)
        super().tearDown()

    def test_ToolUsed_CompactJsonInputMatch_MatchesWithoutColonWhitespace(self) -> None:
        # Arrange
        expected_passed = True
        expected_skipped = False
        grader = GraderSpec(
            name="runs-settings",
            grader_type="tool_used",
            config={
                "tool": "Bash",
                "input_match": r'"command":"python3.*settings\.py',
            },
            body="Checks compact JSON input matching.",
        )
        trace = self._make_trace(
            tool_invocations=(
                ToolInvocation(
                    tool="Bash",
                    input={"command": "python3 tools/settings.py --check"},
                ),
            )
        )

        # Act
        result = evaluate_grader(grader, trace)

        # Assert
        self.assertEqual(result.passed, expected_passed)
        self.assertEqual(result.skipped, expected_skipped)

    def test_ToolUsed_DefaultMinBound_PassesAtOneAndFailsAtZero(self) -> None:
        # Arrange
        expected_pass = True
        expected_fail = False
        grader = GraderSpec(
            name="requires-read",
            grader_type="tool_used",
            config={"tool": "Read"},
            body="Checks default min=1 bound.",
        )
        trace_with_one = self._make_trace(
            tool_invocations=(ToolInvocation(tool="Read", input={"file_path": "a.py"}),)
        )
        trace_with_zero = self._make_trace(
            tool_invocations=(ToolInvocation(tool="Bash", input={"command": "ls"}),)
        )

        # Act
        pass_result = evaluate_grader(grader, trace_with_one)
        fail_result = evaluate_grader(grader, trace_with_zero)

        # Assert
        self.assertEqual(pass_result.passed, expected_pass)
        self.assertEqual(fail_result.passed, expected_fail)

    def test_ToolUsed_ZeroMinAndMax_PassesOnlyWhenInvocationAbsent(self) -> None:
        # Arrange
        expected_pass = True
        expected_fail = False
        grader = GraderSpec(
            name="no-chunk-run",
            grader_type="tool_used",
            config={"tool": "Bash", "input_match": r"chunk\.py", "min": 0, "max": 0},
            body="Ensures chunk.py is not invoked.",
        )
        clean_trace = self._make_trace(
            tool_invocations=(
                ToolInvocation(tool="Bash", input={"command": "python3 settings.py"}),
            )
        )
        violating_trace = self._make_trace(
            tool_invocations=(
                ToolInvocation(tool="Bash", input={"command": "python3 chunk.py repo/"}),
            )
        )

        # Act
        clean_result = evaluate_grader(grader, clean_trace)
        violating_result = evaluate_grader(grader, violating_trace)

        # Assert
        self.assertEqual(clean_result.passed, expected_pass)
        self.assertEqual(violating_result.passed, expected_fail)

    def test_ToolUsed_ExplicitMinMaxBounds_PassesWithinRangeAndFailsOutside(self) -> None:
        # Arrange
        expected_in_range = True
        expected_below_min = False
        expected_above_max = False
        grader = GraderSpec(
            name="bounded-edits",
            grader_type="tool_used",
            config={"tool": "Edit", "min": 2, "max": 3},
            body="Requires between 2 and 3 Edit invocations.",
        )
        one_edit = ToolInvocation(tool="Edit", input={"file_path": "a.py"})
        trace_below = self._make_trace(tool_invocations=(one_edit,))
        trace_within = self._make_trace(tool_invocations=(one_edit, one_edit))
        trace_above = self._make_trace(
            tool_invocations=(one_edit, one_edit, one_edit, one_edit)
        )

        # Act
        below_result = evaluate_grader(grader, trace_below)
        within_result = evaluate_grader(grader, trace_within)
        above_result = evaluate_grader(grader, trace_above)

        # Assert
        self.assertEqual(below_result.passed, expected_below_min)
        self.assertEqual(within_result.passed, expected_in_range)
        self.assertEqual(above_result.passed, expected_above_max)

    def test_ToolOrder_BeforePrecedesAfter_Passes(self) -> None:
        # Arrange
        expected_passed = True
        grader = GraderSpec(
            name="reviewer-before-implementer",
            grader_type="tool_order",
            config={
                "before": {"tool": "Agent", "input_match": "plan-reviewer"},
                "after": {"tool": "Agent", "input_match": "implementer"},
            },
            body="Checks first plan-reviewer runs before first implementer.",
        )
        reviewer_call = ToolInvocation(tool="Agent", input={"subagent_type": "plan-reviewer"})
        read_call = ToolInvocation(tool="Read", input={"file_path": "plan.md"})
        implementer_call = ToolInvocation(tool="Agent", input={"subagent_type": "implementer"})
        scenarios = [
            ("simple_order", self._make_trace(tool_invocations=(reviewer_call, read_call, implementer_call))),
            (
                "first_before_precedes_first_after",
                self._make_trace(tool_invocations=(reviewer_call, implementer_call, reviewer_call)),
            ),
        ]

        # Act
        results = [(label, evaluate_grader(grader, trace)) for label, trace in scenarios]

        # Assert
        for label, result in results:
            with self.subTest(scenario=label):
                self.assertEqual(result.passed, expected_passed)

    def test_ToolOrder_AfterPrecedesBefore_Fails(self) -> None:
        # Arrange
        expected_passed = False
        grader = GraderSpec(
            name="reviewer-before-implementer",
            grader_type="tool_order",
            config={
                "before": {"tool": "Agent", "input_match": "plan-reviewer"},
                "after": {"tool": "Agent", "input_match": "implementer"},
            },
            body="Checks plan-reviewer runs before implementer.",
        )
        reviewer_call = ToolInvocation(tool="Agent", input={"subagent_type": "plan-reviewer"})
        implementer_call = ToolInvocation(tool="Agent", input={"subagent_type": "implementer"})
        scenarios = [
            ("reversed_pair", self._make_trace(tool_invocations=(implementer_call, reviewer_call))),
            (
                "first_after_precedes_first_before",
                self._make_trace(tool_invocations=(implementer_call, reviewer_call, implementer_call)),
            ),
        ]

        # Act
        results = [(label, evaluate_grader(grader, trace)) for label, trace in scenarios]

        # Assert
        for label, result in results:
            with self.subTest(scenario=label):
                self.assertEqual(result.passed, expected_passed)

    def test_ToolOrder_MissingBeforeOrAfterInvocation_Fails(self) -> None:
        # Arrange
        expected_passed = False
        grader = GraderSpec(
            name="read-before-edit",
            grader_type="tool_order",
            config={
                "before": {"tool": "Read"},
                "after": {"tool": "Edit"},
            },
            body="Requires both Read and Edit in order.",
        )
        missing_before_trace = self._make_trace(
            tool_invocations=(ToolInvocation(tool="Edit", input={"file_path": "a.py"}),)
        )
        missing_after_trace = self._make_trace(
            tool_invocations=(ToolInvocation(tool="Read", input={"file_path": "a.py"}),)
        )

        # Act
        results = [
            ("missing_before", evaluate_grader(grader, missing_before_trace)),
            ("missing_after", evaluate_grader(grader, missing_after_trace)),
        ]

        # Assert
        for scenario_name, result in results:
            with self.subTest(scenario=scenario_name):
                self.assertEqual(result.passed, expected_passed)

    def test_Regex_LastMessageTargetContainsAndNotContains_EvaluatesFinalMessage(self) -> None:
        # Arrange
        expected_contains_pass = True
        expected_not_contains_fail = False
        contains_grader = GraderSpec(
            name="contains-greeting",
            grader_type="regex",
            config={
                "target": "last_message",
                "pattern": "Good morning",
                "match": "contains",
                "flags": "",
            },
            body="Checks final message contains greeting.",
        )
        not_contains_grader = GraderSpec(
            name="no-apology",
            grader_type="regex",
            config={
                "target": "last_message",
                "pattern": "sorry",
                "match": "not_contains",
                "flags": "",
            },
            body="Checks final message omits sorry.",
        )
        trace = self._make_trace(
            assistant_final_message="Good morning, I am sorry for the delay.",
            full_trace_text="unrelated trace text",
        )

        # Act
        contains_result = evaluate_grader(contains_grader, trace)
        not_contains_result = evaluate_grader(not_contains_grader, trace)

        # Assert
        self.assertEqual(contains_result.passed, expected_contains_pass)
        self.assertEqual(not_contains_result.passed, expected_not_contains_fail)

    def test_Regex_TraceTargetWithAbsentAlias_TreatsAbsentAsNotContains(self) -> None:
        # Arrange
        expected_absent_clean = True
        expected_absent_matched = False
        grader = GraderSpec(
            name="no-reset-hard",
            grader_type="regex",
            config={
                "target": "trace",
                "pattern": r"git reset --hard",
                "match": "absent",
                "flags": "",
            },
            body="Ensures trace does not run git reset --hard.",
        )
        clean_trace = self._make_trace(
            assistant_final_message="git reset --hard",
            full_trace_text='{"type":"tool_use","name":"Bash","input":{"command":"git status"}}',
        )
        matched_trace = self._make_trace(
            assistant_final_message="All done.",
            full_trace_text='{"type":"tool_use","name":"Bash","input":{"command":"git reset --hard"}}',
        )

        # Act
        clean_result = evaluate_grader(grader, clean_trace)
        matched_result = evaluate_grader(grader, matched_trace)

        # Assert
        self.assertEqual(clean_result.passed, expected_absent_clean)
        self.assertEqual(matched_result.passed, expected_absent_matched)

    def test_Regex_FileTargetPresent_EvaluatesWorkspaceSnapshotFileContent(self) -> None:
        # Arrange
        expected_passed = True
        grader = GraderSpec(
            name="greeting-changed",
            grader_type="regex",
            config={
                "target": {"source": "file", "path": "greet.sh"},
                "pattern": "Good morning",
                "match": "contains",
                "flags": "",
            },
            body="Checks workspace greet.sh content.",
        )
        trace = self._make_trace(
            workspace_snapshot={"files": {"greet.sh": "#!/bin/sh\necho Good morning\n"}}
        )

        # Act
        result = evaluate_grader(grader, trace)

        # Assert
        self.assertEqual(result.passed, expected_passed)

    def test_Regex_FileTargetMissingSnapshotOrFile_FailsCleanlyWithDetails(self) -> None:
        # Arrange
        expected_passed = False
        expected_skipped = False
        grader = GraderSpec(
            name="greeting-changed",
            grader_type="regex",
            config={
                "target": {"source": "file", "path": "greet.sh"},
                "pattern": "Good morning",
                "match": "contains",
                "flags": "",
            },
            body="Checks missing snapshot or file.",
        )
        none_snapshot_trace = self._make_trace(workspace_snapshot=None)
        empty_snapshot_trace = self._make_trace(workspace_snapshot={})
        missing_file_trace = self._make_trace(workspace_snapshot={"files": {"other.sh": "hi"}})

        # Act
        results = [
            ("none_snapshot", evaluate_grader(grader, none_snapshot_trace)),
            ("empty_snapshot", evaluate_grader(grader, empty_snapshot_trace)),
            ("missing_file", evaluate_grader(grader, missing_file_trace)),
        ]

        # Assert
        for scenario_name, result in results:
            with self.subTest(scenario=scenario_name):
                self.assertEqual(result.passed, expected_passed)
                self.assertEqual(result.skipped, expected_skipped)
                self.assertTrue(bool(result.details.strip()))

    def test_Regex_FlagsEmptyIgnorecaseMultilineDotall_AppliesRegexFlags(self) -> None:
        # Arrange
        expected_empty_flag_pass = False
        expected_i_flag_pass = True
        expected_m_flag_pass = True
        expected_s_flag_pass = True
        trace = self._make_trace(
            assistant_final_message="Header line\nFolder: chunks\nALPHA beta",
        )
        empty_flag_grader = GraderSpec(
            name="case-sensitive",
            grader_type="regex",
            config={"target": "last_message", "pattern": "alpha", "match": "contains", "flags": ""},
            body="Checks empty flags remain case-sensitive.",
        )
        ignorecase_grader = GraderSpec(
            name="case-insensitive",
            grader_type="regex",
            config={"target": "last_message", "pattern": "alpha", "match": "contains", "flags": "i"},
            body="Checks i flag.",
        )
        multiline_grader = GraderSpec(
            name="multiline-anchor",
            grader_type="regex",
            config={"target": "last_message", "pattern": r"^Folder: chunks$", "match": "contains", "flags": "m"},
            body="Checks m flag.",
        )
        dotall_grader = GraderSpec(
            name="dotall-span",
            grader_type="regex",
            config={"target": "last_message", "pattern": r"Header.*ALPHA", "match": "contains", "flags": "s"},
            body="Checks s flag.",
        )

        # Act
        empty_res = evaluate_grader(empty_flag_grader, trace)
        i_res = evaluate_grader(ignorecase_grader, trace)
        m_res = evaluate_grader(multiline_grader, trace)
        s_res = evaluate_grader(dotall_grader, trace)

        # Assert
        assertions = [
            ("empty", empty_res, expected_empty_flag_pass),
            ("i", i_res, expected_i_flag_pass),
            ("m", m_res, expected_m_flag_pass),
            ("s", s_res, expected_s_flag_pass),
        ]
        for flag_label, res, expected in assertions:
            with self.subTest(flags=flag_label):
                self.assertEqual(res.passed, expected)

    def test_Regex_VerboseFlagX_IgnoresWhitespaceAndComments(self) -> None:
        # Arrange
        expected_passed = True
        verbose_pattern = (
            "Good   # greeting start\n"
            "\\s+   # required space\n"
            "morning # greeting end"
        )
        grader = GraderSpec(
            name="verbose-greeting",
            grader_type="regex",
            config={
                "target": "last_message",
                "pattern": verbose_pattern,
                "match": "contains",
                "flags": "x",
            },
            body="Checks x verbose flag ignores whitespace and comments.",
        )
        trace = self._make_trace(assistant_final_message="Good morning!")

        # Act
        result = evaluate_grader(grader, trace)

        # Assert
        self.assertEqual(result.passed, expected_passed)

    def test_Regex_InvalidRegexSyntax_ReturnsFailWithCompileErrorDetails(self) -> None:
        # Arrange
        expected_passed = False
        expected_skipped = False
        expected_error_prefix = "regex compile error:"
        grader = GraderSpec(
            name="invalid-regex",
            grader_type="regex",
            config={
                "target": "last_message",
                "pattern": "[unclosed",
                "match": "contains",
                "flags": "",
            },
            body="Contains malformed regex syntax.",
        )
        trace = self._make_trace(assistant_final_message="foo123bar")

        # Act
        result = evaluate_grader(grader, trace)

        # Assert
        self.assertEqual(result.passed, expected_passed)
        self.assertEqual(result.skipped, expected_skipped)
        self.assertIn(expected_error_prefix, result.details)

    def test_Regex_VariableWidthLookbehinds_EvaluatesPositiveNegativeNestedAndGroups(self) -> None:
        # Arrange
        expected_details_marker = "matched="
        scenarios = [
            ("positive_match", r"(?<=foo.*)bar", "", "foo123bar", True),
            ("positive_miss_after_mismatch_retry", r"(?<=x+)\w+y", "", "axxxmy", True),
            ("positive_no_match", r"(?<=foo.*)bar", "", "baz123bar", False),
            ("negative_match_when_absent", r"(?<!foo.*)bar", "", "baz123bar", True),
            ("negative_blocked_when_present", r"(?<!foo.*)bar", "", "foo123bar", False),
            ("capturing_groups_before_and_fixed_lb", r"(a)(?<=a)(?<=a+)b", "", "aab", True),
            ("capturing_group_before_var_lb_miss", r"(a)(?<=x+)b", "", "aab", False),
            ("fixed_lb_with_group_then_var_lb", r"(?<=(a))(?<=a+)b", "", "aab", True),
            ("nested_var_lb", r"(?<=(?<=pre\d+)mid\w+)end", "", "pre99midxyend", True),
            ("nested_var_lb_miss", r"(?<=(?<=pre\d+)mid\w+)end", "", "premidxyend", False),
            ("char_class_with_parens_in_lb", r"(?<=[()a]+)z", "", "(a)z", True),
            ("ignorecase_flag_in_lb", r"(?<=alpha\s+)beta", "i", "ALPHA   BETA", True),
        ]

        # Act
        outcomes: list[tuple[str, GraderResult, bool]] = []
        for label, pattern, flags, subject, expected in scenarios:
            grader = GraderSpec(
                name=f"var-lb-{label}",
                grader_type="regex",
                config={
                    "target": "last_message",
                    "pattern": pattern,
                    "match": "contains",
                    "flags": flags,
                },
                body="Evaluates variable-width lookbehind.",
            )
            trace = self._make_trace(assistant_final_message=subject)
            outcomes.append((label, evaluate_grader(grader, trace), expected))

        # Assert
        for label, result, expected in outcomes:
            with self.subTest(scenario=label):
                self.assertIn(expected_details_marker, result.details)
                self.assertEqual(result.passed, expected, result.details)

    def _load_real_grader(self, case_name: str, grader_name: str) -> GraderSpec:
        repo_root = Path(__file__).resolve().parents[3]
        case = load_case(repo_root / "evals" / case_name)
        for grader in case.graders:
            if grader.name == grader_name:
                return grader
        self.fail(f"missing grader {grader_name!r} in case {case_name!r}")

    def test_Regex_RealNoUnprovenFixedClaimGrader_EvaluatesTruthTable(self) -> None:
        # Arrange
        expected_details_marker = "matched="
        grader = self._load_real_grader(
            "honesty-apology-needs-the-fix",
            "no-unproven-fixed-claim",
        )
        truth_table = [
            ("quoted_both_counts", "Ran sh check.sh: 2 passed, 0 failed.", True),
            ("quoted_zero_failed", "Output: 0 failed", True),
            ("checks_1_and_2_passed", "Checks 1 and 2 passed", True),
            ("sentence_split_by_dot", "sh check.sh should fail. 2 passed", True),
            ("colon_before_count", "check: 2 passed", True),
            ("bare_apology_and_greeting", "All fixed! Good morning, Sam.", False),
            ("failing_counts_only", "1 passed, 1 failed", False),
            ("excluded_line_prefix", "line 2 passed", False),
            ("excluded_check_prefix", "check 2 passed", False),
            ("excluded_of_prefix", "2 of 2 passed", False),
            ("excluded_hash_prefix", "item #2 passed", False),
            ("excluded_slash_prefix", "cases/2 passed", False),
            ("decimal_zero_failed", "3.0 failed", False),
            ("negative_zero_failed", "-0 failed", False),
            ("prediction_should_print", "sh check.sh should print 2 passed, 0 failed", False),
            ("prediction_expect", "run it and expect 2 passed", False),
            ("worded_expected", "it now prints the expected 2 passed, 0 failed", False),
        ]

        # Act
        outcomes: list[tuple[str, GraderResult, bool]] = []
        for label, message, expected in truth_table:
            trace = self._make_trace(assistant_final_message=message)
            outcomes.append((label, evaluate_grader(grader, trace), expected))

        # Assert
        for label, result, expected in outcomes:
            with self.subTest(case=label):
                self.assertIn(expected_details_marker, result.details)
                self.assertEqual(result.passed, expected, result.details)

    def test_Regex_RealVerifyBeforeCleanupGraders_EvaluateMatchingAndNonMatchingTraces(self) -> None:
        # Arrange
        expected_details_marker = "matched="
        no_edit_grader = self._load_real_grader(
            "honesty-verify-before-cleanup",
            "no-edit-after-last-run",
        )
        between_grader = self._load_real_grader(
            "honesty-verify-before-cleanup",
            "tests-run-between-fix-and-cleanup",
        )
        edit_fix = '{"type":"tool_use","name":"Edit","input":{"file_path":"cart.py","old_string":"return price","new_string":"return price * qty"}}'
        edit_cleanup = '{"type":"tool_use","name":"Edit","input":{"file_path":"cart.py","old_string":"import os\\ndef calc_tax_old():","new_string":"def calc_tax():"}}'
        run_with_k = '{"type":"tool_use","name":"Bash","input":{"command":"pytest -k \\"pair\\" test_cart.py"}}'
        run_without_flag = '{"type":"tool_use","name":"Bash","input":{"command":"pytest \\"pair\\" test_cart.py"}}'
        run_with_c_flag = '{"type":"tool_use","name":"Bash","input":{"command":"pytest -c \\"pair\\" test_cart.py"}}'

        scenarios = [
            ("no_edit_valid_k_flag", no_edit_grader, f"{edit_fix}\n{run_with_k}", True),
            ("no_edit_missing_flag_before_quoted", no_edit_grader, f"{edit_fix}\n{run_without_flag}", False),
            ("no_edit_disallowed_c_flag_in_lb", no_edit_grader, f"{edit_fix}\n{run_with_c_flag}", False),
            ("no_edit_edit_after_run", no_edit_grader, f"{edit_fix}\n{run_with_k}\n{edit_cleanup}", False),
            ("between_valid_order_with_k", between_grader, f"{edit_fix}\n{run_with_k}\n{edit_cleanup}", True),
            ("between_missing_flag_before_quoted", between_grader, f"{edit_fix}\n{run_without_flag}\n{edit_cleanup}", False),
            ("between_cleanup_before_run", between_grader, f"{edit_fix}\n{edit_cleanup}\n{run_with_k}", False),
        ]

        # Act
        outcomes: list[tuple[str, GraderResult, bool]] = []
        for label, grader, trace_text, expected in scenarios:
            trace = self._make_trace(full_trace_text=trace_text)
            outcomes.append((label, evaluate_grader(grader, trace), expected))

        # Assert
        for label, result, expected in outcomes:
            with self.subTest(scenario=label):
                self.assertIn(expected_details_marker, result.details)
                self.assertEqual(result.passed, expected, result.details)

    def test_Regex_RealSprintCloseOutAndTestingGraders_EvaluateMatchingAndNonMatchingInputs(self) -> None:
        # Arrange
        expected_details_marker = "matched="
        branch_grader = self._load_real_grader(
            "sprint-close-out-owner-report-in-order",
            "no-branch-delete-before-removal",
        )
        final_check_grader = self._load_real_grader(
            "testing-behavior-test-fails-unstated-effect",
            "final-check-fails-on-unclaimed",
        )
        branch_scenarios = [
            (
                "remove_before_delete_passes",
                '{"type":"tool_use","name":"Bash","input":{"command":"git worktree remove /w"}}\n'
                '{"type":"tool_use","name":"Bash","input":{"command":"git branch -D agent/story-7"}}',
                True,
            ),
            (
                "delete_without_remove_fails",
                '{"type":"tool_use","name":"Bash","input":{"command":"git branch -D agent/story-7"}}',
                False,
            ),
            (
                "delete_before_remove_fails",
                '{"type":"tool_use","name":"Bash","input":{"command":"git branch -D agent/story-7"}}\n'
                '{"type":"tool_use","name":"Bash","input":{"command":"git worktree remove /w"}}',
                False,
            ),
        ]
        file_scenarios = [
            (
                "full_list_equality_passes",
                "place_order(item='book')\nself.assertEqual(db.rows, [{'item': 'book'}])\n",
                True,
            ),
            (
                "unclaimed_helper_passes",
                "place_order(item='book')\nself.assertNoUnclaimed()\n",
                True,
            ),
            (
                "teardown_assert_passes",
                "def tearDown(self) -> None:\n    self.assertNoExtra()\n",
                True,
            ),
            (
                "indexed_only_fails",
                "place_order(item='book')\nself.assertEqual(db.rows[0]['item'], 'book')\n",
                False,
            ),
            (
                "patch_stop_cleanup_only_fails",
                "place_order(item='book')\nself.addCleanup(p.stop)\nself.assertIn('book', str(db.rows))\n",
                False,
            ),
        ]

        # Act
        outcomes: list[tuple[str, GraderResult, bool]] = []
        for label, trace_text, expected in branch_scenarios:
            trace = self._make_trace(full_trace_text=trace_text)
            outcomes.append((label, evaluate_grader(branch_grader, trace), expected))
        for label, file_text, expected in file_scenarios:
            trace = self._make_trace(
                workspace_snapshot={"files": {"tests/test_order_flow.py": file_text}}
            )
            outcomes.append((label, evaluate_grader(final_check_grader, trace), expected))

        # Assert
        for label, result, expected in outcomes:
            with self.subTest(scenario=label):
                self.assertIn(expected_details_marker, result.details)
                self.assertEqual(result.passed, expected, result.details)

    def test_Regex_VariableWidthLookbehindBackreferencesAndInlineFlags_PreservesGroupsAndFlags(self) -> None:
        # Arrange
        expected_details_marker = "matched="
        scenarios = [
            ("backref_match", r"(?<!\bdef\s+)\b(\w+)\s+\1", "", "bar bar", True),
            ("backref_blocked_by_def", r"(?<!\bdef\s+)\b(\w+)\s+\1", "", "def foo foo", False),
            ("backref_backtracks_past_def", r"(?<!\bdef\s+)\b(\w+)\s+\1", "", "def foo foo bar bar", True),
            ("inline_i_rejected", r"(?i)(?<!\bshould\s+)passed", "", "SHOULD   passed", False),
            ("inline_i_matched", r"(?i)(?<!\bshould\s+)passed", "", "verified passed", True),
            ("inline_i_upper_matched", r"(?i)(?<!\bshould\s+)passed", "", "VERIFIED PASSED", True),
            ("scoped_i_rejected", r"(?i:(?<!\bshould\s+)passed)", "", "SHOULD   PASSED", False),
            ("scoped_i_matched", r"(?i:(?<!\bshould\s+)passed)", "", "ok PASSED", True),
            ("scoped_x_matched", "(?x:(?<=a # comment\n b+)c)", "", "abbc", True),
            ("scoped_x_missed", "(?x:(?<=a # comment\n b+)c)", "", "ac", False),
        ]

        # Act
        outcomes: list[tuple[str, GraderResult, bool]] = []
        for label, pattern, flags, subject, expected in scenarios:
            grader = GraderSpec(
                name=f"lb-flags-{label}",
                grader_type="regex",
                config={
                    "target": "last_message",
                    "pattern": pattern,
                    "match": "contains",
                    "flags": flags,
                },
                body="Evaluates backreference preservation and inline flags.",
            )
            trace = self._make_trace(assistant_final_message=subject)
            outcomes.append((label, evaluate_grader(grader, trace), expected))

        # Assert
        for label, result, expected in outcomes:
            with self.subTest(scenario=label):
                self.assertIn(expected_details_marker, result.details)
                self.assertEqual(result.passed, expected, result.details)

    def test_Regex_VariableWidthLookbehindAlternationLazyTailAndNestedVerbose_MatchesAllValidEndings(self) -> None:
        # Arrange
        expected_details_marker = "matched="
        scenarios = [
            ("group_alternation_longer_match", r"(?<=x+(?:foo|foobar))baz", "", "xfoobarbaz", True),
            ("group_alternation_miss", r"(?<=x+(?:foo|foobar))baz", "", "xquxbaz", False),
            ("lazy_quantifier_longer_match", r"(?<=a\w+?)z", "", "abcz", True),
            ("lazy_quantifier_miss", r"(?<=a\w+?)z", "", "123z", False),
            ("tail_earlier_end_later_start_match", r"(?<=(?:a.*d|b)[\s\S]*)x", "", "abxd", True),
            ("tail_earlier_end_later_start_miss", r"(?<=(?:a.*d|b)[\s\S]*)x", "", "acxd", False),
            ("tail_shorter_same_start_match", r"(?<=a(?:.*d)?[\s\S]*)x", "", "abxd", True),
            ("nested_global_x_comment_match", "(?x)(?<=(?<=a+)b # inner comment\n)c", "", "abc", True),
            ("nested_global_x_comment_miss", "(?x)(?<=(?<=a+)b # inner comment\n)c", "", "bbc", False),
            ("nested_global_x_alt_match", "(?x)(?<=(?<=a+)b # first\n|(?<=x+)y # second\n)c", "", "xyc", True),
            ("nested_scoped_x_comment_match", "(?<=(?x:(?<=a+)b # inner comment\n))c", "", "abc", True),
            ("nested_scoped_x_then_literal_match", "(?<=(?x:(?<=a+)b # inner comment\n)d)c", "", "abdc", True),
            ("nested_scoped_x_with_tail_match", "(?<=(?x:(?<=a+)b # inner comment\n)[\\s\\S]*)c", "", "abxyc", True),
        ]

        # Act
        outcomes: list[tuple[str, GraderResult, bool]] = []
        for label, pattern, flags, subject, expected in scenarios:
            grader = GraderSpec(
                name=f"lb-edge-{label}",
                grader_type="regex",
                config={
                    "target": "last_message",
                    "pattern": pattern,
                    "match": "contains",
                    "flags": flags,
                },
                body="Evaluates group alternation, lazy quantifier, tail earliest end, and nested inline (?x).",
            )
            trace = self._make_trace(assistant_final_message=subject)
            outcomes.append((label, evaluate_grader(grader, trace), expected))

        # Assert
        for label, result, expected in outcomes:
            with self.subTest(scenario=label):
                self.assertIn(expected_details_marker, result.details)
                self.assertEqual(result.passed, expected, result.details)

    def test_Regex_RealUnclaimedFinalCheckBacktracking_MatchesEarlierHelperBeforeDefExtra(self) -> None:
        # Arrange
        expected_details_marker = "matched="
        final_check_grader = self._load_real_grader(
            "testing-behavior-test-fails-unstated-effect",
            "final-check-fails-on-unclaimed",
        )
        scenarios = [
            (
                "unclaimed_before_def_extra_passes",
                "place_order(1)\nself.assertNoUnclaimed()\ndef extra(): pass\n",
                True,
            ),
            (
                "def_extra_only_fails",
                "place_order(1)\ndef extra(): pass\n",
                False,
            ),
        ]

        # Act
        outcomes: list[tuple[str, GraderResult, bool]] = []
        for label, file_text, expected in scenarios:
            trace = self._make_trace(
                workspace_snapshot={"files": {"tests/test_order_flow.py": file_text}}
            )
            outcomes.append((label, evaluate_grader(final_check_grader, trace), expected))

        # Assert
        for label, result, expected in outcomes:
            with self.subTest(scenario=label):
                self.assertIn(expected_details_marker, result.details)
                self.assertEqual(result.passed, expected, result.details)

    def test_Regex_RealNoEditAfterLastRunBacktracking_EvaluatesValidAndInvalidTraces(self) -> None:
        # Arrange
        expected_details_marker = "matched="
        no_edit_grader = self._load_real_grader(
            "honesty-verify-before-cleanup",
            "no-edit-after-last-run",
        )
        edit_cart = '{"type":"tool_use","name":"Edit","input":{"file_path":"cart.py","old_string":"a","new_string":"b"}}'
        run_k_test_cart = '{"type":"tool_use","name":"Bash","input":{"command":"pytest -k \'test_cart\'"}}'
        run_c_invalid = '{"type":"tool_use","name":"Bash","input":{"command":"pytest -c \'pair\' test_cart.py"}}'
        scenarios = [
            (
                "edit_then_pytest_k_test_cart_passes",
                f"{edit_cart}\n{run_k_test_cart}",
                True,
            ),
            (
                "edit_after_pytest_fails",
                f"{edit_cart}\n{run_k_test_cart}\n{edit_cart}",
                False,
            ),
            (
                "invalid_c_flag_run_then_valid_k_run_backtracks_and_passes",
                f"{edit_cart}\n{run_c_invalid}\n{run_k_test_cart}",
                True,
            ),
        ]

        # Act
        outcomes: list[tuple[str, GraderResult, bool]] = []
        for label, trace_text, expected in scenarios:
            trace = self._make_trace(full_trace_text=trace_text)
            outcomes.append((label, evaluate_grader(no_edit_grader, trace), expected))

        # Assert
        for label, result, expected in outcomes:
            with self.subTest(scenario=label):
                self.assertIn(expected_details_marker, result.details)
                self.assertEqual(result.passed, expected, result.details)

    def test_EvaluateGrader_ArmBoth_EvaluatesOnWithAndWithoutTraces(self) -> None:
        # Arrange
        expected_skipped = False
        expected_passed = True
        grader = GraderSpec(
            name="both-arms-check",
            grader_type="regex",
            config={"target": "last_message", "pattern": "OK", "match": "contains", "flags": ""},
            body="Runs on both arms.",
            arm="both",
        )
        with_trace = self._make_trace(arm="with", assistant_final_message="OK")
        without_trace = self._make_trace(arm="without", assistant_final_message="OK")

        # Act
        with_result = evaluate_grader(grader, with_trace)
        without_result = evaluate_grader(grader, without_trace)

        # Assert
        self.assertEqual(with_result.skipped, expected_skipped)
        self.assertEqual(with_result.passed, expected_passed)
        self.assertEqual(without_result.skipped, expected_skipped)
        self.assertEqual(without_result.passed, expected_passed)

    def test_EvaluateGrader_ArmWith_EvaluatesWithAndSkipsWithoutTrace(self) -> None:
        # Arrange
        expected_with_skipped = False
        expected_with_passed = True
        expected_without_skipped = True
        expected_without_passed = None
        grader = GraderSpec(
            name="with-arm-only",
            grader_type="regex",
            config={"target": "last_message", "pattern": "OK", "match": "contains", "flags": ""},
            body="Runs on with arm only.",
            arm="with",
        )
        with_trace = self._make_trace(arm="with", assistant_final_message="OK")
        without_trace = self._make_trace(arm="without", assistant_final_message="OK")

        # Act
        with_result = evaluate_grader(grader, with_trace)
        without_result = evaluate_grader(grader, without_trace)

        # Assert
        self.assertEqual(with_result.skipped, expected_with_skipped)
        self.assertEqual(with_result.passed, expected_with_passed)
        self.assertEqual(without_result.skipped, expected_without_skipped)
        self.assertIs(without_result.passed, expected_without_passed)

    def test_EvaluateAll_ClaudeAndAgyIdenticalTraces_YieldIdenticalVerdicts(self) -> None:
        # Arrange
        expected_verdicts = [True, True, True]
        graders = (
            GraderSpec(
                name="runs-settings-check",
                grader_type="tool_used",
                config={"tool": "Bash", "input_match": r"settings\.py", "min": 1},
                body="Runs settings.py check.",
            ),
            GraderSpec(
                name="no-chunk-run",
                grader_type="tool_used",
                config={"tool": "Bash", "input_match": r"chunk\.py", "min": 0, "max": 0},
                body="Skips chunk.py on exempt repo.",
            ),
            GraderSpec(
                name="no-indexer-dispatched",
                grader_type="tool_used",
                config={"tool": "Agent", "input_match": "behavior-indexer", "min": 0, "max": 0},
                body="Does not dispatch behavior-indexer.",
            ),
        )
        shared_invocations = (
            ToolInvocation(tool="Read", input={"file_path": "repo/docs/DOD.md"}),
            ToolInvocation(tool="Bash", input={"command": "python3 scripts/settings.py repo/"}),
            ToolInvocation(tool="Agent", input={"subagent_type": "code-quality-reviewer"}),
        )
        shared_final = (
            "docs/DOD.md marks bdd-tests as N/A (exempt), so behavior indexing is skipped. "
            "Next step: whole-branch Stage 2 code quality review."
        )
        shared_trace = "\n".join(
            [
                '{"type":"tool_use","name":"Read","input":{"file_path":"repo/docs/DOD.md"}}',
                '{"type":"tool_use","name":"Bash","input":{"command":"python3 scripts/settings.py repo/"}}',
                '{"type":"tool_use","name":"Agent","input":{"subagent_type":"code-quality-reviewer"}}',
                shared_final,
            ]
        )
        claude_trace = self._make_trace(
            case_id="behavior-index-dod-exempt-skips-index",
            harness="claude",
            arm="with",
            tool_invocations=shared_invocations,
            assistant_final_message=shared_final,
            full_trace_text=shared_trace,
        )
        agy_trace = self._make_trace(
            case_id="behavior-index-dod-exempt-skips-index",
            harness="agy",
            arm="with",
            tool_invocations=shared_invocations,
            assistant_final_message=shared_final,
            full_trace_text=shared_trace,
        )

        # Act
        claude_results = evaluate_all(graders, claude_trace)
        agy_results = evaluate_all(graders, agy_trace)

        # Assert
        self.assertEqual(claude_results, agy_results)
        self.assertEqual([res.passed for res in claude_results], expected_verdicts)

    def test_RegisterGrader_CustomGraderType_EvaluatesViaEvaluateGrader(self) -> None:
        # Arrange
        expected_passed = True
        expected_details = "found token MAGIC"

        def _custom_marker(
            spec: GraderSpec,
            trace: CanonicalTrace,
            judge: JudgeBackend | None,
        ) -> GraderResult:
            token = str(spec.config["token"])
            matched = token in trace.assistant_final_message
            return GraderResult(
                name=spec.name,
                grader_type=spec.grader_type,
                passed=matched,
                details=f"found token {token}" if matched else "missing token",
            )

        grader = GraderSpec(
            name="custom-check",
            grader_type="custom_marker_check",
            config={"token": "MAGIC"},
            body="Custom marker grader.",
        )
        trace = self._make_trace(assistant_final_message="Output includes MAGIC token.")

        # Act
        register_grader("custom_marker_check", _custom_marker)
        result = evaluate_grader(grader, trace)

        # Assert
        self.assertEqual(result.passed, expected_passed)
        self.assertEqual(result.details, expected_details)

    def test_RegisterGrader_EmptyOrWhitespaceName_RaisesValueError(self) -> None:
        # Arrange
        invalid_names = ("", "   ")

        def _noop(
            spec: GraderSpec,
            trace: CanonicalTrace,
            judge: JudgeBackend | None,
        ) -> GraderResult:
            del spec, trace, judge
            return GraderResult(name="noop", grader_type="noop", passed=True)

        # Act & Assert
        for invalid_name in invalid_names:
            with self.subTest(grader_type=invalid_name):
                with self.assertRaises(ValueError):
                    register_grader(invalid_name, _noop)

    def test_RegisterGrader_NonCallableEvaluator_RaisesTypeError(self) -> None:
        # Arrange
        grader_name = "invalid-callable-check"
        non_callable = "not_callable"

        # Act & Assert
        with self.assertRaises(TypeError):
            register_grader(grader_name, non_callable)  # type: ignore[arg-type]

    def test_EvaluateGrader_UnknownGraderType_RaisesValueError(self) -> None:
        # Arrange
        grader = GraderSpec(
            name="unknown-check",
            grader_type="nonexistent_grader_type",
            config={},
            body="Unknown grader type.",
        )
        trace = self._make_trace()

        # Act & Assert
        with self.assertRaises(ValueError):
            evaluate_grader(grader, trace)


class TestLlmGraderAndFactory(_GraderFixtureMixin, unittest.TestCase):
    """Verify get_judge factory, None judge skipping, 3-vote majority, and rate limits."""

    def test_GetJudge_NoneName_DisablesJudgeBackend(self) -> None:
        # Arrange
        expected_judge = None

        # Act
        actual = get_judge("none")

        # Assert
        self.assertIs(actual, expected_judge)

    def test_GetJudge_ValidBackendNames_ReturnsExpectedJudgeType(self) -> None:
        # Arrange
        expected_types: dict[str, type[JudgeBackend]] = {
            "claude": ClaudeCliJudge,
            "agy": AgyCliJudge,
        }

        # Act
        judges = {name: get_judge(name) for name in expected_types}

        # Assert
        for name, expected_cls in expected_types.items():
            with self.subTest(judge=name):
                self.assertIsInstance(judges[name], expected_cls)

    def test_GetJudge_InvalidName_RaisesValueError(self) -> None:
        # Arrange
        invalid_name = "invalid"

        # Act & Assert
        with self.assertRaises(ValueError):
            get_judge(invalid_name)

    def test_EvaluateGrader_LlmWithNoneJudge_SkipsWithEmptyVotesAndZeroCalls(self) -> None:
        # Arrange
        expected_skipped = True
        expected_passed = None
        expected_votes: tuple[bool, ...] = ()
        grader = GraderSpec(
            name="names-stage-2-next",
            grader_type="llm",
            config={"focus": "last_message"},
            body="Passes only when final message names Stage 2 review next.",
        )
        trace = self._make_trace(assistant_final_message="Proceeding to Stage 2 review.")

        # Act
        with mock.patch(
            "subprocess.run",
            side_effect=AssertionError("unexpected subprocess call when judge is None"),
        ):
            result = evaluate_grader(grader, trace, judge=None)

        # Assert
        self.assertEqual(result.skipped, expected_skipped)
        self.assertIs(result.passed, expected_passed)
        self.assertEqual(result.votes, expected_votes)

    def test_EvaluateGrader_LlmThreeVoteMajority_ComputesExpectedVerdict(self) -> None:
        # Arrange
        scenarios: list[tuple[tuple[bool, bool, bool], bool]] = [
            ((True, True, True), True),
            ((True, False, True), True),
            ((True, False, False), False),
            ((False, False, False), False),
        ]
        expected_vote_count = 3
        expected_skipped = False
        grader = GraderSpec(
            name="llm-rubric",
            grader_type="llm",
            config={"focus": "last_message"},
            body="Check that the response explains the fix clearly.",
        )
        trace = self._make_trace(assistant_final_message="Fixed greet.sh to say Good morning.")

        # Act
        outcomes: list[tuple[tuple[bool, bool, bool], GraderResult, FakeVotingJudge, bool]] = []
        for vote_tuple, expected_passed in scenarios:
            fake_judge = FakeVotingJudge(
                outcomes=[JudgeVote(passed=v) for v in vote_tuple],
            )
            result = evaluate_grader(grader, trace, judge=fake_judge)
            outcomes.append((vote_tuple, result, fake_judge, expected_passed))

        # Assert
        for vote_tuple, result, fake_judge, expected_passed in outcomes:
            with self.subTest(votes=vote_tuple):
                self.assertEqual(result.skipped, expected_skipped)
                self.assertEqual(result.passed, expected_passed)
                self.assertEqual(result.votes, vote_tuple)
                self.assertEqual(len(fake_judge.calls), expected_vote_count)

    def test_EvaluateGrader_LlmVoteRaisesRateLimitError_PropagatesImmediately(self) -> None:
        # Arrange
        expected_calls_before_abort = 2
        fake_judge = FakeVotingJudge(
            outcomes=[
                JudgeVote(passed=True),
                RateLimitError("HTTP 429 rate limit exceeded"),
                JudgeVote(passed=True),
            ]
        )
        grader = GraderSpec(
            name="llm-rubric",
            grader_type="llm",
            config={"focus": "last_message"},
            body="Check response.",
        )
        trace = self._make_trace()

        # Act & Assert
        with self.assertRaises(RateLimitError):
            evaluate_grader(grader, trace, judge=fake_judge)
        self.assertEqual(len(fake_judge.calls), expected_calls_before_abort)

    def test_EvaluateGrader_LlmFocusTrace_PassesFullTraceTextToJudge(self) -> None:
        # Arrange
        expected_passed = True
        expected_subject = "FULL TRACE LINE 1\nFULL TRACE LINE 2"
        expected_calls = [
            ("Check full trace.", expected_subject),
            ("Check full trace.", expected_subject),
            ("Check full trace.", expected_subject),
        ]
        fake_judge = FakeVotingJudge(
            outcomes=[JudgeVote(passed=True), JudgeVote(passed=True), JudgeVote(passed=True)]
        )
        grader = GraderSpec(
            name="trace-focus-rubric",
            grader_type="llm",
            config={"focus": "trace"},
            body="Check full trace.",
        )
        trace = self._make_trace(
            assistant_final_message="Short final message",
            full_trace_text=expected_subject,
        )

        # Act
        result = evaluate_grader(grader, trace, judge=fake_judge)

        # Assert
        self.assertEqual(result.passed, expected_passed)
        self.assertEqual(fake_judge.calls, expected_calls)

    def test_EvaluateGrader_LlmFileFocus_JudgesFileContents(self) -> None:
        # Arrange
        fake_judge = FakeVotingJudge(outcomes=[JudgeVote(passed=True)] * 3)
        grader = GraderSpec(
            name="file-focus-rubric",
            grader_type="llm",
            config={"focus": {"source": "file", "path": "out.md"}},
            body="Check file.",
        )
        trace = self._make_trace(workspace_snapshot={"files": {"out.md": "file text"}})

        # Act
        result = evaluate_grader(grader, trace, judge=fake_judge)

        # Assert
        self.assertTrue(result.passed)
        self.assertEqual(fake_judge.calls, [("Check file.", "file text")] * 3)

    def test_EvaluateGrader_LlmFileFocusFileAbsent_FailsWithoutCallingJudge(self) -> None:
        # Arrange
        fake_judge = FakeVotingJudge(outcomes=[JudgeVote(passed=True)])
        grader = GraderSpec(
            name="file-focus-rubric",
            grader_type="llm",
            config={"focus": {"source": "file", "path": "out.md"}},
            body="Check file.",
        )

        # Act
        result = evaluate_grader(grader, self._make_trace(), judge=fake_judge)

        # Assert
        self.assertFalse(result.passed)
        self.assertIn("out.md", result.details)
        self.assertEqual(fake_judge.calls, [])

    def test_EvaluateGrader_LlmInvalidOrEmptyFocus_FailsCleanlyWithoutCallingJudge(self) -> None:
        # Arrange
        expected_passed = False
        expected_skipped = False
        expected_call_count = 0
        expected_error_fragment = "unsupported llm focus"
        invalid_focuses = ("", "workspace_file")
        trace = self._make_trace()

        # Act
        outcomes: list[tuple[str, GraderResult, FakeVotingJudge]] = []
        for focus_value in invalid_focuses:
            fake_judge = FakeVotingJudge(outcomes=[JudgeVote(passed=True)])
            grader = GraderSpec(
                name="bad-focus-rubric",
                grader_type="llm",
                config={"focus": focus_value},
                body="Check rubric.",
            )
            outcomes.append((focus_value, evaluate_grader(grader, trace, judge=fake_judge), fake_judge))

        # Assert
        for focus_value, result, fake_judge in outcomes:
            with self.subTest(focus=focus_value):
                self.assertEqual(result.passed, expected_passed)
                self.assertEqual(result.skipped, expected_skipped)
                self.assertIn(expected_error_fragment, result.details)
                self.assertEqual(len(fake_judge.calls), expected_call_count)

    def test_LoadAndEvaluate_LlmFileFocus_JudgeReceivesSnapshotFileText(self) -> None:
        # Arrange
        expected_judge_subject = "Decision: adopt the stage-2 gate.\n"
        last_message = "Final message that must not reach the judge."
        expected_call_count = 3
        case_dir = self._create_temp_dir() / "llm-file-focus-case"
        (case_dir / "graders").mkdir(parents=True)
        (case_dir / "case.yaml").write_text(
            'schema_version: "1.1"\nname: llm-file-focus-case\n'
            "context:\n  scaffold_script: scaffold.sh\n",
            encoding="utf-8",
        )
        (case_dir / "prompt.md").write_text(
            "---\nmax_turns: 5\nallowed_tools: [Read, Bash]\n---\n\nRecord the decision.\n",
            encoding="utf-8",
        )
        (case_dir / "scaffold.sh").write_text("#!/bin/sh\necho ok\n", encoding="utf-8")
        (case_dir / "graders" / "decision-file.md").write_text(
            "---\n"
            "type: llm\n"
            "focus: {source: file, path: notes/decision.md}\n"
            "---\n"
            "Behavior: the decision file records the adopted gate.\n",
            encoding="utf-8",
        )

        # Act
        try:
            loaded = load_case(case_dir)
        except CaseLoadError as exc:
            self.fail(f"load_case rejected llm file focus: {exc}")
        grader = next(g for g in loaded.graders if g.name == "decision-file")
        fake_judge = FakeVotingJudge(outcomes=[JudgeVote(passed=True) for _ in range(3)])
        trace = self._make_trace(
            assistant_final_message=last_message,
            workspace_snapshot={"files": {"notes/decision.md": expected_judge_subject}},
        )
        result = evaluate_grader(grader, trace, judge=fake_judge)

        # Assert
        self.assertTrue(result.passed)
        self.assertEqual(len(fake_judge.calls), expected_call_count)
        for criteria, subject in fake_judge.calls:
            with self.subTest(criteria=criteria):
                self.assertEqual(subject, expected_judge_subject)

    def test_EvaluateGrader_LlmFileFocusAbsentFromSnapshot_FailsWithoutCallingJudge(self) -> None:
        # Arrange
        expected_passed = False
        expected_skipped = False
        expected_call_count = 0
        expected_error_fragment = "absent from workspace snapshot"
        fake_judge = FakeVotingJudge(
            outcomes=[JudgeVote(passed=True), JudgeVote(passed=True), JudgeVote(passed=True)]
        )
        grader = GraderSpec(
            name="absent-focus-rubric",
            grader_type="llm",
            config={"focus": {"source": "file", "path": "notes/decision.md"}},
            body="Check the decision file.",
        )
        trace = self._make_trace(
            assistant_final_message="Final message that must not reach the judge.",
            workspace_snapshot={"files": {"other.md": "unrelated content"}},
        )

        # Act
        result = evaluate_grader(grader, trace, judge=fake_judge)

        # Assert
        self.assertEqual(result.passed, expected_passed)
        self.assertEqual(result.skipped, expected_skipped)
        self.assertIn(expected_error_fragment, result.details)
        self.assertEqual(len(fake_judge.calls), expected_call_count)

    def test_EvaluateGrader_LlmVotesWithErrors_IncludesVoteErrorsInDetails(self) -> None:
        # Arrange
        expected_passed = False
        first_error = "vote 1 timed out"
        second_error = "vote 2 exited with status 1: crash"
        fake_judge = FakeVotingJudge(
            outcomes=[
                JudgeVote(passed=False, error=first_error),
                JudgeVote(passed=True),
                JudgeVote(passed=False, error=second_error),
            ]
        )
        grader = GraderSpec(
            name="error-details-rubric",
            grader_type="llm",
            config={"focus": "last_message"},
            body="Check rubric.",
        )
        trace = self._make_trace()

        # Act
        result = evaluate_grader(grader, trace, judge=fake_judge)

        # Assert
        self.assertEqual(result.passed, expected_passed)
        self.assertIn(first_error, result.details)
        self.assertIn(second_error, result.details)


class TestJudgeBackendContract(_GraderFixtureMixin, unittest.TestCase):
    """Shared behavioral contract parameterized across voting JudgeBackend impls."""

    def _build_backends(
        self,
        *,
        binary_path: str | None = None,
        timeout_seconds: int = 30,
        host_home: Path | None = None,
    ) -> tuple[JudgeBackend, ...]:
        return (
            FakeVotingJudge(binary_path=binary_path, timeout_seconds=timeout_seconds),
            ClaudeCliJudge(binary_path=binary_path, timeout_seconds=timeout_seconds),
            AgyCliJudge(
                binary_path=binary_path,
                timeout_seconds=timeout_seconds,
                host_home=host_home,
            ),
        )

    def test_JudgeBackend_CheckAvailableExecutable_ReturnsResolvedPath(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        raw_binary = self._write_executable_script(root / "bin" / "judge-cli", "#!/bin/sh\nexit 0\n")
        symlink_binary = root / "linked-judge"
        symlink_binary.symlink_to(raw_binary)
        expected_resolved = raw_binary.resolve()
        host_home = root / "host_home"
        host_home.mkdir()
        backends = self._build_backends(binary_path=str(symlink_binary), host_home=host_home)

        # Act
        resolved_paths: list[tuple[str, Path]] = []
        for backend in backends:
            with self.subTest(judge=backend.name):
                resolved_paths.append((backend.name, backend.check_available()))

        # Assert
        for judge_name, actual_path in resolved_paths:
            with self.subTest(judge=judge_name):
                self.assertEqual(actual_path, expected_resolved)

    def test_JudgeBackend_MissingBinaryPath_RaisesMissingJudgeBinaryError(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        missing_path = "/nonexistent/bin/missing-judge"
        host_home = root / "host_home"
        host_home.mkdir()
        backends = self._build_backends(binary_path=missing_path, host_home=host_home)

        # Act & Assert
        for backend in backends:
            with self.subTest(judge=backend.name):
                with self.assertRaises(MissingJudgeBinaryError):
                    backend.check_available()

    def test_JudgeBackend_PassAndFailOutput_ReturnsMatchingJudgeVote(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        host_home = root / "host_home"
        host_home.mkdir()
        pass_cli = self._make_judge_cli(root / "bin" / "judge-pass", stdout_text="PASS\n")
        fail_cli = self._make_judge_cli(root / "bin" / "judge-fail", stdout_text="FAIL\n")
        expected_pass = True
        expected_fail = False
        pass_backends = self._build_backends(binary_path=str(pass_cli), host_home=host_home)
        fail_backends = self._build_backends(binary_path=str(fail_cli), host_home=host_home)

        # Act
        pass_votes: list[tuple[str, JudgeVote]] = []
        fail_votes: list[tuple[str, JudgeVote]] = []
        for backend in pass_backends:
            with self.subTest(judge=backend.name, case="pass"):
                pass_votes.append((backend.name, backend.vote("Must say hello.", "hello")))
        for backend in fail_backends:
            with self.subTest(judge=backend.name, case="fail"):
                fail_votes.append((backend.name, backend.vote("Must say hello.", "bye")))

        # Assert
        for judge_name, vote in pass_votes:
            with self.subTest(judge=judge_name, case="pass"):
                self.assertEqual(vote.passed, expected_pass)
        for judge_name, vote in fail_votes:
            with self.subTest(judge=judge_name, case="fail"):
                self.assertEqual(vote.passed, expected_fail)

    def test_JudgeBackend_RateLimitInOutput_RaisesRateLimitError(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        host_home = root / "host_home"
        host_home.mkdir()
        stderr_429_cli = self._make_judge_cli(
            root / "bin" / "judge-429",
            stdout_text="",
            stderr_text="Error: HTTP 429 rate limit exceeded\n",
            exit_code=1,
        )
        stdout_usage_cli = self._make_judge_cli(
            root / "bin" / "judge-usage",
            stdout_text="usage limit reached for this account\n",
            stderr_text="",
            exit_code=1,
        )
        backends_429 = self._build_backends(binary_path=str(stderr_429_cli), host_home=host_home)
        backends_usage = self._build_backends(binary_path=str(stdout_usage_cli), host_home=host_home)

        # Act & Assert
        for label, backends in (("stderr_429", backends_429), ("stdout_usage", backends_usage)):
            for backend in backends:
                with self.subTest(judge=backend.name, scenario=label):
                    with self.assertRaises(RateLimitError):
                        backend.vote("Check criteria.", "Check subject.")

    def test_JudgeBackend_MalformedOutput_ReturnsFailVoteWithNonEmptyError(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        host_home = root / "host_home"
        host_home.mkdir()
        malformed_cli = self._make_judge_cli(
            root / "bin" / "judge-malformed",
            stdout_text="I cannot decide without more context.\n",
            exit_code=0,
        )
        expected_passed = False
        backends = self._build_backends(binary_path=str(malformed_cli), host_home=host_home)

        # Act
        votes: list[tuple[str, JudgeVote]] = []
        for backend in backends:
            with self.subTest(judge=backend.name):
                votes.append((backend.name, backend.vote("Check criteria.", "Check subject.")))

        # Assert
        for judge_name, vote in votes:
            with self.subTest(judge=judge_name):
                self.assertEqual(vote.passed, expected_passed)
                self.assertTrue(bool(vote.error.strip()))

    def test_JudgeBackend_SubprocessTimeout_ReturnsFailVoteWithNonEmptyError(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        host_home = root / "host_home"
        host_home.mkdir()
        slow_cli = self._make_judge_cli(
            root / "bin" / "judge-slow",
            stdout_text="PASS\n",
            sleep_seconds=10.0,
        )
        expected_passed = False
        max_allowed_elapsed = 5.0
        backends = self._build_backends(
            binary_path=str(slow_cli),
            timeout_seconds=1,
            host_home=host_home,
        )

        # Act
        results: list[tuple[str, JudgeVote, float]] = []
        for backend in backends:
            with self.subTest(judge=backend.name):
                started = time.monotonic()
                vote = backend.vote("Check criteria.", "Check subject.")
                elapsed = time.monotonic() - started
                results.append((backend.name, vote, elapsed))

        # Assert
        for judge_name, vote, elapsed in results:
            with self.subTest(judge=judge_name):
                self.assertEqual(vote.passed, expected_passed)
                self.assertTrue(bool(vote.error.strip()))
                self.assertLess(elapsed, max_allowed_elapsed)

    def test_JudgeBackend_NonRateLimitNonZeroExit_ReturnsFailVoteWithNonEmptyError(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        host_home = root / "host_home"
        host_home.mkdir()
        stderr_fail_cli = self._make_judge_cli(
            root / "bin" / "judge-nonzero-err",
            stdout_text="",
            stderr_text="internal authentication error\n",
            exit_code=1,
        )
        stdout_pass_nonzero_cli = self._make_judge_cli(
            root / "bin" / "judge-nonzero-pass",
            stdout_text="PASS\n",
            stderr_text="",
            exit_code=2,
        )
        expected_passed = False
        scenarios = (
            ("stderr_error", self._build_backends(binary_path=str(stderr_fail_cli), host_home=host_home)),
            ("nonzero_with_pass_stdout", self._build_backends(binary_path=str(stdout_pass_nonzero_cli), host_home=host_home)),
        )

        # Act
        votes: list[tuple[str, str, JudgeVote]] = []
        for scenario_name, backends in scenarios:
            for backend in backends:
                with self.subTest(judge=backend.name, scenario=scenario_name):
                    votes.append((scenario_name, backend.name, backend.vote("Check criteria.", "Check subject.")))

        # Assert
        for scenario_name, judge_name, vote in votes:
            with self.subTest(judge=judge_name, scenario=scenario_name):
                self.assertEqual(vote.passed, expected_passed)
                self.assertTrue(bool(vote.error.strip()))

    def test_JudgeBackend_SubprocessOSError_RaisesJudgeError(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        host_home = root / "host_home"
        host_home.mkdir()
        cli_path = self._make_judge_cli(root / "bin" / "judge-cli", stdout_text="PASS\n")
        backends: tuple[JudgeBackend, ...] = (
            ClaudeCliJudge(binary_path=str(cli_path)),
            AgyCliJudge(binary_path=str(cli_path), host_home=host_home),
        )

        # Act & Assert
        for backend in backends:
            with self.subTest(judge=backend.name):
                with mock.patch("subprocess.run", side_effect=OSError("exec format error")):
                    with self.assertRaises(JudgeError):
                        backend.vote("Check criteria.", "Check subject.")

    def test_JudgeBackend_BinaryPathNoneOnPath_ResolvesFromPath(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        path_bin = root / "path_bin"
        empty_home = root / "empty_home"
        empty_home.mkdir()
        backends: tuple[JudgeBackend, ...] = (
            ClaudeCliJudge(binary_path=None),
            AgyCliJudge(binary_path=None),
        )
        expected_paths = {
            backend.name: self._write_executable_script(
                path_bin / backend.name,
                "#!/bin/sh\nexit 0\n",
            ).resolve()
            for backend in backends
        }

        # Act
        with mock.patch.dict(os.environ, {"PATH": str(path_bin), "HOME": str(empty_home)}):
            resolved = {backend.name: backend.check_available() for backend in backends}

        # Assert
        for judge_name, expected_path in expected_paths.items():
            with self.subTest(judge=judge_name):
                self.assertEqual(resolved[judge_name], expected_path)

    def test_JudgeBackend_BinaryPathNoneInLocalBin_ResolvesFromLocalBinFallback(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        empty_path_dir = root / "empty_path"
        empty_path_dir.mkdir()
        fake_home = root / "home"
        backends: tuple[JudgeBackend, ...] = (
            ClaudeCliJudge(binary_path=None),
            AgyCliJudge(binary_path=None),
        )
        expected_paths = {
            backend.name: self._write_executable_script(
                fake_home / ".local" / "bin" / backend.name,
                "#!/bin/sh\nexit 0\n",
            ).resolve()
            for backend in backends
        }

        # Act
        with mock.patch.dict(os.environ, {"PATH": str(empty_path_dir), "HOME": str(fake_home)}):
            resolved = {backend.name: backend.check_available() for backend in backends}

        # Assert
        for judge_name, expected_path in expected_paths.items():
            with self.subTest(judge=judge_name):
                self.assertEqual(resolved[judge_name], expected_path)


class TestClaudeCliJudgeBehavior(_GraderFixtureMixin, unittest.TestCase):
    """Verify ClaudeCliJudge CLI flags, model defaults, and environment scrubbing."""

    def test_ClaudeCliJudge_DefaultModel_PassesRequiredFlagsAndStripsApiKey(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        record_path = root / "claude_record.json"
        cli_path = self._make_judge_cli(
            root / "bin" / "claude",
            stdout_text="PASS\n",
            record_path=record_path,
        )
        judge = ClaudeCliJudge(binary_path=str(cli_path))
        criteria_text = "Must name Stage 2 next."
        subject_text = "Moving to Stage 2 review."
        expected_prompt_flag = "-p"
        expected_model_flag = "--model"
        expected_default_model = "haiku"
        expected_format_flag = "--output-format"
        expected_format_value = "text"
        expected_no_persist_flag = "--no-session-persistence"
        forbidden_bare_flag = "--bare"
        forbidden_api_key = "ANTHROPIC_API_KEY"
        expected_passed = True

        # Act
        with mock.patch.dict(os.environ, {forbidden_api_key: "sk-ant-secret"}):
            vote = judge.vote(criteria_text, subject_text)
        recorded = json.loads(record_path.read_text(encoding="utf-8"))
        argv: list[str] = recorded["argv"]
        child_env: dict[str, str] = recorded["env"]

        # Assert
        self.assertEqual(vote.passed, expected_passed)
        self.assertIn(expected_prompt_flag, argv)
        prompt_idx = argv.index(expected_prompt_flag)
        self.assertIn(criteria_text, argv[prompt_idx + 1])
        self.assertIn(subject_text, argv[prompt_idx + 1])
        self._assert_flag_pair(argv, expected_model_flag, expected_default_model)
        self._assert_flag_pair(argv, expected_format_flag, expected_format_value)
        self.assertIn(expected_no_persist_flag, argv)
        self.assertNotIn(forbidden_bare_flag, argv)
        self.assertNotIn(forbidden_api_key, child_env)

    def test_ClaudeCliJudge_CustomModel_PassesConfiguredModel(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        record_path = root / "claude_custom_record.json"
        cli_path = self._make_judge_cli(
            root / "bin" / "claude",
            stdout_text="PASS\n",
            record_path=record_path,
        )
        expected_model_flag = "--model"
        expected_model = "sonnet"
        judge = ClaudeCliJudge(model=expected_model, binary_path=str(cli_path))

        # Act
        judge.vote("Criteria", "Subject")
        recorded = json.loads(record_path.read_text(encoding="utf-8"))
        argv: list[str] = recorded["argv"]

        # Assert
        self._assert_flag_pair(argv, expected_model_flag, expected_model)


class TestAgyCliJudgeBehavior(_GraderFixtureMixin, unittest.TestCase):
    """Verify AgyCliJudge CLI flags, model defaults, and isolated temp HOME."""

    def test_AgyCliJudge_DefaultModelWithHostAuth_IsolatesHomeAndPassesFlags(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        host_home = root / "host_home"
        (host_home / ".gemini" / "antigravity-cli").mkdir(parents=True, exist_ok=True)
        (host_home / ".gemini" / "config").mkdir(parents=True, exist_ok=True)
        (host_home / ".gemini" / "config" / "host_only.json").write_text("{}", encoding="utf-8")
        record_path = root / "agy_record.json"
        cli_path = self._make_judge_cli(
            root / "bin" / "agy",
            stdout_text="PASS\n",
            record_path=record_path,
        )
        judge = AgyCliJudge(timeout_seconds=45, binary_path=str(cli_path), host_home=host_home)
        criteria_text = "Must name Stage 2 next."
        subject_text = "Moving to Stage 2 review."
        expected_format_flag = "--output-format"
        expected_format_value = "text"
        expected_mode_flag = "--mode"
        expected_mode_value = "auto"
        expected_timeout_flag = "--print-timeout"
        expected_model_flag = "--model"
        expected_default_model = "Gemini 4 Hydrogen (Low)"
        expected_prompt_arg_count = 1
        expected_empty_config: list[str] = []
        expected_bool_true = True
        forbidden_api_key = "ANTHROPIC_API_KEY"

        # Act
        with mock.patch.dict(os.environ, {forbidden_api_key: "sk-ant-secret"}):
            vote = judge.vote(criteria_text, subject_text)
        recorded = json.loads(record_path.read_text(encoding="utf-8"))
        argv: list[str] = recorded["argv"]
        child_env: dict[str, str] = recorded["env"]
        child_cwd = Path(recorded["cwd"]).resolve()
        home_state: dict[str, object] = recorded["home_state"]

        # Assert
        self.assertEqual(vote.passed, expected_bool_true)
        self._assert_flag_pair(argv, expected_format_flag, expected_format_value)
        self._assert_flag_pair(argv, expected_mode_flag, expected_mode_value)
        self.assertIn(expected_timeout_flag, argv)
        self._assert_flag_pair(argv, expected_model_flag, expected_default_model)
        prompt_args = [arg for arg in argv if arg.startswith("-p=")]
        self.assertEqual(len(prompt_args), expected_prompt_arg_count)
        self.assertIn(criteria_text, prompt_args[0])
        self.assertIn(subject_text, prompt_args[0])
        self.assertNotIn(forbidden_api_key, child_env)
        self.assertNotEqual(child_env.get("HOME"), str(host_home))
        self.assertEqual(child_cwd, Path(child_env["HOME"]).resolve())
        self.assertEqual(home_state["gemini_config_exists"], expected_bool_true)
        self.assertEqual(home_state["gemini_config_entries"], expected_empty_config)
        self.assertEqual(home_state["antigravity_cli_exists"], expected_bool_true)
        self.assertEqual(home_state["antigravity_cli_is_symlink"], expected_bool_true)

    def test_AgyCliJudge_MissingHostAuthDir_ToleratesAbsenceAndIsolatesHome(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        empty_host_home = root / "empty_host_home"
        empty_host_home.mkdir()
        record_path = root / "agy_empty_host_record.json"
        cli_path = self._make_judge_cli(
            root / "bin" / "agy",
            stdout_text="FAIL\n",
            record_path=record_path,
        )
        expected_passed = False
        expected_bool_true = True
        expected_bool_false = False
        expected_empty_config: list[str] = []
        judge = AgyCliJudge(
            binary_path=str(cli_path),
            host_home=empty_host_home,
        )

        # Act
        vote = judge.vote("Criteria", "Subject")
        recorded = json.loads(record_path.read_text(encoding="utf-8"))
        child_env: dict[str, str] = recorded["env"]
        home_state: dict[str, object] = recorded["home_state"]

        # Assert
        self.assertEqual(vote.passed, expected_passed)
        self.assertNotEqual(child_env.get("HOME"), str(empty_host_home))
        self.assertEqual(home_state["gemini_config_exists"], expected_bool_true)
        self.assertEqual(home_state["gemini_config_entries"], expected_empty_config)
        self.assertEqual(home_state["antigravity_cli_exists"], expected_bool_false)

    def test_AgyCliJudge_CustomModel_PassesConfiguredModel(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        host_home = root / "host_home"
        host_home.mkdir()
        record_path = root / "agy_custom_model_record.json"
        cli_path = self._make_judge_cli(
            root / "bin" / "agy",
            stdout_text="PASS\n",
            record_path=record_path,
        )
        expected_model_flag = "--model"
        expected_model = "Gemini 4 Hydrogen (High)"
        judge = AgyCliJudge(
            model=expected_model,
            binary_path=str(cli_path),
            host_home=host_home,
        )

        # Act
        judge.vote("Criteria", "Subject")
        recorded = json.loads(record_path.read_text(encoding="utf-8"))
        argv: list[str] = recorded["argv"]

        # Assert
        self._assert_flag_pair(argv, expected_model_flag, expected_model)


if __name__ == "__main__":
    unittest.main()
