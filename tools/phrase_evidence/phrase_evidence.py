#!/usr/bin/env python3
"""Report confidence phrases and bare "Done"/"Works" sentences that lack evidence.

Usage: phrase_evidence.py [FILE ...]   (no file or "-" reads standard input)

Each file is one message. Exit 0: no hit. Exit 1: at least one hit. Exit 2: an
argument is not a readable regular file (other files are still scanned; 2 wins).

Evidence (anywhere in the message, exempts every hit in that message):
  - a fenced block (``` or ~~~) with non-blank content, an unterminated fence
    with content included;
  - "exit N", "exit code N", "exit status N", "exited N", "exited with code N"
    or "exited with status N" (any integer; a colon may follow "code" or
    "status", as in "Exit code: 0");
  - "N passed", "N failed", "N failures", "N test(s) passed", "N test(s) failed";
  - "Ran N test(s)", "N test(s) run", "N test(s) ran".
  A result may wrap over one line break (a blank line ends it).
  Evidence is searched in the raw text, so it counts inside code, quotes and
  ">" lines.

Mentions are skipped: fenced blocks, inline code spans (which may cross the lines
of one paragraph, but never a list item or table row), double-quoted spans on one line (straight or curly), and lines
that start with ">". Each skipped character is replaced by a placeholder that is
neither a space nor a word character, so no phrase joins across a mention and no
mention reads as a sentence start. Newlines are kept, so line numbers stay those
of the input.

Hits: the first three entries of the shared banned list (context_measure), and
"Done" or "Works" when the word stands alone as a sentence. A bare "Done" or
"Works" with no . or ! after it counts only when nothing continues its paragraph
(the next line is not a continuation). Line numbers are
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
# Between the words of a phrase: spaces or tabs, or one newline with spaces and
# tabs around it. A blank line ends the paragraph, so it never joins two words.
BETWEEN_WORDS = r"(?:[ \t]+|[ \t]*\n[ \t]*)"
PHRASE_PATTERNS = tuple(
    (
        phrase,
        re.compile(
            context_measure.phrase_pattern(phrase).pattern.replace(
                re.escape(" "), BETWEEN_WORDS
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
DELIM_CELL_RE = re.compile(r":?-+:?")
FENCE_OPEN_RE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
INLINE_CODE_RE = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)", re.DOTALL)
QUOTE_RE = re.compile("\"[^\"]*\"|\u201c[^\u201d]*\u201d")
SENTENCE_END_RE = re.compile(r"[.!?:]$")
# A result may wrap over one line break: every gap between its words, and the
# gap after "code:" or "status:", joins the way a phrase does.
EVIDENCE_GAP = BETWEEN_WORDS
EVIDENCE_COLON = r":[ \t]*(?:\n[ \t]*)?"
EVIDENCE_RE = re.compile(
    rf"\bexit(?:ed)?(?:{EVIDENCE_GAP}(?:with{EVIDENCE_GAP})?(?:code|status)"
    rf"(?:{EVIDENCE_COLON}|{EVIDENCE_GAP})|{EVIDENCE_GAP})-?\d+\b"
    rf"|\b\d+{EVIDENCE_GAP}passed\b"
    rf"|\b\d+{EVIDENCE_GAP}failed\b"
    rf"|\b\d+{EVIDENCE_GAP}failures\b"
    rf"|\b\d+{EVIDENCE_GAP}tests?{EVIDENCE_GAP}passed\b"
    rf"|\b\d+{EVIDENCE_GAP}tests?{EVIDENCE_GAP}failed\b"
    rf"|\bran{EVIDENCE_GAP}\d+{EVIDENCE_GAP}tests?\b"
    rf"|\b\d+{EVIDENCE_GAP}tests?{EVIDENCE_GAP}(?:run|ran)\b",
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


def _is_table_delimiter(line):
    """True when every non-empty cell of a pipe-separated line is a dash run with
    optional colons. Splitting on pipes keeps the check linear in the line length."""
    cells = [cell.strip() for cell in line.split("|")]
    filled = [cell for cell in cells if cell]
    return bool(filled) and all(DELIM_CELL_RE.fullmatch(cell) for cell in filled)


def _table_flags(lines, fenced):
    """Return flags for table lines: the header row, the delimiter row and the
    rows after it."""
    flags = [False] * len(lines)
    for index in range(1, len(lines)):
        if fenced[index] or "|" not in lines[index] or not _is_table_delimiter(lines[index]):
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


def _ends_with_sentence_end(prefix):
    """True when prefix ends with . ! or ? (optionally closed by ** or _) followed
    by at least one whitespace character. Looks only at the end of prefix."""
    body = prefix.rstrip()
    if len(body) == len(prefix):
        return False
    if body.endswith("**"):
        body = body[:-2]
    elif body.endswith("_"):
        body = body[:-1]
    return body.endswith((".", "!", "?"))


def _is_sentence_start(masked, offset, raw_lines, fenced, index):
    prefix = masked[:offset]
    marker = LIST_RE.match(masked)
    if marker is not None and offset == marker.end():
        return True
    if not prefix.strip():
        return _block_start(raw_lines, fenced, index)
    return _ends_with_sentence_end(prefix)


def _ends_paragraph_line(raw_lines, fenced, table, index):
    """True when nothing continues the sentence after line index: the line is the
    last line, ends in two or more spaces, or the next line is blank, a list item,
    a heading, a fence, a ">" line, a table row, a setext underline or a thematic
    break."""
    if index == len(raw_lines) - 1 or raw_lines[index].endswith("  "):
        return True
    following = raw_lines[index + 1]
    return (
        not following.strip()
        or fenced[index + 1]
        or table[index + 1]
        or LIST_RE.match(following) is not None
        or HEADING_RE.match(following) is not None
        or following.lstrip().startswith(">")
        or SETEXT_RE.match(following) is not None
        or BREAK_RE.match(following) is not None
    )


def _word_hits(raw_lines, masked_lines, fenced, table, skipped, line_starts):
    """Return (offset, word) for bare Done or Works sentences."""
    hits = []
    for index, masked in enumerate(masked_lines):
        raw = raw_lines[index]
        if skipped[index] or HEADING_RE.match(raw) or raw.lstrip().startswith("|"):
            continue
        for match in WORD_RE.finditer(masked):
            if match.group(1) == "DONE":
                continue
            if match.group(2) is None and not _ends_paragraph_line(raw_lines, fenced, table, index):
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
        lines, masked_lines, fenced, table, skipped, _line_starts(lines)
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
