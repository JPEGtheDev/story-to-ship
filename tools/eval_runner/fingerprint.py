"""Configuration fingerprint for eval checkpoints: build, digest, diff and merge."""

from __future__ import annotations

import copy
import hashlib
import json
import os
import stat
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from .cases import BASH_CHECKS_FOLDER, GRADERS_FOLDER
from .contracts import CaseSpec
from .judges import default_judge_model, sanitize_judge_url

_DIGEST_PREFIX = "sha256:"
_READ_CHUNK_BYTES = 1 << 16
_LINK_PREFIX = "link:"
_MISSING = object()

_SKILL_ENTRIES = (
    ".agents",
    ".claude-plugin",
    ".mcp.json",
    "agents",
    "commands",
    "hooks",
    "opencode",
    "package.json",
    "scripts",
    "skills",
    "tools/two_edit_runner",
)
_IGNORED_FOLDERS = frozenset({"__pycache__", "node_modules"})
_IGNORED_FILES = frozenset({".DS_Store"})
_IGNORED_SUFFIXES = (".pyc",)
NESTED_SECTIONS = ("harnesses", "cases")

_JUDGE_NONE = "none"
_LOCAL_JUDGE = "local"
_CLAUDE_JUDGE = "claude"
_CLAUDE_HARNESS = "claude"
_OPENCODE_HARNESS = "opencode"
_SETTINGS_FILE_NAME = "settings.json"
_SETTINGS_RELATIVE_PATH = (".claude", _SETTINGS_FILE_NAME)
_CONFIG_DIR_ENV_KEY = "CLAUDE_CONFIG_DIR"
_JUDGE_FIELD_PREFIX = "judge_"
_SETTINGS_ENV_KEY = "env"
_SETTINGS_FIELDS = {
    "model": "settings_model",
    "effortLevel": "settings_effort",
    "alwaysThinkingEnabled": "settings_thinking",
}
_CLAUDE_ENV_FIELDS = {
    "ANTHROPIC_MODEL": "env_model",
    "CLAUDE_CODE_EFFORT_LEVEL": "reasoning_effort",
    "MAX_THINKING_TOKENS": "max_thinking_tokens",
    "CLAUDE_CODE_MAX_OUTPUT_TOKENS": "max_output_tokens",
    "CLAUDE_CODE_SUBAGENT_MODEL": "subagent_model",
    "ANTHROPIC_DEFAULT_OPUS_MODEL": "opus_alias",
    "ANTHROPIC_DEFAULT_SONNET_MODEL": "sonnet_alias",
    "ANTHROPIC_DEFAULT_HAIKU_MODEL": "haiku_alias",
}


def digest(payload: Any) -> str:
    """Return a stable hex digest of a JSON-compatible payload."""
    text = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return _DIGEST_PREFIX + hashlib.sha256(text.encode("ascii")).hexdigest()


def _sha256_file(path: Path) -> str:
    """Return the sha256 hex digest of a file's bytes, read in chunks."""
    hasher = hashlib.sha256()
    with open(path, "rb") as handle:
        chunk = handle.read(_READ_CHUNK_BYTES)
        while chunk:
            hasher.update(chunk)
            chunk = handle.read(_READ_CHUNK_BYTES)
    return hasher.hexdigest()


def _folder_key(status: os.stat_result) -> tuple[int, int]:
    """Return the (device, inode) pair that identifies a folder from its stat result."""
    return (status.st_dev, status.st_ino)


def _is_ignored(name: str, status: os.stat_result) -> bool:
    """Return True for names left out of tree hashes: folders by name, files by name or suffix."""
    if stat.S_ISDIR(status.st_mode):
        return name in _IGNORED_FOLDERS
    if stat.S_ISREG(status.st_mode):
        return name in _IGNORED_FILES or name.endswith(_IGNORED_SUFFIXES)
    return False


def _collect_entry(
    path: Path, rel: str, name: str, ancestors: frozenset, out: dict[str, str]
) -> None:
    """Record one path under its relative name, following links and skipping loops."""
    try:
        status = os.stat(path)
    except OSError:
        if not os.path.islink(path):
            raise
        out[rel] = _LINK_PREFIX + os.readlink(path)
        return
    if _is_ignored(name, status):
        return
    if stat.S_ISDIR(status.st_mode):
        key = _folder_key(status)
        if key not in ancestors:
            _collect_folder(path, rel + "/", ancestors | {key}, out, frozenset())
    elif stat.S_ISREG(status.st_mode):
        out[rel] = _sha256_file(path)


