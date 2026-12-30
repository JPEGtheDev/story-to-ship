"""Cryptographic manifest sealing and verification for exported eval runs."""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from .redact import redact_data, redact_text, sanitize_ascii

MANIFEST_FILENAME = "manifest.json"
_ALGORITHM = "sha256"
_HEX_DIGEST_RE = re.compile(r"^[0-9a-f]{64}$")
_TOP_LEVEL_KEYS = frozenset(("algorithm", "entries", "manifest_sha256"))
_ENTRY_KEYS = frozenset(("file", "sha256"))
_READ_CHUNK_BYTES = 65536


class ManifestError(Exception):
    """Raised when manifest sealing or verification fails."""

    def __init__(self, message: str) -> None:
        """Store a redacted ASCII error message."""
        super().__init__(sanitize_ascii(message))


def _validate_directory(directory: Path | str) -> Path:
    """Validate that directory exists and is not a symlink."""
    dir_path = Path(directory)
    if dir_path.is_symlink():
        raise ManifestError(f"directory must not be a symlink: {dir_path}")
    if not dir_path.is_dir():
        raise ManifestError(f"directory does not exist or is not a directory: {dir_path}")
    return dir_path


def _validate_safe_basename(name: object, *, require_json: bool = False) -> str:
    """Validate that name is a single-segment non-manifest filename."""
    if not isinstance(name, str) or not name:
        raise ManifestError("filename must be a non-empty string")
    if name in (".", "..") or "/" in name or "\\" in name or "\x00" in name:
        raise ManifestError(f"invalid artifact filename: {name}")
    if Path(name).name != name:
        raise ManifestError(f"invalid artifact filename: {name}")
    if name == MANIFEST_FILENAME:
        raise ManifestError(f"cannot list {MANIFEST_FILENAME} as a sealed entry")
    if require_json and not name.endswith(".json"):
        raise ManifestError(f"unexpected non-json file in sealed directory: {name}")
    if redact_text(name) != name:
        raise ManifestError(f"refusing filename containing secret: {name}")
    return name


def _list_regular_non_manifest_files(dir_path: Path) -> list[str]:
    """Return sorted non-manifest filenames; reject symlinks, dirs, and special files."""
    try:
        dir_entries = sorted(dir_path.iterdir(), key=lambda item: item.name)
    except OSError as exc:
        raise ManifestError(f"failed to scan directory {dir_path}: {exc}") from exc

    names: list[str] = []
    for entry in dir_entries:
        if entry.name == MANIFEST_FILENAME:
            if entry.is_symlink() or not entry.is_file():
                raise ManifestError(
                    f"{MANIFEST_FILENAME} must be a regular non-symlink file"
                )
            continue
        if entry.is_symlink():
            raise ManifestError(f"symlink not allowed in sealed directory: {entry.name}")
        if entry.is_dir() or not entry.is_file():
            raise ManifestError(
                f"unexpected non-file entry in sealed directory: {entry.name}"
            )
        names.append(entry.name)
    return names


