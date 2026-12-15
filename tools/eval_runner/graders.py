"""Grader registry and evaluation stubs for canonical eval traces."""

from __future__ import annotations

from collections.abc import Callable, Sequence

from .contracts import CanonicalTrace, GraderResult, GraderSpec
from .judges import JudgeBackend

GraderFn = Callable[[GraderSpec, CanonicalTrace, JudgeBackend | None], GraderResult]


def register_grader(grader_type: str, evaluator: GraderFn) -> None:
    """Register a grader evaluator function for grader_type."""
    raise NotImplementedError


def evaluate_grader(
    grader: GraderSpec,
    trace: CanonicalTrace,
    judge: JudgeBackend | None = None,
) -> GraderResult:
    """Evaluate a single grader specification against a canonical trace."""
    raise NotImplementedError


def evaluate_all(
    graders: Sequence[GraderSpec],
    trace: CanonicalTrace,
    judge: JudgeBackend | None = None,
) -> tuple[GraderResult, ...]:
    """Evaluate all grader specifications against a canonical trace."""
    raise NotImplementedError