def _collect_folder(
    folder: Path,
    prefix: str,
    ancestors: frozenset,
    out: dict[str, str],
    skip_top: frozenset,
) -> None:
    """Record every eligible file under folder, keyed by its posix relative path."""
    with os.scandir(folder) as entries:
        for entry in entries:
            if not prefix and entry.name in skip_top:
                continue
            _collect_entry(
                Path(entry.path), prefix + entry.name, entry.name, ancestors, out
            )


def _files_under(root: Path, skip_top: frozenset) -> dict[str, str]:
    """Return the eligible files under root, keyed by relative path, leaving out the named top-level entries."""
    files: dict[str, str] = {}
    if root.exists():
        _collect_folder(root, "", frozenset({_folder_key(os.stat(root))}), files, skip_top)
    return files


def _tree_digest(root: Path, skip_top: frozenset) -> str:
    """Return the digest of the tree under root, leaving out the named top-level entries."""
    return digest(_files_under(root, skip_top))


def hash_tree(root: Path) -> str:
    """Return a stable hex digest of the file names and bytes under root."""
    return _tree_digest(root, frozenset())


def _skill_digest(repo_root: Path) -> str:
    """Return the digest of the skill entries that exist under repo_root."""
    entries: dict[str, str] = {}
    for name in _SKILL_ENTRIES:
        path = repo_root / name
        if path.is_dir():
            entries[name] = hash_tree(path)
        elif path.is_file():
            entries[name] = _sha256_file(path)
    return digest(entries)


def _global_section(
    repo_root: Path,
    judge: str,
    judge_model: str | None,
    timeout_seconds: int,
    env: Mapping[str, str],
    judge_url: str | None = None,
) -> dict[str, Any]:
    """Return the global fingerprint fields."""
    section: dict[str, Any] = {
        "skill": _skill_digest(repo_root),
        "judge": judge,
        "timeout": timeout_seconds,
    }
    if judge != _JUDGE_NONE:
        section["judge_model"] = judge_model or default_judge_model(judge)
    if judge == _LOCAL_JUDGE and judge_url is not None:
        section["judge_url"] = sanitize_judge_url(judge_url)
    if judge == _CLAUDE_JUDGE:
        for field, value in _claude_fields(env).items():
            section[_JUDGE_FIELD_PREFIX + field] = value
    return section


def _grader_digest(case_dir: Path) -> str:
    """Return the grader digest: the graders folder, plus bash-checks when the case has that folder.

    A case without bash-checks gets the digest of its graders folder alone, as before bash-checks existed.
    """
    graders = _files_under(case_dir / GRADERS_FOLDER, frozenset())
    bash_checks = case_dir / BASH_CHECKS_FOLDER
    if not os.path.lexists(bash_checks):
        return digest(graders)
    checks: dict[str, str] = {}
    ancestors = frozenset({_folder_key(os.stat(case_dir))})
    _collect_entry(bash_checks, BASH_CHECKS_FOLDER, BASH_CHECKS_FOLDER, ancestors, checks)
    return digest({GRADERS_FOLDER: graders, BASH_CHECKS_FOLDER: checks})


def _case_entry(repo_root: Path, case: CaseSpec) -> dict[str, str]:
    """Return the case and grader digests for one case folder."""
    case_dir = repo_root / case.case_dir
    return {
        "case": _tree_digest(case_dir, frozenset({GRADERS_FOLDER, BASH_CHECKS_FOLDER})),
        "grader": _grader_digest(case_dir),
    }


