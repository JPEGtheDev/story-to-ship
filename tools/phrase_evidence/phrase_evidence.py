#!/usr/bin/env python3
"""Report confidence phrases and bare "Done"/"Works" sentences that lack evidence.

Usage: phrase_evidence.py [FILE ...]   (no file or "-" reads standard input)

Each file is one message. Exit 0: no hit. Exit 1: at least one hit. Exit 2: an
argument is not a readable regular file (other files are still scanned; 2 wins).

Evidence (anywhere in the message, exempts every hit in that message):
  - a fenced block (``` or ~~~) with non-blank content, an unterminated fence
    with content included;
  - "exit N", "exit code N" or "exit status N" (any integer);
  - "N passed", "N failed", "N failures", "N test(s) failed";
  - "Ran N test(s)", "N test(s) run", "N test(s) ran".
  Evidence is searched in the raw text, so it counts inside code, quotes and
  ">" lines.

Mentions are skipped: fenced blocks, inline code spans (which may cross the lines
of one paragraph, but never a list item or table row), double-quoted spans on one line (straight or curly), and lines
that start with ">". Each skipped character is replaced by a placeholder that is
neither a space nor a word character, so no phrase joins across a mention and no
mention reads as a sentence start. Newlines are kept, so line numbers stay those
of the input.

Hits: the first three entries of the shared banned list (context_measure), and
"Done" or "Works" when the word stands alone as a sentence. Line numbers are
reported as "<name>:<line>: ...".
"""

from __future__ import annotations

import os
import re
import sys

_TOOLS = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
sys.path.insert(0, os.path.join(_TOOLS, "context_measure"))
import context_measure  # noqa: E402

SHARED_PHRASES = tuple(context_measure.BANNED_PHRASES[:3])
PHRASE_PATTERNS = tuple(
    (
        phrase,
        re.compile(
            context_measure.phrase_pattern(phrase).pattern.replace(
                re.escape(" "), r"\s+"
            ),
            re.IGNORECASE | re.ASCII,
        ),
    )
    for phrase in SHARED_PHRASES
)

MASK = "\x01"
WORD_RE = re.compile(
    r"(?<![A-Za-z0-9])(?:\*\*|_)?(done|works)(?:\*\*|_)?"
    r"(?:([.!])(?:\*\*|_)?(?=\s|$)|(?:\*\*|_)?[ \t]*$)",
    re.IGNORECASE,
)
LIST_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
HEADING_RE = re.compile(r"^\s{0,3}#{1,6}(?:\s|$)")
SETEXT_RE = re.compile(r"^\s{0,3}(?:=+|-+)\s*$")
BREAK_RE = re.compile(r"^\s{0,3}(?:(?:-\s*){3,}|(?:\*\s*){3,}|(?:_\s*){3,})$")
TABLE_DELIM_RE = re.compile(r"^\s*\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)*\|?\s*$")
FENCE_OPEN_RE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
INLINE_CODE_RE = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)", re.DOTALL)
QUOTE_RE = re.compile("\"[^\"]*\"|\u201c[^\u201d]*\u201d")
SENTENCE_END_RE = re.compile(r"[.!?:]$")
SPACE_AFTER_END_RE = re.compile(r"[.!?](?:\*\*|_)?\s+$")
EVIDENCE_RE = re.compile(
    r"\bexit(?:[ \t]+(?:code|status))?[ \t]+-?\d+\b"
    r"|\b\d+[ \t]+passed\b"
    r"|\b\d+[ \t]+failed\b"
    r"|\b\d+[ \t]+failures\b"
    r"|\b\d+[ \t]+tests?[ \t]+failed\b"
    r"|\bran[ \t]+\d+[ \t]+tests?\b"
    r"|\b\d+[ \t]+tests?[ \t]+(?:run|ran)\b",
    re.IGNORECASE,
)


