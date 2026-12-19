"""Standardized schema dataclasses, helpers, and formatters for story_cost."""

from __future__ import annotations

import csv
from dataclasses import dataclass
import io
import json

VERDICT_KINDS: tuple[str, ...] = (
    "REQUEST CHANGES",
    "GAPS",
    "REJECT",
    "NEEDS WORK",
    "BLOCKED",
)

_VERDICT_CSV_MAP: tuple[tuple[str, str], ...] = tuple(
    (f"verdict_{kind.lower().replace(' ', '_')}", kind) for kind in VERDICT_KINDS
)

CSV_COLUMNS: tuple[str, ...] = (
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
    *(col for col, _ in _VERDICT_CSV_MAP),
    "rework_token_share_pct",
    "owner_turns_mentioning_story",
    "wall_clock_minutes",
    "missing_child_transcripts",
    "malformed_lines",
)

_EFFORT_SUFFIXES: tuple[str, ...] = ("xhigh", "high", "medium", "low")


def _normalize_verdict_counts(counts: dict[str, int]) -> dict[str, int]:
    """Return verdict counts ordered across all VERDICT_KINDS with 0 defaults."""
    return {kind: int(counts.get(kind, 0)) for kind in VERDICT_KINDS}


def _to_ascii(value: object) -> str:
    """Convert any value to a plain-ASCII string."""
    return str(value).encode("ascii", "replace").decode("ascii")


@dataclass
class VerdictEvent:
    """Record for a single non-pass verdict event."""

    verdict: str
    agent_id: str
    agent_type: str
    model: str
    reasoning_effort: str
    total_input_tokens: int
    output_tokens: int

    def to_dict(self) -> dict[str, object]:
        """Serialize the verdict event to a plain dictionary."""
        return {
            "verdict": self.verdict,
            "agent_id": self.agent_id,
            "agent_type": self.agent_type,
            "model": self.model,
            "reasoning_effort": self.reasoning_effort,
            "total_input_tokens": self.total_input_tokens,
            "output_tokens": self.output_tokens,
        }


@dataclass
class AgentModelStats:
    """Record for per-(agent_type, model, reasoning_effort) token and call stats."""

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
        return {
            "agent_type": self.agent_type,
            "model": self.model,
            "reasoning_effort": self.reasoning_effort,
            "dispatches": self.dispatches,
            "model_calls": self.model_calls,
            "fresh_input_tokens": self.fresh_input_tokens,
            "cache_write_tokens": self.cache_write_tokens,
            "cache_read_tokens": self.cache_read_tokens,
            "total_input_tokens": self.total_input_tokens,
            "output_tokens": self.output_tokens,
            "thinking_calls": self.thinking_calls,
        }


@dataclass
class MalformedDiagnostic:
    """Record for a malformed input line diagnostic."""

    path: str
    line: int
    kind: str
    error: str

    def to_dict(self) -> dict[str, object]:
        """Serialize the malformed diagnostic to a plain dictionary."""
        return {
            "path": self.path,
            "line": self.line,
            "kind": self.kind,
            "error": self.error,
        }


@dataclass
class StoryMetrics:
    """Standardized per-story cost and friction metrics record."""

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

    def __post_init__(self) -> None:
        self.verdict_counts = _normalize_verdict_counts(self.verdict_counts)

    def to_dict(self) -> dict[str, object]:
        """Serialize the story metrics record to a plain dictionary."""
        return {
            "story_id": self.story_id,
            "harness": self.harness,
            "mode": self.mode,
            "runners": self.runners,
            "runner_ids": list(self.runner_ids),
            "child_dispatches": self.child_dispatches,
            "model_calls": self.model_calls,
            "fresh_input_tokens": self.fresh_input_tokens,
            "cache_write_tokens": self.cache_write_tokens,
            "cache_read_tokens": self.cache_read_tokens,
            "total_input_tokens": self.total_input_tokens,
            "output_tokens": self.output_tokens,
            "coordinator_share_pct": self.coordinator_share_pct,
            "fix_implementer_dispatches": self.fix_implementer_dispatches,
            "not_pass_verdicts": self.not_pass_verdicts,
            "verdict_counts": _normalize_verdict_counts(self.verdict_counts),
            "verdict_events": [event.to_dict() for event in self.verdict_events],
            "rework_token_share_pct": self.rework_token_share_pct,
            "owner_turns_mentioning_story": self.owner_turns_mentioning_story,
            "wall_clock_minutes": self.wall_clock_minutes,
            "by_agent_model": [stats.to_dict() for stats in self.by_agent_model],
            "missing_child_transcripts": list(self.missing_child_transcripts),
            "malformed_lines": self.malformed_lines,
            "malformed_diagnostics": [
                diag.to_dict() for diag in self.malformed_diagnostics
            ],
        }


