"""End-to-end CLI tests for tools.story_cost.story_cost."""

from __future__ import annotations

import argparse
from contextlib import redirect_stderr, redirect_stdout
import csv
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.story_cost.jsonl_io import InputError  # noqa: E402
from tools.story_cost.schema import CSV_COLUMNS  # noqa: E402
from tools.story_cost.story_cost import build_parser, main  # noqa: E402

SCRIPT_PATH = REPO_ROOT / "tools" / "story_cost" / "story_cost.py"

EXPECTED_JSONL_KEYS: frozenset[str] = frozenset(
    {
        "story_id",
        "harness",
        "mode",
        "runners",
        "runner_ids",
        "child_dispatches",
        "model_calls",
        "fresh_input_tokens",
        "cache_write_tokens",
        "cache_read_tokens",
        "total_input_tokens",
        "output_tokens",
        "coordinator_share_pct",
        "fix_implementer_dispatches",
        "not_pass_verdicts",
        "verdict_counts",
        "verdict_events",
        "rework_token_share_pct",
        "owner_turns_mentioning_story",
        "wall_clock_minutes",
        "by_agent_model",
        "missing_child_transcripts",
        "malformed_lines",
        "malformed_diagnostics",
    }
)


def _is_plain_ascii(text: str) -> bool:
    """Return True if every character in text has code point <= 127."""
    return all(ord(ch) <= 127 for ch in text)


def _write_json(path: Path, payload: dict[str, object]) -> Path:
    """Write a JSON object to disk."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=True), encoding="utf-8")
    return path


def _write_jsonl(path: Path, lines: list[dict[str, object] | str]) -> Path:
    """Write dict records or raw string lines to a JSONL file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    rendered = [
        json.dumps(item, ensure_ascii=True) if isinstance(item, dict) else item
        for item in lines
    ]
    path.write_text("\n".join(rendered) + "\n", encoding="utf-8")
    return path


def _snapshot_tree(root: Path) -> dict[Path, tuple[int, bytes]]:
    """Capture mtime_ns and raw bytes for every file under root."""
    snapshot: dict[Path, tuple[int, bytes]] = {}
    for file_path in sorted(root.rglob("*")):
        if file_path.is_file():
            stat = file_path.stat()
            snapshot[file_path] = (stat.st_mtime_ns, file_path.read_bytes())
    return snapshot


def _claude_user(
    content: object,
    *,
    timestamp: str = "2026-06-01T10:00:00Z",
) -> dict[str, object]:
    """Build a synthetic Claude user transcript record."""
    return {
        "type": "user",
        "timestamp": timestamp,
        "message": {"role": "user", "content": content},
    }


def _claude_assistant(
    message_id: str,
    model: str,
    *,
    input_tokens: int,
    cache_write_tokens: int,
    cache_read_tokens: int,
    output_tokens: int,
    content: list[dict[str, object]] | None = None,
    timestamp: str = "2026-06-01T10:05:00Z",
) -> dict[str, object]:
    """Build a synthetic Claude assistant transcript record."""
    return {
        "type": "assistant",
        "timestamp": timestamp,
        "message": {
            "id": message_id,
            "model": model,
            "usage": {
                "input_tokens": input_tokens,
                "cache_creation_input_tokens": cache_write_tokens,
                "cache_read_input_tokens": cache_read_tokens,
                "output_tokens": output_tokens,
            },
            "content": (
                content
                if content is not None
                else [{"type": "text", "text": "ok"}]
            ),
        },
    }