def _read_settings(path: Path) -> dict[str, Any]:
    """Return the parsed settings object, or an empty mapping when unusable."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _settings_path(env: Mapping[str, str]) -> Path | None:
    """Return the settings.json the child reads: CLAUDE_CONFIG_DIR when set, else HOME/.claude."""
    config_dir = env.get(_CONFIG_DIR_ENV_KEY)
    if config_dir:
        return Path(config_dir) / _SETTINGS_FILE_NAME
    home = env.get("HOME")
    if not home:
        return None
    return Path(home).joinpath(*_SETTINGS_RELATIVE_PATH)


def _settings_fields(env: Mapping[str, str]) -> dict[str, Any]:
    """Return the listed fields read from the user's settings.json."""
    path = _settings_path(env)
    if path is None:
        return {}
    settings = _read_settings(path)
    fields: dict[str, Any] = {}
    for key, field in _SETTINGS_FIELDS.items():
        value = settings.get(key)
        if value is not None and value != "":
            fields[field] = value
    env_block = settings.get(_SETTINGS_ENV_KEY)
    if isinstance(env_block, dict):
        picked = {var: env_block[var] for var in _CLAUDE_ENV_FIELDS if var in env_block}
        if picked:
            fields["settings_env"] = picked
    return fields


def _claude_fields(env: Mapping[str, str]) -> dict[str, Any]:
    """Return the Claude harness fields from the environment and settings.json."""
    fields: dict[str, Any] = {}
    for var, field in _CLAUDE_ENV_FIELDS.items():
        if env.get(var):
            fields[field] = env[var]
    fields.update(_settings_fields(env))
    return fields


def _harness_entry(
    name: str,
    model: str | None,
    env: Mapping[str, str],
    opencode_config: Path | None,
) -> dict[str, Any]:
    """Return the fingerprint entry for one harness."""
    entry: dict[str, Any] = {}
    if model:
        entry["model"] = model
    if name == _CLAUDE_HARNESS:
        entry.update(_claude_fields(env))
    if name == _OPENCODE_HARNESS and opencode_config is not None:
        entry["opencode_config"] = _sha256_file(opencode_config)
    return entry


def build_fingerprint(
    *,
    repo_root: Path,
    cases: Sequence[CaseSpec],
    harness_models: Mapping[str, str | None],
    judge: str,
    judge_model: str | None,
    timeout_seconds: int,
    opencode_config: Path | None,
    env: Mapping[str, str],
    judge_url: str | None = None,
) -> dict[str, Any]:
    """Build the configuration fingerprint saved with a checkpoint."""
    return {
        "global": _global_section(
            repo_root,
            judge,
            judge_model,
            timeout_seconds,
            env,
            judge_url=judge_url,
        ),
        "harnesses": {
            name: _harness_entry(name, model, env, opencode_config)
            for name, model in harness_models.items()
        },
        "cases": {case.name: _case_entry(repo_root, case) for case in cases},
    }


def _changed_fields(old: Mapping[str, Any], new: Mapping[str, Any]) -> list[str]:
    """Return the sorted fields whose values differ, counting one-sided fields as changed."""
    return [
        field
        for field in sorted(set(old) | set(new))
        if old.get(field, _MISSING) != new.get(field, _MISSING)
    ]


def _nested_diff(
    saved: Mapping[str, Any],
    current: Mapping[str, Any],
    section: str,
    label_prefix: str,
) -> list[str]:
    """Return the changed field names of entries present on both sides."""
    saved_entries = saved.get(section, {})
    current_entries = current.get(section, {})
    names: list[str] = []
    for name in sorted(set(saved_entries) & set(current_entries)):
        for field in _changed_fields(saved_entries[name], current_entries[name]):
            names.append(f"{field} ({label_prefix}{name})")
    return names


def diff_fingerprints(
    saved: Mapping[str, Any],
    current: Mapping[str, Any],
) -> list[str]:
    """Return the sorted names of the fields that differ between two fingerprints."""
    names = _changed_fields(saved.get("global", {}), current.get("global", {}))
    names.extend(_nested_diff(saved, current, "harnesses", ""))
    names.extend(_nested_diff(saved, current, "cases", "case "))
    return sorted(names)


def merge_fingerprints(
    saved: Mapping[str, Any],
    current: Mapping[str, Any],
) -> dict[str, Any]:
    """Return saved extended with the harness and case entries only current holds."""
    merged = copy.deepcopy(dict(saved))
    for section in NESTED_SECTIONS:
        target = merged.setdefault(section, {})
        for name, entry in current.get(section, {}).items():
            if name not in target:
                target[name] = copy.deepcopy(entry)
    return merged
