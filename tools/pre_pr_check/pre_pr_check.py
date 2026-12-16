"""Read-only pre-PR check CLI: argument parsing, exit 2 preconditions, changed-file summary,
the open-marker scan, the hygiene scan (hard classes, campaign-tag warnings and the
bare-doc-name-exempt count), the scan note for uncommitted edits, and the conventional
commit check on the commit subjects and the optional PR title."""

import argparse
import fnmatch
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
NON_ASCII_RE = re.compile(rb"[\x80-\xff]")
ISSUE_TAG_RE = re.compile(rb"#[0-9]+")
SPELLED_ISSUE_RE = re.compile(rb"\b[Ii]ssues?[ ]+#?[0-9]+\b")
CROSS_TREE_RE = re.compile(
    rb"\.\./\.\./skills/([A-Za-z0-9_-]+)?|skills/([A-Za-z0-9_-]+)/references/"
)
BARE_DOC_RE = re.compile(rb"\b[A-Z][0-9A-Z_]{2,}\.md\b")
DOC_TEST_RE = re.compile(rb"[A-Za-z0-9_.]+Tests?\b")
CAMPAIGN_TAG_RE = re.compile(rb"[A-Z][0-9]{1,2}")
WARN_CLASSES = ("campaign-tag",)
# The session-link host and path are joined at run time so this module holds no link literal.
SESSION_LINK_RE = re.compile(b"claude" + rb"\.ai/code/")
OWNER_CLAIM_RE = re.compile(
    rb"(owner|user)[^.]{0,60}(approved|confirmed|chose|picked|signed off|ruled)"
    rb"|(approved|confirmed|chosen|signed off) by the (owner|user)",
    re.IGNORECASE,
)
PLAN_PROMISE_RE = re.compile(rb"PR[ -]body|pull request body|PR description", re.IGNORECASE)
COMMIT_SUBJECT_RE = re.compile(
    rb"^(feat|fix|docs|test|chore|refactor|style|perf|build|ci|revert)"
    rb"(\([a-z0-9][a-z0-9._/-]*\))?!?: [a-z0-9](.*[^.])?$"
)
COMMIT_TYPES = (
    b"feat", b"fix", b"docs", b"test", b"chore", b"refactor",
    b"style", b"perf", b"build", b"ci", b"revert",
)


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


def changed_files(entries):
    """Return sorted (changed, deleted) path lists from diff_entries output."""
    changed, deleted = [], []
    for name, _, status in entries:
        if status == b"D":
            deleted.append(name)
        else:
            changed.append(name)
    return sorted(changed), sorted(deleted)


def scan_targets(entries):
    """Non-deleted, non-symlink entries: the files whose committed text is scanned."""
    return [name for name, mode, status in entries if status != b"D" and mode != SYMLINK_MODE]


def committed_texts(repo, head, names):
    """Return (name, bytes) for each named blob that holds no NUL byte."""
    texts = []
    for name in names:
        data = git(repo, "cat-file", "blob", "%s:%s" % (head, name)).stdout
        if b"\0" not in data:
            texts.append((name, data))
    return texts


def snippet(raw):
    """Plain-ASCII form of one line for a finding."""
    return raw.rstrip(b"\r").strip().decode("ascii", "backslashreplace")


def open_marker_findings(texts):
    """One finding per line of each text file that holds an open marker."""
    findings = []
    for name, data in texts:
        for number, line in enumerate(data.split(b"\n"), 1):
            if OPEN_MARKER_RE.search(line):
                findings.append(
                    {"class": "todo", "file": name, "line": number, "text": snippet(line)}
                )
    return findings


def tree_names(repo, head):
    """Every path in the head tree."""
    listing = git(repo, "ls-tree", "-r", "-z", "--name-only", head).stdout
    return [os.fsdecode(name) for name in listing.split(b"\0") if name]


