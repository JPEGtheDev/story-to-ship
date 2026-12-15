"""Data contracts and schema constants for the portable eval runner."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

SCHEMA_VERSION = "1.0"


class RateLimitError(Exception):
    """Raised when a harness or judge encounters an upstream rate limit."""


@dataclass(frozen=True)
class GraderSpec:
    """Definition of a single grader attached to an eval case."""

    name: str
    grader_type: str
    config: dict[str, Any]
    body: str
    arm: str = "with"
    path: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Serialize this GraderSpec to a JSON-compatible dictionary."""
        raise NotImplementedError

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> GraderSpec:
        """Deserialize a GraderSpec from a dictionary representation."""
        raise NotImplementedError


@dataclass(frozen=True)
class CaseSpec:
    """Parsed specification for a single eval case directory."""

    name: str
    schema_version: str
    case_dir: str
    scaffold_script: str
    prompt: str
    max_turns: int
    allowed_tools: tuple[str, ...]
    graders: tuple[GraderSpec, ...]
    description: str = ""
    tags: tuple[str, ...] = ()
    skip: dict[str, Any] | None = None
    bin_label: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Serialize this CaseSpec to a JSON-compatible dictionary."""
        raise NotImplementedError

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CaseSpec:
        """Deserialize a CaseSpec from a dictionary representation."""
        raise NotImplementedError


@dataclass(frozen=True)
class ToolInvocation:
    """Single normalized tool call recorded in a canonical trace."""

    tool: str
    input: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        """Serialize this ToolInvocation to a JSON-compatible dictionary."""
        raise NotImplementedError

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ToolInvocation:
        """Deserialize a ToolInvocation from a dictionary representation."""
        raise NotImplementedError


@dataclass(frozen=True)
class CanonicalTrace:
    """Harness-independent execution trace produced by running an eval arm."""

    case_id: str
    harness: str
    arm: str
    exit_status: int
    tool_invocations: tuple[ToolInvocation, ...]
    assistant_final_message: str
    full_trace_text: str
    rate_limited: bool = False
    timed_out: bool = False
    workspace_snapshot: dict[str, dict[str, str]] | None = None
    duration_seconds: float = 0.0
    schema_version: str = SCHEMA_VERSION

    def to_dict(self) -> dict[str, Any]:
        """Serialize this CanonicalTrace to a JSON-compatible dictionary."""
        raise NotImplementedError

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CanonicalTrace:
        """Deserialize a CanonicalTrace from a dictionary representation."""
        raise NotImplementedError


@dataclass(frozen=True)
class GraderResult:
    """Outcome of running a single grader against a canonical trace."""

    name: str
    grader_type: str
    passed: bool | None
    skipped: bool = False
    details: str = ""
    votes: tuple[bool, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        """Serialize this GraderResult to a JSON-compatible dictionary."""
        raise NotImplementedError

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> GraderResult:
        """Deserialize a GraderResult from a dictionary representation."""
        raise NotImplementedError


@dataclass(frozen=True)
class RunKey:
    """Unique identifier for a single eval run in checkpoints and reports."""

    case_id: str
    harness: str
    arm: str
    run_index: int
    judge: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize this RunKey to a JSON-compatible dictionary."""
        raise NotImplementedError

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RunKey:
        """Deserialize a RunKey from a dictionary representation."""
        raise NotImplementedError


@dataclass(frozen=True)
class CheckpointRecord:
    """Persisted checkpoint entry for one completed or failed eval run."""

    run_key: RunKey
    trace: CanonicalTrace
    grader_results: tuple[GraderResult, ...]
    score: float | None
    passed: bool | None
    unscored: bool
    timestamp: str
    schema_version: str = SCHEMA_VERSION

    def to_dict(self) -> dict[str, Any]:
        """Serialize this CheckpointRecord to a JSON-compatible dictionary."""
        raise NotImplementedError

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CheckpointRecord:
        """Deserialize a CheckpointRecord from a dictionary representation."""
        raise NotImplementedError


@dataclass(frozen=True)
class AggregateReport:
    """Aggregated summary report across all runs in an eval invocation."""

    schema_version: str
    timestamp: str
    threshold: float
    meets_threshold: bool
    total_runs: int
    cases: dict[str, Any]
    summary: dict[str, Any]
    skipped_cases: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        """Serialize this AggregateReport to a JSON-compatible dictionary."""
        raise NotImplementedError

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AggregateReport:
        """Deserialize an AggregateReport from a dictionary representation."""
        raise NotImplementedError
