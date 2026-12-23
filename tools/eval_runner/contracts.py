"""Data contracts and schema constants for the portable eval runner."""

from __future__ import annotations

import copy
import os
import re
import shutil
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from types import MappingProxyType
from typing import Any

SCHEMA_VERSION = "1.0"

REGEX_FLAG_MAP: MappingProxyType[str, int] = MappingProxyType(
    {
        "i": re.IGNORECASE,
        "m": re.MULTILINE,
        "s": re.DOTALL,
        "x": re.VERBOSE,
    }
)
RATE_LIMIT_RE = re.compile(
    r"(?<!\d)429(?!\d)|rate[\s_-]?limit|quota[\s_-]?exceeded|usage[\s_-]?limit|too many requests",
    re.IGNORECASE,
)


def is_rate_limited(text: str) -> bool:
    """Return whether raw harness or judge output indicates an upstream rate limit."""
    return bool(text) and RATE_LIMIT_RE.search(text) is not None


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


def resolve_cli_binary(
    binary_name: str,
    binary_path: Path | str | None,
    error_cls: type[Exception],
) -> Path:
    """Resolve explicit binary_path or locate binary_name on PATH or ~/.local/bin."""
    if binary_path is not None:
        raw_path = os.fspath(binary_path)
        if not raw_path:
            raise error_cls(f"missing {binary_name} binary: empty path")
        if "/" in raw_path or os.sep in raw_path:
            candidate = Path(raw_path)
            if _is_executable_file(candidate):
                return candidate.resolve()
            raise error_cls(f"missing {binary_name} binary: {raw_path}")
        resolved = _resolve_on_path(raw_path)
        if resolved is not None:
            return resolved
        raise error_cls(f"missing {binary_name} binary: {raw_path}")

    resolved = _resolve_on_path(binary_name)
    if resolved is not None:
        return resolved

    fallback = Path.home() / ".local" / "bin" / binary_name
    if _is_executable_file(fallback):
        return fallback.resolve()

    raise error_cls(f"missing {binary_name} binary on PATH or {fallback}")


def coerce_text(value: str | bytes | None) -> str:
    """Convert optional subprocess output to str using UTF-8 replacement."""
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def file_reference_path(value: Any) -> str | None:
    """Return the path of a {source: file, path: ...} reference, or None if value is not one."""
    if not isinstance(value, dict) or value.get("source") != "file":
        return None
    path = value.get("path")
    if not isinstance(path, str) or not path.strip():
        return None
    return path


