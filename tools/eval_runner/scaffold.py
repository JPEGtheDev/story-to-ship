"""Isolated workspace staging and file snapshot helpers for eval cases."""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
import tempfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .contracts import CaseSpec

_AUTH_ENTRY_REL_PATHS: tuple[str, ...] = (
    ".gemini/antigravity-cli",
    ".claude",
    ".claude.json",
)
_GEMINI_CONFIG_REL_PATH = Path(".gemini") / "config"
_RUN_DIR_PREFIX = "eval-run-"


class ScaffoldError(RuntimeError):
    """Raised when staging or cleaning up an isolated eval workspace fails."""


def _ensure_owner_rwx(target: Path, run_root: Path) -> bool:
    """Restore owner rwx permissions on a non-symlink path inside run_root."""
    abs_target = Path(os.path.abspath(target))
    if not abs_target.is_relative_to(run_root):
        return False
    try:
        st = os.lstat(abs_target)
    except OSError:
        return False
    if stat.S_ISLNK(st.st_mode):
        return False
    desired_mode = st.st_mode | stat.S_IRWXU
    if desired_mode == st.st_mode:
        return False
    os.chmod(abs_target, desired_mode)
    return True


def _remove_tree(run_root: Path) -> None:
    """Remove run_root recursively, restoring owner permissions inside run_root."""
    if not os.path.lexists(run_root):
        return
    run_root_abs = Path(os.path.abspath(run_root))

    def _on_rmtree_error(
        func: Callable[..., Any],
        path_str: str,
        exc: BaseException,
    ) -> None:
        if isinstance(exc, FileNotFoundError):
            return
        target = Path(path_str)
        target_abs = Path(os.path.abspath(target))
        parent_changed = (
            _ensure_owner_rwx(target_abs.parent, run_root_abs)
            if target_abs != run_root_abs
            else False
        )
        target_changed = _ensure_owner_rwx(target_abs, run_root_abs)

        if func in (os.open, os.scandir, os.listdir) and (target_changed or parent_changed):
            shutil.rmtree(target_abs, onexc=_on_rmtree_error)
            return
        if func is os.rmdir and (target_changed or parent_changed):
            if os.path.isdir(target_abs) and not os.path.islink(target_abs):
                shutil.rmtree(target_abs, onexc=_on_rmtree_error)
            return
        if func is os.unlink and (target_changed or parent_changed):
            os.unlink(target_abs)
            return
        raise exc

    try:
        shutil.rmtree(run_root_abs, onexc=_on_rmtree_error)
    except OSError as exc:
        raise ScaffoldError(f"failed to clean up {run_root}: {exc}") from exc


@dataclass
class StagedWorkspace:
    """Paths for a staged temporary eval workspace and its cleanup handle."""

    run_root: Path
    workspace_dir: Path
    home_dir: Path
    bin_dir: Path

    def cleanup(self) -> None:
        """Remove the staged temporary workspace directory."""
        _remove_tree(self.run_root)


def _symlink_host_auth(home_dir: Path, host_home: Path) -> None:
    """Symlink existing host auth entries into home_dir without reading contents."""
    for rel_path in _AUTH_ENTRY_REL_PATHS:
        source_path = host_home / rel_path
        if not source_path.exists():
            continue
        dest_path = home_dir / rel_path
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        dest_path.symlink_to(source_path, target_is_directory=source_path.is_dir())


def _build_child_env(home_dir: Path, bin_dir: Path) -> dict[str, str]:
    """Build an isolated subprocess environment for running a case scaffold."""
    env = dict(os.environ)
    env.pop("ANTHROPIC_API_KEY", None)
    env["HOME"] = str(home_dir)
    existing_path = env.get("PATH", "")
    env["PATH"] = f"{bin_dir}{os.pathsep}{existing_path}" if existing_path else str(bin_dir)
    return env


def _resolve_scaffold_path(case: CaseSpec, repo_root: Path) -> Path:
    """Resolve the case scaffold script path and confirm it exists."""
    case_dir = Path(case.case_dir)
    if not case_dir.is_absolute() and not case_dir.exists():
        case_dir = Path(repo_root) / case_dir
    scaffold_path = (case_dir / case.scaffold_script).resolve()
    if not scaffold_path.is_file():
        raise ScaffoldError(
            f"scaffold script does not exist: {case_dir / case.scaffold_script}"
        )
    return scaffold_path


