"""Read-only pre-PR check CLI: argument parsing, exit 2 preconditions, changed-file summary."""

import argparse
import json
import os
import subprocess
import sys

GITLINK_MODE = b"160000"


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


def changed_files(repo, base, head):
    """Return sorted (changed, deleted) path lists; gitlink entries are skipped."""
    raw = git(repo, "diff", "--raw", "-z", "--no-renames", base + "..." + head)
    fields = raw.stdout.split(b"\0")
    changed, deleted = [], []
    for meta, path in zip(fields[0::2], fields[1::2]):
        # --raw fields: ":<old mode> <new mode> <old sha> <new sha> <status>"
        old_mode, new_mode, _, _, status = meta.split()
        if GITLINK_MODE in (old_mode[1:], new_mode):
            continue
        name = os.fsdecode(path)
        if status == b"D":
            deleted.append(name)
        else:
            changed.append(name)
    return sorted(changed), sorted(deleted)


def display_path(name):
    """Printable form of a path: ASCII-escaped, without the repr quotes."""
    return ascii(name)[1:-1]


def summary_lines(changed, deleted):
    lines = ["CHANGED: %d files" % len(changed)]
    lines += ["  " + display_path(name) for name in changed]
    lines += ["DELETED: %d files" % len(deleted)]
    lines += ["  " + display_path(name) for name in deleted]
    return lines


def json_envelope(changed, deleted):
    check = {
        "name": "changed-files",
        "status": "pass",
        "findings": [],
        "changed": changed,
        "deleted": deleted,
    }
    return {"exit": 0, "checks": [check]}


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
    changed, deleted = changed_files(args.repo, resolve_base(args), args.head)
    if args.json:
        print(json.dumps(json_envelope(changed, deleted)))
    else:
        for line in summary_lines(changed, deleted):
            print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
