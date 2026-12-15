"""Assignment checker for the behavior index.

Every manifest chunk must be accounted for by real index lines, by note lines,
or by exactly one none line. Every verdict line must point at a real index
line, and a covered title or near-miss title must appear verbatim in some
scenario text.

A none line is exactly "<id> | none"; a real line needs a verdict line and ends in
one repo-relative "<path>:<line>" location. The behavior-indexer agent text states
the same two line rules for the indexer.
"""

import json
import re
import sys
from collections import Counter
from pathlib import Path

FIELD_SEPARATOR = " | "
NONE_FIELD = "none"
NOTE_FIELD = "note"
RAISED = "raised"
KEY_PATTERN = re.compile(r"^(\d+)#(\d+)$")
COVERED_PATTERN = re.compile(r'^covered by "(.*)"$')
LOCATION_PATTERN = re.compile(r"([^:]+):([1-9][0-9]*)( \(removed\))?")
NEAR_MISS_PATTERN = re.compile(r'^near miss "([^"]*)" \| differs on:(?: (.*))?$')
NEAR_MISS_PARTS = ("inputs", "trigger", "outcome", "side effects")
USAGE = "usage: check.py <manifest.json> <index file> <verdict file> <scenario dir>"


def _content_lines(lines):
    return [line.strip() for line in lines if line.strip()]


def _chunk_ids(manifest):
    return [chunk["id"] for chunk in manifest["chunks"]]


def _index_chunk_id(line):
    return line.split(FIELD_SEPARATOR, 1)[0].strip()


def _stripped_fields(line):
    return [field.strip() for field in line.split(FIELD_SEPARATOR)]


def _fields_after_id(line):
    return _stripped_fields(line)[1:]


def _is_none_line(line):
    return _fields_after_id(line) == [NONE_FIELD]


# On purpose: a first field that merely starts with none is a none line, so a none line with text is named.
def _is_none_like(line):
    fields = _fields_after_id(line)
    return bool(fields) and fields[0].startswith(NONE_FIELD)


def _is_note_line(line):
    fields = _stripped_fields(line)
    return len(fields) > 1 and fields[1].lower() == NOTE_FIELD


def _index_tables(index_lines):
    real_counts = Counter()
    none_ids = set()
    note_ids = set()
    for line in _content_lines(index_lines):
        if _is_none_like(line):
            none_ids.add(_index_chunk_id(line))
        elif _is_note_line(line):
            note_ids.add(_index_chunk_id(line))
        else:
            real_counts[_index_chunk_id(line)] += 1
    return real_counts, none_ids, note_ids


def _malformed_none_violations(index_lines):
    return [
        f"{line}: malformed none line"
        for line in _content_lines(index_lines)
        if _is_none_like(line) and not _is_none_line(line)
    ]


def _last_field(line):
    return line.split(FIELD_SEPARATOR)[-1].strip()


def _is_valid_path(path):
    if "\\" in path or ", " in path or path != path.strip():
        return False
    return all(segment not in ("", ".", "..") for segment in path.split("/"))


def _is_valid_location(location):
    match = LOCATION_PATTERN.fullmatch(location)
    return bool(match) and _is_valid_path(match.group(1))


def _malformed_location_violations(ids, index_lines):
    return [
        f"{line}: malformed location"
        for line in _content_lines(index_lines)
        if _index_chunk_id(line) in ids
        and not _is_none_like(line)
        and not _is_note_line(line)
        and not _is_valid_location(_last_field(line))
    ]


def _coverage_violations(ids, real_counts, none_ids, note_ids):
    violations = []
    for chunk_id in ids:
        has_real = real_counts[chunk_id] > 0
        has_none = chunk_id in none_ids
        has_note = chunk_id in note_ids
        if not has_real and not has_none and not has_note:
            violations.append(f"chunk {chunk_id}: no index line and no none line")
        elif has_real and has_none:
            violations.append(f"chunk {chunk_id}: both a none line and a real index line")
        elif has_none and has_note and not has_real:
            violations.append(f"chunk {chunk_id}: both a none line and a note line")
    return violations


def _key_violations(key, match, ids, real_counts):
    chunk_id, index = match.group(1), int(match.group(2))
    if chunk_id not in ids:
        return [f"verdict {key}: chunk {chunk_id} is not in the manifest"]
    if index < 1 or index > real_counts[chunk_id]:
        return [f"verdict {key}: index {index} is outside 1..{real_counts[chunk_id]}"]
    return []


def _in_some_scenario(title, scenario_texts):
    return any(title in text for text in scenario_texts)


def _covered_violations(key, title, scenario_texts):
    if not title:
        return [f"verdict {key}: covered title is empty and names no scenario"]
    if _in_some_scenario(title, scenario_texts):
        return []
    return [f'verdict {key}: covered title "{title}" is in no scenario']