def skill_of(name):
    """Skill folder of a path under skills/<skill>/, else None."""
    parts = name.split("/")
    return parts[1] if len(parts) > 2 and parts[0] == "skills" else None


def bare_doc_index(names):
    """Map each file basename under skills/ to the set of skill folders holding it."""
    index = {}
    for name in names:
        skill = skill_of(name)
        if skill is not None:
            index.setdefault(name.rsplit("/", 1)[-1], set()).add(skill)
    return index


def cross_tree_hit(match, own):
    """A skill-path reference hits unless it names the file's own skill folder."""
    target = match.group(1) or match.group(2)
    return target is None or target.decode("ascii") != own


def line_hygiene(raw, own, bare_scope, doc_scope, index):
    """(class, column) pairs for the hard hygiene classes one raw line triggers.
    Column is set only for non-ascii; it is the 1-based byte offset."""
    found = []
    non_ascii = NON_ASCII_RE.search(raw)
    if non_ascii:
        found.append(("non-ascii", non_ascii.start() + 1))
    if ISSUE_TAG_RE.search(raw):
        found.append(("issue-tag", None))
    if SPELLED_ISSUE_RE.search(raw):
        found.append(("spelled-issue", None))
    if any(cross_tree_hit(match, own) for match in CROSS_TREE_RE.finditer(raw)):
        found.append(("cross-tree-skill-ref", None))
    if bare_scope and any(
        index.get(match.group().decode("ascii"), set()) - {own}
        for match in BARE_DOC_RE.finditer(raw)
    ):
        found.append(("bare-doc-name-cross-tree", None))
    if doc_scope and DOC_TEST_RE.search(raw):
        found.append(("doc-test-id", None))
    if CAMPAIGN_TAG_RE.search(raw):
        found.append(("campaign-tag", None))
    return found


def bare_doc_exempt_count(raw, bare_scope, index):
    """Bare doc-name matches in a file outside skills/ and agents/ that name a file held
    by some skill folder. The hard cross-tree rule covers the skills/ and agents/ side."""
    if bare_scope:
        return 0
    names = [match.group().decode("ascii") for match in BARE_DOC_RE.finditer(raw)]
    return sum(1 for name in names if index.get(name))


def hygiene_scan(texts, names):
    """Hygiene hits per line of each committed text file, and the bare-doc-name-exempt count."""
    index = bare_doc_index(names)
    findings = []
    exempt = 0
    for name, data in texts:
        own = skill_of(name)
        bare_scope = name.startswith(("skills/", "agents/"))
        doc_scope = fnmatch.fnmatchcase(name, "docs/*") or fnmatch.fnmatchcase(name, "*README.md")
        for number, raw in enumerate(data.split(b"\n"), 1):
            for cls, col in line_hygiene(raw, own, bare_scope, doc_scope, index):
                hit = {"class": cls, "file": name, "line": number, "text": snippet(raw)}
                if col is not None:
                    hit["col"] = col
                findings.append(hit)
            exempt += bare_doc_exempt_count(raw, bare_scope, index)
    return findings, exempt


def pr_body_findings(name, data):
    """(hard, review): hard hits per line for non-ASCII bytes and session links; review
    hits per line for owner-approval claims, which are listed but never fail."""
    hard, review = [], []
    for number, raw in enumerate(data.split(b"\n"), 1):
        non_ascii = NON_ASCII_RE.search(raw)
        if non_ascii:
            hard.append({"class": "non-ascii", "file": name, "line": number,
                         "col": non_ascii.start() + 1, "text": snippet(raw)})
        if SESSION_LINK_RE.search(raw):
            hard.append({"class": "session-link", "file": name, "line": number,
                         "text": snippet(raw)})
        if OWNER_CLAIM_RE.search(raw):
            review.append({"class": "owner-claim", "file": name, "line": number,
                           "text": snippet(raw)})
    return hard, review


