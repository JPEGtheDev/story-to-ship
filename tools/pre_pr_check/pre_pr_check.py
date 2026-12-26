"""Read-only pre-PR check CLI: argument parsing, exit 2 preconditions, changed-file summary,
the open-marker scan, the hygiene scan (hard classes, campaign-tag warnings and the
bare-doc-name-exempt count), the scan note for uncommitted edits, and the conventional
commit check on the commit subjects and the optional PR title, and the DoD (Definition of
Done) canon: the parse (absent state, malformed causes), the layer listing with trigger
status, the stale-taxonomy comparison and the uncommitted-canon warning; and the execution
rule check (tools/execution_checks) on the PR body, as the ninth check named execution."""

import argparse
import fnmatch
import importlib.util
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
ISO_DATE_TIME_RE = re.compile(
    rb"""
    (?<![0-9])                       # not preceded by a digit
    (?:
        [0-9]{4}-[0-9]{2}-[0-9]{2}   # calendar date, extended
      | [0-9]{8}                     # calendar date, basic
      | [0-9]{4}-W[0-9]{2}-[0-9]     # week date, extended
      | [0-9]{4}W[0-9]{3}            # week date, basic
      | [0-9]{4}-[0-9]{3}            # ordinal date, extended
      | [0-9]{7}                     # ordinal date, basic
    )
    T(?:[01][0-9]|2[0-3])            # hour 00-23
    :?[0-5][0-9]                     # minutes, colon optional
    """,
    re.VERBOSE,
)
WARN_CLASSES = ("campaign-tag",)
# The session-link host and path are joined at run time so this module holds no link literal.
SESSION_LINK_RE = re.compile(b"claude" + rb"\.ai/code/")
OWNER_CLAIM_RE = re.compile(
    rb"(owner|user)[^.]{0,60}(approved|confirmed|chose|picked|signed off|ruled)"
    rb"|(approved|confirmed|chosen|signed off) by the (owner|user)",
    re.IGNORECASE,
)
PLAN_PROMISE_RE = re.compile(rb"PR[ -]body|pull request body|PR description", re.IGNORECASE)
COAUTHOR_RE = re.compile(rb"^ *co-authored-by:", re.IGNORECASE)
COMMIT_TYPES = (
    b"feat", b"fix", b"docs", b"test", b"chore", b"refactor",
    b"style", b"perf", b"build", b"ci", b"revert",
)
COMMIT_SUBJECT_RE = re.compile(
    rb"^(" + b"|".join(COMMIT_TYPES) + rb")"
    rb"(\([a-z0-9][a-z0-9._/-]*\))?!?: [a-z0-9](.*[^.\n])?\Z"
)
# Built at run time so this module holds no literal document name or skill path.
CANON_REL = "docs/" + "DOD" + ".md"
TAXONOMY_REL = "/".join(
    ["skills", "defining-" + "done", "references", "DOD" + "_TAXONOMY" + ".md"]
)
ABSENT_LINE = "DOD: absent (generic verification applies)"
TAXONOMY_SKIP_LINE = "DOD: taxonomy stamp unavailable, newer check skipped"
STAMP_RE = re.compile(rb"Stamp: v([0-9]+)")
RULING_RE = re.compile(rb"- ([a-z0-9][a-z0-9-]*): (.*)")
RULING_FORMS = (
    re.compile(rb"ALWAYS"),
    re.compile(rb"CONDITIONAL \| trigger: \S.*"),
    re.compile(rb"N/A \| category: (target-absent|covered-elsewhere|repo-ruled-N/A)( \| .*)?"),
)
CONDITIONAL_PREFIX = b"CONDITIONAL | trigger: "
PATH_TRIGGER_RE = re.compile(rb"diff modifies any file under (\S+)")
TRIGGER_TYPE_RE = re.compile(rb"\b(" + b"|".join(COMMIT_TYPES) + rb"):")
SUBJECT_TYPE_RE = re.compile(rb"([a-z]+)(\([^)]*\))?!?: ")
EXTERNAL_RE = re.compile(rb"\b(issues?|labels?|titles?|spikes?|research|GitHub)\b", re.IGNORECASE)
UNCOMMITTED_LINE = "DOD: warning: canon has uncommitted or untracked edits; checks read the head commit"
EXECUTION_NAME = "execution"
EXECUTION_MODULE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "execution_checks", "execution_checks.py",
)
BYTE_ORDER_MARK = "\ufeff"


