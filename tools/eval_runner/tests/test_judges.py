"""Unit tests for LLM judge backends and subprocess execution."""

from __future__ import annotations

import errno
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.eval_runner.contracts import RateLimitError
from tools.eval_runner.judges import (
    AgyCliJudge,
    ClaudeCliJudge,
    JudgeBackend,
    JudgeError,
    JudgeVote,
)


class _JudgeTestMixin:
    """Shared builders for isolated fake judge executables and temp directories."""

    def _create_temp_dir(self) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return Path(tmp.name)

    def _write_fake_judge_cli(
        self,
        directory: Path,
        name: str = "fake-judge",
        stdout_text: str = "PASS\n",
        stderr_text: str = "",
        exit_code: int = 0,
        record_path: Path | None = None,
    ) -> Path:
        """Create an executable Python script mimicking a judge CLI."""
        script_path = directory / name
        record_expr = repr(str(record_path)) if record_path is not None else "None"
        body = (
            "#!/usr/bin/env python3\n"
            "import json\n"
            "import os\n"
            "import sys\n"
            "from pathlib import Path\n\n"
            f"record_file = {record_expr}\n"
            "stdin_data = sys.stdin.read()\n"
            "if record_file is not None:\n"
            "    payload = {\n"
            "        'argv': sys.argv[1:],\n"
            "        'stdin': stdin_data,\n"
            "        'has_api_key': 'ANTHROPIC_API_KEY' in os.environ,\n"
            "    }\n"
            "    Path(record_file).write_text(json.dumps(payload), encoding='utf-8')\n"
            f"sys.stdout.write({stdout_text!r})\n"
            f"sys.stderr.write({stderr_text!r})\n"
            f"sys.exit({exit_code})\n"
        )
        script_path.write_text(body, encoding="utf-8")
        script_path.chmod(0o755)
        return script_path

    def _make_judge(
        self,
        backend_name: str,
        binary_path: Path,
        host_home: Path,
    ) -> JudgeBackend:
        """Construct the named judge backend pointing at isolated paths."""
        if backend_name == "claude":
            return ClaudeCliJudge(binary_path=str(binary_path))
        if backend_name == "agy":
            return AgyCliJudge(binary_path=str(binary_path), host_home=host_home)
        raise ValueError(f"unexpected backend: {backend_name!r}")


class TestClaudeCliJudgeLargePrompt(unittest.TestCase, _JudgeTestMixin):
    """Tests for ClaudeCliJudge large prompt delivery via stdin."""

    def test_ClaudeCliJudge_LargePromptPass_DeliveredViaStdinAndReturnsPass(
        self,
    ) -> None:
        # Arrange
        tmp_dir = self._create_temp_dir()
        record_path = tmp_dir / "record.json"
        expected_stdout = "PASS\n"
        fake_bin = self._write_fake_judge_cli(
            tmp_dir,
            name="claude",
            stdout_text=expected_stdout,
            record_path=record_path,
        )
        judge = ClaudeCliJudge(binary_path=str(fake_bin))
        criteria = "Verify the implementation covers every requirement."
        subject = "A" * (250 * 1024)
        expected_vote = JudgeVote(passed=True, raw_output=expected_stdout, error="")

        # Act
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "secret-key"}):
            vote = judge.vote(criteria, subject)

        # Assert
        self.assertEqual(vote, expected_vote)
        recorded = json.loads(record_path.read_text(encoding="utf-8"))
        self.assertFalse(recorded["has_api_key"])
        self.assertTrue(all(subject not in arg for arg in recorded["argv"]))
        self.assertIn(criteria, recorded["stdin"])
        self.assertIn(subject, recorded["stdin"])

    def test_ClaudeCliJudge_LargePromptFail_DeliveredViaStdinAndReturnsFail(
        self,
    ) -> None:
        # Arrange
        tmp_dir = self._create_temp_dir()
        record_path = tmp_dir / "record.json"
        expected_stdout = "FAIL\n"
        fake_bin = self._write_fake_judge_cli(
            tmp_dir,
            name="claude",
            stdout_text=expected_stdout,
            record_path=record_path,
        )
        judge = ClaudeCliJudge(binary_path=str(fake_bin))
        criteria = "Verify no regressions were introduced."
        subject = "B" * (250 * 1024)
        expected_vote = JudgeVote(passed=False, raw_output=expected_stdout, error="")

        # Act
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "secret-key"}):
            vote = judge.vote(criteria, subject)

        # Assert
        self.assertEqual(vote, expected_vote)
        recorded = json.loads(record_path.read_text(encoding="utf-8"))
        self.assertFalse(recorded["has_api_key"])
        self.assertTrue(all(subject not in arg for arg in recorded["argv"]))
        self.assertIn(criteria, recorded["stdin"])
        self.assertIn(subject, recorded["stdin"])


