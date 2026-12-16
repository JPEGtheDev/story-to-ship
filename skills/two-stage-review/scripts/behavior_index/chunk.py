"""Chunk a commit range into behavior-index chunks.

A range is split per changed file. Test files are routed aside into a tests
directory; every other changed file is cut into chunks of at most `cap`
changed lines, each with its own unified-diff text and end-commit source.
"""

import functools
import json
import os
import re
import subprocess
import sys

EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
USAGE = "usage: chunk.py <repo> <start> <end> <out> <tests_out>"
TEST_DIR_NAMES = {"tests", "test", "__tests__", "spec", "testdata", "fixtures"}
CASE_INSENSITIVE_NAME_PATTERN = re.compile(r"_(test|spec)\.[^.]+$", re.IGNORECASE)
CASE_SENSITIVE_NAME_PATTERN = re.compile(r"[a-z0-9](Test|Tests|Spec)\.[^.]+$")
SHELL_TEST_NAME_PATTERN = re.compile(r"^test-.+\.sh$", re.IGNORECASE)
GITLINK_HEADER = re.compile(r"^(new file mode 160000|new mode 160000|index \S+ 160000)$")
STALE_CHUNK_FILE = re.compile(r"^\d{3,}\.(diff|src)$")
HUNK_HEADER = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(.*)$")


class ChunkError(Exception):
    """Raised when the commit range cannot be resolved."""


# ---------------------------------------------------------------------------
# Entry point and manifest
# ---------------------------------------------------------------------------

