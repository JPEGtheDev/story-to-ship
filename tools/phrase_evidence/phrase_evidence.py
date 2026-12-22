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

Mentions are skipped: fenced blocks, inline code spans, double-quoted spans on
one line (straight or curly), and lines that start with ">". They are blanked in
one masking step, so line numbers stay those of the input.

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

WORD_RE = re.compile(
    r"(?<![A-Za-z0-9])(?:\*\*|_)?(done|works)(?:\*\*|_)?"
    r"(?:([.!])(?:\*\*|_)?(?=\s|$)|(?:\*\*|_)?$)",
    re.IGNORECASE,
)
LIST_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
HEADING_RE = re.compile(r"^\s{0,3}#{1,6}(?:\s|$)")
FENCE_OPEN_RE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
INLINE_CODE_RE = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)")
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
    return " " * len(text)


def _mask_line(line):
    """Blank inline code, one-line double-quoted spans and ">" lines."""
    if line.lstrip().startswith(">"):
        return _blank(line)
    line = INLINE_CODE_RE.sub(lambda match: _blank(match.group(0)), line)
    return QUOTE_RE.sub(lambda match: _blank(match.group(0)), line)


def _masked_lines(lines, fenced):
    return [
        _blank(line) if fenced[index] else _mask_line(line)
        for index, line in enumerate(lines)
    ]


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
    after a fence, after a heading, or after a line ending in . ! ? :"""
    if index == 0:
        return True
    previous = raw_lines[index - 1]
    if fenced[index - 1] or not previous.strip() or HEADING_RE.match(previous):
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


def _word_hits(raw_lines, masked_lines, fenced, line_starts):
    """Return (offset, word) for bare Done or Works sentences."""
    hits = []
    for index, masked in enumerate(masked_lines):
        raw = raw_lines[index]
        if fenced[index] or HEADING_RE.match(raw) or raw.lstrip().startswith("|"):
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
    masked_lines = _masked_lines(lines, fenced)
    masked_text = "\n".join(masked_lines)
    hits = _phrase_hits(masked_text) + _word_hits(
        lines, masked_lines, fenced, _line_starts(lines)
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
