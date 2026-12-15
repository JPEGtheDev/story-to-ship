"""LLM judge backend interfaces and stub implementations for eval grading."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path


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


class ClaudeCliJudge(JudgeBackend):
    """LLM judge backend stub backed by the Claude Code CLI."""

    name = "claude"

    def __init__(
        self,
        model: str | None = None,
        timeout_seconds: int = 120,
        binary_path: str | None = None,
    ) -> None:
        """Initialize the Claude CLI judge configuration."""
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.binary_path = binary_path

    def check_available(self) -> Path:
        """Return the resolved path to the claude CLI binary."""
        raise NotImplementedError

    def vote(self, criteria: str, subject: str) -> JudgeVote:
        """Evaluate subject against criteria using the Claude Code CLI."""
        raise NotImplementedError


class AgyCliJudge(JudgeBackend):
    """LLM judge backend stub backed by the Antigravity CLI."""

    name = "agy"

    def __init__(
        self,
        model: str | None = None,
        timeout_seconds: int = 120,
        binary_path: str | None = None,
        host_home: Path | None = None,
    ) -> None:
        """Initialize the Antigravity CLI judge configuration."""
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.binary_path = binary_path
        self.host_home = host_home

    def check_available(self) -> Path:
        """Return the resolved path to the agy CLI binary."""
        raise NotImplementedError

    def vote(self, criteria: str, subject: str) -> JudgeVote:
        """Evaluate subject against criteria using the Antigravity CLI."""
        raise NotImplementedError


def get_judge(
    name: str,
    model: str | None = None,
    timeout_seconds: int = 120,
    binary_path: str | None = None,
) -> JudgeBackend | None:
    """Resolve and construct a judge backend by name, or return None."""
    raise NotImplementedError
