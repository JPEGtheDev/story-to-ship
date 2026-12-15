"""LLM judge backend interfaces and CLI implementations for eval grading."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

from .contracts import RateLimitError

_DEFAULT_CLAUDE_MODEL = "haiku"
_DEFAULT_AGY_MODEL = "Gemini 4 Hydrogen (Low)"
_DEFAULT_TIMEOUT_SECONDS = 120
_RATE_LIMIT_RE = re.compile(
    r"(?<!\d)429(?!\d)|rate[\s_-]?limit|quota[\s_-]?exceeded|usage[\s_-]?limit|too many requests",
    re.IGNORECASE,
)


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


def _is_executable_file(path: Path) -> bool:
    """Return True when path is an existing executable regular file."""
    return path.is_file() and os.access(path, os.X_OK)


def _resolve_on_path(executable: str) -> Path | None:
    """Resolve an executable name on PATH, returning None if absent or non-executable."""
    located = shutil.which(executable)
    if located is None:
        return None
    located_path = Path(located)
    return located_path.resolve() if _is_executable_file(located_path) else None


def _resolve_explicit_binary(name: str, binary_path: str) -> Path:
    """Resolve an explicit binary path or executable name, raising if unavailable."""
    if not binary_path:
        raise MissingJudgeBinaryError(f"missing {name} judge binary: empty path")
    if "/" in binary_path or os.sep in binary_path:
        candidate = Path(binary_path)
        resolved = candidate.resolve() if _is_executable_file(candidate) else None
    else:
        resolved = _resolve_on_path(binary_path)
    if resolved is None:
        raise MissingJudgeBinaryError(f"missing {name} judge binary: {binary_path}")
    return resolved


def _resolve_judge_binary(name: str, binary_path: str | None) -> Path:
    """Resolve explicit binary_path or locate name on PATH or ~/.local/bin."""
    if binary_path is not None:
        return _resolve_explicit_binary(name, binary_path)

    resolved = _resolve_on_path(name)
    if resolved is not None:
        return resolved

    fallback = Path.home() / ".local" / "bin" / name
    if _is_executable_file(fallback):
        return fallback.resolve()

    raise MissingJudgeBinaryError(f"missing {name} judge binary on PATH or {fallback}")


def _coerce_text(raw: str | bytes | None) -> str:
    """Convert optional subprocess output to str using UTF-8 replacement."""
    if raw is None:
        return ""
    if isinstance(raw, bytes):
        return raw.decode("utf-8", errors="replace")
    return raw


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


def _parse_verdict(stdout_text: str) -> JudgeVote:
    """Parse a strict standalone PASS/FAIL verdict line from judge stdout."""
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
        error=f"malformed judge output: {stdout_text!r}",
    )


def _run_judge_subprocess(
    judge_name: str,
    cmd: list[str],
    env: dict[str, str],
    timeout_seconds: int,
) -> JudgeVote:
    """Execute a judge CLI command, handling timeouts, rate limits, and verdict parsing."""
    try:
        proc = subprocess.run(
            cmd,
            stdin=subprocess.DEVNULL,
            env=env,
            timeout=timeout_seconds,
            capture_output=True,
            text=True,
            errors="replace",
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        return JudgeVote(
            passed=False,
            raw_output=_coerce_text(exc.stdout),
            error=f"{judge_name} judge subprocess timed out after {timeout_seconds}s",
        )

    stdout_text = proc.stdout or ""
    stderr_text = proc.stderr or ""
    combined = f"{stdout_text}\n{stderr_text}"
    if _RATE_LIMIT_RE.search(combined):
        raise RateLimitError(f"{judge_name} judge rate limit encountered")

    if proc.returncode != 0:
        detail = stderr_text.strip() or stdout_text.strip() or "no output"
        return JudgeVote(
            passed=False,
            raw_output=stdout_text,
            error=f"{judge_name} judge exited with status {proc.returncode}: {detail}",
        )

    return _parse_verdict(stdout_text)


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
        return _resolve_judge_binary(self.name, self.binary_path)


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
            judge_prompt,
            "--model",
            self.model or _DEFAULT_CLAUDE_MODEL,
            "--no-session-persistence",
            "--output-format",
            "text",
        ]
        env = _build_sanitized_env()
        return _run_judge_subprocess(self.name, cmd, env, self.timeout_seconds)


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
        """Evaluate subject against criteria using the Antigravity CLI."""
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
                (gemini_dir / "antigravity-cli").symlink_to(auth_src)
            env = _build_sanitized_env(home_dir=tmp_home_path)
            return _run_judge_subprocess(self.name, cmd, env, self.timeout_seconds)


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
