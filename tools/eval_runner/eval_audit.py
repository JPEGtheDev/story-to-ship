"""Grader audit checker: verifies the classification of every LLM-judged grader.

Stub module: the signatures are fixed; behavior is added by later todos.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


class AuditInputError(Exception):
    """Raised when the audit input (audit dir or TSV files) cannot be read."""


@dataclass(frozen=True)
class AuditReport:
    findings: tuple[str, ...]
    graders: int
    classified: int
    unclassified: int
    by_category: dict[int, int]
    by_area: dict[str, dict[int, int]]


def verify_audit(
    repo_root: Path,
    audit_dir: Path,
    eval_dirs: tuple[str, ...] = ("evals", "evals-expected-default"),
) -> AuditReport:
    return AuditReport(
        findings=(),
        graders=0,
        classified=0,
        unclassified=0,
        by_category={1: 0, 2: 0, 3: 0},
        by_area={},
    )


def main(argv: list[str] | None = None) -> int:
    return 0