def _fence_marker(line):
    """Return the opening fence marker of line, or None if it opens no fence."""
    match = FENCE_OPEN_RE.match(line)
    if match is None:
        return None
    marker, info = match.group(1), match.group(2)
    if marker[0] == "`" and "`" in info:
        return None
    return marker


def _closes_fence(line, marker):
    stripped = line.strip()
    return bool(stripped) and set(stripped) == {marker[0]} and len(stripped) >= len(marker)


def _fence_blocks(lines):
    """Return (first, last, has_content) per fenced block; last is the closing
    line, or the final line when the fence is unterminated."""
    blocks = []
    index = 0
    while index < len(lines):
        marker = _fence_marker(lines[index])
        if marker is None:
            index += 1
            continue
        close = index + 1
        while close < len(lines) and not _closes_fence(lines[close], marker):
            close += 1
        content = lines[index + 1 : close]
        has_content = any(line.strip() for line in content)
        blocks.append((index, min(close, len(lines) - 1), has_content))
        index = close + 1
    return blocks


def _fenced_flags(lines, blocks):
    flags = [False] * len(lines)
    for first, last, _ in blocks:
        for index in range(first, last + 1):
            flags[index] = True
    return flags


def _blank(text):
    return MASK * len(text)


def _blank_keep_newlines(text):
    return re.sub(r"[^\n]", MASK, text)


def _table_flags(lines, fenced):
    """Return flags for table lines: the header row, the delimiter row and the
    rows after it."""
    flags = [False] * len(lines)
    for index in range(1, len(lines)):
        if fenced[index] or "|" not in lines[index] or TABLE_DELIM_RE.match(lines[index]) is None:
            continue
        flags[index - 1] = True
        flags[index] = True
        row = index + 1
        while row < len(lines) and lines[row].strip() and "|" in lines[row] and not fenced[row]:
            flags[row] = True
            row += 1
    return flags


def _runs(lines, fenced, table):
    """Return lists of line indexes that form one paragraph each. A run ends at
    a blank line, a fence, a ">" line or a heading; a heading is a run of its own.
    A list item or table row starts a run of its own."""
    runs = []
    run = []
    for index, line in enumerate(lines):
        is_heading = not fenced[index] and HEADING_RE.match(line) is not None
        if fenced[index] or not line.strip() or line.lstrip().startswith(">") or is_heading:
            if run:
                runs.append(run)
            run = []
            if is_heading:
                runs.append([index])
            continue
        if table[index] or LIST_RE.match(line):
            if run:
                runs.append(run)
            run = []
        run.append(index)
    if run:
        runs.append(run)
    return runs


def _masked_lines(lines, fenced, table):
    """Blank fenced lines and ">" lines, then inline code spans (across the lines
    of one paragraph, list item or table row), then one-line double-quoted spans."""
    masked = [
        _blank(line) if fenced[index] or line.lstrip().startswith(">") else line
        for index, line in enumerate(lines)
    ]
    for run in _runs(lines, fenced, table):
        text = "\n".join(masked[index] for index in run)
        text = INLINE_CODE_RE.sub(lambda match: _blank_keep_newlines(match.group(0)), text)
        for index, part in zip(run, text.split("\n")):
            masked[index] = part
    return [QUOTE_RE.sub(lambda match: _blank(match.group(0)), line) for line in masked]


def _skipped_flags(lines, fenced, table):
    """Return flags for lines that never start a Done or Works sentence: fenced
    lines, setext heading text (a plain paragraph line only, not a list item or
    table row), and table rows."""
    flags = [fenced[index] or table[index] for index in range(len(lines))]
    for index in range(len(lines) - 1):
        plain = lines[index].strip() and not LIST_RE.match(lines[index]) and not table[index]
        if plain and not fenced[index + 1] and SETEXT_RE.match(lines[index + 1]):
            flags[index] = True
    return flags


def _has_evidence(text, blocks):
    if any(has_content for _, _, has_content in blocks):
        return True
    return EVIDENCE_RE.search(text) is not None


