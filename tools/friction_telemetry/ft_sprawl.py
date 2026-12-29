"""The sprawl subcommand: count stray working-tree files via git status (stdlib only)."""

from __future__ import annotations

import argparse
import json
import os
import posixpath
import subprocess

from ft_schema import InputError, error_text

_STATUS_HEADER_LEN = 3
_RENAME_OR_COPY = (ord("R"), ord("C"))


def add_parser(subparsers) -> argparse.ArgumentParser:
    """Register the sprawl subcommand parser."""
    sub = subparsers.add_parser(
        "sprawl", help="count working-tree files outside allowed paths"
    )
    sub.add_argument("--repo", default=".")
    sub.add_argument("--allowed", action="append", default=[])
    sub.add_argument("--stray-limit", type=int, default=5)
    sub.add_argument("--json", action="store_true")
    return sub


def _run_git(repo_path: str, args: list[str]) -> bytes:
    """Run a read-only git command in repo_path and return raw stdout bytes."""
    try:
        proc = subprocess.run(
            ["git", "-C", repo_path, *args],
            capture_output=True,
            check=False,
        )
    except OSError as exc:
        raise InputError(f"cannot run git in {repo_path}: {exc}") from None
    if proc.returncode != 0:
        detail = proc.stderr.decode("utf-8", "backslashreplace").strip()
        msg = detail or f"git exited with status {proc.returncode}"
        raise InputError(f"{repo_path}: {msg}")
    return proc.stdout


def _resolve_toplevel(repo_path: str) -> tuple[bytes, str]:
    """Return canonical git toplevel as (realpath bytes, decoded string)."""
    raw_top = _run_git(repo_path, ["rev-parse", "--show-toplevel"]).rstrip(b"\r\n")
    if not raw_top:
        raise InputError(f"{repo_path}: empty git toplevel")
    real_top = os.path.realpath(raw_top)
    return real_top, real_top.decode("utf-8", "backslashreplace")


def _escapes_root(norm_path: str) -> bool:
    """Return True if a normalized POSIX path points above its root."""
    return norm_path == ".." or norm_path.startswith("../")


def _rel_posix_to_toplevel(real_bytes: bytes, toplevel_bytes: bytes) -> str:
    """Express real_bytes relative to toplevel_bytes using POSIX separators."""
    rel = os.path.relpath(real_bytes, toplevel_bytes).decode(
        "utf-8", "backslashreplace"
    )
    return posixpath.normpath(rel.replace(os.sep, "/"))


def _normalize_abs_allowed(raw: str, toplevel_bytes: bytes) -> str:
    """Resolve an absolute allowed path and verify it stays in toplevel."""
    try:
        real_allowed = os.path.realpath(os.fsencode(raw))
        norm = _rel_posix_to_toplevel(real_allowed, toplevel_bytes)
    except (OSError, ValueError) as exc:
        raise InputError(f"invalid allowed path {raw!r}: {exc}") from None
    if _escapes_root(norm):
        raise InputError(f"allowed path outside repository: {raw}")
    return norm


def _normalize_one_allowed(
    raw: str, toplevel_bytes: bytes, repo_prefix: str
) -> str:
    """Validate and normalize one allowed path relative to git toplevel."""
    if not isinstance(raw, str) or not raw.strip():
        raise InputError("allowed path must not be empty")
    posix_raw = raw.replace("\\", "/")
    if os.path.isabs(raw) or posix_raw.startswith("/"):
        return _normalize_abs_allowed(raw, toplevel_bytes)

    rel_norm = posixpath.normpath(posix_raw)
    if _escapes_root(rel_norm):
        raise InputError(f"allowed path escapes repository: {raw}")
    if repo_prefix == ".":
        return rel_norm
    combined = posixpath.normpath(posixpath.join(repo_prefix, rel_norm))
    if _escapes_root(combined):
        raise InputError(f"allowed path escapes repository: {raw}")
    return combined


def _normalize_allowed_paths(
    allowed_paths: list[str], toplevel_bytes: bytes, repo_prefix: str
) -> list[str]:
    """Validate, normalize, deduplicate, and sort allowed paths."""
    normalized = {
        _normalize_one_allowed(entry, toplevel_bytes, repo_prefix)
        for entry in allowed_paths
    }
    return sorted(normalized)


