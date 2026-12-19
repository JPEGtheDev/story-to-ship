"""Claude Code sprint session adapter stub for story_cost."""

from __future__ import annotations

from pathlib import Path

from tools.story_cost.schema import StoryMetrics

MAX_HOPS: int = 10


def collect_claude(
    session_dir: Path,
    recover: bool = False,
    story_filter: str | None = None,
    warnings: list[str] | None = None,
) -> list[StoryMetrics]:
    """Collect per-story metrics from a Claude Code sprint session directory."""
    raise NotImplementedError("stub")