def _decode_subprocess_output(raw: str | bytes | None) -> str:
    """Normalize optional subprocess output into stripped text."""
    if raw is None:
        return ""
    if isinstance(raw, bytes):
        return raw.decode("utf-8", errors="replace").strip()
    return raw.strip()


def _run_scaffold_script(
    scaffold_path: Path,
    workspace_dir: Path,
    env: dict[str, str],
    timeout_seconds: int,
) -> None:
    """Execute the case scaffold script inside workspace_dir."""
    try:
        completed = subprocess.run(
            ["bash", str(scaffold_path)],
            cwd=workspace_dir,
            env=env,
            timeout=timeout_seconds,
            capture_output=True,
            text=True,
            errors="replace",
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        stderr_text = _decode_subprocess_output(exc.stderr)
        detail = f": {stderr_text}" if stderr_text else ""
        raise ScaffoldError(
            f"scaffold script {scaffold_path} timed out after {timeout_seconds}s{detail}"
        ) from exc
    except OSError as exc:
        raise ScaffoldError(
            f"failed to execute scaffold script {scaffold_path}: {exc}"
        ) from exc

    if completed.returncode != 0:
        stderr_text = completed.stderr.strip()
        detail = f": {stderr_text}" if stderr_text else ""
        raise ScaffoldError(
            f"scaffold script {scaffold_path} failed with exit code "
            f"{completed.returncode}{detail}"
        )


def stage_workspace(
    case: CaseSpec,
    repo_root: Path,
    base_tmp: Path | None = None,
    host_home: Path | None = None,
    timeout_seconds: int = 60,
) -> StagedWorkspace:
    """Stage an isolated workspace directory for the given eval case."""
    base_dir: Path | None = None
    if base_tmp is not None:
        base_dir = Path(base_tmp)
        base_dir.mkdir(parents=True, exist_ok=True)

    run_root = Path(tempfile.mkdtemp(prefix=_RUN_DIR_PREFIX, dir=base_dir))
    workspace_dir = run_root / "workspace"
    home_dir = run_root / "home"
    bin_dir = home_dir / "bin"
    staged = StagedWorkspace(
        run_root=run_root,
        workspace_dir=workspace_dir,
        home_dir=home_dir,
        bin_dir=bin_dir,
    )

    try:
        workspace_dir.mkdir(parents=True, exist_ok=True)
        bin_dir.mkdir(parents=True, exist_ok=True)
        (home_dir / _GEMINI_CONFIG_REL_PATH).mkdir(parents=True, exist_ok=True)

        effective_host_home = Path(host_home) if host_home is not None else Path.home()
        _symlink_host_auth(home_dir, effective_host_home)

        env = _build_child_env(home_dir, bin_dir)
        scaffold_path = _resolve_scaffold_path(case, repo_root)
        _run_scaffold_script(scaffold_path, workspace_dir, env, timeout_seconds)
    except Exception as exc:
        staged.cleanup()
        if isinstance(exc, ScaffoldError):
            raise
        raise ScaffoldError(f"failed to stage workspace for {case.name}: {exc}") from exc

    return staged


def _validate_snapshot_path(workspace_root: Path, rel_path: str) -> Path:
    """Validate that rel_path is relative and resolves inside workspace_root."""
    if not isinstance(rel_path, str) or not rel_path:
        raise ScaffoldError(f"snapshot path must be a non-empty relative string: {rel_path!r}")
    candidate = Path(rel_path)
    if candidate.is_absolute() or ".." in candidate.parts:
        raise ScaffoldError(f"snapshot path escapes workspace: {rel_path!r}")
    resolved = (workspace_root / candidate).resolve()
    if not resolved.is_relative_to(workspace_root):
        raise ScaffoldError(f"snapshot path resolves outside workspace: {rel_path!r}")
    return resolved


def capture_snapshot(
    workspace_dir: Path,
    rel_paths: Sequence[str],
) -> dict[str, dict[str, str]]:
    """Capture UTF-8 file contents for validated relative paths under workspace_dir."""
    workspace_root = Path(workspace_dir).resolve()
    files: dict[str, str] = {}
    for rel_path in rel_paths:
        resolved = _validate_snapshot_path(workspace_root, rel_path)
        try:
            if not resolved.is_file():
                continue
            files[rel_path] = resolved.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
    return {"files": files}
