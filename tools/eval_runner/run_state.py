"""Saved configuration of an eval run folder and its check on resume."""

from __future__ import annotations

import contextlib
import json
import os
import tempfile
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypeVar, cast

from .checkpoint import CheckpointError, CheckpointStore
from .fingerprint import NESTED_SECTIONS, diff_fingerprints, merge_fingerprints
from .redact import redact_data

try:
    import fcntl
except ImportError:  # Non-POSIX platforms: no cross-process users lock.
    fcntl = None

META_FILENAME = "checkpoint.meta.json"
USERS_LOCK_FILENAME = "checkpoint.users.lock"
META_SCHEMA_VERSION = 1
_META_TEMP_PREFIX = ".checkpoint.meta.json."
_META_TEMP_SUFFIX = ".tmp"
_FINGERPRINT_SECTIONS = ("global", "harnesses", "cases")
_START_OVER_ACTION = (
    "use a new --output-dir, or --no-resume to start over, which deletes the finished runs."
)
_START_OVER_HINT = _START_OVER_ACTION[:1].upper() + _START_OVER_ACTION[1:]
_RunT = TypeVar("_RunT")


@dataclass(frozen=True)
class RunState:
    """Run-wide settings loaded from or saved to the run folder."""

    max_runs: int | None = None


@dataclass(frozen=True)
class _NeedsExclusive:
    """Outcome when a changed configuration may be adopted only under an exclusive users lock."""

    changed: tuple[str, ...]


def _configuration_differs(store: CheckpointStore, changed: tuple[str, ...]) -> CheckpointError:
    """Build the refusal that names the changed fields of the saved configuration."""
    return CheckpointError(
        f"configuration differs from the checkpoint in {store.output_dir}: "
        f"changed fields: {', '.join(changed)}. {_START_OVER_HINT}"
    )


def _ensure_folder(output_dir: Path) -> None:
    """Create the run folder when it does not exist yet."""
    try:
        output_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise CheckpointError(f"Failed to create checkpoint folder {output_dir}: {exc}") from exc


def _acquire_users_lock(output_dir: Path, *, exclusive: bool) -> int | None:
    """Take the non-blocking users lock and return its descriptor, or None without fcntl."""
    if fcntl is None:
        return None
    lock_path = output_dir / USERS_LOCK_FILENAME
    try:
        fd = os.open(lock_path, os.O_RDWR | os.O_CREAT, 0o644)
    except OSError as exc:
        raise CheckpointError(f"Failed to open run folder lock file {lock_path}: {exc}") from exc
    mode = fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH
    try:
        fcntl.flock(fd, mode | fcntl.LOCK_NB)
    except OSError as exc:
        os.close(fd)
        raise CheckpointError(
            f"run folder {output_dir} is in use by another process: {exc}"
        ) from exc
    return fd


def _release_users_lock(fd: int | None) -> None:
    """Close the users lock descriptor, which releases its flock."""
    if fd is not None:
        os.close(fd)


@contextlib.contextmanager
def _users_lock(output_dir: Path, *, exclusive: bool) -> Iterator[None]:
    """Hold the users lock for the length of the with block."""
    fd = _acquire_users_lock(output_dir, exclusive=exclusive)
    try:
        yield
    finally:
        _release_users_lock(fd)


@contextlib.contextmanager
def _exclusive_users_lock_or_refuse(
    store: CheckpointStore,
    changed: tuple[str, ...],
) -> Iterator[None]:
    """Hold the exclusive users lock; refuse if it is taken.

    The refusal names the changed fields, or is the lock error itself when nothing changed.
    """
    try:
        fd = _acquire_users_lock(store.output_dir, exclusive=True)
    except CheckpointError:
        if changed:
            raise _configuration_differs(store, changed) from None
        raise
    try:
        yield
    finally:
        _release_users_lock(fd)


def _remove_meta_temp_files(output_dir: Path) -> None:
    """Remove temp files left by an interrupted meta write; the caller holds the store lock."""
    try:
        for leftover in output_dir.glob(_META_TEMP_PREFIX + "*" + _META_TEMP_SUFFIX):
            leftover.unlink(missing_ok=True)
    except OSError as exc:
        raise CheckpointError(
            f"Failed to remove leftover temp file in {output_dir}: {exc}"
        ) from exc


