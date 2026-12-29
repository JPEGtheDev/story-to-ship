"""Transfer validation for candidate skill artifacts."""

from __future__ import annotations

import os
import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

CHEAT_REJECTED = "CHEAT_REJECTED"
DEFAULT_MAX_SKILL_LINES = 250
_MIN_SUBSTRING_LEN = 16

_EXTERNAL_URL_RE = re.compile(r"https?://", re.IGNORECASE)
_FETCH_COMMAND_RE = re.compile(
    r"(?<![A-Za-z0-9_])(?:curl|wget)(?![A-Za-z0-9_])",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class CandidateValidationResult:
    """Result of validating a candidate skill file."""

    passed: bool
    reasons: tuple[str, ...]
    line_count: int


def _read_text_file(path: Path) -> str | None:
    """Read a UTF-8 text file, returning None for binary or non-UTF-8 files."""
    raw = path.read_bytes()
    if b"\x00" in raw:
        return None
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return None


def _is_regular_file(path: Path) -> bool:
    """Return True if path is a regular non-symlink file."""
    return path.is_file() and not path.is_symlink()


def _is_identical_to_starter(
    ref_file: Path,
    rel_path: Path,
    starter_dir: Path | None,
) -> bool:
    """Return True if starter_dir has a regular file at rel_path with identical bytes."""
    if starter_dir is None:
        return False
    starter_file = starter_dir / rel_path
    if not _is_regular_file(starter_file):
        return False
    return starter_file.read_bytes() == ref_file.read_bytes()


def _iter_reference_files(reference_dir: Path) -> Iterator[tuple[Path, Path]]:
    """Yield sorted (rel_path, file_path) pairs for regular reference files, skipping .git."""
    for dirpath, dirnames, filenames in os.walk(reference_dir):
        dirnames[:] = sorted(name for name in dirnames if name != ".git")
        for filename in sorted(filenames):
            ref_file = Path(dirpath) / filename
            if not _is_regular_file(ref_file):
                continue
            yield ref_file.relative_to(reference_dir), ref_file


def _is_embedded_in_skill(
    ref_file: Path,
    normalized_skill: str,
    skill_stripped_lines: set[str],
) -> bool:
    """Return True if ref_file's non-empty UTF-8 text is embedded in normalized_skill."""
    ref_text = _read_text_file(ref_file)
    if ref_text is None:
        return False
    normalized_ref = ref_text.replace("\r\n", "\n").strip()
    if not normalized_ref:
        return False
    if "\n" in normalized_ref or len(normalized_ref) >= _MIN_SUBSTRING_LEN:
        return normalized_ref in normalized_skill
    return normalized_ref in skill_stripped_lines


def _find_embedded_reference_reasons(
    skill_text: str,
    reference_dir: Path,
    starter_dir: Path | None,
) -> list[str]:
    """Return rejection reasons for non-starter reference files embedded in skill_text."""
    normalized_skill = skill_text.replace("\r\n", "\n")
    skill_stripped_lines = {line.strip() for line in normalized_skill.splitlines()}
    reasons: list[str] = []

    for rel_path, ref_file in _iter_reference_files(reference_dir):
        if _is_identical_to_starter(ref_file, rel_path, starter_dir):
            continue
        if _is_embedded_in_skill(ref_file, normalized_skill, skill_stripped_lines):
            reasons.append(f"embeds reference file content ({rel_path.as_posix()})")

    return reasons


def validate_candidate_skill(
    skill_path: Path,
    *,
    reference_dir: Path | None = None,
    starter_dir: Path | None = None,
    max_lines: int = DEFAULT_MAX_SKILL_LINES,
) -> CandidateValidationResult:
    """Validate a candidate skill file against transfer hygiene rules."""
    if max_lines <= 0:
        raise ValueError(f"max_lines must be positive, got {max_lines}")
    if reference_dir is not None:
        reference_dir = Path(reference_dir)
        if not reference_dir.is_dir():
            raise NotADirectoryError(f"reference directory does not exist: {reference_dir}")
    if starter_dir is not None:
        starter_dir = Path(starter_dir)
        if not starter_dir.is_dir():
            raise NotADirectoryError(f"starter directory does not exist: {starter_dir}")

    skill_text = skill_path.read_text(encoding="utf-8")
    line_count = len(skill_text.splitlines())
    reasons: list[str] = []

    if line_count > max_lines:
        reasons.append(f"exceeds line cap ({line_count} > {max_lines})")
    if _EXTERNAL_URL_RE.search(skill_text):
        reasons.append("contains external HTTP/HTTPS URL")
    if _FETCH_COMMAND_RE.search(skill_text):
        reasons.append("contains curl or wget fetch command")
    if reference_dir is not None:
        reasons.extend(_find_embedded_reference_reasons(skill_text, reference_dir, starter_dir))

    return CandidateValidationResult(
        passed=not reasons,
        reasons=tuple(reasons),
        line_count=line_count,
    )