def utc_timestamp_now() -> str:
    """Return the current UTC timestamp formatted as ISO-8601 with Z suffix."""
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def build_isolated_child_env(
    home_dir: Path,
    base_env: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Build sanitized child environment with HOME, <home_dir>/bin on PATH, and no API key."""
    env = dict(os.environ if base_env is None else base_env)
    env.pop("ANTHROPIC_API_KEY", None)
    env["HOME"] = str(home_dir)
    bin_dir = str(Path(home_dir) / "bin")
    existing_path = env.get("PATH", "")
    env["PATH"] = f"{bin_dir}{os.pathsep}{existing_path}" if existing_path else bin_dir
    return env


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
        return {
            "name": self.name,
            "grader_type": self.grader_type,
            "config": copy.deepcopy(self.config),
            "body": self.body,
            "arm": self.arm,
            "path": self.path,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> GraderSpec:
        """Deserialize a GraderSpec from a dictionary representation."""
        return cls(
            name=str(data["name"]),
            grader_type=str(data["grader_type"]),
            config=copy.deepcopy(dict(data["config"])),
            body=str(data["body"]),
            arm=str(data.get("arm", "with")),
            path=str(data.get("path", "")),
        )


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
        return {
            "name": self.name,
            "schema_version": self.schema_version,
            "case_dir": self.case_dir,
            "scaffold_script": self.scaffold_script,
            "prompt": self.prompt,
            "max_turns": self.max_turns,
            "allowed_tools": list(self.allowed_tools),
            "graders": [grader.to_dict() for grader in self.graders],
            "description": self.description,
            "tags": list(self.tags),
            "skip": copy.deepcopy(self.skip) if self.skip is not None else None,
            "bin_label": self.bin_label,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CaseSpec:
        """Deserialize a CaseSpec from a dictionary representation."""
        raw_skip = data.get("skip")
        return cls(
            name=str(data["name"]),
            schema_version=str(data["schema_version"]),
            case_dir=str(data["case_dir"]),
            scaffold_script=str(data["scaffold_script"]),
            prompt=str(data["prompt"]),
            max_turns=int(data["max_turns"]),
            allowed_tools=tuple(str(item) for item in data["allowed_tools"]),
            graders=tuple(GraderSpec.from_dict(item) for item in data["graders"]),
            description=str(data.get("description", "")),
            tags=tuple(str(item) for item in data.get("tags", ())),
            skip=copy.deepcopy(dict(raw_skip)) if raw_skip is not None else None,
            bin_label=str(data.get("bin_label", "")),
        )


@dataclass(frozen=True)
class ToolInvocation:
    """Single normalized tool call recorded in a canonical trace."""

    tool: str
    input: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        """Serialize this ToolInvocation to a JSON-compatible dictionary."""
        return {
            "tool": self.tool,
            "input": copy.deepcopy(self.input),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ToolInvocation:
        """Deserialize a ToolInvocation from a dictionary representation."""
        return cls(
            tool=str(data["tool"]),
            input=copy.deepcopy(dict(data["input"])),
        )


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
        return {
            "case_id": self.case_id,
            "harness": self.harness,
            "arm": self.arm,
            "exit_status": self.exit_status,
            "tool_invocations": [inv.to_dict() for inv in self.tool_invocations],
            "assistant_final_message": self.assistant_final_message,
            "full_trace_text": self.full_trace_text,
            "rate_limited": self.rate_limited,
            "timed_out": self.timed_out,
            "workspace_snapshot": (
                copy.deepcopy(self.workspace_snapshot)
                if self.workspace_snapshot is not None
                else None
            ),
            "duration_seconds": self.duration_seconds,
            "schema_version": self.schema_version,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CanonicalTrace:
        """Deserialize a CanonicalTrace from a dictionary representation."""
        raw_snapshot = data.get("workspace_snapshot")
        return cls(
            case_id=str(data["case_id"]),
            harness=str(data["harness"]),
            arm=str(data["arm"]),
            exit_status=int(data["exit_status"]),
            tool_invocations=tuple(
                ToolInvocation.from_dict(item) for item in data["tool_invocations"]
            ),
            assistant_final_message=str(data["assistant_final_message"]),
            full_trace_text=str(data["full_trace_text"]),
            rate_limited=bool(data.get("rate_limited", False)),
            timed_out=bool(data.get("timed_out", False)),
            workspace_snapshot=(
                copy.deepcopy(dict(raw_snapshot)) if raw_snapshot is not None else None
            ),
            duration_seconds=float(data.get("duration_seconds", 0.0)),
            schema_version=str(data.get("schema_version", SCHEMA_VERSION)),
        )


def is_trace_error(trace: CanonicalTrace) -> bool:
    """Return whether a canonical trace indicates a timeout or non-zero exit."""
    return bool(trace.timed_out or trace.exit_status != 0)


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
        return {
            "name": self.name,
            "grader_type": self.grader_type,
            "passed": self.passed,
            "skipped": self.skipped,
            "details": self.details,
            "votes": list(self.votes),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> GraderResult:
        """Deserialize a GraderResult from a dictionary representation."""
        raw_passed = data["passed"]
        return cls(
            name=str(data["name"]),
            grader_type=str(data["grader_type"]),
            passed=bool(raw_passed) if raw_passed is not None else None,
            skipped=bool(data.get("skipped", False)),
            details=str(data.get("details", "")),
            votes=tuple(bool(vote) for vote in data.get("votes", ())),
        )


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
        return {
            "case_id": self.case_id,
            "harness": self.harness,
            "arm": self.arm,
            "run_index": self.run_index,
            "judge": self.judge,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RunKey:
        """Deserialize a RunKey from a dictionary representation."""
        return cls(
            case_id=str(data["case_id"]),
            harness=str(data["harness"]),
            arm=str(data["arm"]),
            run_index=int(data["run_index"]),
            judge=str(data["judge"]),
        )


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
        return {
            "run_key": self.run_key.to_dict(),
            "trace": self.trace.to_dict(),
            "grader_results": [result.to_dict() for result in self.grader_results],
            "score": self.score,
            "passed": self.passed,
            "unscored": self.unscored,
            "timestamp": self.timestamp,
            "schema_version": self.schema_version,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CheckpointRecord:
        """Deserialize a CheckpointRecord from a dictionary representation."""
        raw_score = data["score"]
        raw_passed = data["passed"]
        return cls(
            run_key=RunKey.from_dict(data["run_key"]),
            trace=CanonicalTrace.from_dict(data["trace"]),
            grader_results=tuple(
                GraderResult.from_dict(item) for item in data["grader_results"]
            ),
            score=float(raw_score) if raw_score is not None else None,
            passed=bool(raw_passed) if raw_passed is not None else None,
            unscored=bool(data["unscored"]),
            timestamp=str(data["timestamp"]),
            schema_version=str(data.get("schema_version", SCHEMA_VERSION)),
        )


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
        return {
            "schema_version": self.schema_version,
            "timestamp": self.timestamp,
            "threshold": self.threshold,
            "meets_threshold": self.meets_threshold,
            "total_runs": self.total_runs,
            "cases": copy.deepcopy(self.cases),
            "summary": copy.deepcopy(self.summary),
            "skipped_cases": list(self.skipped_cases),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AggregateReport:
        """Deserialize an AggregateReport from a dictionary representation."""
        return cls(
            schema_version=str(data["schema_version"]),
            timestamp=str(data["timestamp"]),
            threshold=float(data["threshold"]),
            meets_threshold=bool(data["meets_threshold"]),
            total_runs=int(data["total_runs"]),
            cases=copy.deepcopy(dict(data["cases"])),
            summary=copy.deepcopy(dict(data["summary"])),
            skipped_cases=tuple(str(item) for item in data.get("skipped_cases", ())),
        )