class TestAgyCliJudgeOsErrors(unittest.TestCase, _JudgeTestMixin):
    """Tests for AgyCliJudge OS error handling including E2BIG."""

    def test_AgyCliJudge_LargePromptE2big_ReturnsFailedVoteWithE2bigError(
        self,
    ) -> None:
        # Arrange
        tmp_dir = self._create_temp_dir()
        fake_bin = self._write_fake_judge_cli(tmp_dir, name="agy")
        host_home = tmp_dir / "host-home"
        host_home.mkdir()
        judge = AgyCliJudge(binary_path=str(fake_bin), host_home=host_home)
        criteria = "Evaluate large output."
        subject = "x" * (250 * 1024)
        expected_raw = ""
        expected_error_token = "e2big"

        # Act
        with mock.patch(
            "tools.eval_runner.judges.subprocess.run",
            side_effect=OSError(errno.E2BIG, "Argument list too long"),
        ):
            vote = judge.vote(criteria, subject)

        # Assert
        self.assertFalse(vote.passed)
        self.assertEqual(vote.raw_output, expected_raw)
        self.assertIn(expected_error_token, vote.error.lower())

    def test_AgyCliJudge_NonE2bigOsError_RaisesJudgeError(self) -> None:
        # Arrange
        tmp_dir = self._create_temp_dir()
        fake_bin = self._write_fake_judge_cli(tmp_dir, name="agy")
        host_home = tmp_dir / "host-home"
        host_home.mkdir()
        judge = AgyCliJudge(binary_path=str(fake_bin), host_home=host_home)

        # Act & Assert
        with mock.patch(
            "tools.eval_runner.judges.subprocess.run",
            side_effect=OSError(errno.EACCES, "Permission denied"),
        ):
            with self.assertRaises(JudgeError):
                judge.vote("c", "s")


