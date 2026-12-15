"""Eval case discovery and loading interfaces."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from .contracts import CaseSpec


class CaseLoadError(ValueError):
    """Raised when an eval case directory or definition is invalid."""


def load_case(case_dir: Path) -> CaseSpec:
    """Load and validate a single eval case from case_dir."""
    raise NotImplementedError


def load_cases(
    root: Path,
    glob_patterns: str | Sequence[str] | None = None,
) -> list[CaseSpec]:
    """Discover and load eval cases under root matching glob_patterns."""
    raise NotImplementedError
