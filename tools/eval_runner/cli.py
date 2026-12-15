"""CLI orchestrator for the portable eval runner."""

from __future__ import annotations

import argparse
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import TextIO

from .adapters import HarnessAdapter
from .judges import JudgeBackend
from .scaffold import StagedWorkspace

EXIT_PASS = 0
EXIT_BELOW_THRESHOLD = 1
EXIT_ERROR = 2
EXIT_RATE_LIMITED = 3


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser for the portable eval runner."""
    raise NotImplementedError


def main(
    argv: Sequence[str] | None = None,
    *,
    adapter_resolver: Callable[[str], HarnessAdapter] | None = None,
    judge_resolver: Callable[..., JudgeBackend | None] | None = None,
    stage_fn: Callable[..., StagedWorkspace] | None = None,
    repo_root: Path | None = None,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    """Run the portable eval runner CLI and return an exit status code."""
    raise NotImplementedError