class GitFailure(Exception):
    """A git call that exited nonzero; the message names the git subcommand."""


def git(repo, *args, input=None):
    return subprocess.run(["git", "-C", repo, *args], input=input, capture_output=True)


def git_stdout(repo, *args, input=None):
    """Stdout bytes of a git call; raises GitFailure when git exits nonzero. The message
    names the subcommand (the first argument that is not an option) and git's fatal or
    error stderr line in plain ASCII, or its first stderr line when neither is present."""
    result = git(repo, *args, input=input)
    if result.returncode != 0:
        subcommand = next(arg for arg in args if not arg.startswith("-"))
        message = "git %s failed (exit %d)" % (subcommand, result.returncode)
        lines = result.stderr.strip().split(b"\n")
        first = next(
            (line for line in lines if line.startswith((b"fatal:", b"error:"))), lines[0])
        if first:
            message += ": " + plain(first)
        raise GitFailure(message)
    return result.stdout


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
        return args.base, None
    origin_ok = resolves(args.repo, "origin/main")
    return ("origin/main", True) if origin_ok else ("main", None)


def diff_entries(repo, base, head):
    """Return (name, new_mode, new_sha, status) per changed entry; gitlink entries are skipped."""
    raw = git_stdout(
        repo, "diff", "--raw", "-z", "--no-renames", "--no-relative", base + "..." + head)
    fields = raw.split(b"\0")
    entries = []
    for meta, path in zip(fields[0::2], fields[1::2]):
        # --raw fields: ":<old mode> <new mode> <old sha> <new sha> <status>"
        old_mode, new_mode, _, new_sha, status = meta.split()
        if GITLINK_MODE in (old_mode[1:], new_mode):
            continue
        entries.append((os.fsdecode(path), new_mode, new_sha, status))
    return entries


def changed_files(entries):
    """Return sorted (changed, deleted) path lists from diff_entries output."""
    changed, deleted = [], []
    for name, _, _, status in entries:
        if status == b"D":
            deleted.append(name)
        else:
            changed.append(name)
    return sorted(changed), sorted(deleted)


def scan_targets(entries):
    """Non-deleted, non-symlink entries: (name, new_sha) whose committed text is scanned."""
    return [
        (name, new_sha)
        for name, mode, new_sha, status in entries
        if status != b"D" and mode != SYMLINK_MODE
    ]


def cat_file_batch(repo, specs):
    """Fetch objects via one `git cat-file --batch` call; return {spec: (obj_type, data)}."""
    if not specs:
        return {}
    unique = list(dict.fromkeys(specs))
    stdin_data = b"\n".join(unique) + b"\n"
    out = git_stdout(repo, "cat-file", "--batch", input=stdin_data)
    results = {}
    pos = 0
    total = len(out)
    for spec in unique:
        nl = out.find(b"\n", pos)
        if nl == -1:
            raise GitFailure("git cat-file failed: truncated response")
        header = out[pos:nl]
        pos = nl + 1
        if header.endswith((b" missing", b" ambiguous")):
            kind = header.rsplit(b" ", 1)[-1]
            results[spec] = (kind, None)
            continue
        parts = header.rsplit(b" ", 2)
        if len(parts) != 3 or not parts[2].isdigit():
            raise GitFailure("git cat-file failed: unexpected header: " + plain(header))
        obj_type = parts[1]
        size = int(parts[2])
        end = pos + size
        if end + 1 > total or out[end:end + 1] != b"\n":
            raise GitFailure("git cat-file failed: truncated object body")
        results[spec] = (obj_type, out[pos:end])
        pos = end + 1
    if pos != total:
        raise GitFailure("git cat-file failed: trailing bytes in batch response")
    return results


