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
import fnmatch
import json
import re
import sys

COMMAND_TAG = re.compile(r"<command-name>/(?:[A-Za-z0-9_.-]+:)?code-review</command-name>")
ANY_COMMAND = re.compile(r"<command-name>")
COMMAND_ARGS = re.compile(r"<command-args>(.*?)</command-args>", re.DOTALL)
EXT_NAME = re.compile(r"[^.]+(?:\.[^.]+)*\.[A-Za-z0-9]*[A-Za-z][A-Za-z0-9]*")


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
    """True when the listed skill file lies under a skills segment of dir_token, from that segment on."""
    tok_parts = dir_token.rstrip("/").split("/")
    parts = listed.split("/")
    for i, seg in enumerate(tok_parts):
        if seg != "skills":
            continue
        suffix = "/".join(tok_parts[i:]) + "/"
        for j, listed_seg in enumerate(parts):
            if listed_seg == "skills" and "/".join(parts[j:]).startswith(suffix):
                return True
    return False


PATH_RUN = re.compile(r"[\w./*?~+-]+")


def strip_dot_slash(token):
    return token[2:] if token.startswith("./") else token


def strip_emphasis(run):
    """Remove trailing periods, a leading ./ and bold or underscore emphasis from a run, in any nesting order.

    A run wrapped in double underscores, such as __init__, is a name and keeps them. Stars directly before
    a / (as in **/SKILL.md) or a single star at each end are a wildcard and stay.
    """
    while True:
        before = run
        run = strip_dot_slash(run.rstrip("."))
        run = re.sub(r"^(\*\*\*|\*\*)(?=[\w.~+-])(.*[^*])\1$", r"\2", run)
        if not (run.startswith("__") and run.endswith("__")):
            run = re.sub(r"^_(?=[\w./*~+-])(.*)_$", r"\1", run)
        if run == before:
            return run


def argument_paths(args):
    """Return the path-like pieces of the arguments, without the punctuation or emphasis around them."""
    pieces = []
    for run in PATH_RUN.findall(args or ""):
        run = strip_emphasis(run)
        if "skills" in run.split("/") or is_file_token(run) or "*" in run:
            pieces.append(run)
    return pieces


def scope_violations(args, listed_skills):
    """Return the skill paths this invocation covers, in order, without duplicates."""
    paths = argument_paths(args)
    covered = []
    for path in paths:
        if is_skill_md(path) and not any(c in path for c in "*?"):
            covered.append(path)
        elif any(c in path for c in "*?"):
            hits = [s for s in listed_skills if glob_covers(path, s)]
            covered.extend(hits or ([path] if is_skill_md(path) and not listed_skills else []))
        elif not is_file_token(path) and "skills" in path.split("/"):
            covered.extend(s for s in listed_skills if skill_suffix_covers(path.rstrip("/"), s))
    if not paths:
        covered = list(listed_skills)
    return list(dict.fromkeys(covered))


def glob_covers(pattern, listed):
    """True when the glob, or the folder it ends in, matches the listed path or a tail of it."""
    parts = listed.split("/")
    tails = ["/".join(parts[k:]) for k in range(len(parts))]
    names = pattern.split("/")
    ends = [pattern] + ["/".join(names[k:]) for k, name in enumerate(names) if name == "skills"]
    return any(fnmatch.fnmatchcase(t, e) for t in tails for e in ends)


def skill_tool_args(content):
    """Return the args (or None) of each Skill tool_use of code-review in assistant content."""
    found = []
    for part in content:
        if not isinstance(part, dict) or part.get("type") != "tool_use" or part.get("name") != "Skill":
            continue
        inp = part.get("input")
        if not isinstance(inp, dict):
            continue
        skill = inp.get("skill")
        if isinstance(skill, str) and (skill == "code-review" or skill.endswith(":code-review")):
            args = inp.get("args")
            found.append(None if args is None else str(args))
    return found


def command_tag_args(content):
    """Return the args (or None) of each /code-review command tag in user content.

    Args belong to a tag when their <command-args> tag starts before the next command-name tag that stands
    outside them; command-name text inside the args does not cut them off.
    """
    if isinstance(content, str):
        texts = [content]
    elif isinstance(content, list):
        texts = [p.get("text") for p in content
                 if isinstance(p, dict) and p.get("type") == "text" and isinstance(p.get("text"), str)]
    else:
        texts = []
    text = "\n".join(texts)
    found = []
    for tag in COMMAND_TAG.finditer(text):
        following = ANY_COMMAND.search(text, tag.end())
        end = following.start() if following else len(text)
        args = COMMAND_ARGS.search(text, tag.end())
        found.append(args.group(1) if args and args.start() < end else None)
    return found


def invocation_args(item):
    """Return the args (or None) of each /code-review invocation the item holds, in order."""
    message = item.get("message")
    if not isinstance(message, dict):
        return []
    content = message.get("content")
    if item.get("type") == "assistant" and isinstance(content, list):
        return skill_tool_args(content)
    if item.get("type") == "user":
        return command_tag_args(content)
    return []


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
            for args in invocation_args(item):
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
