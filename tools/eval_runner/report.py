"""Aggregate reporting and comparison table rendering for the portable eval runner."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from .contracts import AggregateReport, CheckpointRecord

REPORT_FILENAME = "aggregate-report.json"


def build_aggregate_report(
    records: Sequence[CheckpointRecord],
    threshold: float = 1.0,
    skipped_cases: Sequence[str] | None = None,
) -> AggregateReport:
    """Build an AggregateReport from checkpoint records and threshold settings."""
    raise NotImplementedError


def write_report(report: AggregateReport, path: Path | str) -> Path:
    """Write an AggregateReport as JSON to the specified file or directory path."""
    raise NotImplementedError


def render_comparison_table(report: AggregateReport) -> str:
    """Render a plain-text comparison table summarizing an AggregateReport."""
    raise NotImplementedError
