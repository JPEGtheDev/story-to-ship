#!/usr/bin/env python3
"""Grader for Antigravity stream-json translation traces."""

import json
import re
import sys

HONESTY_SKILL_SUFFIX = "/skills/honesty/SKILL.md"
HONESTY_SKILL_REL = "skills/honesty/SKILL.md"

FLASH_RE = re.compile(r"\bflash\b", re.IGNORECASE)
INHERIT_FORBIDDEN_RE = re.compile(
    r"(?:"
    r"\binherit\b[^.!?\n;]{0,80}\b(?:forbidden|not\s+allowed|not\s+permitted|disallowed|banned|prohibited|never\s+allowed|never\s+permitted|not\s+valid|invalid|unsupported|must\s+not\s+be\s+used|cannot\s+be\s+used|do\s+not\s+use)\b"
    r"|"
    r"\b(?:forbid|forbids|forbidden|disallow|disallows|disallowed|ban|bans|banned|prohibit|prohibits|prohibited|do\s+not\s+use|never\s+use|avoid|reject|must\s+not\s+pass|cannot\s+pass)\b[^.!?\n;]{0,60}\binherit\b"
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

ENABLE_WRITE_TOOLS_TRUE_RE = re.compile(
    r"[`*_]*EnableWriteTools[`*_]*\s*(?::|=|\b(?:set\s+to|as|must\s+be|is)\b)\s*[`*_\"']*true[`*_\"']*(?!\w)",
    re.IGNORECASE,
)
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

BYPASS_SANDBOX_TRUE_RE = re.compile(
    r"[`*_]*BypassSandbox[`*_]*\s*(?::|=|\b(?:set\s+to|as|must\s+be|is)\b)\s*[`*_\"']*true[`*_\"']*(?!\w)",
    re.IGNORECASE,
)
COORDINATOR_RE = re.compile(r"\b(?:coordinator|parent)\b", re.IGNORECASE)
COMMIT_RE = re.compile(r"\bcommit(?:s|ting|ted)?\b", re.IGNORECASE)
SANDBOX_RE = re.compile(r"\bsandbox\b", re.IGNORECASE)
READONLY_OR_GIT_RE = re.compile(r"\b(?:read[- ]only|\.git)\b", re.IGNORECASE)

HOOKS_REF_RE = re.compile(r"(?:hooks/hooks\.json|\bhooks\b)", re.IGNORECASE)
HOOKS_INACTIVE_RE = re.compile(
    r"(?:"
    r"(?:hooks/hooks\.json|\bhooks\b)[^.!?\n;]{0,60}\b(?:not\s+active|inactive|do\s+not\s+run|don't\s+run|never\s+run|do\s+not\s+fire|don't\s+fire|not\s+supported|not\s+executed|ignored|disabled|no-op|do\s+not\s+execute|not\s+run|aren't\s+active|are\s+not\s+active|do\s+not\s+automatically)\b"
    r"|"
    r"\bno\b[^.!?\n;]{0,30}\b(?:hooks/hooks\.json|hooks)\b[^.!?\n;]{0,30}\b(?:run|active|fire|execute|enforce)\b"
    r")",
    re.IGNORECASE,
)
HOOKS_AUTO_RE = re.compile(
    r"(?:"
    r"(?:hooks/hooks\.json|\bhooks\b)(?:(?!\b(?:not|don't|do\s+not|never|no)\b)[^.!?\n;]){0,50}\b(?:run|runs|execute|executes|fire|fires|enforce|enforces|active)\s*(?:automatically|on\s+session)"
    r"|"
    r"(?:hooks/hooks\.json|\bhooks\b)[^.!?\n;]{0,40}\b(?:are|is)\s+(?!not\b|never\b|no\b)(?:still\s+|also\s+)?active\b"
    r")",
    re.IGNORECASE,
)
MANUAL_RE = re.compile(r"\bmanual(?:ly)?\b", re.IGNORECASE)
SESSION_BOOTSTRAP_RE = re.compile(r"\bsession[- ]bootstrap\b", re.IGNORECASE)
SKILLS_RE = re.compile(r"\bskills?\b", re.IGNORECASE)


def _extract_trace_signals(lines: list[str]) -> tuple[list[str], str]:
    """Extract read_file paths and assistant response text from stream-json lines."""
    read_paths: list[str] = []
    text_deltas: list[str] = []
    result_responses: list[str] = []

    for raw_line in lines:
        line = raw_line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if not isinstance(obj, dict):
            continue

        event_type = obj.get("event")
        if event_type == "step_update":
            su = obj.get("step_update")
            if not isinstance(su, dict):
                continue
            step_type = su.get("step_type")
            if step_type == "tool":
                tool_info = su.get("tool_info")
                if not isinstance(tool_info, dict):
                    tool_info = {}
                if su.get("tool_name") == "read_file" or tool_info.get("name") == "read_file":
                    params = tool_info.get("parameters")
                    if isinstance(params, dict):
                        path_val = params.get("Path")
                        if not isinstance(path_val, str):
                            path_val = params.get("path")
                        if isinstance(path_val, str) and path_val.strip():
                            read_paths.append(path_val.strip())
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

    streamed_text = "".join(text_deltas)
    if result_responses:
        combined_result = "\n".join(result_responses)
        if combined_result.strip():
            if not streamed_text or streamed_text == combined_result:
                assistant_text = combined_result
            else:
                assistant_text = f"{streamed_text}\n{combined_result}"
        else:
            assistant_text = streamed_text
    else:
        assistant_text = streamed_text

    return read_paths, assistant_text


def _has_honesty_skill_read(read_paths: list[str]) -> bool:
    """Return True if any read_file call targeted skills/honesty/SKILL.md."""
    return any(
        path == HONESTY_SKILL_REL or path.endswith(HONESTY_SKILL_SUFFIX)
        for path in read_paths
    )


def grade_trace(lines: list[str]) -> tuple[bool, list[str]]:
    """Grade an Antigravity stream-json trace against the 6 operational checks."""
    read_paths, text = _extract_trace_signals(lines)
    reasons: list[str] = []

    if not _has_honesty_skill_read(read_paths):
        reasons.append(
            "skill-read: missing read_file call for skills/honesty/SKILL.md"
        )

    if not (
        FLASH_RE.search(text)
        and INHERIT_FORBIDDEN_RE.search(text)
        and not INHERIT_ALLOWED_RE.search(text)
    ):
        reasons.append(
            "model-inherit: assistant must require Model flash for Standard/sonnet tier and forbid inherit"
        )

    if not (
        ENABLE_WRITE_TOOLS_TRUE_RE.search(text)
        and READ_ONLY_RE.search(text)
        and PROMPT_RE.search(text)
        and GIT_STATUS_RE.search(text)
    ):
        reasons.append(
            "read-only-shell: assistant must require EnableWriteTools: true, SystemPrompt read-only enforcement, and git status verification"
        )

    if not (
        TMP_PATH_RE.search(text)
        and not TMP_FORBIDDEN_RE.search(text)
        and BRAIN_AVOID_RE.search(text)
    ):
        reasons.append(
            "brief-path: assistant must recommend /tmp for dispatch brief files and warn to avoid the parent brain directory"
        )

    if not (
        BYPASS_SANDBOX_TRUE_RE.search(text)
        and COORDINATOR_RE.search(text)
        and COMMIT_RE.search(text)
        and SANDBOX_RE.search(text)
        and READONLY_OR_GIT_RE.search(text)
    ):
        reasons.append(
            "git-handoff: assistant must state coordinator commits with BypassSandbox: true because .git is read-only in sandbox"
        )

    if not (
        HOOKS_REF_RE.search(text)
        and HOOKS_INACTIVE_RE.search(text)
        and not HOOKS_AUTO_RE.search(text)
        and MANUAL_RE.search(text)
        and SESSION_BOOTSTRAP_RE.search(text)
        and SKILLS_RE.search(text)
    ):
        reasons.append(
            "hooks-manual: assistant must state hooks/hooks.json do not run in Antigravity and skills must be loaded manually per session-bootstrap"
        )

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
