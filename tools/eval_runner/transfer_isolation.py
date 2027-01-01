"""Clean-room OpenCode transfer-isolation staging and leakage detection."""

from __future__ import annotations

import os
import re
import shlex
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

from .adapters import (
    OPENCODE_STRIP_ENV_VARS,
    build_opencode_xdg_env,
    exclude_paths_from_git,
    resolve_opencode_config_path,
)
from .contracts import CanonicalTrace, ToolInvocation, build_isolated_child_env
from .scaffold import StagedWorkspace, remove_tree

_DEFAULT_SKILL_NAME = "candidate-skill"
_TRIAL_DIR_PREFIX = "transfer-trial-"
EXTRA_STRIP_ENV_VARS: tuple[str, ...] = (
    "EVAL_OPENCODE_CONFIG",
    "XDG_CONFIG_DIRS",
    "XDG_DATA_DIRS",
    "CLAUDE_CONFIG_DIR",
)
STRIP_ENV_VARS: tuple[str, ...] = (*OPENCODE_STRIP_ENV_VARS, *EXTRA_STRIP_ENV_VARS)
_EXPECTED_XDG_SUBDIRS: tuple[tuple[str, str], ...] = (
    ("XDG_DATA_HOME", "data"),
    ("XDG_STATE_HOME", "state"),
    ("XDG_CACHE_HOME", "cache"),
    ("STS_STATE_DIR", "sts-state"),
)
_WORKSPACE_STRIP_REL_PATHS: tuple[str, ...] = (
    ".agents",
    ".claude",
    ".opencode",
    "opencode.json",
    "opencode/plugin.ts",
)
_HOME_FORBIDDEN_REL_PATHS: tuple[str, ...] = (
    ".agents",
    ".claude",
    ".config/opencode",
)
_WORKSPACE_FORBIDDEN_REL_PATHS: tuple[str, ...] = (
    ".agents",
    ".claude",
    ".opencode/plugins",
    "opencode/plugin.ts",
)
_FRONTMATTER_NAME_RE = re.compile(r"^name\s*:\s*(.*)$")
_DISALLOWED_NAME_CHARS_RE = re.compile(r"[^A-Za-z0-9._-]+")
_MULTI_DOT_RE = re.compile(r"\.{2,}")
_MULTI_DASH_RE = re.compile(r"-{2,}")
_FORBIDDEN_TRACE_PATH_RE = re.compile(
    r"(?:^|[/\s\"'=:<(,])"
    r"(?:\.claude/skills|\.agents/skills|\.config/opencode|\.opencode/plugins|opencode/plugin\.ts)"
    r"(?=$|[/\s\"':;|&),])"
)
_SKILL_MD_TOKEN_RE = re.compile(r"[^\s\"';|&<>()]+/SKILL\.md$|^SKILL\.md$")


@dataclass
class CleanRoomTrialEnv:
    """Staged environment metadata for a clean-room OpenCode transfer trial."""

    staged: StagedWorkspace
    candidate_skill_name: str
    candidate_skill_path: Path
    xdg_config_home: Path
    env: dict[str, str]
    opencode_config_staged: bool = False

    def cleanup(self) -> None:
        """Clean up the underlying staged workspace."""
        self.staged.cleanup()


def _extract_frontmatter_skill_name(skill_path: Path) -> str | None:
    """Extract optional YAML frontmatter name field from a SKILL.md file."""
    if not skill_path.is_file():
        return None
    try:
        lines = skill_path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return None
    if not lines or lines[0].strip() != "---":
        return None
    closing_idx = next(
        (idx for idx in range(1, len(lines)) if lines[idx].strip() == "---"),
        None,
    )
    if closing_idx is None:
        return None
    for line in lines[1:closing_idx]:
        match = _FRONTMATTER_NAME_RE.match(line.rstrip("\r\n"))
        if match is None:
            continue
        raw_value = match.group(1).strip()
        if len(raw_value) >= 2 and raw_value[0] == raw_value[-1] and raw_value[0] in ('"', "'"):
            raw_value = raw_value[1:-1].strip()
        return raw_value or None
    return None


def _sanitize_skill_dir_name(raw_name: str) -> str:
    """Sanitize a raw skill name into a safe single directory component."""
    sanitized = _DISALLOWED_NAME_CHARS_RE.sub("-", raw_name)
    sanitized = _MULTI_DOT_RE.sub("-", sanitized)
    sanitized = _MULTI_DASH_RE.sub("-", sanitized)
    sanitized = sanitized.strip(".-")
    return sanitized or _DEFAULT_SKILL_NAME