def _build_claude_fixture(
    base_dir: Path, *, include_missing_child: bool = False
) -> Path:
    """Create a synthetic Claude Code session directory with coordinator, fix child, and reviewer."""
    session_dir = base_dir / "session-101"
    subagents = session_dir / "subagents"
    subagents.mkdir(parents=True)

    _write_json(
        subagents / "agent-a1.meta.json",
        {"agentType": "story-coordinator", "description": f"Story {'#'}101 coordinator"},
    )
    _write_jsonl(
        subagents / "agent-a1.jsonl",
        [
            _claude_user(
                "Coordinate STORY_NUMBER = 101",
                timestamp="2026-06-01T10:00:00Z",
            ),
            _claude_assistant(
                "msg-coord-1",
                "claude-sonnet-4-6",
                input_tokens=100,
                cache_write_tokens=50,
                cache_read_tokens=200,
                output_tokens=40,
                timestamp="2026-06-01T10:02:00Z",
            ),
        ],
    )

    _write_json(
        subagents / "agent-a2.meta.json",
        {
            "agentType": "implementer",
            "parentAgentId": "a1",
            "description": "Round 1 fix for review findings",
        },
    )
    _write_jsonl(
        subagents / "agent-a2.jsonl",
        [
            _claude_user("Apply fixes", timestamp="2026-06-01T10:03:00Z"),
            _claude_assistant(
                "msg-impl-1",
                "claude-sonnet-4-6-high",
                input_tokens=200,
                cache_write_tokens=100,
                cache_read_tokens=300,
                output_tokens=80,
                timestamp="2026-06-01T10:06:00Z",
            ),
        ],
    )

    _write_json(
        subagents / "agent-a3.meta.json",
        {
            "agentType": "code-quality-reviewer",
            "parentAgentId": "a1",
            "description": f"Review {'#'}101",
        },
    )
    _write_jsonl(
        subagents / "agent-a3.jsonl",
        [
            _claude_user("Review changes", timestamp="2026-06-01T10:07:00Z"),
            _claude_assistant(
                "msg-rev-1",
                "claude-opus-5-5-xhigh",
                input_tokens=150,
                cache_write_tokens=0,
                cache_read_tokens=100,
                output_tokens=60,
                content=[
                    {
                        "type": "tool_use",
                        "name": "SubagentHandback",
                        "input": {
                            "message": "VERDICT: REQUEST CHANGES\nFix edge case."
                        },
                    }
                ],
                timestamp="2026-06-01T10:10:00Z",
            ),
        ],
    )

    if include_missing_child:
        _write_json(
            subagents / "agent-a_missing.meta.json",
            {
                "agentType": "implementer",
                "parentAgentId": "a1",
                "description": "Aborted child",
            },
        )

    _write_jsonl(
        base_dir / "session-101.jsonl",
        [
            _claude_user(
                f"Please ship {'#'}101",
                timestamp="2026-06-01T09:59:00Z",
            ),
            _claude_user(
                f"Unrelated turn for {'#'}999",
                timestamp="2026-06-01T09:59:30Z",
            ),
        ],
    )
    return session_dir


def _ag_user(
    content: str,
    *,
    step_index: int,
    created_at: str,
) -> dict[str, object]:
    """Build a synthetic Antigravity USER_INPUT record."""
    return {
        "source": "USER_EXPLICIT",
        "type": "USER_INPUT",
        "status": "DONE",
        "step_index": step_index,
        "created_at": created_at,
        "content": content,
    }


def _ag_planner(
    *,
    model: str,
    input_tokens: int,
    cache_read_tokens: int,
    output_tokens: int,
    step_index: int,
    created_at: str,
    tool_calls: list[dict[str, object]] | None = None,
    content: str | None = None,
) -> dict[str, object]:
    """Build a synthetic Antigravity PLANNER_RESPONSE record."""
    record: dict[str, object] = {
        "source": "MODEL",
        "type": "PLANNER_RESPONSE",
        "status": "DONE",
        "step_index": step_index,
        "created_at": created_at,
        "model": model,
        "input_tokens": input_tokens,
        "cache_read_tokens": cache_read_tokens,
        "output_tokens": output_tokens,
        "tool_calls": [] if tool_calls is None else tool_calls,
    }
    if content is not None:
        record["content"] = content
    return record


def _ag_generic(
    conv_id: str,
    *,
    step_index: int,
    created_at: str,
) -> dict[str, object]:
    """Build a synthetic Antigravity GENERIC subagent-completion record."""
    return {
        "source": "SYSTEM",
        "type": "GENERIC",
        "status": "DONE",
        "step_index": step_index,
        "created_at": created_at,
        "content": json.dumps({"conversationId": conv_id}, ensure_ascii=True),
    }