def committed_blobs(repo, head, targets, want_taxonomy):
    """Fetch scan_targets blobs (by new_sha) plus CANON_REL and optional default TAXONOMY_REL
    in a single `git cat-file --batch` call. Returns (texts, canon, default_taxonomy).
    Raises GitFailure if any scan target is missing or non-blob."""
    head_bytes = os.fsencode(head)
    canon_spec = head_bytes + b":" + CANON_REL.encode("ascii")
    tax_spec = head_bytes + b":" + TAXONOMY_REL.encode("ascii") if want_taxonomy else None
    specs = [new_sha for _, new_sha in targets] + [canon_spec]
    if tax_spec is not None:
        specs.append(tax_spec)
    batch = cat_file_batch(repo, specs)
    texts = []
    for name, new_sha in targets:
        obj_type, data = batch[new_sha]
        if obj_type != b"blob":
            raise GitFailure(
                "git cat-file failed: object %s for %s is %s"
                % (plain(new_sha), ascii(name), plain(obj_type))
            )
        if b"\0" not in data:
            texts.append((name, data))
    canon_type, canon_data = batch[canon_spec]
    canon = canon_data if canon_type == b"blob" else None
    default_taxonomy = None
    if tax_spec is not None:
        tax_type, tax_data = batch[tax_spec]
        if tax_type == b"blob":
            default_taxonomy = tax_data
    return texts, canon, default_taxonomy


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
    listing = git_stdout(repo, "ls-tree", "-r", "--full-tree", "-z", "--name-only", head)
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
    if CAMPAIGN_TAG_RE.search(ISO_DATE_TIME_RE.sub(b" ", raw)):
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