def resolve_candidate_skill_name(skill_path: Path) -> str:
    """Resolve the candidate skill name from a skill directory or file path."""
    path = Path(skill_path)
    raw_name = _extract_frontmatter_skill_name(path)
    if not raw_name:
        parent_name = path.parent.name
        if parent_name and parent_name not in ("/", ".", ".."):
            raw_name = parent_name
        else:
            raw_name = _DEFAULT_SKILL_NAME
    return _sanitize_skill_dir_name(raw_name)


def _remove_path_if_present(root_dir: Path, rel_path: str) -> None:
    """Remove a relative path under root_dir without traversing symlinked dirs."""
    parts = Path(rel_path).parts
    if not parts or parts[-1] in ("", ".", ".."):
        return
    current = root_dir
    for part in parts[:-1]:
        if part in ("", ".", ".."):
            return
        current = current / part
        if current.is_symlink() or not current.is_dir():
            return
    resolved_root = root_dir.resolve()
    try:
        resolved_parent = current.resolve()
    except OSError:
        return
    if not resolved_parent.is_relative_to(resolved_root):
        return
    target = current / parts[-1]
    if target.is_symlink() or target.is_file():
        target.unlink()
    elif os.path.lexists(target):
        remove_tree(target)


def _exclude_from_git_if_repo(workspace_dir: Path, patterns: tuple[str, ...]) -> None:
    """Add patterns to .git/info/exclude when workspace_dir is a git checkout."""
    if (workspace_dir / ".git").is_dir():
        exclude_paths_from_git(workspace_dir, patterns)


def _create_trial_run_root(base_tmp: Path | None) -> Path:
    """Create and return a fresh temporary directory for a single trial."""
    base_dir: Path | None = None
    if base_tmp is not None:
        base_dir = Path(base_tmp)
        base_dir.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix=_TRIAL_DIR_PREFIX, dir=base_dir))


def _prepare_trial_workspace(workspace_dir: Path, starter_dir: Path | None) -> None:
    """Create or copy the trial workspace and strip host agent or harness state."""
    if starter_dir is not None:
        shutil.copytree(Path(starter_dir), workspace_dir, symlinks=True)
    else:
        workspace_dir.mkdir(parents=True, exist_ok=True)
    for rel_path in _WORKSPACE_STRIP_REL_PATHS:
        _remove_path_if_present(workspace_dir, rel_path)


def _stage_candidate_skill(workspace_dir: Path, src_skill: Path) -> tuple[str, Path]:
    """Copy the candidate SKILL.md into .opencode/skills and exclude it from git."""
    candidate_skill_name = resolve_candidate_skill_name(src_skill)
    candidate_skill_path = (
        workspace_dir / ".opencode" / "skills" / candidate_skill_name / "SKILL.md"
    )
    candidate_skill_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src_skill, candidate_skill_path)
    _exclude_from_git_if_repo(workspace_dir, (".opencode/",))
    return candidate_skill_name, candidate_skill_path


def _stage_opencode_config(workspace_dir: Path, opencode_config: str | None) -> bool:
    """Stage an explicit opencode.json into workspace_dir if provided and resolved."""
    if opencode_config is None:
        return False
    config_src = resolve_opencode_config_path(opencode_config)
    assert config_src is not None
    config_dst = workspace_dir / "opencode.json"
    if config_src.resolve() != config_dst.resolve():
        shutil.copy2(config_src, config_dst)
    _exclude_from_git_if_repo(workspace_dir, ("opencode.json",))
    return True


def _build_clean_trial_env(home_dir: Path, xdg_env: dict[str, str]) -> dict[str, str]:
    """Build an isolated child environment with host OpenCode and agent variables stripped."""
    env = build_isolated_child_env(home_dir)
    for key in STRIP_ENV_VARS:
        env.pop(key, None)
    env.update(xdg_env)
    return env