def chunk_range(repo, start, end, out_dir, tests_dir, cap=200):
    test_folders = _settings().load_test_folders(repo)
    if cap < 1:
        raise ChunkError("cap must be at least 1")
    start_rev, end_rev = _resolve_range(repo, start, end)
    records = _changed_files(repo, start_rev, end_rev)
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(tests_dir, exist_ok=True)
    _remove_stale_chunk_files(out_dir)
    _remove_stale_chunk_files(tests_dir)
    entries = _route_records(repo, end_rev, records, cap, out_dir, tests_dir, test_folders)
    manifest = {"start": start, "end": end, "chunks": entries}
    with open(os.path.join(out_dir, "manifest.json"), "w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=2)
    return manifest


def _remove_stale_chunk_files(directory):
    """Delete NNN.diff and NNN.src files left by an earlier run into the same folder."""
    for name in os.listdir(directory):
        full = os.path.join(directory, name)
        if STALE_CHUNK_FILE.match(name) and os.path.isfile(full):
            os.remove(full)


def _route_records(repo, end_rev, records, cap, out_dir, tests_dir, test_folders):
    """Send test files to tests_dir and cut every other file into chunk entries."""
    entries = []
    for record in records:
        if is_test_path(record["path"], test_folders):
            _write_test_file(repo, end_rev, record, tests_dir)
            if record["status"] == "R" and not is_test_path(record["old"], test_folders):
                removal = dict(record, path=record["old"], status="D")
                entries.extend(_emit_file(repo, end_rev, removal, cap, out_dir, len(entries) + 1))
        else:
            entries.extend(_emit_file(repo, end_rev, record, cap, out_dir, len(entries) + 1))
    return entries


# ---------------------------------------------------------------------------
# Test-file predicate
# ---------------------------------------------------------------------------

def is_test_path(path, test_folders=()):
    parts = path.split("/")
    name = parts[-1]
    return (_in_test_directory(parts[:-1]) or _is_test_file_name(name)
            or _in_test_folder(path, test_folders))


def _settings():
    """Import settings.py from this script's folder, whatever the current directory is."""
    script_dir = os.path.dirname(os.path.abspath(__file__))
    if script_dir not in sys.path:
        sys.path.insert(0, script_dir)
    import settings
    return settings


def _in_test_folder(path, test_folders):
    """True when the path or any folder above it fully matches a test_folders glob."""
    matchers = _compile_folder_globs(tuple(test_folders))
    parts = path.split("/")
    candidates = ["/".join(parts[:index]) for index in range(1, len(parts) + 1)]
    return any(matcher.fullmatch(candidate) for candidate in candidates for matcher in matchers)


@functools.lru_cache(maxsize=None)
def _compile_folder_globs(folders):
    """Compile each test_folders glob once; the cache is keyed on the folder tuple."""
    return tuple(re.compile(_glob_to_regex(folder)) for folder in folders)


def _glob_to_regex(glob):
    """Translate a repo-relative glob: ** crosses folders, * and ? stay inside one folder name."""
    pieces, index = [], 0
    while index < len(glob):
        if glob.startswith("**/", index):
            pieces.append("(?:.*/)?")
            index += 3
        elif glob.startswith("**", index):
            pieces.append(".*")
            index += 2
        else:
            pieces.append(_glob_char_to_regex(glob[index]))
            index += 1
    return "".join(pieces)


def _glob_char_to_regex(char):
    if char == "*":
        return "[^/]*"
    if char == "?":
        return "[^/]"
    return re.escape(char)


def _in_test_directory(directories):
    return any(part.lower() in TEST_DIR_NAMES for part in directories)


def _is_test_file_name(name):
    lowered = name.lower()
    if lowered.startswith("test_") or lowered == "conftest.py":
        return True
    if ".test." in lowered or ".spec." in lowered:
        return True
    return bool(CASE_INSENSITIVE_NAME_PATTERN.search(name)
                or CASE_SENSITIVE_NAME_PATTERN.search(name)
                or SHELL_TEST_NAME_PATTERN.search(name))


# ---------------------------------------------------------------------------
# Git helpers
# ---------------------------------------------------------------------------

def _git(repo, args, check=True):
    proc = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    if check and proc.returncode != 0:
        message = proc.stderr.decode("utf-8", "replace").strip()
        raise ChunkError(f"git {args[0]} failed: {message}")
    return proc


def _git_text(repo, args):
    return _git(repo, args).stdout.decode("utf-8", "surrogateescape")


def _git_bytes(repo, args):
    return _git(repo, args).stdout


def _resolve_commit(repo, name):
    proc = _git(repo, ["rev-parse", "--verify", f"{name}^{{commit}}"], check=False)
    if proc.returncode != 0:
        raise ChunkError(f"cannot resolve commit: {name}")
    return proc.stdout.decode("utf-8").strip()


def _is_ancestor(repo, ancestor, descendant):
    proc = _git(repo, ["merge-base", "--is-ancestor", ancestor, descendant], check=False)
    return proc.returncode == 0


def _resolve_range(repo, start, end):
    end_rev = _resolve_commit(repo, end)
    if start == "empty":
        return EMPTY_TREE, end_rev
    start_rev = _resolve_commit(repo, start)
    if not _is_ancestor(repo, start_rev, end_rev):
        raise ChunkError(f"{start} is not an ancestor of {end}")
    return start_rev, end_rev


# ---------------------------------------------------------------------------
# Parsing git output
# ---------------------------------------------------------------------------

def _lines(text):
    parts = text.split("\n")
    if parts and parts[-1] == "":
        parts.pop()
    return [part + "\n" for part in parts]


def _parse_name_status(raw):
    tokens = raw.split("\0")
    records = []
    index = 0
    while index < len(tokens) and tokens[index]:
        status = tokens[index][0]
        if status in "RC":
            old, new = tokens[index + 1], tokens[index + 2]
            index += 3
        else:
            old = new = tokens[index + 1]
            index += 2
        records.append({"status": status, "old": old, "path": new})
    return records


def _parse_numstat_binary_flags(raw):
    tokens = raw.split("\0")
    flags = []
    index = 0
    while index < len(tokens) and tokens[index]:
        added, _deleted, path = tokens[index].split("\t", 2)
        flags.append(added == "-")
        index += 3 if path == "" else 1
    return flags


def _split_sections(lines):
    sections = []
    for line in lines:
        if line.startswith("diff --git "):
            sections.append([])
        if sections:
            sections[-1].append(line)
    return sections


def _split_type_changes(records, flags):
    """Expand each type change (T) into a delete of the old entry and an add of the new one.

    Git prints two patch sections for a type change but lists one name-status record.
    """
    expanded = []
    for record, flag in zip(records, flags):
        if record["status"] == "T":
            expanded.append((dict(record, status="D"), flag))
            expanded.append((dict(record, status="A"), flag))
        else:
            expanded.append((record, flag))
    return expanded


def _changed_files(repo, start_rev, end_rev):
    """Return one record per changed file, sorted by path, with binary flag and patch section."""
    records = _parse_name_status(
        _git_text(repo, ["diff", "--name-status", "-z", "-M", start_rev, end_rev]))
    flags = _parse_numstat_binary_flags(
        _git_text(repo, ["diff", "--numstat", "-z", "-M", start_rev, end_rev]))
    sections = _split_sections(_lines(_patch_text(repo, start_rev, end_rev)))
    if len(records) != len(flags):
        raise ChunkError("git diff listings disagree on the number of changed files")
    expanded = _split_type_changes(records, flags)
    if len(expanded) != len(sections):
        raise ChunkError("git diff patch does not match its file list")
    merged = [dict(record, binary=flag or _is_gitlink(section), gitlink=_is_gitlink(section),
                   section=section)
              for (record, flag), section in zip(expanded, sections)]
    return sorted(merged, key=lambda record: record["path"])


def _is_gitlink(section):
    """True when the section changes a submodule entry, which has no blob to show."""
    return any(GITLINK_HEADER.match(line.rstrip("\n")) for line in section)


def _patch_text(repo, start_rev, end_rev):
    return _git_text(repo, ["diff", "--no-color", "--no-ext-diff", "-M",
                            "--find-renames", "-U3", start_rev, end_rev])


# ---------------------------------------------------------------------------
# Hunk splitting and grouping
# ---------------------------------------------------------------------------

def _split_hunks(section):
    header, hunks = [], []
    for line in section:
        if line.startswith("@@"):
            hunks.append([line])
        elif hunks:
            hunks[-1].append(line)
        else:
            header.append(line)
    return header, hunks


def _is_change(line):
    return line[:1] in ("+", "-")


def _changed_count(lines):
    return sum(1 for line in lines if _is_change(line))


def _old_side_count(body):
    return sum(1 for line in body if line[:1] in (" ", "-"))


def _new_side_count(body):
    return sum(1 for line in body if line[:1] in (" ", "+"))


def _group_hunks(hunks, cap):
    """Pack whole hunks into groups of at most cap changed lines; split oversized hunks."""
    groups, current, current_count = [], [], 0
    for hunk in hunks:
        count = _changed_count(hunk)
        if count > cap:
            if current:
                groups.append(current)
            current, current_count = [], 0
            groups.extend([piece] for piece in _split_hunk(hunk, cap))
            continue
        if current and current_count + count > cap:
            groups.append(current)
            current, current_count = [], 0
        current.append(hunk)
        current_count += count
    if current:
        groups.append(current)
    return groups


def _split_hunk(hunk, cap):
    """Cut one hunk into pieces of at most cap changed lines, each a valid hunk."""
    match = HUNK_HEADER.match(hunk[0].rstrip("\n"))
    old_start, old_len, new_start, new_len = (
        int(match.group(1)), int(match.group(2) or 1),
        int(match.group(3)), int(match.group(4) or 1))
    tail = match.group(5)
    old_base = _base_line(old_start, old_len)
    new_base = _base_line(new_start, new_len)
    pieces, old_before, new_before = [], 0, 0
    for body in _cut_body(hunk[1:], cap):
        piece_old = _old_side_count(body)
        piece_new = _new_side_count(body)
        first_old = _first_line(old_base, old_before, piece_old)
        first_new = _first_line(new_base, new_before, piece_new)
        header = f"@@ -{first_old},{piece_old} +{first_new},{piece_new} @@{tail}\n"
        pieces.append([header] + body)
        old_before += piece_old
        new_before += piece_new
    return pieces


def _base_line(start, length):
    """Line number a hunk side begins at; an empty side is anchored one line later."""
    return start if length > 0 else start + 1


def _first_line(base, lines_before, piece_length):
    """First line number of a piece; an empty piece side is anchored one line earlier."""
    return base + lines_before - (0 if piece_length > 0 else 1)


def _cut_body(body, cap):
    pieces, current, count = [], [], 0
    for line in body:
        if _is_change(line) and count == cap:
            pieces.append(current)
            current, count = [], 0
        current.append(line)
        if _is_change(line):
            count += 1
    pieces.append(current)
    return pieces


# ---------------------------------------------------------------------------
# Planning and writing chunks
# ---------------------------------------------------------------------------

def _plan_pieces(record, cap):
    """Return a list of (changed_lines, lines) chunks for one non-binary file."""
    header, hunks = _split_hunks(record["section"])
    if not hunks:
        return [(0, header)]
    if record["status"] == "D":
        flat = [line for hunk in hunks for line in hunk]
        return [(_changed_count(flat), header + flat)]
    return [(sum(_changed_count(hunk) for hunk in group),
             header + [line for hunk in group for line in hunk])
            for group in _group_hunks(hunks, cap)]


def _emit_file(repo, end_rev, record, cap, out_dir, first_number):
    path = record["path"]
    if record["binary"]:
        return [_binary_entry(first_number, path)]
    pieces = _plan_pieces(record, cap)
    deleted = record["status"] == "D"
    entries = []
    for part, (changed, lines) in enumerate(pieces, start=1):
        chunk_id = _chunk_id(first_number + part - 1)
        entries.append(_emit_piece(repo, end_rev, out_dir, chunk_id, path, part,
                                   len(pieces), changed, lines, deleted))
    return entries


def _binary_entry(number, path):
    return {"id": _chunk_id(number), "file": path, "part": 1, "of": 1,
            "changed_lines": 0, "path": None, "binary": True}


def _emit_piece(repo, end_rev, out_dir, chunk_id, path, part, of, changed, lines, deleted):
    entry = {"id": chunk_id, "file": path, "part": part, "of": of,
             "changed_lines": changed, "path": f"{chunk_id}.diff"}
    if deleted:
        entry["deleted"] = True
    _write_bytes(os.path.join(out_dir, f"{chunk_id}.diff"),
                 "".join(lines).encode("utf-8", "surrogateescape"))
    if not deleted:
        _write_bytes(os.path.join(out_dir, f"{chunk_id}.src"),
                     _git_bytes(repo, ["show", f"{end_rev}:{path}"]))
    return entry


def _write_test_file(repo, end_rev, record, tests_dir):
    if record["status"] == "D" or record["gitlink"]:
        return
    target = os.path.join(tests_dir, record["path"])
    os.makedirs(os.path.dirname(target), exist_ok=True)
    _write_bytes(target, _git_bytes(repo, ["show", f"{end_rev}:{record['path']}"]))


def _write_bytes(path, data):
    with open(path, "wb") as handle:
        handle.write(data)


def _chunk_id(number):
    return f"{number:03d}"


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

def main(argv):
    if len(argv) != 5:
        print(USAGE, file=sys.stderr)
        return 2
    repo, start, end, out_dir, tests_dir = argv
    settings = _settings()
    try:
        chunk_range(repo, start, end, out_dir, tests_dir)
    except ChunkError as error:
        print(str(error), file=sys.stderr)
        return 2
    except settings.SettingBlocked as error:
        print(f"BLOCKED: {error}", file=sys.stderr)
        return 2
    print(os.path.join(out_dir, "manifest.json"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