def plan_promise_hits(name, data):
    """One review hit per plan line that promises PR body content."""
    return [
        {"class": "plan-promise", "file": name, "line": number, "text": snippet(raw)}
        for number, raw in enumerate(data.split(b"\n"), 1)
        if PLAN_PROMISE_RE.search(raw)
    ]


def read_file(path):
    with open(path, "rb") as handle:
        return handle.read()


def commit_subjects(repo, base, head):
    """(full hash, subject bytes) per non-merge commit in the base..head range."""
    listing = git(repo, "log", "--no-merges", "--format=%H%x09%s", base + ".." + head).stdout
    pairs = []
    for line in listing.split(b"\n"):
        if line:
            full, _, subject = line.partition(b"\t")
            pairs.append((full.decode("ascii"), subject))
    return pairs


def commit_rule(subject):
    """None when the subject is valid, else the first rule it breaks."""
    if NON_ASCII_RE.search(subject):
        return "non-ascii"
    if COMMIT_SUBJECT_RE.match(subject):
        return None
    head, sep, description = subject.partition(b": ")
    if not sep or head.split(b"(", 1)[0].rstrip(b"!") not in COMMIT_TYPES:
        return "missing type"
    if re.match(rb"[A-Z]", description):
        return "uppercase description start"
    if subject.endswith(b"."):
        return "trailing period"
    return "format mismatch"


def plain(data):
    """Plain-ASCII form of a subject or title for a finding."""
    return data.decode("ascii", "backslashreplace")


def commit_findings(pairs, title):
    """One finding per commit subject, and one for the PR title, that breaks a rule."""
    findings = []
    for full, subject in pairs:
        rule = commit_rule(subject)
        if rule is not None:
            findings.append({"label": full[:7], "rule": rule, "subject": plain(subject)})
    if title is not None:
        raw = os.fsencode(title)
        rule = commit_rule(raw)
        if rule is not None:
            findings.append({"label": "PR_TITLE", "rule": rule, "subject": plain(raw)})
    return findings


def is_warn(hit):
    return hit["class"] in WARN_CLASSES


def hard_hits(hits):
    return [hit for hit in hits if not is_warn(hit)]


def hygiene_status(hits, exempt):
    """fail on any hard hit; warn on campaign-tag hits or exempt names; else pass."""
    if hard_hits(hits):
        return "fail"
    return "warn" if hits or exempt else "pass"


def exit_code(todo_hits, hygiene_hits, strict, body_hard=(), commit_hits=()):
    """1 on any open marker, hard hygiene hit, hard PR body hit or commit rule hit; under
    strict also on any campaign-tag hit."""
    hard = bool(hard_hits(hygiene_hits)) or bool(body_hard) or bool(commit_hits)
    campaign = any(is_warn(hit) for hit in hygiene_hits)
    return 1 if (todo_hits or hard or (strict and campaign)) else 0


def finding_line(hit):
    """Human form of one finding: file:line[:col]: class: text."""
    where = "%s:%d" % (display_path(hit["file"]), hit["line"])
    if "col" in hit:
        where += ":%d" % hit["col"]
    return "%s: %s: %s" % (where, hit["class"], hit["text"])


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


def json_envelope(changed, deleted, todo_hits, hygiene_hits, exempt, notes, code,
                  body=None, plan=None, commits=(0, [], None)):
    """code is the exit code main computed; body is None (skipped) or (hard, review);
    plan is None (not given) or a hit list; commits is (count, hits, title)."""
    summary = {
        "name": "changed-files",
        "status": "pass",
        "findings": [],
        "changed": changed,
        "deleted": deleted,
    }
    todo = {
        "name": "todo-scan",
        "status": "fail" if todo_hits else "pass",
        "findings": todo_hits,
    }
    hygiene = {
        "name": "hygiene",
        "status": hygiene_status(hygiene_hits, exempt),
        "findings": hygiene_hits,
        "bare_doc_name_exempt": exempt,
    }
    if body is None:
        pr_body = {"name": "pr-body", "status": "skipped", "findings": [], "review": []}
    else:
        hard, review = body
        pr_body = {"name": "pr-body", "status": "fail" if hard else "pass",
                   "findings": hard, "review": review}
    plan_check = {
        "name": "plan",
        "status": "skipped" if plan is None else "pass",
        "findings": [] if plan is None else plan,
    }
    count, commit_hits, _ = commits
    commit_check = {
        "name": "commits",
        "status": "fail" if commit_hits else "pass",
        "findings": commit_hits,
        "commits": count,
    }
    return {
        "exit": code,
        "checks": [summary, todo, hygiene, pr_body, plan_check, commit_check],
        "notes": notes,
    }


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


