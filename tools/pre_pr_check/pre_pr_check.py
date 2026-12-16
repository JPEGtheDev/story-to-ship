"""Read-only pre-PR check CLI: argument parsing, exit 2 preconditions, changed-file summary,
the open-marker scan and the scan note for uncommitted edits."""

import argparse
import json
import os
import re
import subprocess
import sys

GITLINK_MODE = b"160000"
SYMLINK_MODE = b"120000"
# Assembled at run time so this module holds no literal marker word.
OPEN_MARKERS = ("TO" + "DO", "FIX" + "ME", "HA" + "CK", "X" + "XX")
OPEN_MARKER_RE = re.compile(b"|".join(word.encode("ascii") for word in OPEN_MARKERS))
NOTE_PREFIX = "NOTE: scan read commit "
NOTE_SUFFIX = ", not uncommitted edits"


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, *args], capture_output=True)


def parse_args(argv):
    parser = argparse.ArgumentParser(
        prog="pre-pr-check",
        description="Read-only pre-PR check for a branch.",
    )
    parser.add_argument("--repo", default=os.getcwd(), help="repository to check")
    parser.add_argument("--base", default=None, help="base ref")
    parser.add_argument("--head", default="HEAD", help="head ref")
    parser.add_argument("--pr-body", default=None, help="PR body file")
    parser.add_argument("--plan", default=None, help="plan file")
    parser.add_argument("--pr-title", default=None, help="PR title")
    parser.add_argument("--taxonomy", default=None, help="taxonomy file")
    parser.add_argument("--strict", action="store_true", help="warnings exit 1")
    parser.add_argument("--json", action="store_true", help="print JSON envelope")
    return parser.parse_args(argv)


def resolves(repo, ref):
    return git(repo, "rev-parse", "--verify", "--quiet", ref + "^{commit}").returncode == 0


def resolve_base(args):
    if args.base is not None:
        return args.base
    return "origin/main" if resolves(args.repo, "origin/main") else "main"


def diff_entries(repo, base, head):
    """Return (name, new_mode, status) per changed entry; gitlink entries are skipped."""
    raw = git(repo, "diff", "--raw", "-z", "--no-renames", base + "..." + head)
    fields = raw.stdout.split(b"\0")
    entries = []
    for meta, path in zip(fields[0::2], fields[1::2]):
        # --raw fields: ":<old mode> <new mode> <old sha> <new sha> <status>"
        old_mode, new_mode, _, _, status = meta.split()
        if GITLINK_MODE in (old_mode[1:], new_mode):
            continue
        entries.append((os.fsdecode(path), new_mode, status))
    return entries


def changed_files(repo, base, head):
    """Return sorted (changed, deleted) path lists."""
    changed, deleted = [], []
    for name, _, status in diff_entries(repo, base, head):
        if status == b"D":
            deleted.append(name)
        else:
            changed.append(name)
    return sorted(changed), sorted(deleted)


def scan_targets(repo, base, head):
    """Non-deleted, non-symlink entries: the files whose committed text is scanned."""
    return [
        name
        for name, mode, status in diff_entries(repo, base, head)
        if status != b"D" and mode != SYMLINK_MODE
    ]


def open_marker_findings(repo, head, names):
    """One finding per line of each text file (no NUL byte) that holds an open marker."""
    findings = []
    for name in names:
        data = git(repo, "cat-file", "blob", "%s:%s" % (head, name)).stdout
        if b"\0" in data:
            continue
        for number, line in enumerate(data.split(b"\n"), 1):
            if OPEN_MARKER_RE.search(line):
                text = line.rstrip(b"\r").strip().decode("ascii", "backslashreplace")
                findings.append({"class": "todo", "file": name, "line": number, "text": text})
    return findings


def scan_note(repo, head):
    """Plain-ASCII note when the scan reads HEAD and the working tree has edits."""
    if head != "HEAD" or git(repo, "status", "--porcelain").stdout.strip() == b"":
        return None
    short = git(repo, "rev-parse", "--short", "HEAD").stdout.decode("ascii").strip()
    return NOTE_PREFIX + short + NOTE_SUFFIX


def display_path(name):
    """Printable form of a path: ASCII-escaped, without the repr quotes."""
    return ascii(name)[1:-1]


def summary_lines(changed, deleted):
    lines = ["CHANGED: %d files" % len(changed)]
    lines += ["  " + display_path(name) for name in changed]
    lines += ["DELETED: %d files" % len(deleted)]
    lines += ["  " + display_path(name) for name in deleted]
    return lines


def json_envelope(changed, deleted, hits, notes):
    summary = {
        "name": "changed-files",
        "status": "pass",
        "findings": [],
        "changed": changed,
        "deleted": deleted,
    }
    todo = {
        "name": "todo-scan",
        "status": "fail" if hits else "pass",
        "findings": hits,
    }
    exit_code = 1 if hits else 0
    return {"exit": exit_code, "checks": [summary, todo], "notes": notes}


def input_problem(label, path):
    if os.path.isdir(path):
        return "%s is a directory: %s" % (label, ascii(path))
    if not (os.path.isfile(path) and os.access(path, os.R_OK)):
        return "%s is missing or unreadable: %s" % (label, ascii(path))
    return None


def precondition_problem(args):
    inside = git(args.repo, "rev-parse", "--is-inside-work-tree")
    if inside.returncode != 0 or inside.stdout.strip() != b"true":
        return "not a git repository: %s" % ascii(args.repo)

    base = resolve_base(args)
    if not resolves(args.repo, base):
        return "base ref does not resolve: %s" % ascii(base)
    if not resolves(args.repo, args.head):
        return "head ref does not resolve: %s" % ascii(args.head)
    if git(args.repo, "merge-base", base, args.head).returncode != 0:
        return "no merge base between %s and %s" % (ascii(base), ascii(args.head))

    for label, path in (
        ("PR body", args.pr_body),
        ("plan", args.plan),
        ("taxonomy", args.taxonomy),
    ):
        if path is not None:
            problem = input_problem(label, path)
            if problem is not None:
                return problem
    return None


def main(argv):
    args = parse_args(argv)
    problem = precondition_problem(args)
    if problem is not None:
        sys.stderr.write("pre-pr-check: error: " + problem + "\n")
        return 2
    base = resolve_base(args)
    changed, deleted = changed_files(args.repo, base, args.head)
    hits = open_marker_findings(args.repo, args.head, scan_targets(args.repo, base, args.head))
    note = scan_note(args.repo, args.head)
    notes = [] if note is None else [note]
    if args.json:
        print(json.dumps(json_envelope(changed, deleted, hits, notes)))
    else:
        for line in summary_lines(changed, deleted):
            print(line)
        print("CHECK todo-scan: %s" % ("FAIL" if hits else "ok"))
        for hit in hits:
            print("%s:%d: todo: %s" % (display_path(hit["file"]), hit["line"], hit["text"]))
        for line in notes:
            print(line)
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
