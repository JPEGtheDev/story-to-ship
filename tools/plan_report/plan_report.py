#!/usr/bin/env python3
"""Reports on a plan file. It reports and does not block."""

import os
import re
import sys
import typing

USAGE = (
    "usage: plan_report.py [--] PLANFILE\n"
    "Reports on a plan file. It reports and does not block.\n"
    "Prints one line per finding, then the finding count. Exit 0 when the file was read.\n"
)

PLACEHOLDER_PHRASES = ("add appropriate error handling", "write tests for the above")
VAGUE_RE = re.compile(
    r"\b(?:later|eventually|when needed|if needed|as needed|when necessary"
    r"|if necessary|when required|if required)\b",
    re.IGNORECASE,
)
DEFER_RE = re.compile(r"\bDEFER\b")
DEFER_NEXT_RE = re.compile(r"[ *]*(?:--|-|,|:|\(|revisit\b|until\b)")
CONCRETE_RE = re.compile(r"[0-9]|\b(?:when|once|if|after|until|above)\b\s+\S", re.IGNORECASE)
# A code span opens with a run of backticks and closes with a run of the same length.
CODE_SPAN_RE = re.compile(r"(`+)(?!`).*?(?<!`)\1(?!`)")
CODE_SPAN_WORD = " code "
FENCE_RE = re.compile(r"^ *(`{3,}|~{3,})")
# A fence opened after list markers, such as "- ```sh" or "1. ~~~".
LIST_FENCE_RE = re.compile(r"^[ \t]*(?:(?:[-*+]|[0-9]+[.)])[ \t]+)+(`{3,}|~{3,})")
FENCE_CLOSE_RE = re.compile(r"^ *(`{3,}|~{3,})[ \t]*$")
# A header is a column-0 "Todo N" or "Task N", optionally after "#"s and spaces (as plan-check.sh reads it).
ENTRY_RE = re.compile(r"^(?:#+ +)?(?:Todo|Task) +[0-9]+(?![A-Za-z0-9])")
HEADING_RE = re.compile(r"^ *(#{1,6})(?:[ \t]|$)")
FILES_RE = re.compile(r"^Files:(.*)$")
FILES_ITEM_RE = re.compile(r"^\s+-\s+(.*)$")
ALLOWED_BODY_RE = re.compile(r"^\s*(?:loop:|Depends on:|lane:)")
UNCLEAR_PHRASE_RE = re.compile(
    r"requirements are clear|nothing is unclear|discovery is not needed"
    r"|clarification is not needed",
    re.IGNORECASE,
)
UNCLEAR_BLOCK_RE = re.compile(r"\b(?:until|before|once|if|not)\b", re.IGNORECASE)
# "No [UNCLEAR", "zero open [UNCLEAR" and similar name the marker without leaving one open.
MARKER_MENTION_RE = re.compile(r"\b(?:no|zero)\s+(?:(?:open|remaining|more)\s+)*\[UNCLEAR", re.IGNORECASE)
SENTENCE_END_RE = re.compile(r"[.!?](?=\s|$)")
SENTENCE_ABBREVIATIONS = ("e.g.", "i.e.")
QUOTE_CHARS = '"\u201c\u201d'


class Finding(typing.NamedTuple):
    line: int
    rule: str
    message: str


class PlanError(Exception):
    """A plan file that cannot be read as UTF-8 text."""


class Entry(typing.NamedTuple):
    number: int
    text: str
    body: list


def split_lines(text):
    """Return (number, text) pairs with the trailing carriage return (CR) removed."""
    raw = text.split("\n")
    if raw and raw[-1] == "":
        raw.pop()
    return [
        (number, line[:-1] if line.endswith("\r") else line)
        for number, line in enumerate(raw, 1)
    ]


def opening_fence(text):
    """Return the fence run that opens a fence on this line, or None."""
    match = FENCE_RE.match(text)
    if match:
        return match.group(1)
    match = LIST_FENCE_RE.match(text)
    if not match:
        return None
    run = match.group(1)
    # A backtick fence's info string cannot contain a backtick, so "- ```run.sh``` x" is inline code.
    if run[0] == "`" and "`" in text[match.end():]:
        return None
    return run


def visible_lines(text):
    """Return the (number, text) pairs outside fences; fence lines are dropped."""
    result = []
    fence_char = None
    fence_len = 0
    for number, line in split_lines(text):
        if fence_char is None:
            opening = opening_fence(line)
            if opening:
                fence_char = opening[0]
                fence_len = len(opening)
            else:
                result.append((number, line))
            continue
        closing = FENCE_CLOSE_RE.match(line)
        if closing and closing.group(1)[0] == fence_char and len(closing.group(1)) >= fence_len:
            fence_char = None
    return result


def strip_code(text):
    return CODE_SPAN_RE.sub(CODE_SPAN_WORD, text)


def heading_level(text):
    match = HEADING_RE.match(text)
    return len(match.group(1)) if match else 0


def hash_count(text):
    return len(re.match(r"[ #]*", text).group(0).replace(" ", ""))