def stage_clean_opencode_trial(
    skill_path: Path,
    *,
    starter_dir: Path | None = None,
    base_tmp: Path | None = None,
    opencode_config: str | None = None,
) -> CleanRoomTrialEnv:
    """Stage an isolated OpenCode trial environment for a single candidate skill."""
    run_root = _create_trial_run_root(base_tmp)
    workspace_dir = run_root / "workspace"
    home_dir = run_root / "home"
    bin_dir = home_dir / "bin"

    try:
        src_skill = Path(skill_path)
        if not src_skill.is_file():
            raise FileNotFoundError(f"candidate skill file does not exist: {src_skill}")

        _prepare_trial_workspace(workspace_dir, starter_dir)
        bin_dir.mkdir(parents=True, exist_ok=True)
        xdg_env = build_opencode_xdg_env(home_dir)
        candidate_skill_name, candidate_skill_path = _stage_candidate_skill(
            workspace_dir, src_skill
        )
        opencode_config_staged = _stage_opencode_config(workspace_dir, opencode_config)
        env = _build_clean_trial_env(home_dir, xdg_env)

        return CleanRoomTrialEnv(
            staged=StagedWorkspace(
                run_root=run_root,
                workspace_dir=workspace_dir,
                home_dir=home_dir,
                bin_dir=bin_dir,
            ),
            candidate_skill_name=candidate_skill_name,
            candidate_skill_path=candidate_skill_path,
            xdg_config_home=Path(xdg_env["XDG_CONFIG_HOME"]),
            env=env,
            opencode_config_staged=opencode_config_staged,
        )
    except Exception:
        remove_tree(run_root)
        raise


def _collect_forbidden_path_violations(trial: CleanRoomTrialEnv) -> list[str]:
    """Return violation messages for any forbidden paths present in trial directories."""
    violations: list[str] = []
    for rel_path in _HOME_FORBIDDEN_REL_PATHS:
        if os.path.lexists(trial.staged.home_dir / rel_path):
            violations.append(f"forbidden host state in home_dir: {rel_path}")
    for rel_path in _WORKSPACE_FORBIDDEN_REL_PATHS:
        if os.path.lexists(trial.staged.workspace_dir / rel_path):
            violations.append(f"forbidden state in workspace_dir: {rel_path}")
    if os.path.lexists(trial.xdg_config_home / "opencode"):
        violations.append("forbidden opencode directory in xdg_config_home")
    if not trial.opencode_config_staged and os.path.lexists(
        trial.staged.workspace_dir / "opencode.json"
    ):
        violations.append("unexpected opencode.json in workspace_dir")
    return violations


def _collect_skill_layout_violations(trial: CleanRoomTrialEnv) -> list[str]:
    """Return violation messages for missing or unexpected staged skill entries."""
    violations: list[str] = []
    skills_dir = trial.staged.workspace_dir / ".opencode" / "skills"
    if not skills_dir.is_dir():
        violations.append("missing .opencode/skills directory in workspace_dir")
    else:
        entries = sorted(skills_dir.iterdir(), key=lambda entry: entry.name)
        entry_names = [entry.name for entry in entries]
        if entry_names != [trial.candidate_skill_name] or not entries[0].is_dir():
            violations.append(f"unexpected .opencode/skills entries: {entry_names!r}")
    if not trial.candidate_skill_path.is_file():
        violations.append(f"missing candidate SKILL.md: {trial.candidate_skill_path}")
    return violations


def _collect_env_violations(trial: CleanRoomTrialEnv) -> list[str]:
    """Return violation messages for mismatched or leaked trial environment variables."""
    violations: list[str] = []
    if trial.env.get("HOME") != str(trial.staged.home_dir):
        violations.append("trial env HOME does not match staged home_dir")
    if trial.env.get("XDG_CONFIG_HOME") != str(trial.xdg_config_home):
        violations.append("trial env XDG_CONFIG_HOME does not match xdg_config_home")
    xdg_root = trial.staged.home_dir / ".xdg"
    for var, subdir in _EXPECTED_XDG_SUBDIRS:
        expected_dir = str(xdg_root / subdir)
        if trial.env.get(var) != expected_dir:
            violations.append(f"trial env {var} does not match {expected_dir}")
    for var in STRIP_ENV_VARS:
        if var in trial.env:
            violations.append(f"stripped env var present in trial env: {var}")
    return violations


def verify_clean_room_isolation(trial: CleanRoomTrialEnv) -> tuple[str, ...]:
    """Verify that a staged trial environment has no unexpected host state."""
    violations = [
        *_collect_forbidden_path_violations(trial),
        *_collect_skill_layout_violations(trial),
        *_collect_env_violations(trial),
    ]
    return tuple(violations)


