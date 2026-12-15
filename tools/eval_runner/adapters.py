"""Harness adapter interfaces, registry stubs, and trace normalizer stubs."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

from .contracts import CanonicalTrace, CaseSpec
from .scaffold import StagedWorkspace


class AdapterError(RuntimeError):
    """Base error raised for harness adapter failures."""


class UnsupportedAdapterError(AdapterError):
    """Raised when an unknown harness adapter name is requested."""


class MissingBinaryError(AdapterError):
    """Raised when a required harness CLI binary cannot be located."""


@dataclass(frozen=True)
class RunOptions:
    """Execution options passed to a harness adapter run."""

    repo_root: Path
    timeout_seconds: int = 300
    model: str | None = None
    binary_path: str | None = None


class HarnessAdapter(ABC):
    """Abstract base class for eval harness execution adapters."""

    name: str

    @abstractmethod
    def check_available(self, binary_path: str | None = None) -> Path:
        """Return the resolved path to the harness CLI binary or raise."""
        raise NotImplementedError

    @abstractmethod
    def run(
        self,
        case: CaseSpec,
        staged: StagedWorkspace,
        arm: str,
        options: RunOptions,
    ) -> CanonicalTrace:
        """Execute an eval case arm in a staged workspace and return a trace."""
        raise NotImplementedError


class ClaudeAdapter(HarnessAdapter):
    """Harness adapter stub for the Claude Code CLI."""

    name = "claude"

    def check_available(self, binary_path: str | None = None) -> Path:
        """Return the resolved path to the claude binary."""
        raise NotImplementedError

    def run(
        self,
        case: CaseSpec,
        staged: StagedWorkspace,
        arm: str,
        options: RunOptions,
    ) -> CanonicalTrace:
        """Execute an eval case arm using the Claude Code CLI."""
        raise NotImplementedError


class AgyAdapter(HarnessAdapter):
    """Harness adapter stub for the Antigravity CLI."""

    name = "agy"

    def check_available(self, binary_path: str | None = None) -> Path:
        """Return the resolved path to the agy binary."""
        raise NotImplementedError

    def run(
        self,
        case: CaseSpec,
        staged: StagedWorkspace,
        arm: str,
        options: RunOptions,
    ) -> CanonicalTrace:
        """Execute an eval case arm using the Antigravity CLI."""
        raise NotImplementedError


def register_adapter(adapter: HarnessAdapter) -> None:
    """Register a harness adapter instance by name."""
    raise NotImplementedError


def get_adapter(name: str) -> HarnessAdapter:
    """Return the registered harness adapter for name."""
    raise NotImplementedError


def list_adapters() -> tuple[str, ...]:
    """Return the sorted names of registered harness adapters."""
    raise NotImplementedError


def is_rate_limited(text: str) -> bool:
    """Return whether raw harness output indicates an upstream rate limit."""
    raise NotImplementedError
