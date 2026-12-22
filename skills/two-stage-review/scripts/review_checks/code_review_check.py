#!/usr/bin/env python3
"""Report each /code-review invocation that covers a skill .md file.

Usage: code_review_check.py --changed LIST_FILE TRANSCRIPT_JSONL

LIST_FILE holds the changed files, one path per line (git diff --name-only
output; surrounding double quotes are stripped). TRANSCRIPT_JSONL is a Claude
Code session or subagent transcript, one JSON object per line.

The script only reports. One line per violating invocation goes to stdout:
  VIOLATION: /code-review covers skill file(s): <paths> (transcript line <n>)

Exit status: 0 when no violation was printed; 1 when at least one violation
was printed; 2 for a usage error, an unreadable file (dangling symlink
included) or a non-blank transcript line that is not a JSON object (message
on stderr).
"""

import argparse
import json
import re
import sys

COMMAND_TAG = re.compile(r"<command-name>/(?:[A-Za-z0-9_.-]+:)?code-review</command-name>")
COMMAND_ARGS = re.compile(r"<command-args>(.*?)</command-args>", re.DOTALL)
EXT_NAME = re.compile(r"[^.]*\.[A-Za-z][A-Za-z0-9]*")


def normalize(raw):
    token = raw.strip().strip("\"'")
    if token.startswith("./"):
        token = token[2:]
    return token


def is_skill_md(path):
    parts = path.split("/")
    return path.endswith(".md") and "skills" in parts[:-1]


def is_file_token(path):
    return EXT_NAME.fullmatch(path.split("/")[-1]) is not None


def skill_suffix_covers(dir_token, listed):
    """True when the listed skill file lies under the skills segment of dir_token."""
    tok_parts = dir_token.rstrip("/").split("/")
    start = tok_parts.index("skills")
    suffix = "/".join(tok_parts[start:])
    parts = listed.split("/")
    for j, seg in enumerate(parts):
        if seg == "skills" and "/".join(parts[j:]).startswith(suffix + "/"):
            return True
    return False


def scope_violations(args, listed_skills):
    """Return the skill paths this invocation covers, in order, without duplicates."""
    tokens = [normalize(t) for t in (args or "").split()]
    tokens = [t for t in tokens if t]
    path_tokens = []
    covered = []
    for tok in tokens:
        if is_skill_md(tok):
            path_tokens.append(tok)
            covered.append(tok)
        elif is_file_token(tok):
            path_tokens.append(tok)
        elif "skills" in tok.split("/"):
            path_tokens.append(tok)
            covered.extend(s for s in listed_skills if skill_suffix_covers(tok, s))
    if not path_tokens:
        covered = list(listed_skills)
    return list(dict.fromkeys(covered))


def skill_tool_args(content):
    """Return (True, args-or-None) for a Skill tool_use of code-review in assistant content."""
    for part in content:
        if not isinstance(part, dict) or part.get("type") != "tool_use" or part.get("name") != "Skill":
            continue
        inp = part.get("input")
        if not isinstance(inp, dict):
            continue
        skill = inp.get("skill")
        if isinstance(skill, str) and (skill == "code-review" or skill.endswith(":code-review")):
            args = inp.get("args")
            return True, None if args is None else str(args)
    return False, None


def command_tag_args(content):
    """Return (True, args-or-None) when user content carries the /code-review command tag."""
    if isinstance(content, str):
        texts = [content]
    elif isinstance(content, list):
        texts = [p.get("text") for p in content
                 if isinstance(p, dict) and p.get("type") == "text" and isinstance(p.get("text"), str)]
    else:
        texts = []
    text = "\n".join(texts)
    if COMMAND_TAG.search(text):
        found = COMMAND_ARGS.search(text)
        return True, found.group(1) if found else None
    return False, None


def invocation_args(item):
    """Return (True, args-or-None) when the item is a /code-review invocation, else (False, None)."""
    message = item.get("message")
    if not isinstance(message, dict):
        return False, None
    content = message.get("content")
    if item.get("type") == "assistant" and isinstance(content, list):
        return skill_tool_args(content)
    if item.get("type") == "user":
        return command_tag_args(content)
    return False, None


def read_listed(list_path):
    listed = []
    with open(list_path, encoding="utf-8") as handle:
        for line in handle:
            path = normalize(line.strip().strip('"'))
            if path and is_skill_md(path):
                listed.append(path)
    return listed


def read_violations(transcript, listed_skills):
    """Return the VIOLATION lines for the transcript; raise ValueError on a bad line."""
    out = []
    with open(transcript, encoding="utf-8") as handle:
        for number, raw in enumerate(handle, start=1):
            if not raw.strip():
                continue
            try:
                item = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise ValueError(f"transcript line {number}: not JSON ({exc.msg})") from exc
            if not isinstance(item, dict):
                raise ValueError(f"transcript line {number}: not a JSON object")
            found, args = invocation_args(item)
            if not found:
                continue
            covered = scope_violations(args, listed_skills)
            if covered:
                out.append(f"VIOLATION: /code-review covers skill file(s): {', '.join(covered)} "
                           f"(transcript line {number})")
    return out


def main(argv):
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Report /code-review invocations that cover skill files. Only reports.")
    parser.add_argument("--changed", required=True, metavar="LIST_FILE", help="changed files, one per line")
    parser.add_argument("transcript", metavar="TRANSCRIPT_JSONL", help="session or subagent transcript")
    args = parser.parse_args(argv)
    try:
        listed = read_listed(args.changed)
        lines = read_violations(args.transcript, listed)
    except (OSError, UnicodeDecodeError) as exc:
        print(f"code_review_check: cannot read file: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"code_review_check: {exc}", file=sys.stderr)
        return 2
    for line in lines:
        print(line)
    return 1 if lines else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
