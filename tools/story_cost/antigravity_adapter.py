"""Antigravity brain transcript adapter for story_cost."""

from __future__ import annotations

from pathlib import Path

from tools.story_cost.schema import StoryMetrics

MAX_HOPS: int = 10


def collect_antigravity(
    transcript_path: Path,
    brain_dir: Path,
    story_id: str | None = None,
    start_step: int | None = None,
    end_step: int | None = None,
    recover: bool = False,
    warnings: list[str] | None = None,
) -> list[StoryMetrics]:
    """Collect per-story metrics from an Antigravity root transcript and brain directory."""
    raise NotImplementedError("stub")
