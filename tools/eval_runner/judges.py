"""Large Language Model (LLM) judge backend interfaces and CLI implementations for eval grading."""

from __future__ import annotations

import errno
import os
import re
import subprocess
import tempfile
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .contracts import (
    RateLimitError,
    coerce_text,
    is_rate_limited,
    resolve_cli_binary,
)
from .process_tree import run_tree

_DEFAULT_CLAUDE_MODEL = "haiku"
_DEFAULT_AGY_MODEL = "Gemini 4 Hydrogen (Low)"
_DEFAULT_TIMEOUT_SECONDS = 120
_DEFAULT_JUDGE_MODELS = {"claude": _DEFAULT_CLAUDE_MODEL, "agy": _DEFAULT_AGY_MODEL}
_PROVIDER_ERROR_RE = re.compile(r"API Error: (\d{3})(?!\d)")


class JudgeError(RuntimeError):
    """Base error raised for LLM judge backend failures."""


class MissingJudgeBinaryError(JudgeError):
    """Raised when a required judge CLI binary cannot be located."""


@dataclass(frozen=True)
class JudgeVote:
    """Single binary vote returned by an LLM judge backend."""

    passed: bool
    raw_output: str = ""
    error: str = ""


class JudgeBackend(ABC):
    """Abstract base class for LLM judge backends."""

    name: str

    @abstractmethod
    def check_available(self) -> Path:
        """Return the resolved path to the judge CLI binary or raise."""
        raise NotImplementedError

    @abstractmethod
    def vote(self, criteria: str, subject: str) -> JudgeVote:
        """Evaluate subject against criteria and return a JudgeVote."""
        raise NotImplementedError


def default_judge_model(name: str) -> str:
    """Return the default model name for the named judge backend."""
    if name not in _DEFAULT_JUDGE_MODELS:
        raise ValueError(f"unsupported judge backend: {name!r}")
    return _DEFAULT_JUDGE_MODELS[name]


def _build_judge_prompt(criteria: str, subject: str) -> str:
    """Format the evaluation prompt instructing the judge to output PASS or FAIL."""
    return (
        "You are a strict binary eval grader. Evaluate the subject against the criteria.\n"
        "Respond with a single word on its own line: PASS or FAIL.\n\n"
        f"Criteria:\n{criteria}\n\n"
        f"Subject:\n{subject}\n"
    )


def _build_sanitized_env(home_dir: Path | None = None) -> dict[str, str]:
    """Build a child environment with ANTHROPIC_API_KEY stripped and optional HOME override."""
    env = dict(os.environ)
    env.pop("ANTHROPIC_API_KEY", None)
    if home_dir is not None:
        env["HOME"] = str(home_dir)
    return env


def _provider_error_status(text: str) -> int | None:
    """Return the first provider HTTP status of 400 or more printed as an API Error, or None."""
    for match in _PROVIDER_ERROR_RE.finditer(text):
        status = int(match.group(1))
        if status >= 400:
            return status
    return None


def _parse_verdict(stdout_text: str, provider_status: int | None = None) -> JudgeVote:
    """Parse a strict standalone PASS/FAIL verdict line from judge stdout.

    A provider error status replaces the output text in the recorded error.
    """
    verdicts = {
        line.strip().upper()
        for line in stdout_text.splitlines()
        if line.strip().upper() in ("PASS", "FAIL")
    }
    if verdicts == {"PASS"}:
        return JudgeVote(passed=True, raw_output=stdout_text)
    if verdicts == {"FAIL"}:
        return JudgeVote(passed=False, raw_output=stdout_text)
    return JudgeVote(
        passed=False,
        raw_output=stdout_text,
        error=(
            f"malformed judge output: provider error {provider_status}"
            if provider_status is not None
            else f"malformed judge output: {stdout_text!r}"
        ),
    )


def _run_judge_subprocess(
    judge_name: str,
    cmd: list[str],
    env: dict[str, str],
    timeout_seconds: int,
    cwd: Path | None = None,
    stdin_text: str | None = None,
) -> JudgeVote:
    """Execute a judge CLI command, handling timeouts, E2BIG, rate limits, and verdict parsing."""
    stdin_kwargs: dict[str, Any] = (
        {"input": stdin_text}
        if stdin_text is not None
        else {"stdin": subprocess.DEVNULL}
    )
    try:
        proc = run_tree(
            cmd,
            cwd=cwd,
            env=env,
            timeout=timeout_seconds,
            **stdin_kwargs,
        )
    except subprocess.TimeoutExpired as exc:
        return JudgeVote(
            passed=False,
            raw_output=coerce_text(exc.stdout),
            error=f"{judge_name} judge subprocess timed out after {timeout_seconds}s",
        )
    except OSError as exc:
        if exc.errno == errno.E2BIG:
            return JudgeVote(
                passed=False,
                raw_output="",
                error=f"{judge_name} judge prompt exceeded OS argument limit (E2BIG): {exc}",
            )
        raise JudgeError(f"failed to execute {judge_name} judge binary: {exc}") from exc

    stdout_text = proc.stdout or ""
    stderr_text = proc.stderr or ""
    combined = f"{stdout_text}\n{stderr_text}"
    if is_rate_limited(combined):
        raise RateLimitError(f"{judge_name} judge rate limit encountered")

    provider_status = _provider_error_status(combined)
    if proc.returncode != 0:
        if provider_status is not None:
            detail = f"provider error {provider_status}"
        else:
            detail = stderr_text.strip() or stdout_text.strip() or "no output"
        return JudgeVote(
            passed=False,
            raw_output=stdout_text,
            error=f"{judge_name} judge exited with status {proc.returncode}: {detail}",
        )

    return _parse_verdict(stdout_text, provider_status)