def load_execution_checks():
    """The execution_checks module, loaded by its path beside this tool's folder so the
    import does not depend on the working directory. Bytecode follows the caller's -B."""
    spec = importlib.util.spec_from_file_location("execution_checks", EXECUTION_MODULE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def execution_findings(name, data):
    """Execution rule findings for the PR body bytes: UTF-8 with undecodable bytes
    replaced, a leading byte order mark dropped, CRLF read as LF. An empty body passes."""
    text = data.decode("utf-8", "replace")
    if text.startswith(BYTE_ORDER_MARK):
        text = text[1:]
    text = text.replace("\r\n", "\n")
    if not text.strip():
        return []
    return [
        {"class": rule, "file": name, "line": line_no, "text": message}
        for line_no, rule, message in load_execution_checks().check_text(text, False)
    ]


def plan_promise_hits(name, data):
    """One review hit per plan line that promises PR body content."""
    return [
        {"class": "plan-promise", "file": name, "line": number, "text": snippet(raw)}
        for number, raw in enumerate(data.split(b"\n"), 1)
        if PLAN_PROMISE_RE.search(raw)
    ]


def log_commits(repo, base, head):
    """Single git log call returning (pairs, coauthor_hits) for non-merge commits in
    base..head. pairs is [(full_hash, subject_bytes)]; coauthor_hits has at most one
    finding per commit whose message body has a co-author trailer."""
    raw = git_stdout(
        repo, "log", "--no-merges", "--format=%H%x00%s%x00%B%x01", base + ".." + head
    )
    pairs = []
    coauthor_hits = []
    for record in raw.split(b"\x01"):
        record = record.lstrip(b"\r\n")
        if not record:
            continue
        parts = record.split(b"\x00", 2)
        if len(parts) != 3:
            raise GitFailure("git log failed: malformed commit record")
        full_bytes, subject, body = parts
        full = full_bytes.decode("ascii")
        pairs.append((full, subject))
        for line in body.split(b"\n"):
            if COAUTHOR_RE.match(line):
                coauthor_hits.append(
                    {"class": "coauthor", "commit": full[:7], "text": snippet(line)}
                )
                break
    return pairs, coauthor_hits


def coauthor_body_findings(name, data):
    """One finding per line in the PR body that matches a co-author trailer."""
    return [
        {"class": "coauthor", "file": name, "line": number, "text": snippet(raw)}
        for number, raw in enumerate(data.split(b"\n"), 1)
        if COAUTHOR_RE.match(raw)
    ]


def coauthor_findings(commit_hits, pr_body_path=None, pr_body_data=None):
    """Combined co-author trailer findings across non-merge commits and optional PR body."""
    findings = list(commit_hits)
    if pr_body_path is not None and pr_body_data is not None:
        findings += coauthor_body_findings(pr_body_path, pr_body_data)
    return findings


def read_file(path):
    with open(path, "rb") as handle:
        return handle.read()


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


def frontmatter_end(lines):
    """Index of the first line after the frontmatter fences, or 0 when there are none."""
    if lines and lines[0].strip() == b"---":
        for index in range(1, len(lines)):
            if lines[index].strip() == b"---":
                return index + 1
    return 0


def stamp_problems(body):
    """(malformed reasons for the Stamp line, canon stamp number or None)."""
    stamps = [index for index, line in enumerate(body) if line.strip().startswith(b"Stamp:")]
    if not stamps:
        return ["missing Stamp line"], None
    last = stamps[-1]
    reasons = []
    if len(stamps) > 1:
        reasons.append("duplicate Stamp line")
    if any(line.strip() for line in body[last + 1:]):
        reasons.append("content after the Stamp line")
    match = STAMP_RE.fullmatch(body[last].strip())
    if match is None:
        reasons.append("unparseable Stamp line: " + plain(body[last].strip()))
        return reasons, None
    return reasons, int(match.group(1))


def ruling_problems(body):
    """Malformed reasons for the ruling lines: the closed forms and duplicate layer keys,
    each checked once on the ruling joined with its continuation lines."""
    reasons, seen = [], set()
    for text in ruling_entries(body):
        match = RULING_RE.fullmatch(text)
        if match is None:
            reasons.append("ruling line matches no closed form: " + plain(text.strip()))
            continue
        key, rest = match.group(1), match.group(2)
        if not any(form.fullmatch(rest) for form in RULING_FORMS):
            reasons.append("ruling line for %s matches no closed form" % plain(key))
        if key in seen:
            reasons.append("duplicate layer key %s" % plain(key))
        seen.add(key)
    return reasons


def canon_body(data):
    """The canon lines after the frontmatter fences."""
    lines = data.split(b"\n")
    return lines[frontmatter_end(lines):]


def canon_problems(body):
    """(malformed reasons, canon stamp number or None) for the canon body lines."""
    reasons, number = stamp_problems(body)
    return reasons + ruling_problems(body), number


def taxonomy_number(data):
    """Integer of the last Stamp line in the taxonomy bytes, or None."""
    matches = [STAMP_RE.fullmatch(line.strip()) for line in data.split(b"\n")]
    found = [int(match.group(1)) for match in matches if match is not None]
    return found[-1] if found else None


def taxonomy_bytes(taxonomy_path, default_taxonomy):
    """Bytes of an explicit taxonomy file, else of the default taxonomy at head; None when
    the default is absent at head."""
    if taxonomy_path is not None:
        return read_file(taxonomy_path)
    return default_taxonomy


def ruling_entries(body):
    """Each ruling line, with indented continuation lines joined onto the ruling before
    them by one space; the result keeps the leading dash-space of the ruling line."""
    entries = []
    for raw in body:
        line = raw.rstrip()
        if line.startswith(b"- "):
            entries.append(line)
        elif line.startswith(b"  ") and entries and line.strip():
            entries[-1] += b" " + line.strip()
    return entries


def carried_types(subjects):
    """Commit types (bytes) that the subjects carry, e.g. feat for 'feat(scope)!: text'."""
    found = set()
    for subject in subjects:
        match = SUBJECT_TYPE_RE.match(subject)
        if match is not None:
            found.add(match.group(1))
    return found


def trigger_status(trigger, names, types):
    """FIRED, NOT_FIRED or MANUAL_CHECK for one conditional trigger text. A path prefix fires
    when a changed or deleted name starts with it; a commit type fires when a carried type
    matches. Any external-state words make an unfired trigger MANUAL_CHECK."""
    prefixes = [os.fsdecode(prefix) for prefix in PATH_TRIGGER_RE.findall(trigger)]
    wanted = TRIGGER_TYPE_RE.findall(trigger)
    fired = any(name.startswith(prefix) for prefix in prefixes for name in names)
    if fired or any(kind in types for kind in wanted):
        return "FIRED"
    if EXTERNAL_RE.search(trigger) or not (prefixes or wanted):
        return "MANUAL_CHECK"
    return "NOT_FIRED"


def canon_layers(body, names, types):
    """(always keys, conditional [(key, status)]) from the ruling lines; N/A layers are
    not listed."""
    always, conditional = [], []
    for entry in ruling_entries(body):
        key, _, rest = entry[2:].partition(b": ")
        if rest == b"ALWAYS":
            always.append(plain(key))
        elif rest.startswith(CONDITIONAL_PREFIX):
            status = trigger_status(rest[len(CONDITIONAL_PREFIX):], names, types)
            conditional.append((plain(key), status))
    return always, conditional


def git_status_z(repo):
    """Porcelain -z status listing including all untracked files, without locking the index."""
    return git_stdout(
        repo, "--no-optional-locks", "status", "--porcelain", "-z", "--untracked-files=all"
    )


def canon_uncommitted(listing):
    """True when git status lists the canon as modified, staged or untracked. Porcelain
    paths are root-relative whatever the working directory, so no pathspec is passed. A
    record is a two-character status, a space and the path, ended by NUL; a rename or copy
    record is followed by a second NUL-ended path, the rename source, and both paths are
    compared with the canon. Untracked files are listed one by one, so an untracked canon
    under a new folder is not collapsed to the folder name."""
    records = listing.split(b"\0")
    index = 0
    while index < len(records):
        record = records[index]
        index += 1
        if not record:
            continue
        status, path = record[:2], record[3:]
        paths = [path]
        if b"R" in status or b"C" in status:
            paths += records[index:index + 1]
            index += 1
        if any(os.fsdecode(name) == CANON_REL for name in paths):
            return True
    return False


def stamp_verdict(canon_number, taxonomy):
    """(findings, notes, stale) from the canon stamp number against the taxonomy bytes. A
    missing taxonomy stamp is a skip note; a canon newer than the taxonomy is malformed; an
    older canon is a stale warning."""
    number = None if taxonomy is None else taxonomy_number(taxonomy)
    if number is None:
        return [], [TAXONOMY_SKIP_LINE], False
    if canon_number > number:
        reason = "canon stamp v%d is newer than taxonomy stamp v%d" % (canon_number, number)
        return [{"class": "malformed", "reason": reason}], [], False
    if canon_number < number:
        return [], ["DOD-STALE: canon v%d behind taxonomy v%d" % (canon_number, number)], True
    return [], [], False


def dod_report(status_listing, canon, default_taxonomy, taxonomy_path, names, pairs, title):
    """(findings, notes, absent, warned, layers) for the DoD canon read from the head commit.
    An explicit taxonomy path is read from the file system; the default taxonomy comes from
    head. warned is True for a stale stamp or an uncommitted canon (strict-only exit 1)."""
    notes, warned = [], False
    if canon_uncommitted(status_listing):
        notes.append(UNCOMMITTED_LINE)
        warned = True
    if canon is None:
        return [], notes, True, warned, ([], [])
    body = canon_body(canon)
    subjects = [subject for _, subject in pairs]
    if title is not None:
        subjects.append(os.fsencode(title))
    layers = canon_layers(body, names, carried_types(subjects))
    reasons, canon_number = canon_problems(body)
    findings = [{"class": "malformed", "reason": reason} for reason in reasons]
    if canon_number is not None:
        stamp_findings, stamp_notes, stale = stamp_verdict(
            canon_number, taxonomy_bytes(taxonomy_path, default_taxonomy))
        findings += stamp_findings
        notes += stamp_notes
        warned = warned or stale
    return findings, notes, False, warned, layers


def is_warn(hit):
    return hit["class"] in WARN_CLASSES


def hard_hits(hits):
    return [hit for hit in hits if not is_warn(hit)]


def hygiene_status(hits, exempt):
    """fail on any hard hit; warn on campaign-tag hits or exempt names; else pass."""
    if hard_hits(hits):
        return "fail"
    return "warn" if hits or exempt else "pass"


def exit_code(todo_hits, hygiene_hits, strict, body_hard=(), commit_hits=(), dod_hits=(),
              dod_warn=False, coauthor_hits=(), execution_hits=()):
    """1 on any open marker, hard hygiene hit, hard PR body hit, commit rule hit, DoD
    malformed cause, co-author hit or execution finding; under strict also on any
    campaign-tag hit or DoD warning."""
    hard = (bool(hard_hits(hygiene_hits)) or bool(body_hard) or bool(commit_hits)
            or bool(dod_hits) or bool(coauthor_hits) or bool(execution_hits))
    campaign = any(is_warn(hit) for hit in hygiene_hits)
    return 1 if (todo_hits or hard or (strict and (campaign or dod_warn))) else 0


def finding_line(hit):
    """Human form of one finding: file:line[:col]: class: text."""
    where = "%s:%d" % (display_path(hit["file"]), hit["line"])
    if "col" in hit:
        where += ":%d" % hit["col"]
    return "%s: %s: %s" % (where, hit["class"], hit["text"])


def scan_note(repo, head, status_listing):
    """Plain-ASCII note when the scan reads HEAD and the working tree has edits."""
    if head != "HEAD" or not status_listing:
        return None
    short = git_stdout(repo, "rev-parse", "--short", "HEAD").decode("ascii").strip()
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
                  body=None, plan=None, commits=(0, [], None), dod_findings=(),
                  layers=([], []), dod_warned=False, coauthor_hits=(),
                  execution_hits=None):
    """code is the exit code main computed; body is None (skipped) or (hard, review);
    plan is None (not given) or a hit list; commits is (count, hits, title); dod_findings
    is the list of DOD-MALFORMED causes (empty when the canon is absent or valid); layers
    is (always keys, conditional (key, status) pairs); dod_warned marks a stale or
    uncommitted canon warning; coauthor_hits is the list of co-author findings;
    execution_hits is None (--pr-body not given) or the execution finding list."""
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
    dod_check = {
        "name": "dod",
        "status": "fail" if dod_findings else ("warn" if dod_warned else "pass"),
        "findings": list(dod_findings),
    }
    coauthor_check = {
        "name": "coauthor",
        "status": "fail" if coauthor_hits else "pass",
        "findings": list(coauthor_hits),
    }
    execution_check = execution_status(execution_hits)
    always, conditional = layers
    return {
        "exit": code,
        "checks": [
            summary, todo, hygiene, pr_body, plan_check, commit_check, dod_check,
            coauthor_check, execution_check,
        ],
        "notes": notes,
        "dod": {
            "always": always,
            "conditional": [{"key": key, "status": status} for key, status in conditional],
        },
    }