def parse_reasoning_effort(model: str) -> str:
    """Parse trailing reasoning effort suffix from a model name."""
    if not model:
        return "unknown"
    normalized = model.strip().lower()
    for effort in _EFFORT_SUFFIXES:
        if normalized.endswith(f"-{effort}"):
            return effort
    return "unknown"


def safe_pct(part: int, whole: int) -> float:
    """Compute percentage of part over whole, returning 0.0 when whole <= 0."""
    if whole <= 0:
        return 0.0
    return round((part / whole) * 100.0, 1)


def format_jsonl(rows: list[StoryMetrics]) -> str:
    """Format story metrics rows as JSONL."""
    if not rows:
        return ""
    return "\n".join(json.dumps(row.to_dict(), ensure_ascii=True) for row in rows) + "\n"


def format_csv(rows: list[StoryMetrics]) -> str:
    """Format story metrics rows as CSV matching StoryMetrics scalar key order."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(CSV_COLUMNS)
    verdict_col_to_kind = dict(_VERDICT_CSV_MAP)
    for row in rows:
        data = row.to_dict()
        verdict_counts = _normalize_verdict_counts(row.verdict_counts)
        csv_row: list[object] = []
        for col in CSV_COLUMNS:
            if col in ("runner_ids", "missing_child_transcripts"):
                csv_row.append(";".join(data[col]))
            elif col in verdict_col_to_kind:
                csv_row.append(verdict_counts[verdict_col_to_kind[col]])
            else:
                csv_row.append(data[col])
        writer.writerow(csv_row)
    return buf.getvalue()


def format_table(rows: list[StoryMetrics]) -> str:
    """Format story metrics rows as a plain-ASCII summary table."""
    headers = (
        "story_id",
        "harness",
        "mode",
        "runners",
        "dispatches",
        "input_tokens",
        "output_tokens",
        "coord_pct",
        "rework_pct",
        "not_pass",
        "owner_turns",
        "wall_min",
    )
    table_rows: list[tuple[str, ...]] = []
    for row in rows:
        table_rows.append(
            (
                _to_ascii(row.story_id),
                _to_ascii(row.harness),
                _to_ascii(row.mode),
                str(row.runners),
                str(row.child_dispatches),
                str(row.total_input_tokens),
                str(row.output_tokens),
                f"{row.coordinator_share_pct:.1f}",
                f"{row.rework_token_share_pct:.1f}",
                str(row.not_pass_verdicts),
                str(row.owner_turns_mentioning_story),
                f"{row.wall_clock_minutes:.1f}",
            )
        )

    widths = [len(h) for h in headers]
    for trow in table_rows:
        for idx, cell in enumerate(trow):
            if len(cell) > widths[idx]:
                widths[idx] = len(cell)

    def _render_line(cells: tuple[str, ...]) -> str:
        return "  ".join(cell.ljust(widths[idx]) for idx, cell in enumerate(cells))

    lines = [
        _render_line(headers),
        "  ".join("-" * w for w in widths),
    ]
    if not table_rows:
        lines.append("(no rows)")
    else:
        lines.extend(_render_line(trow) for trow in table_rows)
    return "\n".join(lines) + "\n"