def _build_antigravity_fixture(
    base_dir: Path,
    *,
    truncated_root: bool = False,
) -> tuple[Path, Path]:
    """Create a synthetic Antigravity brain directory with depth-1 and depth-2 children."""
    brain_dir = base_dir / "brain"
    root_id = "root-102"
    child1_id = "child-d1"
    child2_id = "child-d2"
    root_tx = brain_dir / root_id / ".system_generated" / "logs" / "transcript.jsonl"
    child1_tx = brain_dir / child1_id / ".system_generated" / "logs" / "transcript.jsonl"
    child2_tx = brain_dir / child2_id / ".system_generated" / "logs" / "transcript.jsonl"

    if truncated_root:
        _write_jsonl(
            root_tx,
            [
                _ag_planner(
                    model="flash-high",
                    input_tokens=120,
                    cache_read_tokens=80,
                    output_tokens=30,
                    step_index=10,
                    created_at="2026-06-02T12:00:00Z",
                ),
                '{"type": "PLANNER_RESPONSE", "model": "flash"',
            ],
        )
        return root_tx, brain_dir

    _write_jsonl(
        root_tx,
        [
            _ag_user(
                "Out of slice turn",
                step_index=5,
                created_at="2026-06-02T11:55:00Z",
            ),
            _ag_user(
                "Run story 102",
                step_index=10,
                created_at="2026-06-02T12:00:00Z",
            ),
            _ag_planner(
                model="flash-high",
                input_tokens=100,
                cache_read_tokens=200,
                output_tokens=40,
                step_index=12,
                created_at="2026-06-02T12:02:00Z",
                tool_calls=[
                    {
                        "name": "invoke_subagent",
                        "args": {
                            "TypeName": "implementer",
                            "Role": "Implementer",
                            "Prompt": "Build feature",
                            "Model": "flash",
                        },
                    }
                ],
            ),
            _ag_generic(
                child1_id,
                step_index=13,
                created_at="2026-06-02T12:05:00Z",
            ),
        ],
    )
    _write_jsonl(
        child1_tx,
        [
            _ag_planner(
                model="flash-medium",
                input_tokens=150,
                cache_read_tokens=50,
                output_tokens=25,
                step_index=1,
                created_at="2026-06-02T12:03:00Z",
                tool_calls=[
                    {
                        "name": "invoke_subagent",
                        "args": {
                            "TypeName": "code-quality-reviewer",
                            "Role": "Reviewer",
                            "Prompt": "Review work",
                            "Model": "pro",
                        },
                    }
                ],
            ),
            _ag_generic(
                child2_id,
                step_index=2,
                created_at="2026-06-02T12:04:00Z",
            ),
        ],
    )
    _write_jsonl(
        child2_tx,
        [
            _ag_planner(
                model="pro-xhigh",
                input_tokens=80,
                cache_read_tokens=20,
                output_tokens=15,
                step_index=1,
                created_at="2026-06-02T12:03:30Z",
                tool_calls=[
                    {
                        "name": "send_message",
                        "args": {
                            "Recipient": child1_id,
                            "Message": "STATUS: GAPS\nMissing test.",
                        },
                    }
                ],
            ),
        ],
    )
    return root_tx, brain_dir


def _run_cli(
    args: list[str],
    *,
    as_module: bool = True,
    cwd: Path = REPO_ROOT,
) -> subprocess.CompletedProcess[str]:
    """Invoke the story_cost CLI as a module or direct script."""
    cmd = (
        [sys.executable, "-m", "tools.story_cost.story_cost", *args]
        if as_module
        else [sys.executable, str(SCRIPT_PATH), *args]
    )
    return subprocess.run(
        cmd,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=False,
    )