def input_problem(label, path):
    if os.path.isdir(path):
        return "%s is a directory: %s" % (label, ascii(path))
    if not (os.path.isfile(path) and os.access(path, os.R_OK)):
        return "%s is missing or unreadable: %s" % (label, ascii(path))
    return None


def precondition_problem(args):
    """Return (base, None) when preconditions pass, else (None, problem_message)."""
    inside = git(args.repo, "rev-parse", "--is-inside-work-tree")
    if inside.returncode != 0 or inside.stdout.strip() != b"true":
        return None, "not a git repository: %s" % ascii(args.repo)

    base, base_ok = resolve_base(args)
    if git(args.repo, "merge-base", base + "^{commit}", args.head + "^{commit}").returncode != 0:
        if base_ok is None and not resolves(args.repo, base):
            return None, "base ref does not resolve: %s" % ascii(base)
        if not resolves(args.repo, args.head):
            return None, "head ref does not resolve: %s" % ascii(args.head)
        return None, "no merge base between %s and %s" % (ascii(base), ascii(args.head))

    for label, path in (
        ("PR body", args.pr_body),
        ("plan", args.plan),
        ("taxonomy", args.taxonomy),
    ):
        if path is not None:
            problem = input_problem(label, path)
            if problem is not None:
                return None, problem
    return base, None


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