def print_listing(label, hits):
    if not hits:
        print("%s: none" % label)
        return
    print("%s: %d" % (label, len(hits)))
    for hit in hits:
        print(finding_line(hit))


def print_review_report(body, plan):
    if body is None:
        print("PR_BODY: skipped (--pr-body not provided)")
    else:
        hard, review = body
        print("CHECK pr-body: %s" % ("FAIL" if hard else "ok"))
        for hit in hard:
            print(finding_line(hit))
        print_listing("OWNER_CLAIMS", review)
    if plan is not None:
        print_listing("PLAN_PROMISES", plan)


def print_commit_report(commits):
    count, hits, title = commits
    print("COMMITS: %d commits" % count)
    print("CHECK commits: %s" % ("FAIL" if hits else "ok"))
    for hit in hits:
        print("%s %s: %s" % (hit["label"], hit["rule"], hit["subject"]))
    if title is None:
        print("PR_TITLE: skipped (--pr-title not provided)")


def print_text_report(changed, deleted, todo_hits, hygiene_hits, exempt, notes,
                      body=None, plan=None, commits=(0, [], None)):
    for line in summary_lines(changed, deleted):
        print(line)
    print("CHECK todo-scan: %s" % ("FAIL" if todo_hits else "ok"))
    for hit in todo_hits:
        print(finding_line(hit))
    status = hygiene_status(hygiene_hits, exempt)
    print("CHECK hygiene: %s" % {"fail": "FAIL", "warn": "warn", "pass": "ok"}[status])
    for hit in hygiene_hits:
        print(finding_line(hit))
    if exempt:
        print("bare-doc-name-exempt: %d" % exempt)
    print_review_report(body, plan)
    print_commit_report(commits)
    for line in notes:
        print(line)


def main(argv):
    args = parse_args(argv)
    problem = precondition_problem(args)
    if problem is not None:
        sys.stderr.write("pre-pr-check: error: " + problem + "\n")
        return 2
    base = resolve_base(args)
    entries = diff_entries(args.repo, base, args.head)
    changed, deleted = changed_files(entries)
    texts = committed_texts(args.repo, args.head, scan_targets(entries))
    todo_hits = open_marker_findings(texts)
    hygiene_hits, exempt = hygiene_scan(texts, tree_names(args.repo, args.head))
    note = scan_note(args.repo, args.head)
    notes = [] if note is None else [note]
    body = None
    if args.pr_body is not None:
        body = pr_body_findings(args.pr_body, read_file(args.pr_body))
    plan = None
    if args.plan is not None:
        plan = plan_promise_hits(args.plan, read_file(args.plan))
    pairs = commit_subjects(args.repo, base, args.head)
    commits = (len(pairs), commit_findings(pairs, args.pr_title), args.pr_title)
    body_hard = [] if body is None else body[0]
    code = exit_code(todo_hits, hygiene_hits, args.strict, body_hard, commits[1])
    if args.json:
        envelope = json_envelope(
            changed, deleted, todo_hits, hygiene_hits, exempt, notes, code,
            body, plan, commits,
        )
        print(json.dumps(envelope))
    else:
        print_text_report(
            changed, deleted, todo_hits, hygiene_hits, exempt, notes, body, plan,
            commits,
        )
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
