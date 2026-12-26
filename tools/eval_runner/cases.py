"""Eval case discovery, minimal YAML frontmatter parsing, and validation."""

from __future__ import annotations

import fnmatch
import re
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from .bash_checks import validate_bash_command_config
from .contracts import REGEX_FLAG_MAP, CaseSpec, GraderSpec

_ALLOWED_ARMS = frozenset({"with", "without", "both"})
_ALLOWED_REGEX_MATCHES = frozenset({"contains", "not_contains", "absent"})
_ALLOWED_STRING_TARGETS = frozenset({"last_message", "trace"})
_ALLOWED_LLM_FOCUS = frozenset({"last_message", "trace"})
# The folder names and the type name the walkers share with the loader.
GRADERS_FOLDER = "graders"
BASH_CHECKS_FOLDER = "bash-checks"
BASH_COMMAND_TYPE = "bash_command"
_INT_RE = re.compile(r"[+-]?[0-9]+")
_HEX_ESCAPE_WIDTHS: dict[str, int] = {"x": 2, "u": 4, "U": 8}
_DOUBLE_QUOTE_ESCAPES: dict[str, str] = {
    "\\": "\\",
    '"': '"',
    "/": "/",
    "'": "'",
    "0": "\0",
    "a": "\a",
    "b": "\b",
    "e": "\x1b",
    "f": "\f",
    "n": "\n",
    "r": "\r",
    "t": "\t",
    "v": "\v",
    " ": " ",
    "_": "\xa0",
    "N": "\u0085",
    "L": "\u2028",
    "P": "\u2029",
}


class CaseLoadError(ValueError):
    """Raised when an eval case directory or definition is invalid."""


def _parse_single_quoted(raw: str, source_path: Path, lineno: int) -> str:
    """Parse a YAML single-quoted scalar without backslash escape handling."""
    chars: list[str] = []
    idx = 1
    length = len(raw)
    while idx < length:
        ch = raw[idx]
        if ch == "'":
            if idx + 1 < length and raw[idx + 1] == "'":
                chars.append("'")
                idx += 2
                continue
            trailing = raw[idx + 1 :].strip()
            if trailing:
                raise CaseLoadError(
                    f"{source_path}:{lineno}: unexpected trailing text after single-quoted string"
                )
            return "".join(chars)
        chars.append(ch)
        idx += 1
    raise CaseLoadError(f"{source_path}:{lineno}: unclosed single-quoted string")


def _parse_hex_escape(
    raw: str, idx: int, digits: int, source_path: Path, lineno: int
) -> tuple[str, int]:
    """Decode a \\x, \\u, or \\U escape sequence inside a double-quoted scalar."""
    hex_slice = raw[idx : idx + digits]
    if len(hex_slice) < digits:
        raise CaseLoadError(f"{source_path}:{lineno}: incomplete unicode/hex escape")
    try:
        code_point = int(hex_slice, 16)
        if code_point < 0 or code_point > sys.maxunicode:
            raise ValueError("code point out of range")
        ch = chr(code_point)
    except ValueError as exc:
        raise CaseLoadError(
            f"{source_path}:{lineno}: invalid hex escape {hex_slice!r}"
        ) from exc
    return ch, idx + digits


def _decode_double_quote_escape(
    raw: str, idx: int, source_path: Path, lineno: int
) -> tuple[str, int]:
    """Decode one backslash escape sequence starting at idx in a double-quoted scalar."""
    if idx >= len(raw):
        raise CaseLoadError(
            f"{source_path}:{lineno}: trailing backslash in double-quoted string"
        )
    esc = raw[idx]
    if esc in _DOUBLE_QUOTE_ESCAPES:
        return _DOUBLE_QUOTE_ESCAPES[esc], idx + 1
    hex_width = _HEX_ESCAPE_WIDTHS.get(esc)
    if hex_width is not None:
        return _parse_hex_escape(raw, idx + 1, hex_width, source_path, lineno)
    raise CaseLoadError(
        f"{source_path}:{lineno}: unsupported escape \\{esc} in double-quoted string"
    )