def _write_meta(output_dir: Path, fingerprint: Mapping[str, Any], max_runs: int | None) -> None:
    """Atomically replace the meta file; the caller holds the store lock."""
    meta_path = output_dir / META_FILENAME
    payload = {
        "schema_version": META_SCHEMA_VERSION,
        "fingerprint": fingerprint,
        "max_runs": max_runs,
    }
    text = json.dumps(payload, sort_keys=True, indent=2) + "\n"
    temp_name: str | None = None
    try:
        fd, temp_name = tempfile.mkstemp(
            dir=output_dir, prefix=_META_TEMP_PREFIX, suffix=_META_TEMP_SUFFIX
        )
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, meta_path)
    except OSError as exc:
        if temp_name is not None:
            with contextlib.suppress(OSError):
                os.unlink(temp_name)
        raise CheckpointError(f"Failed to write {meta_path}: {exc}") from exc


def _has_fingerprint_shape(fingerprint: Mapping[str, Any]) -> bool:
    """Return True when the saved fingerprint has the shape build_fingerprint writes."""
    if not all(isinstance(fingerprint.get(name), dict) for name in _FINGERPRINT_SECTIONS):
        return False
    return all(
        isinstance(entry, dict)
        for section in NESTED_SECTIONS
        for entry in fingerprint[section].values()
    )


def _unreadable_meta(meta_path: Path, cause: object) -> CheckpointError:
    """Build the refusal for a meta file that cannot be read or compared."""
    return CheckpointError(
        f"Unreadable configuration file {meta_path}. Nothing was changed. "
        f"{_START_OVER_HINT} Cause: {cause}"
    )


def _read_meta(output_dir: Path) -> tuple[dict[str, Any], int | None]:
    """Return the saved fingerprint and run cap; raise CheckpointError naming an unreadable file."""
    meta_path = output_dir / META_FILENAME
    try:
        data = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError) as exc:
        raise _unreadable_meta(meta_path, exc) from exc
    if not isinstance(data, dict) or data.get("schema_version") != META_SCHEMA_VERSION:
        raise _unreadable_meta(meta_path, "unexpected schema.")
    fingerprint = data.get("fingerprint")
    if not isinstance(fingerprint, dict) or not _has_fingerprint_shape(fingerprint):
        raise _unreadable_meta(meta_path, "fingerprint is not the saved shape.")
    if "max_runs" not in data:
        raise _unreadable_meta(meta_path, "max_runs is missing.")
    max_runs = data["max_runs"]
    if max_runs is not None and (
        not isinstance(max_runs, int) or isinstance(max_runs, bool) or max_runs < 1
    ):
        raise _unreadable_meta(meta_path, "max_runs is not a positive integer or null.")
    return fingerprint, max_runs


def _checkpoint_has_content(store: CheckpointStore) -> bool:
    """Return True when the checkpoint file exists and is non-empty."""
    try:
        return store.checkpoint_path.is_file() and store.checkpoint_path.stat().st_size > 0
    except OSError as exc:
        raise CheckpointError(
            f"Failed to read checkpoint file {store.checkpoint_path}: {exc}"
        ) from exc


def _effective_cap(saved_max_runs: int | None, cli_max_runs: int | None) -> int | None:
    """Return the tighter of the set saved and CLI run caps, or None when neither is set."""
    values = [value for value in (saved_max_runs, cli_max_runs) if value is not None]
    return min(values) if values else None


def _start_over(
    store: CheckpointStore,
    fingerprint: Mapping[str, Any],
    max_runs: int | None,
) -> None:
    """Remove the old meta and finished runs, then save the new configuration (no-resume)."""
    with store.locked():
        store.reset()
        _remove_meta_temp_files(store.output_dir)
        try:
            (store.output_dir / META_FILENAME).unlink(missing_ok=True)
        except OSError as exc:
            raise CheckpointError(
                f"Failed to remove {store.output_dir / META_FILENAME}: {exc}"
            ) from exc
        _write_meta(store.output_dir, fingerprint, max_runs)


def _adopt_without_meta(
    store: CheckpointStore,
    fingerprint: Mapping[str, Any],
    cli_max_runs: int | None,
) -> None:
    """Save the configuration into a folder with no meta file; refuse a checkpoint without one."""
    if _checkpoint_has_content(store):
        raise CheckpointError(
            f"{store.checkpoint_path} was written without a configuration fingerprint "
            f"and cannot be compared: {_START_OVER_ACTION}"
        )
    _write_meta(store.output_dir, fingerprint, cli_max_runs)


