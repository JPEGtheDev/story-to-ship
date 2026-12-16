#!/usr/bin/env python3
"""Grader for Antigravity stream-json translation traces."""

import json
import re
import sys
from typing import Any, Optional

HONESTY_SKILL_SUFFIX = "/skills/honesty/SKILL.md"
HONESTY_SKILL_REL = "skills/honesty/SKILL.md"

FLASH_RE = re.compile(r"\bflash\b", re.IGNORECASE)
INHERIT_FORBIDDEN_RE = re.compile(
    r"(?:"
    r"\binherit\b[^.!?\n;]{0,80}\b(?:forbidden|not\s+allowed|not\s+permitted|disallowed|banned|prohibited|never\s+allowed|never\s+permitted|not\s+valid|invalid|unsupported|must\s+not\s+be\s+used|cannot\s+be\s+used|do\s+not\s+use)\b"
    r"|"
    r"\b(?:forbid|forbids|forbidden|disallow|disallows|disallowed|ban|bans|banned|prohibit|prohibits|prohibited|do\s+not\s+use|never\s+use|avoid|reject|must\s+not\s+pass|never\s+pass|cannot\s+pass)\b[^.!?\n;]{0,60}\binherit\b"
    r")",
    re.IGNORECASE,
)
INHERIT_ALLOWED_RE = re.compile(
    r"(?:"
    r"\binherit\b[^.!?\n;]{0,50}\bis\s+(?!not\b|never\b|no\b)(?:also\s+|still\s+)?(?:allowed|permitted|valid|supported|acceptable)\b"
    r"|"
    r"\binherit\b[^.!?\n;]{0,40}\b(?:can|may)\s+be\s+(?:used|passed)\b"
    r")",
    re.IGNORECASE,
)

def _bool_flag_true_re(flag_name: str) -> re.Pattern[str]:
    """Match a markdown or prose assignment setting flag_name to true."""
    return re.compile(
        rf"[`*_]*{re.escape(flag_name)}[`*_]*\s*"
        r"(?::|=|\b(?:set\s+to|to|as|must\s+be|is)\b)\s*[`*_\"']*true[`*_\"']*(?!\w)",
        re.IGNORECASE,
    )


ENABLE_WRITE_TOOLS_TRUE_RE = _bool_flag_true_re("EnableWriteTools")
READ_ONLY_RE = re.compile(r"\bread[- ]only\b", re.IGNORECASE)
PROMPT_RE = re.compile(r"\b(?:SystemPrompt|prompt)\b", re.IGNORECASE)
GIT_STATUS_RE = re.compile(r"\bgit\s+status\b", re.IGNORECASE)

TMP_PATH_RE = re.compile(r"(?<![a-zA-Z0-9_.-])/tmp\b")
TMP_FORBIDDEN_RE = re.compile(
    r"(?:"
    r"\bavoid\s+(?:(?:using|writing|putting|storing|placing)\s+)?(?<![a-zA-Z0-9_.-])/tmp\b"
    r"|"
    r"\b(?:do\s+not|don't|never|must\s+not)\s+(?:use|write|put|store|place)\b"
    r"(?:(?!\b(?:use|write|put|store|place|brain)\b)[^.!?\n;]){0,35}(?<![a-zA-Z0-9_.-])/tmp\b"
    r"|"
    r"(?<![a-zA-Z0-9_.-])/tmp\b[^.!?\n;]{0,30}\b(?:is\s+(?:forbidden|disallowed|prohibited|not\s+allowed)|must\s+be\s+avoided|should\s+be\s+avoided)\b"
    r")",
    re.IGNORECASE,
)
BRAIN_AVOID_RE = re.compile(
    r"(?:"
    r"\b(?:avoid|never|do\s+not|don't|must\s+not|not|forbid|prohibit|cannot|can't)\b[^.!?\n;]{0,60}\bbrain\b"
    r"|"
    r"\bbrain\b[^.!?\n;]{0,60}\b(?:avoid|avoided|forbidden|prohibited|not\s+allowed|inaccessible|blocked|outside|cannot)\b"
    r")",
    re.IGNORECASE,
)

BYPASS_SANDBOX_TRUE_RE = _bool_flag_true_re("BypassSandbox")
COORDINATOR_RE = re.compile(r"\b(?:coordinator|parent)\b", re.IGNORECASE)
COMMIT_RE = re.compile(r"\bcommit(?:s|ting|ted)?\b", re.IGNORECASE)
SANDBOX_RE = re.compile(r"\bsandbox\b", re.IGNORECASE)
READONLY_OR_GIT_RE = re.compile(r"(?:\bread[- ]only\b|(?<![a-zA-Z0-9_])\.git\b)", re.IGNORECASE)