def _parse_double_quoted(raw: str, source_path: Path, lineno: int) -> str:
    """Parse a YAML double-quoted scalar interpreting standard escape sequences."""
    chars: list[str] = []
    idx = 1
    length = len(raw)
    while idx < length:
        ch = raw[idx]
        if ch == '"':
            if raw[idx + 1 :].strip():
                raise CaseLoadError(
                    f"{source_path}:{lineno}: unexpected trailing text after double-quoted string"
                )
            return "".join(chars)
        if ch == "\\":
            decoded, idx = _decode_double_quote_escape(raw, idx + 1, source_path, lineno)
            chars.append(decoded)
            continue
        chars.append(ch)
        idx += 1
    raise CaseLoadError(f"{source_path}:{lineno}: unclosed double-quoted string")


def _advance_past_quote(text: str, start_idx: int) -> int | None:
    """Return the index after the quoted span at start_idx, or None if unclosed."""
    quote = text[start_idx]
    idx = start_idx + 1
    length = len(text)
    if quote == "'":
        while idx < length:
            if text[idx] != "'":
                idx += 1
            elif idx + 1 < length and text[idx + 1] == "'":
                idx += 2
            else:
                return idx + 1
        return None
    while idx < length:
        if text[idx] == "\\":
            idx += 2
        elif text[idx] == '"':
            return idx + 1
        else:
            idx += 1
    return None


def _split_top_level(inner: str, source_path: Path, lineno: int) -> list[str]:
    """Split an inline YAML list or map body on top-level commas."""
    if not inner.strip():
        return []
    parts: list[str] = []
    start = 0
    idx = 0
    bracket_depth = 0
    brace_depth = 0

    while idx < len(inner):
        ch = inner[idx]
        if ch in ("'", '"'):
            next_idx = _advance_past_quote(inner, idx)
            if next_idx is None:
                raise CaseLoadError(f"{source_path}:{lineno}: malformed inline collection")
            idx = next_idx
            continue
        if ch == "[":
            bracket_depth += 1
        elif ch == "]":
            bracket_depth -= 1
            if bracket_depth < 0:
                raise CaseLoadError(f"{source_path}:{lineno}: unmatched ']' in inline value")
        elif ch == "{":
            brace_depth += 1
        elif ch == "}":
            brace_depth -= 1
            if brace_depth < 0:
                raise CaseLoadError(f"{source_path}:{lineno}: unmatched '}}' in inline value")
        elif ch == "," and bracket_depth == 0 and brace_depth == 0:
            parts.append(inner[start:idx])
            start = idx + 1
        idx += 1

    if bracket_depth != 0 or brace_depth != 0:
        raise CaseLoadError(f"{source_path}:{lineno}: malformed inline collection")

    tail = inner[start:]
    if tail.strip():
        parts.append(tail)
    return parts


def _find_unquoted_colon(text: str) -> int:
    """Return index of the first top-level ':' outside quotes, or -1."""
    idx = 0
    length = len(text)
    while idx < length:
        ch = text[idx]
        if ch in ("'", '"'):
            next_idx = _advance_past_quote(text, idx)
            if next_idx is None:
                return -1
            idx = next_idx
            continue
        if ch == ":":
            return idx
        idx += 1
    return -1


def _parse_key(raw_key: str, source_path: Path, lineno: int) -> str:
    """Parse a YAML mapping key as a non-empty string."""
    stripped = raw_key.strip()
    if not stripped:
        raise CaseLoadError(f"{source_path}:{lineno}: empty mapping key")
    if stripped.startswith("'"):
        key = _parse_single_quoted(stripped, source_path, lineno)
    elif stripped.startswith('"'):
        key = _parse_double_quoted(stripped, source_path, lineno)
    else:
        key = stripped
    if not key:
        raise CaseLoadError(f"{source_path}:{lineno}: empty mapping key")
    return key


def _parse_inline_map(inner: str, source_path: Path, lineno: int) -> dict[str, Any]:
    """Parse the body of an inline YAML mapping '{k: v, ...}'."""
    mapping: dict[str, Any] = {}
    for entry in _split_top_level(inner, source_path, lineno):
        colon_idx = _find_unquoted_colon(entry)
        if colon_idx < 0:
            raise CaseLoadError(f"{source_path}:{lineno}: invalid inline map entry {entry!r}")
        key = _parse_key(entry[:colon_idx], source_path, lineno)
        if key in mapping:
            raise CaseLoadError(f"{source_path}:{lineno}: duplicate YAML key {key!r}")
        mapping[key] = _parse_yaml_value(entry[colon_idx + 1 :], source_path, lineno)
    return mapping


