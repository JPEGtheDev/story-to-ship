"""Read-only pre-PR check CLI: argument parsing and exit 2 preconditions."""

import argparse
import os
import subprocess
import sys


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

    base = args.base
    if base is None:
        base = "origin/main" if resolves(args.repo, "origin/main") else "main"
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
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