def _parse_porcelain_z(stdout: bytes) -> list[str]:
    """Parse NUL-delimited `git status --porcelain -uall -z` records."""
    if not stdout:
        return []
    tokens = stdout.split(b"\0")
    if tokens and tokens[-1] == b"":
        tokens.pop()
    paths: list[str] = []
    idx = 0
    while idx < len(tokens):
        rec = tokens[idx]
        idx += 1
        if len(rec) <= _STATUS_HEADER_LEN or rec[2] != ord(" "):
            raise InputError("unexpected git status output format")
        xy = rec[:2]
        raw_path = rec[_STATUS_HEADER_LEN:]
        if xy[0] in _RENAME_OR_COPY or xy[1] in _RENAME_OR_COPY:
            if idx >= len(tokens):
                raise InputError("truncated rename/copy record in git status")
            idx += 1
        paths.append(raw_path.decode("utf-8", "backslashreplace"))
    return paths


def _is_allowed(path: str, allowed_paths: list[str]) -> bool:
    """Return True if path matches any normalized allowed path segment."""
    for allowed in allowed_paths:
        if allowed == "." or path == allowed or path.startswith(allowed + "/"):
            return True
    return False


def _validate_count_inputs(repo_path: str, stray_limit: int) -> None:
    if (
        isinstance(stray_limit, bool)
        or not isinstance(stray_limit, int)
        or stray_limit < 0
    ):
        raise InputError(f"stray_limit must be >= 0, got {stray_limit!r}")
    if (
        not isinstance(repo_path, str)
        or not repo_path
        or not os.path.isdir(repo_path)
    ):
        raise InputError(f"repo path is not a directory: {repo_path!r}")


def _resolve_repo_context(repo_path: str) -> tuple[bytes, str, str]:
    """Return (toplevel_bytes, toplevel_str, repo_prefix) for repo_path."""
    toplevel_bytes, toplevel_str = _resolve_toplevel(repo_path)
    repo_real_bytes = os.path.realpath(os.fsencode(repo_path))
    repo_prefix = _rel_posix_to_toplevel(repo_real_bytes, toplevel_bytes)
    if _escapes_root(repo_prefix):
        raise InputError(f"repo path is outside git toplevel: {repo_path}")
    return toplevel_bytes, toplevel_str, repo_prefix


def _collect_stray_files(
    repo_path: str, repo_prefix: str, allowed_paths: list[str]
) -> list[str]:
    """Return sorted working-tree paths in repo_path outside allowed_paths."""
    status_args = ["status", "--porcelain", "-uall", "-z"]
    if repo_prefix != ".":
        status_args.extend(["--", "."])
    changed_paths = _parse_porcelain_z(_run_git(repo_path, status_args))
    return sorted(
        {
            path
            for path in changed_paths
            if not _is_allowed(path, allowed_paths)
        }
    )


def count_sprawl(
    repo_path: str, allowed_paths: list[str], stray_limit: int
) -> dict:
    """Count working-tree files outside allowed_paths in repo_path."""
    _validate_count_inputs(repo_path, stray_limit)
    toplevel_bytes, toplevel_str, repo_prefix = _resolve_repo_context(
        repo_path
    )
    sorted_allowed = _normalize_allowed_paths(
        allowed_paths, toplevel_bytes, repo_prefix
    )
    stray_files = _collect_stray_files(
        repo_path, repo_prefix, sorted_allowed
    )
    return {
        "repo": toplevel_str,
        "stray_limit": stray_limit,
        "stray_count": len(stray_files),
        "alert": len(stray_files) > stray_limit,
        "allowed_paths": sorted_allowed,
        "stray_files": stray_files,
    }


def _print_text(result: dict) -> None:
    alert_text = "true" if result["alert"] else "false"
    print(
        f"sprawl stray_count={result['stray_count']} "
        f"stray_limit={result['stray_limit']} "
        f"alert={alert_text}"
    )
    for path in result["stray_files"]:
        print(f"stray_file {error_text(path)}")
    if result["alert"]:
        print(
            f"sprawl_alert stray_count={result['stray_count']} "
            f"exceeds stray_limit={result['stray_limit']}"
        )


def run(args: argparse.Namespace) -> int:
    """Execute the sprawl subcommand and return its exit code."""
    result = count_sprawl(args.repo, args.allowed or [], args.stray_limit)
    if args.json:
        print(
            json.dumps(
                result, ensure_ascii=True, separators=(",", ":"), sort_keys=True
            )
        )
    else:
        _print_text(result)
    return 0
