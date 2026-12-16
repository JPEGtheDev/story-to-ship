#!/usr/bin/env python3
"""Antigravity lifecycle hook adapter stub."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Sequence

SubprocessRunner = Callable[
    [Sequence[str], str, dict[str, str], str, float],
    tuple[int, str, str],
]


def handle_event(
    payload: dict[str, Any],
    *,
    hooks_dir: Path | None = None,
    runner: SubprocessRunner | None = None,
) -> dict[str, Any]:
    """Translate an Antigravity hook event payload and dispatch hook scripts."""
    raise NotImplementedError("stub")


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for the Antigravity lifecycle hook adapter."""
    raise NotImplementedError("stub")


if __name__ == "__main__":
    raise SystemExit(main())