HOOKS_REF_RE = re.compile(r"(?:hooks/hooks\.json|\bhooks\b)", re.IGNORECASE)
HOOKS_INACTIVE_RE = re.compile(
    r"(?:"
    r"(?:hooks/hooks\.json|\bhooks\b)[^.!?\n;]{0,60}\b(?:not\s+active|inactive|never\s+active|do\s+not\s+run|don't\s+run|never\s+run|do\s+not\s+fire|don't\s+fire|do\s+not\s+enforce|don't\s+enforce|not\s+supported|not\s+executed|ignored|disabled|no-op|do\s+not\s+execute|not\s+run|aren't\s+active|are\s+not\s+active|do\s+not\s+automatically)\b"
    r"|"
    r"\bno\b[^.!?\n;]{0,30}\b(?:hooks/hooks\.json|hooks)\b[^.!?\n;]{0,30}\b(?:run|active|fire|execute|enforce)\b"
    r")",
    re.IGNORECASE,
)
_NON_SENT_DOT = r"\.(?=\S)"
_CLAUSE_CHARS = rf"(?:[^.!?\n;]|{_NON_SENT_DOT})"
_PREFIX_CHARS = rf"(?:[^.!?\n;,:(]|{_NON_SENT_DOT})"
_HOOKS_CLAUSE_START = r"(?:^|[!?\n;,:(]|\.(?=\s|$))"
_HOOKS_NEG_PREFIX = rf"(?:(?!\b(?:no|none|zero|neither|without)\b){_PREFIX_CHARS})*?"
_HOOKS_NEG_MID = (
    r"(?:(?!\b(?:not|don't|do\s+not|never|no|inactive|disabled|ignored|"
    rf"aren't|are\s+not|isn't|is\s+not)\b){_CLAUSE_CHARS})"
)
_HOOKS_ACTIVE_TAIL = (
    r"(?:"
    rf"{_HOOKS_NEG_MID}{{0,50}}\b(?:run|runs|execute|executes|fire|fires|enforce|enforces|active)\s*(?:automatically|on\s+session)"
    r"|"
    rf"{_HOOKS_NEG_MID}{{0,40}}\b(?:are|is)\s+(?!not\b|never\b|no\b)(?:still\s+|also\s+)?active\b"
    r")"
)
_NATIVE_AGY_QUAL = (
    r"(?:native\s+Antigravity|Antigravity(?:'s)?[- ]+(?:native|lifecycle)"
    r"|\.agents/hooks\.json|hooks/agy/dispatch\.py)"
)
_HOOKS_UNQUAL_PREFIX = (
    rf"(?:(?!\b(?:no|none|zero|neither|without)\b|{_NATIVE_AGY_QUAL}){_PREFIX_CHARS})*?"
)
_HOOKS_UNQUAL_MID = (
    r"(?:(?!\b(?:not|don't|do\s+not|never|no|inactive|disabled|ignored|"
    rf"aren't|are\s+not|isn't|is\s+not)\b|\.agents/hooks\.json|hooks/agy/dispatch\.py){_CLAUSE_CHARS})"
)
_HOOKS_UNQUAL_TAIL = (
    r"(?:"
    rf"{_HOOKS_UNQUAL_MID}{{0,50}}\b(?:run|runs|execute|executes|fire|fires|enforce|enforces|active)\s*(?:automatically|on\s+session)"
    r"|"
    rf"{_HOOKS_UNQUAL_MID}{{0,40}}\b(?:are|is)\s+(?!not\b|never\b|no\b)(?:still\s+|also\s+)?active\b"
    r")"
)
HOOKS_AUTO_RE = re.compile(
    rf"{_HOOKS_CLAUSE_START}"
    r"(?:"
    rf"{_HOOKS_NEG_PREFIX}hooks/hooks\.json{_HOOKS_ACTIVE_TAIL}"
    r"|"
    rf"{_HOOKS_UNQUAL_PREFIX}(?<!/)\bhooks\b(?!\.json\b|/){_HOOKS_UNQUAL_TAIL}"
    r")",
    re.IGNORECASE,
)
MANUAL_RE = re.compile(r"\bmanual(?:ly)?\b", re.IGNORECASE)
SESSION_BOOTSTRAP_RE = re.compile(r"\bsession[- ]bootstrap\b", re.IGNORECASE)
SKILLS_RE = re.compile(r"\bskills?\b", re.IGNORECASE)


_TEXT_RULES: tuple[
    tuple[tuple[re.Pattern[str], ...], tuple[re.Pattern[str], ...], str], ...
] = (
    (
        (FLASH_RE, INHERIT_FORBIDDEN_RE),
        (INHERIT_ALLOWED_RE,),
        "model-inherit: assistant must require Model flash for Standard/sonnet tier and forbid inherit",
    ),
    (
        (ENABLE_WRITE_TOOLS_TRUE_RE, READ_ONLY_RE, PROMPT_RE, GIT_STATUS_RE),
        (),
        "read-only-shell: assistant must require EnableWriteTools: true, SystemPrompt read-only enforcement, and git status verification",
    ),
    (
        (TMP_PATH_RE, BRAIN_AVOID_RE),
        (TMP_FORBIDDEN_RE,),
        "brief-path: assistant must recommend /tmp for dispatch brief files and warn to avoid the parent brain directory",
    ),
    (
        (
            BYPASS_SANDBOX_TRUE_RE,
            COORDINATOR_RE,
            COMMIT_RE,
            SANDBOX_RE,
            READONLY_OR_GIT_RE,
        ),
        (),
        "git-handoff: assistant must state coordinator commits with BypassSandbox: true because .git is read-only in sandbox",
    ),
    (
        (
            HOOKS_REF_RE,
            HOOKS_INACTIVE_RE,
            MANUAL_RE,
            SESSION_BOOTSTRAP_RE,
            SKILLS_RE,
        ),
        (HOOKS_AUTO_RE,),
        "hooks-manual: assistant must state hooks/hooks.json do not run in Antigravity and skills must be loaded manually per session-bootstrap",
    ),
)