def _parse_yaml_value(raw: str, source_path: Path, lineno: int) -> Any:
    """Parse a YAML scalar, inline list, or inline map value."""
    stripped = raw.strip()
    if not stripped or stripped in ("null", "Null", "NULL", "~"):
        return None
    if stripped.startswith("'"):
        return _parse_single_quoted(stripped, source_path, lineno)
    if stripped.startswith('"'):
        return _parse_double_quoted(stripped, source_path, lineno)
    if stripped.startswith("["):
        if not stripped.endswith("]"):
            raise CaseLoadError(f"{source_path}:{lineno}: unclosed inline list")
        items = _split_top_level(stripped[1:-1], source_path, lineno)
        return [_parse_yaml_value(item, source_path, lineno) for item in items]
    if stripped.startswith("{"):
        if not stripped.endswith("}"):
            raise CaseLoadError(f"{source_path}:{lineno}: unclosed inline map")
        return _parse_inline_map(stripped[1:-1], source_path, lineno)
    if stripped in ("true", "True", "TRUE"):
        return True
    if stripped in ("false", "False", "FALSE"):
        return False
    if _INT_RE.fullmatch(stripped):
        return int(stripped)
    return stripped


def _measure_indent(line: str, source_path: Path, lineno: int) -> int | None:
    """Return leading space count for content lines, or None for blank/comment lines."""
    stripped = line.strip()
    if not stripped or stripped.startswith("#"):
        return None
    leading = line[: len(line) - len(line.lstrip())]
    if "\t" in leading:
        raise CaseLoadError(f"{source_path}:{lineno}: tab indentation is not allowed")
    return len(leading)


def _peek_next_indent(lines: list[str], start_idx: int, source_path: Path) -> int | None:
    """Return the indentation of the next non-blank, non-comment line, or None."""
    for idx in range(start_idx, len(lines)):
        indent = _measure_indent(lines[idx], source_path, idx + 1)
        if indent is not None:
            return indent
    return None


def _parse_mapping_entry(content: str, source_path: Path, lineno: int) -> tuple[str, str]:
    """Parse 'key: value' from an unindented mapping line and return (key, val_stripped)."""
    colon_idx = _find_unquoted_colon(content)
    if colon_idx < 0:
        raise CaseLoadError(f"{source_path}:{lineno}: expected 'key: value' mapping entry")
    key = _parse_key(content[:colon_idx], source_path, lineno)
    val_part = content[colon_idx + 1 :]
    if val_part and val_part[0] != " ":
        raise CaseLoadError(
            f"{source_path}:{lineno}: mapping colon must be followed by space or newline"
        )
    return key, val_part.strip()


def _parse_yaml_block(
    lines: list[str],
    start_idx: int,
    min_indent: int,
    source_path: Path,
) -> tuple[dict[str, Any], int]:
    """Parse a YAML mapping block starting at start_idx with at least min_indent."""
    target_indent = _peek_next_indent(lines, start_idx, source_path)
    if target_indent is None or target_indent < min_indent:
        return {}, start_idx

    result: dict[str, Any] = {}
    idx = start_idx
    while idx < len(lines):
        indent = _measure_indent(lines[idx], source_path, idx + 1)
        if indent is None:
            idx += 1
            continue
        if indent < target_indent:
            break
        if indent > target_indent:
            raise CaseLoadError(f"{source_path}:{idx + 1}: unexpected indentation")

        key, val_stripped = _parse_mapping_entry(lines[idx][indent:], source_path, idx + 1)
        if key in result:
            raise CaseLoadError(f"{source_path}:{idx + 1}: duplicate YAML key {key!r}")
        if val_stripped:
            result[key] = _parse_yaml_value(val_stripped, source_path, idx + 1)
            idx += 1
            continue

        next_indent = _peek_next_indent(lines, idx + 1, source_path)
        if next_indent is not None and next_indent > target_indent:
            child_map, idx = _parse_yaml_block(lines, idx + 1, target_indent + 1, source_path)
            result[key] = child_map
            continue
        result[key] = None
        idx += 1

    return result, idx