class TestCliInvocationsAndFormats(unittest.TestCase):
    """End-to-end tests for script/module invocation and output formats."""

    def test_CliScript_ClaudeFixtureOutsideRepoDefaultJsonl_ExitsZeroWithLosslessRecord(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            session_dir = _build_claude_fixture(tmp_path)
            outside_cwd = tmp_path
            expected_exit = 0
            expected_stderr = ""
            expected_line_count = 1
            expected_story_id = "101"
            expected_harness = "claude-code"
            expected_mode = "running-a-sprint"
            expected_runners = 1
            expected_runner_ids = ["a1:story-coordinator"]
            expected_total_input = 1200
            expected_output = 180
            expected_not_pass = 1
            expected_req_changes = 1
            expected_event_count = 1
            expected_owner_turns = 1
            expected_fix_dispatches = 1
            expected_empty_list: list[object] = []
            expected_malformed_lines = 0

            # Act
            proc = _run_cli(
                ["--claude", str(session_dir)],
                as_module=False,
                cwd=outside_cwd,
            )

            # Assert
            self.assertEqual(proc.returncode, expected_exit, proc.stderr)
            self.assertEqual(proc.stderr, expected_stderr)
            lines = proc.stdout.strip().splitlines()
            self.assertEqual(len(lines), expected_line_count)
            record = json.loads(lines[0])
            self.assertEqual(set(record.keys()), EXPECTED_JSONL_KEYS)
            self.assertNotIn("top_limiter", record)
            self.assertEqual(record["story_id"], expected_story_id)
            self.assertEqual(record["harness"], expected_harness)
            self.assertEqual(record["mode"], expected_mode)
            self.assertEqual(record["runners"], expected_runners)
            self.assertEqual(record["runner_ids"], expected_runner_ids)
            self.assertEqual(record["total_input_tokens"], expected_total_input)
            self.assertEqual(record["output_tokens"], expected_output)
            self.assertEqual(record["not_pass_verdicts"], expected_not_pass)
            self.assertEqual(
                record["verdict_counts"]["REQUEST CHANGES"], expected_req_changes
            )
            self.assertEqual(len(record["verdict_events"]), expected_event_count)
            self.assertGreater(len(record["by_agent_model"]), 0)
            self.assertEqual(
                record["fix_implementer_dispatches"], expected_fix_dispatches
            )
            self.assertEqual(
                record["owner_turns_mentioning_story"], expected_owner_turns
            )
            self.assertEqual(record["missing_child_transcripts"], expected_empty_list)
            self.assertEqual(record["malformed_lines"], expected_malformed_lines)
            self.assertEqual(record["malformed_diagnostics"], expected_empty_list)

    def test_CliModule_ClaudeFixtureDefaultJsonl_ExitsZeroWithStoryRecord(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            session_dir = _build_claude_fixture(Path(tmp_dir))
            expected_exit = 0
            expected_stderr = ""
            expected_story_id = "101"
            expected_harness = "claude-code"

            # Act
            proc = _run_cli(["--claude", str(session_dir)], as_module=True)

            # Assert
            self.assertEqual(proc.returncode, expected_exit, proc.stderr)
            self.assertEqual(proc.stderr, expected_stderr)
            record = json.loads(proc.stdout.strip())
            self.assertEqual(record["story_id"], expected_story_id)
            self.assertEqual(record["harness"], expected_harness)

    def test_CliModule_AntigravityFixtureStepSliceJsonl_ExitsZeroWithLosslessRecord(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            root_tx, brain_dir = _build_antigravity_fixture(Path(tmp_dir))
            expected_exit = 0
            expected_stderr = ""
            expected_line_count = 1
            expected_story_id = "102"
            expected_harness = "antigravity"
            expected_mode = "direct"
            expected_cache_write = 0
            expected_fresh = 330
            expected_cache_read = 270
            expected_total_input = 600
            expected_output = 80
            expected_not_pass = 1
            expected_gaps = 1
            expected_owner_turns = 1

            # Act
            proc = _run_cli(
                [
                    "--antigravity",
                    str(root_tx),
                    "--brain-dir",
                    str(brain_dir),
                    "--story",
                    "102",
                    "--start-step",
                    "10",
                    "--end-step",
                    "20",
                ],
                as_module=True,
            )

            # Assert
            self.assertEqual(proc.returncode, expected_exit, proc.stderr)
            self.assertEqual(proc.stderr, expected_stderr)
            lines = proc.stdout.strip().splitlines()
            self.assertEqual(len(lines), expected_line_count)
            record = json.loads(lines[0])
            self.assertEqual(set(record.keys()), EXPECTED_JSONL_KEYS)
            self.assertNotIn("top_limiter", record)
            self.assertEqual(record["story_id"], expected_story_id)
            self.assertEqual(record["harness"], expected_harness)
            self.assertEqual(record["mode"], expected_mode)
            self.assertEqual(record["cache_write_tokens"], expected_cache_write)
            self.assertEqual(record["fresh_input_tokens"], expected_fresh)
            self.assertEqual(record["cache_read_tokens"], expected_cache_read)
            self.assertEqual(record["total_input_tokens"], expected_total_input)
            self.assertEqual(record["output_tokens"], expected_output)
            self.assertEqual(record["not_pass_verdicts"], expected_not_pass)
            self.assertEqual(record["verdict_counts"]["GAPS"], expected_gaps)
            self.assertEqual(
                record["owner_turns_mentioning_story"], expected_owner_turns
            )

    def test_CliModule_ClaudeFixtureCsvFormat_EmitsExactCsvColumnsAndRow(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            session_dir = _build_claude_fixture(Path(tmp_dir))
            expected_exit = 0
            expected_row_count = 2
            expected_header = list(CSV_COLUMNS)
            expected_story_id = "101"
            expected_runner_ids = "a1:story-coordinator"
            expected_req_changes = "1"

            # Act
            proc = _run_cli(
                ["--claude", str(session_dir), "--format", "csv"],
                as_module=True,
            )

            # Assert
            self.assertEqual(proc.returncode, expected_exit, proc.stderr)
            rows = list(csv.reader(io.StringIO(proc.stdout)))
            self.assertEqual(len(rows), expected_row_count)
            self.assertEqual(rows[0], expected_header)
            row_map = dict(zip(rows[0], rows[1]))
            self.assertEqual(row_map["story_id"], expected_story_id)
            self.assertEqual(row_map["runner_ids"], expected_runner_ids)
            self.assertEqual(row_map["verdict_request_changes"], expected_req_changes)

    def test_CliScript_AntigravityOutsideRepoTableFormat_ExitsZeroWithPlainAsciiTable(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            root_tx, brain_dir = _build_antigravity_fixture(tmp_path)
            outside_cwd = tmp_path
            expected_exit = 0
            expected_header_token = "story_id"
            expected_harness_token = "antigravity"
            expected_row_token = "root-102"

            # Act
            proc = _run_cli(
                [
                    "--antigravity",
                    str(root_tx),
                    "--brain-dir",
                    str(brain_dir),
                    "--format",
                    "table",
                ],
                as_module=False,
                cwd=outside_cwd,
            )

            # Assert
            self.assertEqual(proc.returncode, expected_exit, proc.stderr)
            self.assertTrue(_is_plain_ascii(proc.stdout))
            self.assertIn(expected_header_token, proc.stdout)
            self.assertIn(expected_harness_token, proc.stdout)
            self.assertIn(expected_row_token, proc.stdout)


class TestCliStoryFiltering(unittest.TestCase):
    """End-to-end tests for --story filtering behavior."""

    def test_CliModule_ClaudeMatchingStoryFilter_EmitsOnlySelectedStory(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            session_dir = Path(tmp_dir) / "session-multi"
            subagents = session_dir / "subagents"
            subagents.mkdir(parents=True)
            _write_json(
                subagents / "agent-r1.meta.json",
                {"agentType": "story-coordinator", "description": f"Story {'#'}701"},
            )
            _write_jsonl(
                subagents / "agent-r1.jsonl",
                [_claude_user("Run STORY_NUMBER = 701")],
            )
            _write_json(
                subagents / "agent-r2.meta.json",
                {"agentType": "story-coordinator", "description": f"Story {'#'}702"},
            )
            _write_jsonl(
                subagents / "agent-r2.jsonl",
                [_claude_user("Run STORY_NUMBER = 702")],
            )
            expected_exit = 0
            expected_line_count = 1
            expected_story_id = "702"

            # Act
            proc = _run_cli(
                ["--claude", str(session_dir), "--story", "702"],
                as_module=True,
            )

            # Assert
            self.assertEqual(proc.returncode, expected_exit, proc.stderr)
            lines = proc.stdout.strip().splitlines()
            self.assertEqual(len(lines), expected_line_count)
            self.assertEqual(json.loads(lines[0])["story_id"], expected_story_id)

    def test_CliModule_ClaudeNonMatchingStoryFilterJsonl_ExitsZeroWithEmptyStdout(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            session_dir = _build_claude_fixture(Path(tmp_dir))
            expected_exit = 0
            expected_stdout = ""

            # Act
            proc = _run_cli(
                ["--claude", str(session_dir), "--story", "999"],
                as_module=True,
            )

            # Assert
            self.assertEqual(proc.returncode, expected_exit, proc.stderr)
            self.assertEqual(proc.stdout, expected_stdout)

    def test_CliModule_ClaudeNonMatchingStoryFilterCsv_ExitsZeroWithHeaderOnly(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            session_dir = _build_claude_fixture(Path(tmp_dir))
            expected_exit = 0
            expected_stdout = ",".join(CSV_COLUMNS) + "\n"

            # Act
            proc = _run_cli(
                ["--claude", str(session_dir), "--story", "999", "--format", "csv"],
                as_module=True,
            )

            # Assert
            self.assertEqual(proc.returncode, expected_exit, proc.stderr)
            self.assertEqual(proc.stdout, expected_stdout)


class TestCliFlagValidation(unittest.TestCase):
    """End-to-end tests for CLI flag validation and exit code 2 diagnostics."""

    def test_CliModule_NeitherHarnessGiven_ExitsTwoWithAsciiStderr(self) -> None:
        # Arrange
        args: list[str] = []
        expected_exit = 2
        expected_stdout = ""

        # Act
        proc = _run_cli(args, as_module=True)

        # Assert
        self.assertEqual(proc.returncode, expected_exit)
        self.assertEqual(proc.stdout, expected_stdout)
        self.assertTrue(proc.stderr.strip())
        self.assertTrue(_is_plain_ascii(proc.stderr))

    def test_CliModule_BothHarnessesGiven_ExitsTwoWithAsciiStderr(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            session_dir = _build_claude_fixture(tmp_path)
            root_tx, brain_dir = _build_antigravity_fixture(tmp_path)
            args = [
                "--claude",
                str(session_dir),
                "--antigravity",
                str(root_tx),
                "--brain-dir",
                str(brain_dir),
            ]
            expected_exit = 2
            expected_stdout = ""

            # Act
            proc = _run_cli(args, as_module=True)

            # Assert
            self.assertEqual(proc.returncode, expected_exit)
            self.assertEqual(proc.stdout, expected_stdout)
            self.assertTrue(proc.stderr.strip())
            self.assertTrue(_is_plain_ascii(proc.stderr))

    def test_CliModule_AntigravityWithoutBrainDir_ExitsTwoWithAsciiStderr(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            root_tx, _ = _build_antigravity_fixture(Path(tmp_dir))
            args = ["--antigravity", str(root_tx)]
            expected_exit = 2
            expected_stdout = ""

            # Act
            proc = _run_cli(args, as_module=True)

            # Assert
            self.assertEqual(proc.returncode, expected_exit)
            self.assertEqual(proc.stdout, expected_stdout)
            self.assertTrue(proc.stderr.strip())
            self.assertTrue(_is_plain_ascii(proc.stderr))

    def test_CliModule_ClaudeWithBrainDir_ExitsTwoWithAsciiStderr(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            session_dir = _build_claude_fixture(tmp_path)
            args = ["--claude", str(session_dir), "--brain-dir", str(tmp_path)]
            expected_exit = 2
            expected_stdout = ""

            # Act
            proc = _run_cli(args, as_module=True)

            # Assert
            self.assertEqual(proc.returncode, expected_exit)
            self.assertEqual(proc.stdout, expected_stdout)
            self.assertTrue(proc.stderr.strip())
            self.assertTrue(_is_plain_ascii(proc.stderr))

    def test_CliModule_ClaudeWithStartStep_ExitsTwoWithAsciiStderr(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            session_dir = _build_claude_fixture(Path(tmp_dir))
            args = ["--claude", str(session_dir), "--start-step", "1"]
            expected_exit = 2
            expected_stdout = ""

            # Act
            proc = _run_cli(args, as_module=True)

            # Assert
            self.assertEqual(proc.returncode, expected_exit)
            self.assertEqual(proc.stdout, expected_stdout)
            self.assertTrue(proc.stderr.strip())
            self.assertTrue(_is_plain_ascii(proc.stderr))

    def test_CliModule_ClaudeWithEndStep_ExitsTwoWithAsciiStderr(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            session_dir = _build_claude_fixture(Path(tmp_dir))
            args = ["--claude", str(session_dir), "--end-step", "10"]
            expected_exit = 2
            expected_stdout = ""

            # Act
            proc = _run_cli(args, as_module=True)

            # Assert
            self.assertEqual(proc.returncode, expected_exit)
            self.assertEqual(proc.stdout, expected_stdout)
            self.assertTrue(proc.stderr.strip())
            self.assertTrue(_is_plain_ascii(proc.stderr))

    def test_CliModule_AntigravityInvertedStepRange_ExitsTwoWithAsciiStderr(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            missing_tx = tmp_path / "missing-transcript.jsonl"
            missing_brain = tmp_path / "missing-brain"
            args = [
                "--antigravity",
                str(missing_tx),
                "--brain-dir",
                str(missing_brain),
                "--start-step",
                "20",
                "--end-step",
                "10",
            ]
            expected_exit = 2
            expected_stdout = ""

            # Act
            proc = _run_cli(args, as_module=True)

            # Assert
            self.assertEqual(proc.returncode, expected_exit)
            self.assertEqual(proc.stdout, expected_stdout)
            self.assertIn("--start-step", proc.stderr)
            self.assertIn("--end-step", proc.stderr)
            self.assertTrue(_is_plain_ascii(proc.stderr))

    def test_CliModule_EmptyPathFlags_ExitsTwoNamingFlagWithAsciiStderr(
        self,
    ) -> None:
        # Arrange
        cases = [
            (["--claude", ""], "--claude"),
            (["--claude", "   "], "--claude"),
            (["--antigravity", "", "--brain-dir", "/tmp/brain"], "--antigravity"),
            (["--antigravity", "/tmp/tx.jsonl", "--brain-dir", "   "], "--brain-dir"),
        ]

        # Act & Assert
        for args, expected_flag in cases:
            proc = _run_cli(args, as_module=True)
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(proc.stdout, "")
            self.assertIn(expected_flag, proc.stderr)
            self.assertTrue(_is_plain_ascii(proc.stderr))

    def test_CliModule_InvalidFormatValue_ExitsTwoWithAsciiStderr(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            session_dir = _build_claude_fixture(Path(tmp_dir))
            args = ["--claude", str(session_dir), "--format", "xml"]
            expected_exit = 2
            expected_stdout = ""

            # Act
            proc = _run_cli(args, as_module=True)

            # Assert
            self.assertEqual(proc.returncode, expected_exit)
            self.assertEqual(proc.stdout, expected_stdout)
            self.assertTrue(proc.stderr.strip())
            self.assertTrue(_is_plain_ascii(proc.stderr))


class TestCliErrorHandlingAndReadOnly(unittest.TestCase):
    """End-to-end tests for missing paths, truncation diagnosis, --recover, and immutability."""

    def test_CliModule_MissingClaudePath_ExitsTwoWithPathOnStderr(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            missing_dir = Path(tmp_dir) / "does-not-exist"
            expected_exit = 2
            expected_stdout = ""
            expected_path_text = str(missing_dir)

            # Act
            proc = _run_cli(["--claude", str(missing_dir)], as_module=True)

            # Assert
            self.assertEqual(proc.returncode, expected_exit)
            self.assertEqual(proc.stdout, expected_stdout)
            self.assertIn(expected_path_text, proc.stderr)
            self.assertTrue(_is_plain_ascii(proc.stderr))

    def test_CliModule_NonAsciiClaudePath_ExitsTwoWithEscapedAsciiStderr(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            non_ascii_dir = Path(tmp_dir) / "caf\u00e9"

            # Act
            proc = _run_cli(["--claude", str(non_ascii_dir)], as_module=True)

            # Assert
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(proc.stdout, "")
            self.assertTrue(proc.stderr.isascii())
            self.assertIn("caf?", proc.stderr)

    def test_CliModule_MissingAntigravityTranscript_ExitsTwoWithPathOnStderr(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            brain_dir = tmp_path / "brain"
            brain_dir.mkdir()
            missing_tx = tmp_path / "missing-transcript.jsonl"
            expected_exit = 2
            expected_stdout = ""
            expected_path_text = str(missing_tx)

            # Act
            proc = _run_cli(
                ["--antigravity", str(missing_tx), "--brain-dir", str(brain_dir)],
                as_module=True,
            )

            # Assert
            self.assertEqual(proc.returncode, expected_exit)
            self.assertEqual(proc.stdout, expected_stdout)
            self.assertIn(expected_path_text, proc.stderr)
            self.assertTrue(_is_plain_ascii(proc.stderr))

    def test_CliModule_NonAsciiClaudePath_ExitsTwoWithEscapedAsciiStderr(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            non_ascii_dir = Path(tmp_dir) / "caf\u00e9"

            # Act
            proc = _run_cli(["--claude", str(non_ascii_dir)], as_module=True)

            # Assert
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(proc.stdout, "")
            self.assertTrue(proc.stderr.isascii())
            self.assertIn("caf?", proc.stderr)

    def test_CliModule_TruncatedJsonlStrict_ExitsTwoWithDiagnosticAndLeavesFilesUnchanged(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            root_tx, brain_dir = _build_antigravity_fixture(
                tmp_path, truncated_root=True
            )
            before_snapshot = _snapshot_tree(tmp_path)
            expected_exit = 2
            expected_stdout = ""
            expected_path_text = str(root_tx)
            expected_line_text = "2"
            expected_kind_text = "eof_truncation"

            # Act
            proc = _run_cli(
                ["--antigravity", str(root_tx), "--brain-dir", str(brain_dir)],
                as_module=True,
            )

            # Assert
            after_snapshot = _snapshot_tree(tmp_path)
            self.assertEqual(proc.returncode, expected_exit)
            self.assertEqual(proc.stdout, expected_stdout)
            self.assertIn(expected_path_text, proc.stderr)
            self.assertIn(expected_line_text, proc.stderr)
            self.assertIn(expected_kind_text, proc.stderr)
            self.assertTrue(_is_plain_ascii(proc.stderr))
            self.assertEqual(after_snapshot, before_snapshot)

    def test_CliModule_TruncatedJsonlRecover_ExitsZeroRecordsDiagnosticAndLeavesFilesUnchanged(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            root_tx, brain_dir = _build_antigravity_fixture(
                tmp_path, truncated_root=True
            )
            before_snapshot = _snapshot_tree(tmp_path)
            expected_exit = 0
            expected_malformed_lines = 1
            expected_diag_count = 1
            expected_diag_line = 2
            expected_diag_kind = "eof_truncation"
            expected_diag_path = str(root_tx)

            # Act
            proc = _run_cli(
                [
                    "--antigravity",
                    str(root_tx),
                    "--brain-dir",
                    str(brain_dir),
                    "--recover",
                ],
                as_module=True,
            )

            # Assert
            after_snapshot = _snapshot_tree(tmp_path)
            self.assertEqual(proc.returncode, expected_exit, proc.stderr)
            record = json.loads(proc.stdout.strip())
            self.assertEqual(record["malformed_lines"], expected_malformed_lines)
            self.assertEqual(len(record["malformed_diagnostics"]), expected_diag_count)
            diag = record["malformed_diagnostics"][0]
            self.assertEqual(diag["path"], expected_diag_path)
            self.assertEqual(diag["line"], expected_diag_line)
            self.assertEqual(diag["kind"], expected_diag_kind)
            self.assertEqual(after_snapshot, before_snapshot)


class TestCliMissingChildAndProgrammaticMain(unittest.TestCase):
    """End-to-end tests for missing-child degradation and direct main(argv) API."""

    def test_CliModule_MissingChildTranscript_ExitsZeroWarnsStderrAndRecordsMissingId(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            session_dir = _build_claude_fixture(
                Path(tmp_dir), include_missing_child=True
            )
            expected_exit = 0
            expected_missing_id = "a_missing"

            # Act
            proc = _run_cli(["--claude", str(session_dir)], as_module=True)

            # Assert
            self.assertEqual(proc.returncode, expected_exit, proc.stderr)
            self.assertIn("warning: ", proc.stderr)
            self.assertIn(expected_missing_id, proc.stderr)
            self.assertTrue(_is_plain_ascii(proc.stderr))
            record = json.loads(proc.stdout.strip())
            self.assertIn(expected_missing_id, record["missing_child_transcripts"])

    def test_BuildParser_DefaultInvocation_DefinesExpectedCliFlags(self) -> None:
        # Arrange
        parser = build_parser()

        # Act
        claude_args = parser.parse_args(
            ["--claude", "session-dir", "--story", "101", "--format", "csv", "--recover"]
        )
        ag_args = parser.parse_args(
            [
                "--antigravity",
                "tx.jsonl",
                "--brain-dir",
                "brain",
                "--start-step",
                "1",
                "--end-step",
                "5",
                "--format",
                "table",
            ]
        )

        # Assert
        self.assertIsInstance(parser, argparse.ArgumentParser)
        self.assertEqual(claude_args.claude, "session-dir")
        self.assertEqual(claude_args.story, "101")
        self.assertEqual(claude_args.output_format, "csv")
        self.assertTrue(claude_args.recover)
        self.assertEqual(ag_args.antigravity, "tx.jsonl")
        self.assertEqual(ag_args.brain_dir, "brain")
        self.assertEqual(ag_args.start_step, 1)
        self.assertEqual(ag_args.end_step, 5)
        self.assertEqual(ag_args.output_format, "table")

    def test_Main_HelpFlag_ReturnsZeroInt(self) -> None:
        # Arrange
        stdout_buf = io.StringIO()
        stderr_buf = io.StringIO()

        # Act
        with redirect_stdout(stdout_buf), redirect_stderr(stderr_buf):
            rc = main(["--help"])

        # Assert
        self.assertIs(type(rc), int)
        self.assertEqual(rc, 0)
        self.assertIn("--claude", stdout_buf.getvalue())

    def test_Main_ValidClaudeSession_ReturnsZeroIntAndEmitsJsonl(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            session_dir = _build_claude_fixture(Path(tmp_dir))
            expected_code = 0
            expected_story_id = "101"
            stdout_buf = io.StringIO()
            stderr_buf = io.StringIO()

            # Act
            with redirect_stdout(stdout_buf), redirect_stderr(stderr_buf):
                rc = main(["--claude", str(session_dir)])

            # Assert
            self.assertIs(type(rc), int)
            self.assertEqual(rc, expected_code)
            self.assertEqual(
                json.loads(stdout_buf.getvalue().strip())["story_id"],
                expected_story_id,
            )

    def test_Main_MissingClaudeSession_ReturnsTwoIntAndWritesDiagnostic(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            missing_dir = Path(tmp_dir) / "missing-session"
            expected_code = 2
            expected_path_text = str(missing_dir)
            stdout_buf = io.StringIO()
            stderr_buf = io.StringIO()

            # Act
            with redirect_stdout(stdout_buf), redirect_stderr(stderr_buf):
                rc = main(["--claude", str(missing_dir)])

            # Assert
            self.assertIs(type(rc), int)
            self.assertEqual(rc, expected_code)
            self.assertIn(expected_path_text, stderr_buf.getvalue())
            self.assertTrue(_is_plain_ascii(stderr_buf.getvalue()))

    def test_Main_NonAsciiInputErrorFromAdapter_EscapesStderrToPlainAscii(
        self,
    ) -> None:
        # Arrange
        stdout_buf = io.StringIO()
        stderr_buf = io.StringIO()

        # Act
        with (
            mock.patch(
                "tools.story_cost.story_cost.collect_claude",
                side_effect=InputError("Unreadable caf\u00e9"),
            ),
            redirect_stdout(stdout_buf),
            redirect_stderr(stderr_buf),
        ):
            rc = main(["--claude", "session-dir"])

        # Assert
        self.assertEqual(rc, 2)
        self.assertTrue(stderr_buf.getvalue().isascii())
        self.assertIn("caf?", stderr_buf.getvalue())


if __name__ == "__main__":
    unittest.main()