def print_dod_report(dod):
    """dod is (findings, notes, absent, warned, layers): the absent line, the notes, the
    layer lines, then the check verdict and one DOD-MALFORMED line per cause."""
    findings, notes, absent, warned, (always, conditional) = dod
    if absent:
        print(ABSENT_LINE)
    for line in notes:
        print(line)
    for key in always:
        print("DOD ALWAYS: " + key)
    for key, status in conditional:
        print("DOD CONDITIONAL %s: %s" % (key, status))
    verdict = "FAIL" if findings else ("warn" if warned else "ok")
    print("CHECK dod: %s" % verdict)
    for hit in findings:
        print("DOD-MALFORMED: " + hit["reason"])


def print_coauthor_report(coauthor_hits):
    print("CHECK coauthor: %s" % ("FAIL" if coauthor_hits else "ok"))
    for hit in coauthor_hits:
        if "commit" in hit:
            print("%s: coauthor: %s" % (hit["commit"], hit["text"]))
        else:
            print(finding_line(hit))


def execution_status(execution_hits):
    """The JSON envelope entry for the execution check; None hits mean it was skipped."""
    if execution_hits is None:
        return {"name": EXECUTION_NAME, "status": "skipped", "findings": []}
    return {
        "name": EXECUTION_NAME,
        "status": "fail" if execution_hits else "pass",
        "findings": list(execution_hits),
    }