def _phrase_hits(masked_text):
    """Return (offset, phrase) for each shared phrase found in the masked text."""
    return [
        (match.start(), phrase)
        for phrase, pattern in PHRASE_PATTERNS
        for match in pattern.finditer(masked_text)
    ]


def _block_start(raw_lines, fenced, index):
    """True when line index begins a new block: first line, after a blank line,
    after a fence, after a heading, after a setext underline or thematic break,
    or after a line ending in . ! ? :"""
    if index == 0:
        return True
    previous = raw_lines[index - 1]
    if fenced[index - 1] or not previous.strip() or HEADING_RE.match(previous):
        return True
    if SETEXT_RE.match(previous) or BREAK_RE.match(previous):
        return True
    return SENTENCE_END_RE.search(previous.rstrip()) is not None


def _is_sentence_start(masked, offset, raw_lines, fenced, index):
    prefix = masked[:offset]
    marker = LIST_RE.match(masked)
    if marker is not None and offset == marker.end():
        return True
    if not prefix.strip():
        return _block_start(raw_lines, fenced, index)
    return SPACE_AFTER_END_RE.search(prefix) is not None


def _word_hits(raw_lines, masked_lines, fenced, skipped, line_starts):
    """Return (offset, word) for bare Done or Works sentences."""
    hits = []
    for index, masked in enumerate(masked_lines):
        raw = raw_lines[index]
        if skipped[index] or HEADING_RE.match(raw) or raw.lstrip().startswith("|"):
            continue
        for match in WORD_RE.finditer(masked):
            if match.group(1) == "DONE":
                continue
            if _is_sentence_start(masked, match.start(), raw_lines, fenced, index):
                hits.append((line_starts[index] + match.start(), match.group(1).capitalize()))
    return hits


def _line_starts(lines):
    starts = []
    position = 0
    for line in lines:
        starts.append(position)
        position += len(line) + 1
    return starts


def scan(text):
    """Return (line, phrase) for each hit without evidence, in text order."""
    lines = text.split("\n")
    blocks = _fence_blocks(lines)
    fenced = _fenced_flags(lines, blocks)
    if _has_evidence(text, blocks):
        return []
    table = _table_flags(lines, fenced)
    masked_lines = _masked_lines(lines, fenced, table)
    masked_text = "\n".join(masked_lines)
    skipped = _skipped_flags(lines, fenced, table)
    hits = _phrase_hits(masked_text) + _word_hits(
        lines, masked_lines, fenced, skipped, _line_starts(lines)
    )
    hits.sort(key=lambda hit: hit[0])
    return [(masked_text.count("\n", 0, offset) + 1, phrase) for offset, phrase in hits]


def _decode(data):
    text = data.decode("utf-8-sig", errors="replace")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _emit(line):
    sys.stdout.buffer.write((line + "\n").encode("utf-8", "backslashreplace"))


def _read_file(name):
    """Return the decoded text of a regular file, or None after reporting it."""
    if not os.path.isfile(name):
        print(f"{name}: not a readable regular file", file=sys.stderr)
        return None
    try:
        with open(name, "rb") as handle:
            return _decode(handle.read())
    except OSError as error:
        print(f"{name}: {error.strerror}", file=sys.stderr)
        return None


def main(argv):
    """Scan each message named in argv (or stdin) and report hits."""
    names = argv or ["-"]
    any_hit = False
    any_bad = False
    for name in names:
        if name == "-":
            text = _decode(sys.stdin.buffer.read())
            label = "<stdin>"
        else:
            text = _read_file(name)
            label = name
            if text is None:
                any_bad = True
                continue
        for line, phrase in scan(text):
            any_hit = True
            _emit(f'{label}:{line}: "{phrase}" has no evidence in this message')
    sys.stdout.flush()
    if any_bad:
        return 2
    return 1 if any_hit else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