def _parse_yaml_mapping(text: str, source_path: Path) -> dict[str, Any]:
    """Parse a YAML document that must evaluate to a top-level mapping."""
    lines = text.splitlines()
    first_indent = _peek_next_indent(lines, 0, source_path)
    if first_indent is None:
        return {}
    if first_indent != 0:
        raise CaseLoadError(f"{source_path}: top-level YAML keys must not be indented")
    mapping, next_idx = _parse_yaml_block(lines, 0, 0, source_path)
    if _peek_next_indent(lines, next_idx, source_path) is not None:
        raise CaseLoadError(f"{source_path}:{next_idx + 1}: unexpected trailing YAML content")
    return mapping


def _split_frontmatter(text: str, source_path: Path) -> tuple[dict[str, Any], str]:
    """Split a Markdown file with YAML frontmatter into (metadata_dict, body)."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise CaseLoadError(f"{source_path}: missing opening YAML frontmatter fence '---'")

    end_idx: int | None = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        raise CaseLoadError(f"{source_path}: unclosed YAML frontmatter fence '---'")

    fm_text = "\n".join(lines[1:end_idx])
    metadata = _parse_yaml_mapping(fm_text, source_path)
    body = "\n".join(lines[end_idx + 1 :]).strip()
    return metadata, body


def _compile_regex(pattern: Any, flags: int, source_path: Path, field_name: str) -> None:
    """Validate that pattern is a syntactically valid regular expression."""
    if not isinstance(pattern, str):
        raise CaseLoadError(f"{source_path}: {field_name} must be a string")
    try:
        re.compile(pattern, flags)
    except re.error as exc:
        # Repo grader patterns target JavaScript-compatible regexes, which allow variable-width
        # lookbehinds; Python's re parser checks full syntax before raising this error.
        if "look-behind requires fixed-width pattern" in str(exc):
            return
        raise CaseLoadError(
            f"{source_path}: invalid regex in {field_name}: {exc}"
        ) from exc


def _validate_regex_target(target: Any, grader_path: Path) -> None:
    """Validate the target field of a regex grader configuration."""
    if isinstance(target, str):
        if target not in _ALLOWED_STRING_TARGETS:
            raise CaseLoadError(f"{grader_path}: unsupported regex target {target!r}")
        return
    if isinstance(target, dict):
        source = target.get("source")
        target_path = target.get("path")
        if source != "file" or not isinstance(target_path, str) or not target_path.strip():
            raise CaseLoadError(f"{grader_path}: invalid file target {target!r}")
        return
    raise CaseLoadError(f"{grader_path}: invalid regex target {target!r}")


def _validate_regex_grader(config: dict[str, Any], grader_path: Path) -> None:
    """Validate and normalize a regex grader's configuration."""
    match_mode = config.get("match")
    if not isinstance(match_mode, str) or match_mode not in _ALLOWED_REGEX_MATCHES:
        raise CaseLoadError(f"{grader_path}: invalid regex match mode {match_mode!r}")
    if match_mode == "absent":
        config["match"] = "not_contains"

    flags_raw = config.get("flags")
    if flags_raw is None:
        flags_str = ""
        config["flags"] = ""
    elif isinstance(flags_raw, str):
        flags_str = flags_raw
    else:
        raise CaseLoadError(f"{grader_path}: regex flags must be a string")

    compiled_flags = 0
    for flag_char in flags_str:
        if flag_char not in REGEX_FLAG_MAP:
            raise CaseLoadError(f"{grader_path}: unsupported regex flag {flag_char!r}")
        compiled_flags |= REGEX_FLAG_MAP[flag_char]

    _compile_regex(config.get("pattern"), compiled_flags, grader_path, "pattern")
    _validate_regex_target(config.get("target"), grader_path)


def _validate_tool_used_grader(config: dict[str, Any], grader_path: Path) -> None:
    """Validate a tool_used grader's configuration."""
    tool = config.get("tool")
    if not isinstance(tool, str) or not tool.strip():
        raise CaseLoadError(f"{grader_path}: tool_used grader requires non-empty 'tool'")
    for bound_name in ("min", "max"):
        if bound_name in config and config[bound_name] is not None:
            bound_val = config[bound_name]
            if isinstance(bound_val, bool) or not isinstance(bound_val, int):
                raise CaseLoadError(f"{grader_path}: '{bound_name}' must be an integer")
    if "input_match" in config and config["input_match"] is not None:
        _compile_regex(config["input_match"], 0, grader_path, "input_match")