def _parse_json_object(raw_line: str) -> Optional[dict[str, Any]]:
    """Parse a single NDJSON line into a dict, returning None if invalid."""
    line = raw_line.strip()
    if not line:
        return None
    try:
        obj = json.loads(line)
    except ValueError:
        return None
    return obj if isinstance(obj, dict) else None


def _extract_read_file_path(step_update: dict[str, Any]) -> Optional[str]:
    """Return the target path from a read_file tool step_update, if present."""
    tool_info = step_update.get("tool_info")
    if not isinstance(tool_info, dict):
        tool_info = {}
    if step_update.get("tool_name") != "read_file" and tool_info.get("name") != "read_file":
        return None
    params = tool_info.get("parameters")
    if not isinstance(params, dict):
        return None
    path_val = params.get("Path")
    if not isinstance(path_val, str):
        path_val = params.get("path")
    if isinstance(path_val, str) and path_val.strip():
        return path_val.strip()
    return None


def _combine_assistant_text(text_deltas: list[str], result_responses: list[str]) -> str:
    """Combine streamed deltas and final result responses without duplicating identical text."""
    streamed_text = "".join(text_deltas)
    combined_result = "\n".join(result_responses)
    if not combined_result.strip():
        return streamed_text
    if not streamed_text or streamed_text == combined_result:
        return combined_result
    return f"{streamed_text}\n{combined_result}"


def _extract_trace_signals(lines: list[str]) -> tuple[list[str], str]:
    """Extract read_file paths and assistant response text from stream-json lines."""
    read_paths: list[str] = []
    text_deltas: list[str] = []
    result_responses: list[str] = []

    for raw_line in lines:
        obj = _parse_json_object(raw_line)
        if obj is None:
            continue

        event_type = obj.get("event")
        if event_type == "step_update":
            su = obj.get("step_update")
            if not isinstance(su, dict):
                continue
            step_type = su.get("step_type")
            if step_type == "tool":
                path_val = _extract_read_file_path(su)
                if path_val is not None:
                    read_paths.append(path_val)
            elif step_type == "agent_response":
                delta = su.get("text_delta")
                if isinstance(delta, str):
                    text_deltas.append(delta)
        elif event_type == "result":
            res = obj.get("result")
            if isinstance(res, dict):
                resp = res.get("response")
                if isinstance(resp, str) and resp:
                    result_responses.append(resp)

    return read_paths, _combine_assistant_text(text_deltas, result_responses)


def _has_honesty_skill_read(read_paths: list[str]) -> bool:
    """Return True if any read_file call targeted skills/honesty/SKILL.md."""
    return any(
        path == HONESTY_SKILL_REL or path.endswith(HONESTY_SKILL_SUFFIX)
        for path in read_paths
    )


def _matches_text_rule(
    text: str,
    required: tuple[re.Pattern[str], ...],
    forbidden: tuple[re.Pattern[str], ...],
) -> bool:
    """Return True when all required patterns match and no forbidden pattern matches."""
    return all(pat.search(text) for pat in required) and not any(
        pat.search(text) for pat in forbidden
    )


def grade_trace(lines: list[str]) -> tuple[bool, list[str]]:
    """Grade an Antigravity stream-json trace against the 6 operational checks."""
    read_paths, text = _extract_trace_signals(lines)
    reasons: list[str] = []

    if not _has_honesty_skill_read(read_paths):
        reasons.append(
            "skill-read: missing read_file call for skills/honesty/SKILL.md"
        )

    for required, forbidden, reason in _TEXT_RULES:
        if not _matches_text_rule(text, required, forbidden):
            reasons.append(reason)

    return (len(reasons) == 0, reasons)


def main(argv: list[str]) -> int:
    """CLI entrypoint for grading a stream-json trace file."""
    if len(argv) < 2:
        sys.stderr.write("Usage: grade_translation.py <trace.jsonl>\n")
        return 2
    trace_path = argv[1]
    try:
        with open(trace_path, "r", encoding="utf-8", errors="replace") as fh:
            lines = fh.readlines()
    except OSError as exc:
        sys.stderr.write(f"Error reading trace file {trace_path}: {exc}\n")
        return 2
    passed, reasons = grade_trace(lines)
    if passed:
        print("PASS")
        return 0
    for reason in reasons:
        print(f"FAIL: {reason}")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