def check_placeholder(lines):
    found = []
    for number, text in lines:
        plain = strip_code(text).lower()
        if any(phrase in plain for phrase in PLACEHOLDER_PHRASES):
            found.append(Finding(number, "placeholder", "placeholder wording; name the concrete step"))
    return found


def defer_is_vague(plain):
    """True when a DEFER record on the line has only a vague condition."""
    if not VAGUE_RE.search(plain):
        return False
    for match in DEFER_RE.finditer(plain):
        after = plain[match.end():]
        if not DEFER_NEXT_RE.match(after):
            continue
        tail = VAGUE_RE.sub(" ", after)
        if not CONCRETE_RE.search(tail):
            return True
    return False


def check_defer(lines):
    found = []
    for number, text in lines:
        if defer_is_vague(strip_code(text)):
            found.append(Finding(number, "defer", "vague DEFER condition; name a concrete trigger"))
    return found


def sentence_start(plain, pos):
    """Return the index where the sentence holding position pos starts."""
    start = 0
    for match in SENTENCE_END_RE.finditer(plain):
        end = match.start()
        if end >= pos:
            break
        if plain[max(0, end - 3):end + 1].lower() in SENTENCE_ABBREVIATIONS:
            continue
        start = end + 1
    return start


def unclear_phrase_counts(plain):
    """True when a clear-requirements phrase on the line is not quoted or negated."""
    for match in UNCLEAR_PHRASE_RE.finditer(plain):
        quotes = sum(plain[:match.start()].count(ch) for ch in QUOTE_CHARS)
        if quotes % 2 == 1:
            continue
        sentence = plain[sentence_start(plain, match.start()):match.start()]
        if UNCLEAR_BLOCK_RE.search(sentence):
            continue
        return True
    return False


def check_unclear(lines):
    marker = next(
        (number for number, text in lines if "[UNCLEAR" in MARKER_MENTION_RE.sub("", strip_code(text))),
        None,
    )
    if marker is None:
        return []
    found = []
    for number, text in lines:
        if unclear_phrase_counts(strip_code(text)):
            message = "clear-requirements claim while the [UNCLEAR marker on line %d is open" % marker
            found.append(Finding(number, "unclear", message))
    return found


def find_entries(lines):
    entries = []
    for pos, (number, text) in enumerate(lines):
        if not ENTRY_RE.match(text):
            continue
        level = hash_count(text)
        body = []
        for later_number, later in lines[pos + 1:]:
            if ENTRY_RE.match(later):
                break
            head = heading_level(later)
            if head and (level == 0 or head <= level):
                break
            body.append((later_number, later))
        entries.append(Entry(number, text, body))
    return entries


def files_block(body):
    """Return the line numbers owned by the Files list in an entry body."""
    owned = set()
    active = False
    for number, text in body:
        if FILES_RE.match(text):
            owned.add(number)
            active = True
            continue
        if active and FILES_ITEM_RE.match(text):
            owned.add(number)
            continue
        if active and text[:1] in (" ", "\t") and text.strip():
            owned.add(number)
            continue
        if text.strip():
            active = False
    return owned


def check_description(entries):
    found = []
    for entry in entries:
        rest = entry.text[ENTRY_RE.match(entry.text).end():]
        if any(ch.isalnum() for ch in rest):
            continue
        owned = files_block(entry.body)
        concrete = any(
            text.strip()
            and number not in owned
            and not ALLOWED_BODY_RE.match(text)
            for number, text in entry.body
        )
        if not concrete:
            found.append(Finding(entry.number, "description", "entry has no title or concrete description"))
    return found


def report(text):
    lines = visible_lines(text)
    entries = find_entries(lines)
    found = []
    found += check_placeholder(lines)
    found += check_defer(lines)
    found += check_description(entries)
    found += check_unclear(lines)
    return sorted(found, key=lambda item: (item.line, item.rule))


def read_plan(path):
    if os.path.isdir(path):
        raise PlanError("the plan path is a directory")
    if not os.path.isfile(path):
        raise PlanError("no readable plan file at the given path")
    try:
        with open(path, "rb") as handle:
            data = handle.read()
    except OSError:
        raise PlanError("the plan file cannot be read")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise PlanError("the plan file is not UTF-8 text")


def main(argv):
    args = list(argv)
    if args and args[0] in ("-h", "--help"):
        sys.stdout.write(USAGE)
        return 0
    if args and args[0] == "--":
        args = args[1:]
    elif args and args[0].startswith("-") and args[0] != "-":
        sys.stderr.write(
            "plan_report: unknown option; pass a name that starts with a dash after --\n"
        )
        return 2
    if len(args) != 1:
        sys.stderr.write("usage: plan_report.py [--] PLANFILE\n")
        return 2
    try:
        text = read_plan(args[0])
    except PlanError as error:
        sys.stderr.write("plan_report: %s\n" % error)
        return 2
    found = report(text)
    for finding in found:
        print("line %d: %s: %s" % (finding.line, finding.rule, finding.message))
    print("%d finding(s)" % len(found))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