class _CliJudgeBase(JudgeBackend):
    """Shared CLI configuration and binary resolution for subprocess judge backends."""

    def __init__(
        self,
        model: str | None = None,
        timeout_seconds: int = _DEFAULT_TIMEOUT_SECONDS,
        binary_path: str | None = None,
    ) -> None:
        """Initialize common CLI judge settings."""
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.binary_path = binary_path

    def check_available(self) -> Path:
        """Return the resolved path to this judge's CLI binary."""
        return resolve_cli_binary(self.name, self.binary_path, MissingJudgeBinaryError)


class ClaudeCliJudge(_CliJudgeBase):
    """LLM judge backend backed by the Claude Code CLI."""

    name = "claude"

    def vote(self, criteria: str, subject: str) -> JudgeVote:
        """Evaluate subject against criteria using the Claude Code CLI."""
        binary = self.check_available()
        judge_prompt = _build_judge_prompt(criteria, subject)
        cmd = [
            str(binary),
            "-p",
            "--model",
            self.model or _DEFAULT_CLAUDE_MODEL,
            "--no-session-persistence",
            "--output-format",
            "text",
        ]
        env = _build_sanitized_env()
        return _run_judge_subprocess(
            self.name,
            cmd,
            env,
            self.timeout_seconds,
            stdin_text=judge_prompt,
        )


class AgyCliJudge(_CliJudgeBase):
    """LLM judge backend backed by the Antigravity CLI."""

    name = "agy"

    def __init__(
        self,
        model: str | None = None,
        timeout_seconds: int = _DEFAULT_TIMEOUT_SECONDS,
        binary_path: str | None = None,
        host_home: Path | None = None,
    ) -> None:
        """Initialize the Antigravity CLI judge configuration."""
        super().__init__(
            model=model,
            timeout_seconds=timeout_seconds,
            binary_path=binary_path,
        )
        self.host_home = host_home

    def vote(self, criteria: str, subject: str) -> JudgeVote:
        """Evaluate subject against criteria using the Antigravity CLI.

        agy text mode requires -p=<prompt> on argv; oversized prompts hitting
        E2BIG return a structured failed JudgeVote rather than crashing the eval batch.
        """
        binary = self.check_available()
        judge_prompt = _build_judge_prompt(criteria, subject)
        cmd = [
            str(binary),
            "--output-format",
            "text",
            "--mode",
            "auto",
            "--print-timeout",
            f"{self.timeout_seconds}s",
            "--model",
            self.model or _DEFAULT_AGY_MODEL,
            f"-p={judge_prompt}",
        ]
        host_home = self.host_home if self.host_home is not None else Path.home()
        auth_src = host_home / ".gemini" / "antigravity-cli"

        with tempfile.TemporaryDirectory(prefix="eval-agy-judge-") as tmp_home:
            tmp_home_path = Path(tmp_home)
            gemini_dir = tmp_home_path / ".gemini"
            (gemini_dir / "config").mkdir(parents=True, exist_ok=True)
            if auth_src.exists():
                (gemini_dir / "antigravity-cli").symlink_to(
                    auth_src,
                    target_is_directory=auth_src.is_dir(),
                )
            env = _build_sanitized_env(home_dir=tmp_home_path)
            return _run_judge_subprocess(
                self.name,
                cmd,
                env,
                self.timeout_seconds,
                cwd=tmp_home_path,
            )


_JUDGE_CLASSES: dict[str, type[_CliJudgeBase]] = {
    "claude": ClaudeCliJudge,
    "agy": AgyCliJudge,
}


def get_judge(
    name: str,
    model: str | None = None,
    timeout_seconds: int = _DEFAULT_TIMEOUT_SECONDS,
    binary_path: str | None = None,
) -> JudgeBackend | None:
    """Resolve and construct a judge backend by name, or return None."""
    if name == "none":
        return None
    judge_cls = _JUDGE_CLASSES.get(name)
    if judge_cls is None:
        raise ValueError(f"unsupported judge backend: {name!r}")
    return judge_cls(
        model=model,
        timeout_seconds=timeout_seconds,
        binary_path=binary_path,
    )