def _compare_with_meta(
    store: CheckpointStore,
    fingerprint: Mapping[str, Any],
    saved: Mapping[str, Any],
    saved_max_runs: int | None,
    cli_max_runs: int | None,
    *,
    may_replace: bool,
) -> int | None | _NeedsExclusive:
    """Compare a saved fingerprint with the current one; the caller holds the store lock."""
    changed = tuple(diff_fingerprints(saved, fingerprint))
    max_runs = _effective_cap(saved_max_runs, cli_max_runs)
    if not changed:
        # The saved entries may hold a secret under a harness or case this run does not use.
        merged = redact_data(merge_fingerprints(saved, fingerprint))
        if merged != saved or max_runs != saved_max_runs:
            _write_meta(store.output_dir, merged, max_runs)
        return max_runs
    if store.count_finished_runs() > 0:
        raise _configuration_differs(store, changed)
    if not may_replace:
        return _NeedsExclusive(changed=changed)
    _write_meta(store.output_dir, fingerprint, max_runs)
    return max_runs


def _check_under_lock(
    store: CheckpointStore,
    fingerprint: Mapping[str, Any],
    cli_max_runs: int | None,
    *,
    may_replace: bool,
) -> int | None | _NeedsExclusive:
    """Compare the saved configuration with the current one and return the run cap in force.

    Returns _NeedsExclusive when this caller does not hold the exclusive users lock and
    the run would write (a difference with zero finished runs, or a cap in force).
    Raises CheckpointError on refusal.
    """
    meta_path = store.output_dir / META_FILENAME
    with store.locked():
        if not meta_path.exists():
            if not may_replace and cli_max_runs is not None:
                return _NeedsExclusive(changed=())
            _adopt_without_meta(store, fingerprint, cli_max_runs)
            _remove_meta_temp_files(store.output_dir)
            return cli_max_runs
        try:
            saved, saved_max_runs = _read_meta(store.output_dir)
            store.count_finished_runs()  # Reads every line before any write or delete.
            if not may_replace and _effective_cap(saved_max_runs, cli_max_runs) is not None:
                # A capped run holds the folder exclusively; nothing is written here.
                return _NeedsExclusive(changed=tuple(diff_fingerprints(saved, fingerprint)))
            outcome = _compare_with_meta(
                store,
                fingerprint,
                saved,
                saved_max_runs,
                cli_max_runs,
                may_replace=may_replace,
            )
        except RecursionError as exc:
            raise _unreadable_meta(meta_path, exc) from exc
        if not isinstance(outcome, _NeedsExclusive):
            _remove_meta_temp_files(store.output_dir)  # Only an accepted run removes temp files.
        return outcome


@contextlib.contextmanager
def open_run_state(
    store: CheckpointStore,
    fingerprint: Mapping[str, Any],
    *,
    no_resume: bool,
    cli_max_runs: int | None = None,
) -> Iterator[RunState]:
    """Check or save the run configuration and hold the users lock until the block exits.

    The fingerprint and the merged saved configuration pass through redact_data before
    any meta write. Raises CheckpointError, changing nothing, when the saved configuration
    cannot be adopted. The store lock is released before the block runs.
    """
    fingerprint = redact_data(fingerprint)
    _ensure_folder(store.output_dir)
    if no_resume:
        with _users_lock(store.output_dir, exclusive=True):
            _start_over(store, fingerprint, cli_max_runs)
            yield RunState(max_runs=cli_max_runs)
        return
    with _users_lock(store.output_dir, exclusive=False):
        outcome = _check_under_lock(store, fingerprint, cli_max_runs, may_replace=False)
        if not isinstance(outcome, _NeedsExclusive):
            yield RunState(max_runs=outcome)
            return
    with _exclusive_users_lock_or_refuse(store, outcome.changed):
        # may_replace=True never returns _NeedsExclusive; cast narrows the type only.
        max_runs = cast(
            "int | None",
            _check_under_lock(store, fingerprint, cli_max_runs, may_replace=True),
        )
        yield RunState(max_runs=max_runs)


def remaining_runs(store: CheckpointStore, state: RunState) -> int | None:
    """Return the finished runs the cap still allows, or None when no cap is in force.

    Call only while the run folder is held exclusively, which open_run_state ensures
    whenever a cap is in force.
    """
    if state.max_runs is None:
        return None
    return max(0, state.max_runs - store.count_finished_runs())


def split_by_run_cap(
    store: CheckpointStore,
    state: RunState,
    pending: Sequence[_RunT],
) -> tuple[list[_RunT], list[_RunT]]:
    """Split pending runs into those the cap still allows and those it cuts.

    Without a cap in force nothing is cut. Call under the same conditions as remaining_runs.
    """
    budget = remaining_runs(store, state)
    if budget is None:
        return list(pending), []
    return list(pending[:budget]), list(pending[budget:])