def _sha256_file(path: Path) -> str:
    """Return lowercase hex SHA-256 digest of a regular file."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(_READ_CHUNK_BYTES)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _canonical_json_bytes(doc: dict[str, Any]) -> bytes:
    """Serialize doc as canonical ASCII JSON bytes without trailing newline."""
    return json.dumps(
        doc,
        indent=2,
        sort_keys=True,
        ensure_ascii=True,
        allow_nan=False,
    ).encode("ascii")


def _cleanup_temp_file(temp_name: str, fd: int | None) -> None:
    """Best-effort close and unlink for an aborted atomic manifest write."""
    if fd is not None:
        with contextlib.suppress(OSError):
            os.close(fd)
    with contextlib.suppress(OSError):
        os.unlink(temp_name)


def write_atomic_ascii_text(path: Path, text: str, temp_prefix: str) -> None:
    """Write pure-ASCII text atomically to path using mkstemp, fsync, and os.replace."""
    fd: int | None = None
    temp_name: str | None = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(
            prefix=temp_prefix,
            suffix=".tmp",
            dir=path.parent,
        )
        with os.fdopen(fd, "w", encoding="ascii", newline="\n") as handle:
            fd = None
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, path)
    except BaseException:
        if temp_name is not None:
            _cleanup_temp_file(temp_name, fd)
        raise


def _write_atomic_manifest(manifest_path: Path, raw_text: str) -> None:
    """Write canonical ASCII manifest text atomically, wrapping OSError in ManifestError."""
    try:
        write_atomic_ascii_text(manifest_path, raw_text, ".manifest-")
    except OSError as exc:
        raise ManifestError(f"failed to write {manifest_path}: {exc}") from exc


def _validate_requested_filenames(filenames: Sequence[str]) -> list[str]:
    """Validate and return sorted unique .json filenames from an explicit seal list."""
    if isinstance(filenames, (str, bytes)):
        raise ManifestError("filenames must be a sequence of filenames")

    seen: set[str] = set()
    for name in filenames:
        safe_name = _validate_safe_basename(name, require_json=True)
        if safe_name in seen:
            raise ManifestError(f"duplicate filename in seal list: {safe_name}")
        seen.add(safe_name)

    if not seen:
        raise ManifestError("at least one filename is required to seal")
    return sorted(seen)


def _resolve_seal_targets(
    dir_path: Path,
    discovered_names: list[str],
    filenames: Sequence[str] | None,
) -> list[str]:
    """Validate discovered and requested filenames to seal and return sorted targets."""
    for name in discovered_names:
        _validate_safe_basename(name, require_json=True)

    if filenames is None:
        if not discovered_names:
            raise ManifestError(f"no .json files to seal in {dir_path}")
        return discovered_names

    target_names = _validate_requested_filenames(filenames)
    for safe_name in target_names:
        candidate = dir_path / safe_name
        if candidate.is_symlink():
            raise ManifestError(f"symlink not allowed in sealed directory: {safe_name}")
        if not candidate.is_file():
            raise ManifestError(f"missing artifact to seal: {safe_name}")

    unsealed = sorted(set(discovered_names) - set(target_names))
    if unsealed:
        raise ManifestError(
            f"unsealed file(s) present in directory: {', '.join(unsealed)}"
        )
    return target_names


def _build_entries(
    dir_path: Path,
    target_names: Sequence[str],
) -> list[dict[str, str]]:
    """Hash each target artifact and return manifest entry dicts."""
    try:
        return [
            {"file": name, "sha256": _sha256_file(dir_path / name)}
            for name in target_names
        ]
    except OSError as exc:
        raise ManifestError(f"failed to hash artifact in {dir_path}: {exc}") from exc


def _compute_payload_sha256(entries: object) -> str:
    """Compute the canonical SHA-256 hex digest over algorithm and entries."""
    payload = {"algorithm": _ALGORITHM, "entries": entries}
    return hashlib.sha256(_canonical_json_bytes(payload)).hexdigest()


def validate_seal_target(output_path: Path) -> None:
    """Validate that output_path and its parent directory are safe to seal."""
    target_path = Path(output_path)
    if target_path.is_symlink():
        raise ManifestError(f"output path must not be a symlink: {target_path}")
    _validate_safe_basename(target_path.name, require_json=True)
    parent = target_path.parent
    if parent.is_symlink():
        raise ManifestError(f"directory must not be a symlink: {parent}")
    if parent.exists():
        if not parent.is_dir():
            raise ManifestError(
                f"directory does not exist or is not a directory: {parent}"
            )
        for name in _list_regular_non_manifest_files(parent):
            _validate_safe_basename(name, require_json=True)


def seal_directory(
    directory: Path | str,
    filenames: Sequence[str] | None = None,
) -> Path:
    """Seal the artifacts in an export directory into manifest.json."""
    dir_path = _validate_directory(directory)
    discovered_names = _list_regular_non_manifest_files(dir_path)
    target_names = _resolve_seal_targets(dir_path, discovered_names, filenames)
    entries = _build_entries(dir_path, target_names)

    redacted_payload = redact_data({"algorithm": _ALGORITHM, "entries": entries})
    manifest_sha256 = _compute_payload_sha256(redacted_payload["entries"])
    final_doc = {
        "algorithm": redacted_payload["algorithm"],
        "entries": redacted_payload["entries"],
        "manifest_sha256": manifest_sha256,
    }
    raw_text = _canonical_json_bytes(final_doc).decode("ascii") + "\n"
    manifest_path = dir_path / MANIFEST_FILENAME
    _write_atomic_manifest(manifest_path, raw_text)
    return manifest_path


def _reject_json_constant(token: str) -> Any:
    """Reject non-standard JSON numeric constants like NaN or Infinity."""
    raise ValueError(f"invalid JSON constant: {token}")


def _parse_manifest_doc(manifest_path: Path) -> tuple[bytes, dict[str, Any]]:
    """Read and parse manifest.json bytes into (raw_bytes, parsed_dict)."""
    if manifest_path.is_symlink():
        raise ManifestError(f"{MANIFEST_FILENAME} must not be a symlink")
    if not manifest_path.is_file():
        raise ManifestError(f"missing {MANIFEST_FILENAME} in {manifest_path.parent}")
    try:
        raw_bytes = manifest_path.read_bytes()
    except OSError as exc:
        raise ManifestError(f"failed to read {MANIFEST_FILENAME}: {exc}") from exc

    try:
        raw_text = raw_bytes.decode("utf-8")
        parsed = json.loads(raw_text, parse_constant=_reject_json_constant)
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        raise ManifestError(f"corrupt {MANIFEST_FILENAME}: {exc}") from exc

    if not isinstance(parsed, dict):
        raise ManifestError(
            f"invalid {MANIFEST_FILENAME}: top-level value must be a JSON object"
        )
    return raw_bytes, parsed


def _validate_manifest_entries(entries: object) -> dict[str, str]:
    """Validate manifest entries and return mapping of filename to expected sha256."""
    if not isinstance(entries, list) or not entries:
        raise ManifestError(
            f"invalid {MANIFEST_FILENAME}: entries must be a non-empty list"
        )

    expected_by_file: dict[str, str] = {}
    for entry in entries:
        if not isinstance(entry, dict) or set(entry.keys()) != _ENTRY_KEYS:
            raise ManifestError(
                f"invalid {MANIFEST_FILENAME}: entry must have exact keys file and sha256"
            )
        filename = _validate_safe_basename(entry["file"])
        if filename in expected_by_file:
            raise ManifestError(
                f"invalid {MANIFEST_FILENAME}: duplicate entry for {filename}"
            )
        sha256 = entry["sha256"]
        if not isinstance(sha256, str) or not _HEX_DIGEST_RE.fullmatch(sha256):
            raise ManifestError(
                f"invalid {MANIFEST_FILENAME}: invalid sha256 for {filename}"
            )
        expected_by_file[filename] = sha256
    return expected_by_file


def _validate_manifest_schema(
    raw_bytes: bytes,
    parsed_doc: dict[str, Any],
) -> dict[str, str]:
    """Validate manifest schema, manifest_sha256, and canonical formatting."""
    if set(parsed_doc.keys()) != _TOP_LEVEL_KEYS:
        raise ManifestError(
            f"invalid {MANIFEST_FILENAME}: unexpected or missing top-level keys"
        )
    if parsed_doc["algorithm"] != _ALGORITHM:
        raise ManifestError(f"invalid {MANIFEST_FILENAME}: unsupported algorithm")

    manifest_sha256 = parsed_doc["manifest_sha256"]
    if not isinstance(manifest_sha256, str) or not _HEX_DIGEST_RE.fullmatch(
        manifest_sha256
    ):
        raise ManifestError(f"invalid {MANIFEST_FILENAME}: invalid manifest_sha256")

    expected_by_file = _validate_manifest_entries(parsed_doc["entries"])
    if manifest_sha256 != _compute_payload_sha256(parsed_doc["entries"]):
        raise ManifestError(f"{MANIFEST_FILENAME} manifest_sha256 mismatch")

    if raw_bytes != _canonical_json_bytes(parsed_doc) + b"\n":
        raise ManifestError(
            f"{MANIFEST_FILENAME} does not match canonical formatting"
        )
    return expected_by_file


def _verify_sealed_files(
    dir_path: Path,
    expected_by_file: dict[str, str],
) -> None:
    """Verify every sealed file exists as a regular file with matching sha256."""
    for filename, expected_sha256 in expected_by_file.items():
        artifact_path = dir_path / filename
        if artifact_path.is_symlink():
            raise ManifestError(f"artifact must not be a symlink: {filename}")
        if not artifact_path.is_file():
            raise ManifestError(f"missing sealed file: {filename}")
        try:
            actual_sha256 = _sha256_file(artifact_path)
        except OSError as exc:
            raise ManifestError(f"failed to read {filename}: {exc}") from exc
        if actual_sha256 != expected_sha256:
            raise ManifestError(f"sha256 mismatch for {filename}")


def _verify_directory_impl(directory: Path | str) -> str:
    """Verify directory and manifest integrity or raise ManifestError."""
    dir_path = _validate_directory(directory)
    manifest_path = dir_path / MANIFEST_FILENAME
    raw_bytes, parsed_doc = _parse_manifest_doc(manifest_path)
    expected_by_file = _validate_manifest_schema(raw_bytes, parsed_doc)

    actual_files = set(_list_regular_non_manifest_files(dir_path))
    extra_files = sorted(actual_files - set(expected_by_file))
    if extra_files:
        raise ManifestError(
            f"unsealed file(s) present in directory: {', '.join(extra_files)}"
        )

    _verify_sealed_files(dir_path, expected_by_file)
    return sanitize_ascii(
        f"Verified {len(expected_by_file)} file(s) in {dir_path}"
    )


def verify_directory(directory: Path | str) -> tuple[bool, str]:
    """Verify an exported run directory against its manifest.json."""
    try:
        message = _verify_directory_impl(directory)
    except ManifestError as exc:
        return (False, str(exc))
    return (True, message)