def _near_miss_violations(key, verdict, match, scenario_texts):
    title, part = match.group(1), match.group(2)
    if not title:
        return [f"verdict {key}: near miss title is empty and names no scenario: {verdict}"]
    if not _in_some_scenario(title, scenario_texts):
        return [f'verdict {key}: near miss title "{title}" is in no scenario: {verdict}']
    if part is None:
        return [f"verdict {key}: near miss names no part: {verdict}"]
    if part not in NEAR_MISS_PARTS:
        return [
            f'verdict {key}: near miss part "{part}" is not one of '
            f"{', '.join(NEAR_MISS_PARTS)}: {verdict}"
        ]
    return []


def _content_violations(key, verdict, scenario_texts):
    if verdict == RAISED:
        return []
    covered = COVERED_PATTERN.match(verdict)
    if covered:
        return _covered_violations(key, covered.group(1), scenario_texts)
    near_miss = NEAR_MISS_PATTERN.match(verdict)
    if near_miss:
        return _near_miss_violations(key, verdict, near_miss, scenario_texts)
    return [f"verdict {key}: neither covered, raised nor near miss: {verdict}"]


def _one_verdict_violations(key, ids, real_counts, verdict, scenario_texts):
    match = KEY_PATTERN.match(key)
    if not match:
        return [f"verdict key {key} is not of the form <id>#<k>"]
    return _key_violations(key, match, ids, real_counts) + _content_violations(
        key, verdict, scenario_texts
    )


def _verdict_entries(verdicts):
    for line in _content_lines(verdicts):
        key, separator, verdict = line.partition(FIELD_SEPARATOR)
        yield line, key.strip(), separator, verdict


def _verdict_violations(verdicts, ids, real_counts, scenario_texts):
    violations = []
    seen_keys = set()
    for line, key, separator, verdict in _verdict_entries(verdicts):
        if not separator:
            violations.append(f"malformed verdict line (no ' | '): {line}")
        elif key in seen_keys:
            violations.append(f"verdict {key}: duplicate key")
        else:
            seen_keys.add(key)
            violations.extend(
                _one_verdict_violations(key, ids, real_counts, verdict.strip(), scenario_texts)
            )
    return violations


def _verdict_keys(verdicts):
    return {key for _, key, separator, _ in _verdict_entries(verdicts) if separator}


def _no_verdict_violations(ids, real_counts, verdict_keys):
    # real_counts is in first-appearance order of the index file (dict insertion order).
    return [
        f"{chunk_id}#{k}: no verdict"
        for chunk_id, count in real_counts.items()
        if chunk_id in ids
        for k in range(1, count + 1)
        if f"{chunk_id}#{k}" not in verdict_keys
    ]


def check_assignment(manifest, index_lines, verdicts, scenario_texts):
    ids = _chunk_ids(manifest)
    real_counts, none_ids, note_ids = _index_tables(index_lines)
    return (
        _coverage_violations(ids, real_counts, none_ids, note_ids)
        + _malformed_none_violations(index_lines)
        + _malformed_location_violations(ids, index_lines)
        + _no_verdict_violations(ids, real_counts, _verdict_keys(verdicts))
        + _verdict_violations(verdicts, ids, real_counts, scenario_texts)
    )


def _read_text(path):
    try:
        return Path(path).read_text(encoding="utf-8")
    except UnicodeDecodeError as error:
        raise ValueError(f"{path} is not UTF-8 text: {error}") from error


def _require_chunks_list(manifest, path):
    if not isinstance(manifest, dict) or not isinstance(manifest.get("chunks"), list):
        raise ValueError(f"manifest {path} has no chunks list")


def _require_string_ids(manifest, path):
    for chunk in manifest["chunks"]:
        if not isinstance(chunk["id"], str):
            raise ValueError(f"manifest {path} has a chunk id that is not a string: {chunk['id']!r}")


def _read_manifest(path):
    manifest = json.loads(_read_text(path))
    _require_chunks_list(manifest, path)
    _require_string_ids(manifest, path)
    return manifest


def _scenario_files(directory):
    root = Path(directory)
    if not root.is_dir():
        raise ValueError(f"scenario directory {directory} is not a directory")
    return [path for path in sorted(root.rglob("*")) if path.is_file()]


def _read_scenarios(directory):
    texts = []
    for path in _scenario_files(directory):
        try:
            texts.append(path.read_text(encoding="utf-8"))
        except UnicodeDecodeError:
            continue  # binary file (build output, image): not scenario text
    return texts


def _load_inputs(argv):
    manifest_path, index_path, verdict_path, scenario_dir = argv
    return (
        _read_manifest(manifest_path),
        _read_text(index_path).splitlines(),
        _read_text(verdict_path).splitlines(),
        _read_scenarios(scenario_dir),
    )


def main(argv):
    if len(argv) != 4:
        print(USAGE, file=sys.stderr)
        return 2
    try:
        manifest, index_lines, verdicts, scenario_texts = _load_inputs(argv)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"check.py: cannot read input: {error}", file=sys.stderr)
        return 2
    violations = check_assignment(manifest, index_lines, verdicts, scenario_texts)
    for violation in violations:
        print(violation)
    return 1 if violations else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