class TestJudgeBehaviorPreservation(unittest.TestCase, _JudgeTestMixin):
    """Tests preserving existing behavior for ClaudeCliJudge and AgyCliJudge."""

    def _run_normal_prompt_case(
        self,
        backend_name: str,
        stdout_text: str,
        expected_passed: bool,
    ) -> None:
        # Arrange
        tmp_dir = self._create_temp_dir()
        fake_bin = self._write_fake_judge_cli(
            tmp_dir,
            name=backend_name,
            stdout_text=stdout_text,
        )
        host_home = tmp_dir / "host-home"
        host_home.mkdir()
        judge = self._make_judge(backend_name, fake_bin, host_home)
        expected_vote = JudgeVote(
            passed=expected_passed,
            raw_output=stdout_text,
            error="",
        )

        # Act
        vote = judge.vote("Criteria text", "Subject text")

        # Assert
        self.assertEqual(vote, expected_vote)

    def _run_malformed_output_case(self, backend_name: str) -> None:
        # Arrange
        tmp_dir = self._create_temp_dir()
        malformed_stdout = "MAYBE\n"
        fake_bin = self._write_fake_judge_cli(
            tmp_dir,
            name=backend_name,
            stdout_text=malformed_stdout,
        )
        host_home = tmp_dir / "host-home"
        host_home.mkdir()
        judge = self._make_judge(backend_name, fake_bin, host_home)
        expected_error_substring = "malformed judge output"

        # Act
        vote = judge.vote("Criteria text", "Subject text")

        # Assert
        self.assertFalse(vote.passed)
        self.assertEqual(vote.raw_output, malformed_stdout)
        self.assertIn(expected_error_substring, vote.error)

    def _run_nonzero_exit_case(self, backend_name: str) -> None:
        # Arrange
        tmp_dir = self._create_temp_dir()
        fake_bin = self._write_fake_judge_cli(
            tmp_dir,
            name=backend_name,
            stdout_text="",
            stderr_text="boom",
            exit_code=1,
        )
        host_home = tmp_dir / "host-home"
        host_home.mkdir()
        judge = self._make_judge(backend_name, fake_bin, host_home)
        expected_error_substring = "exited with status 1"

        # Act
        vote = judge.vote("Criteria text", "Subject text")

        # Assert
        self.assertFalse(vote.passed)
        self.assertIn(expected_error_substring, vote.error)

    def _run_timeout_case(self, backend_name: str) -> None:
        # Arrange
        tmp_dir = self._create_temp_dir()
        fake_bin = self._write_fake_judge_cli(tmp_dir, name=backend_name)
        host_home = tmp_dir / "host-home"
        host_home.mkdir()
        judge = self._make_judge(backend_name, fake_bin, host_home)
        expected_error_substring = "timed out"

        # Act
        with mock.patch(
            "tools.eval_runner.judges.subprocess.run",
            side_effect=subprocess.TimeoutExpired(cmd=[str(fake_bin)], timeout=120),
        ):
            vote = judge.vote("Criteria text", "Subject text")

        # Assert
        self.assertFalse(vote.passed)
        self.assertIn(expected_error_substring, vote.error)

    def _run_rate_limit_case(self, backend_name: str) -> None:
        # Arrange
        tmp_dir = self._create_temp_dir()
        fake_bin = self._write_fake_judge_cli(
            tmp_dir,
            name=backend_name,
            stdout_text="",
            stderr_text="HTTP 429 rate limit exceeded",
            exit_code=1,
        )
        host_home = tmp_dir / "host-home"
        host_home.mkdir()
        judge = self._make_judge(backend_name, fake_bin, host_home)

        # Act & Assert
        with self.assertRaises(RateLimitError):
            judge.vote("Criteria text", "Subject text")

    def _run_api_key_stripped_case(self, backend_name: str) -> None:
        # Arrange
        tmp_dir = self._create_temp_dir()
        fake_bin = self._write_fake_judge_cli(tmp_dir, name=backend_name)
        host_home = tmp_dir / "host-home"
        host_home.mkdir()
        judge = self._make_judge(backend_name, fake_bin, host_home)
        completed = subprocess.CompletedProcess(
            args=[str(fake_bin)],
            returncode=0,
            stdout="PASS\n",
            stderr="",
        )

        # Act
        with (
            mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "should-be-stripped"}),
            mock.patch(
                "tools.eval_runner.judges.subprocess.run",
                return_value=completed,
            ) as mock_run,
        ):
            judge.vote("Criteria text", "Subject text")

        # Assert
        child_env = mock_run.call_args.kwargs["env"]
        self.assertNotIn("ANTHROPIC_API_KEY", child_env)

    def test_ClaudeCliJudge_NormalPromptPass_ReturnsPassVote(self) -> None:
        self._run_normal_prompt_case("claude", "PASS\n", expected_passed=True)

    def test_ClaudeCliJudge_NormalPromptFail_ReturnsFailVote(self) -> None:
        self._run_normal_prompt_case("claude", "FAIL\n", expected_passed=False)

    def test_AgyCliJudge_NormalPromptPass_ReturnsPassVote(self) -> None:
        self._run_normal_prompt_case("agy", "PASS\n", expected_passed=True)

    def test_AgyCliJudge_NormalPromptFail_ReturnsFailVote(self) -> None:
        self._run_normal_prompt_case("agy", "FAIL\n", expected_passed=False)

    def test_ClaudeCliJudge_MalformedOutput_ReturnsMalformedError(self) -> None:
        self._run_malformed_output_case("claude")

    def test_AgyCliJudge_MalformedOutput_ReturnsMalformedError(self) -> None:
        self._run_malformed_output_case("agy")

    def test_ClaudeCliJudge_NonZeroExit_ReturnsExitStatusError(self) -> None:
        self._run_nonzero_exit_case("claude")

    def test_AgyCliJudge_NonZeroExit_ReturnsExitStatusError(self) -> None:
        self._run_nonzero_exit_case("agy")

    def test_ClaudeCliJudge_Timeout_ReturnsTimedOutError(self) -> None:
        self._run_timeout_case("claude")

    def test_AgyCliJudge_Timeout_ReturnsTimedOutError(self) -> None:
        self._run_timeout_case("agy")

    def test_ClaudeCliJudge_RateLimitOutput_RaisesRateLimitError(self) -> None:
        self._run_rate_limit_case("claude")

    def test_AgyCliJudge_RateLimitOutput_RaisesRateLimitError(self) -> None:
        self._run_rate_limit_case("agy")

    def test_ClaudeCliJudge_AnthropicApiKeySet_StripsKeyFromChildEnv(self) -> None:
        self._run_api_key_stripped_case("claude")

    def test_AgyCliJudge_AnthropicApiKeySet_StripsKeyFromChildEnv(self) -> None:
        self._run_api_key_stripped_case("agy")


if __name__ == "__main__":
    unittest.main()