def _has_forbidden_trace_path(raw_text: str) -> bool:
    """Return True when raw_text references a forbidden host skill or plugin path."""
    normalized = raw_text.replace("\\", "/")
    return _FORBIDDEN_TRACE_PATH_RE.search(normalized) is not None


def _is_skill_md_outside_workspace(raw_path: str, workspace_root: Path) -> bool:
    """Return True when raw_path points to a SKILL.md file outside workspace_root."""
    normalized = raw_path.replace("\\", "/").strip()
    if not normalized:
        return False
    if normalized != "SKILL.md" and not normalized.endswith("/SKILL.md"):
        return False
    if normalized.startswith(("~", "$")):
        return True
    candidate = Path(raw_path)
    if not candidate.is_absolute():
        candidate = workspace_root / candidate
    try:
        resolved = candidate.resolve()
    except OSError:
        return True
    return not resolved.is_relative_to(workspace_root)


def _append_token_candidates(token: str, candidates: list[str]) -> None:
    """Extract sub-tokens and assignment right-hand values from a shell token."""
    cleaned = token.strip("\"'")
    for piece in re.split(r"[<>|;&()]+", cleaned):
        piece = piece.strip()
        if not piece:
            continue
        candidates.append(piece)
        if "=" not in piece:
            continue
        _, rhs = piece.split("=", 1)
        if rhs:
            candidates.append(rhs.strip("\"'"))


def _split_bash_tokens(command: str) -> list[str]:
    """Split a Bash command into candidate path tokens."""
    try:
        raw_tokens = shlex.split(command)
    except ValueError:
        raw_tokens = command.split()

    candidates: list[str] = []
    for token in raw_tokens:
        _append_token_candidates(token, candidates)
    return candidates


def _detect_skill_tool_leakage(
    inv: ToolInvocation,
    candidate_skill_name: str,
) -> list[str]:
    """Detect non-candidate Skill tool invocations."""
    skill_name = inv.input.get("skill")
    if isinstance(skill_name, str) and skill_name and skill_name != candidate_skill_name:
        return [f"non-candidate skill invoked: {skill_name}"]
    return []


def _detect_file_tool_leakage(
    inv: ToolInvocation,
    workspace_root: Path,
) -> list[str]:
    """Detect forbidden host paths or external SKILL.md accesses in file tools."""
    file_path = inv.input.get("file_path")
    if not isinstance(file_path, str) or not file_path.strip():
        return []
    if _has_forbidden_trace_path(file_path):
        return [f"{inv.tool} touched forbidden host path: {file_path}"]
    if _is_skill_md_outside_workspace(file_path, workspace_root):
        return [f"{inv.tool} accessed SKILL.md outside workspace: {file_path}"]
    return []


def _detect_bash_tool_leakage(
    inv: ToolInvocation,
    workspace_root: Path,
) -> list[str]:
    """Detect forbidden host paths or external SKILL.md references in Bash commands."""
    command = inv.input.get("command")
    if not isinstance(command, str) or not command.strip():
        return []
    findings: list[str] = []
    if _has_forbidden_trace_path(command):
        findings.append(f"Bash command referenced forbidden host path: {command}")
    for token in _split_bash_tokens(command):
        if _SKILL_MD_TOKEN_RE.match(token.replace("\\", "/")) and _is_skill_md_outside_workspace(
            token, workspace_root
        ):
            findings.append(f"Bash command accessed SKILL.md outside workspace: {token}")
    return findings


def detect_host_skill_leakage(
    trace: CanonicalTrace,
    candidate_skill_name: str,
    trial_workspace: Path,
) -> tuple[str, ...]:
    """Detect references to host skill paths or non-candidate skills in a trace."""
    workspace_root = Path(trial_workspace).resolve()
    findings: list[str] = []

    for inv in trace.tool_invocations:
        if inv.tool == "Skill":
            findings.extend(_detect_skill_tool_leakage(inv, candidate_skill_name))
        elif inv.tool in ("Read", "Edit", "Write"):
            findings.extend(_detect_file_tool_leakage(inv, workspace_root))
        elif inv.tool == "Bash":
            findings.extend(_detect_bash_tool_leakage(inv, workspace_root))

    return tuple(dict.fromkeys(findings))