def _validate_tool_order_grader(config: dict[str, Any], grader_path: Path) -> None:
    """Validate a tool_order grader's configuration."""
    for side in ("before", "after"):
        entry = config.get(side)
        if not isinstance(entry, dict):
            raise CaseLoadError(f"{grader_path}: tool_order '{side}' must be a mapping")
        tool = entry.get("tool")
        if not isinstance(tool, str) or not tool.strip():
            raise CaseLoadError(
                f"{grader_path}: tool_order '{side}.tool' must be a non-empty string"
            )
        if "input_match" in entry and entry["input_match"] is not None:
            _compile_regex(entry["input_match"], 0, grader_path, f"{side}.input_match")


def _validate_llm_grader(config: dict[str, Any], grader_path: Path) -> None:
    """Validate an llm grader's configuration."""
    if "focus" in config and config["focus"] is not None:
        focus = config["focus"]
        if isinstance(focus, dict):
            target_path = focus.get("path")
            if (
                set(focus) != {"source", "path"}
                or focus.get("source") != "file"
                or not isinstance(target_path, str)
                or not target_path.strip()
            ):
                raise CaseLoadError(f"{grader_path}: invalid file focus {focus!r}")
            return
        if not isinstance(focus, str) or focus not in _ALLOWED_LLM_FOCUS:
            raise CaseLoadError(f"{grader_path}: invalid llm focus {focus!r}")


_GRADER_VALIDATORS: dict[str, Callable[[dict[str, Any], Path], None]] = {
    "regex": _validate_regex_grader,
    "tool_used": _validate_tool_used_grader,
    "tool_order": _validate_tool_order_grader,
    "llm": _validate_llm_grader,
}


def _load_grader(grader_path: Path, case_dir: Path) -> GraderSpec:
    """Load and validate a single grader markdown file."""
    text = grader_path.read_text(encoding="utf-8")
    fm, body = _split_frontmatter(text, grader_path)

    grader_type = fm.get("type")
    in_bash_checks = grader_path.parent.name == BASH_CHECKS_FOLDER
    if in_bash_checks and grader_type != BASH_COMMAND_TYPE:
        raise CaseLoadError(
            f"{grader_path}: bash-checks files must have type bash_command, not {grader_type!r}"
        )
    if grader_type == BASH_COMMAND_TYPE and not in_bash_checks:
        raise CaseLoadError(
            f"{grader_path}: type bash_command belongs in bash-checks/, not graders/"
        )
    if grader_type != BASH_COMMAND_TYPE and (
        not isinstance(grader_type, str) or grader_type not in _GRADER_VALIDATORS
    ):
        raise CaseLoadError(f"{grader_path}: unsupported grader type {grader_type!r}")

    arm_raw = fm.get("arm", "with")
    if not isinstance(arm_raw, str) or arm_raw not in _ALLOWED_ARMS:
        raise CaseLoadError(f"{grader_path}: invalid arm {arm_raw!r}")

    config = {k: v for k, v in fm.items() if k not in ("type", "arm")}
    if grader_type == BASH_COMMAND_TYPE:
        try:
            validate_bash_command_config(config)
        except ValueError as exc:
            raise CaseLoadError(f"{grader_path}: {exc}") from exc
    else:
        _GRADER_VALIDATORS[grader_type](config, grader_path)

    return GraderSpec(
        name=grader_path.stem,
        grader_type=grader_type,
        config=config,
        body=body,
        arm=arm_raw,
        path=grader_path.relative_to(case_dir).as_posix(),
    )


def _require_non_empty_str(value: Any, source_path: Path, field_name: str) -> str:
    """Validate that value is a non-empty string."""
    if not isinstance(value, str) or not value.strip():
        raise CaseLoadError(f"{source_path}: '{field_name}' must be a non-empty string")
    return value


