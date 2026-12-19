"""Schema dataclasses and output formatting stubs for story_cost."""

from __future__ import annotations

from dataclasses import dataclass

VERDICT_KINDS: tuple[str, ...] = ()
CSV_COLUMNS: tuple[str, ...] = ()


@dataclass
class VerdictEvent:
    """Stub record for a single non-pass verdict event."""

    verdict: str
    agent_id: str
    agent_type: str
    model: str
    reasoning_effort: str
    total_input_tokens: int
    output_tokens: int

    def to_dict(self) -> dict[str, object]:
        """Serialize the verdict event to a plain dictionary."""
        raise NotImplementedError("stub")


@dataclass
class AgentModelStats:
    """Stub record for per-(agent_type, model, reasoning_effort) stats."""

    agent_type: str
    model: str
    reasoning_effort: str
    dispatches: int
    model_calls: int
    fresh_input_tokens: int
    cache_write_tokens: int
    cache_read_tokens: int
    total_input_tokens: int
    output_tokens: int
    thinking_calls: int

    def to_dict(self) -> dict[str, object]:
        """Serialize the agent/model stats to a plain dictionary."""
        raise NotImplementedError("stub")


@dataclass
class MalformedDiagnostic:
    """Stub record for a malformed input line diagnostic."""

    path: str
    line: int
    kind: str
    error: str

    def to_dict(self) -> dict[str, object]:
        """Serialize the malformed diagnostic to a plain dictionary."""
        raise NotImplementedError("stub")


@dataclass
class StoryMetrics:
    """Stub record for standardized per-story cost and friction metrics."""

    story_id: str
    harness: str
    mode: str
    runners: int
    runner_ids: list[str]
    child_dispatches: int
    model_calls: int
    fresh_input_tokens: int
    cache_write_tokens: int
    cache_read_tokens: int
    total_input_tokens: int
    output_tokens: int
    coordinator_share_pct: float
    fix_implementer_dispatches: int
    not_pass_verdicts: int
    verdict_counts: dict[str, int]
    verdict_events: list[VerdictEvent]
    rework_token_share_pct: float
    owner_turns_mentioning_story: int
    wall_clock_minutes: float
    by_agent_model: list[AgentModelStats]
    missing_child_transcripts: list[str]
    malformed_lines: int
    malformed_diagnostics: list[MalformedDiagnostic]

    def to_dict(self) -> dict[str, object]:
        """Serialize the story metrics record to a plain dictionary."""
        raise NotImplementedError("stub")


def parse_reasoning_effort(model: str) -> str:
    """Parse trailing reasoning effort suffix from a model name."""
    raise NotImplementedError("stub")


def safe_pct(part: int, whole: int) -> float:
    """Compute percentage of part over whole, returning 0.0 when whole <= 0."""
    raise NotImplementedError("stub")


def format_jsonl(rows: list[StoryMetrics]) -> str:
    """Format story metrics rows as JSONL."""
    raise NotImplementedError("stub")


def format_csv(rows: list[StoryMetrics]) -> str:
    """Format story metrics rows as CSV."""
    raise NotImplementedError("stub")


def format_table(rows: list[StoryMetrics]) -> str:
    """Format story metrics rows as a plain-ASCII summary table."""
    raise NotImplementedError("stub")
