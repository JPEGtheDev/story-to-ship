"""Isolated workspace staging and file snapshot helpers for eval cases."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from .contracts import CaseSpec


class ScaffoldError(RuntimeError):
    """Raised when staging or cleaning up an isolated eval workspace fails."""


@dataclass
class StagedWorkspace:
    """Paths for a staged temporary eval workspace and its cleanup handle."""

    run_root: Path
    workspace_dir: Path
    home_dir: Path
    bin_dir: Path

    def cleanup(self) -> None:
        """Remove the staged temporary workspace directory."""
        raise NotImplementedError


def stage_workspace(
    case: CaseSpec,
    repo_root: Path,
    base_tmp: Path | None = None,
    host_home: Path | None = None,
    timeout_seconds: int = 60,
) -> StagedWorkspace:
    """Stage an isolated workspace directory for the given eval case."""
    raise NotImplementedError


def capture_snapshot(
    workspace_dir: Path,
    rel_paths: Sequence[str],
) -> dict[str, dict[str, str]]:
    """Capture a size and digest snapshot for relative paths under workspace_dir."""
    raise NotImplementedError