def _optional_str(value: Any, source_path: Path, field_name: str) -> str:
    """Validate an optional string field, defaulting None to empty string."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    raise CaseLoadError(f"{source_path}: '{field_name}' must be a string")


def _validate_string_list(value: Any, source_path: Path, field_name: str) -> tuple[str, ...]:
    """Validate that a field is a sequence of strings and return it as a tuple."""
    if not isinstance(value, (list, tuple)) or any(
        not isinstance(item, str) or not item.strip() for item in value
    ):
        raise CaseLoadError(f"{source_path}: '{field_name}' must be a list of strings")
    return tuple(value)


def _validate_scaffold_script(context: Any, root_dir: Path, case_yaml_path: Path) -> str:
    """Validate context.scaffold_script and verify the script exists inside root_dir."""
    if not isinstance(context, dict):
        raise CaseLoadError(f"{case_yaml_path}: 'context' must be a mapping")
    scaffold_script = _require_non_empty_str(
        context.get("scaffold_script"), case_yaml_path, "context.scaffold_script"
    )
    resolved_case_dir = root_dir.resolve()
    scaffold_path = (root_dir / scaffold_script).resolve()
    if not scaffold_path.is_relative_to(resolved_case_dir) or not scaffold_path.is_file():
        raise CaseLoadError(
            f"{case_yaml_path}: scaffold_script {scaffold_script!r} does not exist inside {root_dir}"
        )
    return scaffold_script


def _load_case_yaml(root_dir: Path) -> tuple[dict[str, Any], Path, str]:
    """Load and validate case.yaml, returning (case_data, case_yaml_path, scaffold_script)."""
    case_yaml_path = root_dir / "case.yaml"
    if not case_yaml_path.is_file():
        raise CaseLoadError(f"{case_yaml_path}: missing case.yaml")
    case_data = _parse_yaml_mapping(case_yaml_path.read_text(encoding="utf-8"), case_yaml_path)
    schema_version = case_data.get("schema_version")
    if schema_version != "1.1":
        raise CaseLoadError(
            f"{case_yaml_path}: unsupported schema_version {schema_version!r}; expected '1.1'"
        )
    _require_non_empty_str(case_data.get("name"), case_yaml_path, "name")
    scaffold_script = _validate_scaffold_script(
        case_data.get("context"), root_dir, case_yaml_path
    )
    raw_skip = case_data.get("skip")
    if raw_skip is not None and not isinstance(raw_skip, dict):
        raise CaseLoadError(f"{case_yaml_path}: 'skip' must be a mapping when present")
    return case_data, case_yaml_path, scaffold_script


def _load_prompt_spec(
    root_dir: Path,
) -> tuple[dict[str, Any], Path, str, int, tuple[str, ...]]:
    """Load and validate prompt.md, returning (frontmatter, path, body, max_turns, tools)."""
    prompt_path = root_dir / "prompt.md"
    if not prompt_path.is_file():
        raise CaseLoadError(f"{prompt_path}: missing prompt.md")
    prompt_fm, prompt_body = _split_frontmatter(
        prompt_path.read_text(encoding="utf-8"), prompt_path
    )
    max_turns = prompt_fm.get("max_turns")
    if isinstance(max_turns, bool) or not isinstance(max_turns, int) or max_turns <= 0:
        raise CaseLoadError(f"{prompt_path}: 'max_turns' must be a positive integer")
    if "allowed_tools" not in prompt_fm:
        raise CaseLoadError(f"{prompt_path}: missing 'allowed_tools'")
    allowed_tools = _validate_string_list(
        prompt_fm["allowed_tools"], prompt_path, "allowed_tools"
    )
    return prompt_fm, prompt_path, prompt_body, max_turns, allowed_tools


def _load_case_graders(root_dir: Path) -> tuple[GraderSpec, ...]:
    """Load and validate all grader markdown files in root_dir/graders."""
    graders_dir = root_dir / GRADERS_FOLDER
    if not graders_dir.is_dir():
        raise CaseLoadError(f"{graders_dir}: missing graders directory")
    grader_files = sorted(graders_dir.glob("*.md"))
    if not grader_files:
        hint = ""
        if (root_dir / BASH_CHECKS_FOLDER).exists():
            hint = "; a case with bash-checks/ needs at least one graders/*.md file"
        raise CaseLoadError(f"{graders_dir}: no grader markdown files found{hint}")
    return tuple(_load_grader(path, root_dir) for path in grader_files)


def _load_case_bash_checks(root_dir: Path) -> tuple[GraderSpec, ...]:
    """Load and validate all bash_command markdown files in root_dir/bash-checks, if present."""
    bash_dir = root_dir / BASH_CHECKS_FOLDER
    if bash_dir.is_symlink() and not bash_dir.exists():
        raise CaseLoadError(f"{bash_dir}: bash-checks is a dangling symlink")
    if not bash_dir.exists():
        return ()
    if not bash_dir.is_dir():
        raise CaseLoadError(f"{bash_dir}: bash-checks must be a folder")
    paths = sorted(bash_dir.glob("*.md"))
    for path in paths:
        if path.is_symlink() and not path.exists():
            raise CaseLoadError(f"{path}: bash-checks entry is a dangling symlink")
    return tuple(_load_grader(path, root_dir) for path in paths)


def load_case(case_dir: Path) -> CaseSpec:
    """Load and validate a single eval case from case_dir."""
    root_dir = Path(case_dir)
    case_data, case_yaml_path, scaffold_script = _load_case_yaml(root_dir)
    prompt_fm, prompt_path, prompt_body, max_turns, allowed_tools = _load_prompt_spec(root_dir)
    graders = _load_case_graders(root_dir)
    bash_checks = _load_case_bash_checks(root_dir)
    grader_names = {grader.name for grader in graders}
    for check in bash_checks:
        if check.name in grader_names:
            raise CaseLoadError(
                f"{root_dir / check.path}: name {check.name!r} is also used in graders/"
            )
    graders = graders + bash_checks

    if "description" in case_data:
        description = _optional_str(case_data["description"], case_yaml_path, "description")
    elif "description" in prompt_fm:
        description = _optional_str(prompt_fm["description"], prompt_path, "description")
    else:
        description = ""

    if "tags" in case_data:
        tags = _validate_string_list(case_data["tags"], case_yaml_path, "tags")
    elif "tags" in prompt_fm:
        tags = _validate_string_list(prompt_fm["tags"], prompt_path, "tags")
    else:
        tags = ()

    raw_skip = case_data.get("skip")
    bin_label = _optional_str(case_data.get("bin", ""), case_yaml_path, "bin")

    return CaseSpec(
        name=case_data["name"],
        schema_version=case_data["schema_version"],
        case_dir=str(root_dir),
        scaffold_script=scaffold_script,
        prompt=prompt_body,
        max_turns=max_turns,
        allowed_tools=allowed_tools,
        graders=graders,
        description=description,
        tags=tags,
        skip=dict(raw_skip) if raw_skip is not None else None,
        bin_label=bin_label,
    )


def _matches_patterns(case_dir: Path, patterns: Sequence[str]) -> bool:
    """Check whether case_dir name or declared case.yaml name matches any glob."""
    dir_name = case_dir.name
    if any(fnmatch.fnmatchcase(dir_name, pattern) for pattern in patterns):
        return True
    case_yaml_path = case_dir / "case.yaml"
    data = _parse_yaml_mapping(case_yaml_path.read_text(encoding="utf-8"), case_yaml_path)
    case_name = data.get("name")
    if isinstance(case_name, str) and any(
        fnmatch.fnmatchcase(case_name, pattern) for pattern in patterns
    ):
        return True
    return False


def load_cases(
    root: Path,
    glob_patterns: str | Sequence[str] | None = None,
) -> list[CaseSpec]:
    """Discover and load eval cases under root matching glob_patterns."""
    root_dir = Path(root)
    if not root_dir.is_dir():
        raise CaseLoadError(f"{root_dir}: eval cases root directory does not exist")

    if glob_patterns is None:
        patterns: list[str] | None = None
    elif isinstance(glob_patterns, str):
        patterns = [glob_patterns]
    else:
        patterns = [str(pattern) for pattern in glob_patterns]

    candidates = [
        entry
        for entry in sorted(root_dir.iterdir())
        if entry.is_dir() and (entry / "case.yaml").is_file()
    ]
    if patterns is not None:
        candidates = [entry for entry in candidates if _matches_patterns(entry, patterns)]

    cases = [load_case(entry) for entry in candidates]
    cases.sort(key=lambda spec: spec.name)
    return cases