def print_execution_report(execution_hits):
    if execution_hits is None:
        print("CHECK execution: skipped (--pr-body not provided)")
        return
    print("CHECK execution: %s" % ("FAIL" if execution_hits else "ok"))
    for hit in execution_hits:
        print(finding_line(hit))


def print_text_report(changed, deleted, todo_hits, hygiene_hits, exempt, notes,
                      body=None, plan=None, commits=(0, [], None),
                      dod=((), (), False, False, ([], [])), coauthor_hits=(),
                      execution_hits=None):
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
    print_dod_report(dod)
    print_coauthor_report(coauthor_hits)
    print_execution_report(execution_hits)
    for line in notes:
        print(line)


def main(argv):
    args = parse_args(argv)
    base, problem = precondition_problem(args)
    if problem is not None:
        sys.stderr.write("pre-pr-check: error: " + problem + "\n")
        return 2
    try:
        return run_checks(args, base)
    except GitFailure as failure:
        sys.stderr.write("pre-pr-check: error: " + str(failure) + "\n")
        return 2


def run_checks(args, base):
    """Run every check and print the report; nothing is printed before the last git call
    returns, so a GitFailure leaves stdout empty."""
    entries = diff_entries(args.repo, base, args.head)
    changed, deleted = changed_files(entries)
    texts, canon, default_taxonomy = committed_blobs(
        args.repo, args.head, scan_targets(entries), args.taxonomy is None
    )
    todo_hits = open_marker_findings(texts)
    hygiene_hits, exempt = hygiene_scan(texts, tree_names(args.repo, args.head))
    status_listing = git_status_z(args.repo)
    note = scan_note(args.repo, args.head, status_listing)
    notes = [] if note is None else [note]
    body = None
    pr_body_data = None
    if args.pr_body is not None:
        pr_body_data = read_file(args.pr_body)
        body = pr_body_findings(args.pr_body, pr_body_data)
    plan = None
    if args.plan is not None:
        plan = plan_promise_hits(args.plan, read_file(args.plan))
    pairs, commit_coauthor_hits = log_commits(args.repo, base, args.head)
    commits = (len(pairs), commit_findings(pairs, args.pr_title), args.pr_title)
    names = [name for name, _, _, _ in entries]
    dod = dod_report(
        status_listing, canon, default_taxonomy, args.taxonomy, names, pairs, args.pr_title
    )
    coauthor_hits = coauthor_findings(
        commit_coauthor_hits, args.pr_body, pr_body_data,
    )
    execution_hits = None
    if pr_body_data is not None:
        execution_hits = execution_findings(args.pr_body, pr_body_data)
    body_hard = [] if body is None else body[0]
    code = exit_code(todo_hits, hygiene_hits, args.strict, body_hard, commits[1], dod[0],
                     dod_warn=dod[3], coauthor_hits=coauthor_hits,
                     execution_hits=execution_hits or ())
    if args.json:
        envelope = json_envelope(
            changed, deleted, todo_hits, hygiene_hits, exempt, notes + dod[1], code,
            body, plan, commits, dod[0], dod[4], dod_warned=dod[3],
            coauthor_hits=coauthor_hits, execution_hits=execution_hits,
        )
        print(json.dumps(envelope))
    else:
        print_text_report(
            changed, deleted, todo_hits, hygiene_hits, exempt, notes, body, plan,
            commits, dod, coauthor_hits=coauthor_hits, execution_hits=execution_hits,
        )
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
