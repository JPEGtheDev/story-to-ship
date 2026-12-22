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
FENCE_CLOSE_RE = re.compile(r"^ *(`{3,}|~{3,})[ \t]*$")
ENTRY_RE = re.compile(r"^[ #]*(?:Todo|Task) +[0-9]+(?![A-Za-z0-9])")
HEADING_RE = re.compile(r"^ *(#{1,6})(?:[ \t]|$)")
THREE_ROLE_RE = re.compile(r"^\s*loop:\s*three-role\b")
FILES_RE = re.compile(r"^Files:(.*)$")
FILES_ITEM_RE = re.compile(r"^\s+-\s+(.*)$")
TEST_LABEL_RE = re.compile(r"^\*{0,2}Test\*{0,2}:")
ALLOWED_BODY_RE = re.compile(r"^\s*(?:loop:|Depends on:|lane:)")
STEP_RE = re.compile(
    r"^\s*(?:(?:[-*]|[0-9]+[.)]|\[ \])\s+)*\**\s*(?:Step\s+[0-9]+\**\s*[:.]?\s*)?\**"
    r"\s*(RED|GREEN|REFACTOR|COMMIT)(?![A-Za-z])"
)
EXPECTED_STEPS = (
    ("RED", "RED"),
    ("RED", "RED confirm"),
    ("GREEN", "GREEN"),
    ("GREEN", "GREEN full suite"),
    ("REFACTOR", "REFACTOR"),
    ("COMMIT", "COMMIT"),
)
SECTION_WORD_RE = re.compile(r"failure mode", re.IGNORECASE)
ITEM_ANY_RE = re.compile(r"^\s*(?:[-*]|[0-9]+[.)])\s+(.*)$")
ITEM_RE = re.compile(r"^[ \t]*(?:[-*]|[0-9]+[.)])[ \t]+(.*)$")
TABLE_SEP_RE = re.compile(r"^\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)*\|?\s*$")
UNCLEAR_PHRASE_RE = re.compile(
    r"requirements are clear|nothing is unclear|discovery is not needed"
    r"|clarification is not needed",
    re.IGNORECASE,
)
UNCLEAR_BLOCK_RE = re.compile(r"\b(?:until|before|once|if|not)\b", re.IGNORECASE)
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
    level: int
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


def visible_lines(text):
    """Return the (number, text) pairs outside fences; fence lines are dropped."""
    result = []
    fence_char = None
    fence_len = 0
    for number, line in split_lines(text):
        opening = FENCE_RE.match(line)
        if fence_char is None:
            if opening:
                fence_char = opening.group(1)[0]
                fence_len = len(opening.group(1))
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


def indent_of(text):
    return len(text) - len(text.lstrip())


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
    marker = next((number for number, text in lines if "[UNCLEAR" in strip_code(text)), None)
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
        entries.append(Entry(number, text, level, body))
    return entries


def files_block(body):
    """Return (line numbers owned by Files, Files item texts) for an entry body."""
    owned = set()
    items = []
    active = False
    for number, text in body:
        match = FILES_RE.match(text)
        if match:
            owned.add(number)
            active = True
            if match.group(1).strip():
                items.append(match.group(1).strip())
            continue
        item = FILES_ITEM_RE.match(text)
        if active and item:
            owned.add(number)
            items.append(item.group(1).strip())
            continue
        if active and text[:1] in (" ", "\t") and text.strip():
            owned.add(number)
            continue
        if text.strip():
            active = False
    return owned, items


def step_kinds(body):
    kinds = []
    for _, text in body:
        match = STEP_RE.match(text)
        if match:
            kinds.append(match.group(1))
    return kinds


def common_length(expected, kinds):
    """Length of the longest common subsequence of two step-kind lists."""
    row = [0] * (len(kinds) + 1)
    for want in expected:
        previous = 0
        for column, kind in enumerate(kinds, 1):
            kept = row[column]
            row[column] = previous + 1 if kind == want else max(row[column], row[column - 1])
            previous = kept
    return row[-1]


def first_missing_step(kinds):
    """Name the first missing step; None when the six steps match as a subsequence."""
    expected = [kind for kind, _ in EXPECTED_STEPS]
    best = common_length(expected, kinds)
    if best == len(expected):
        return None
    for index, (kind, name) in enumerate(EXPECTED_STEPS):
        rest = expected[:index] + expected[index + 1:]
        if common_length(rest, kinds) == best:
            if expected.count(kind) == 2 and common_length([k for k in expected if k != kind], kinds) < best:
                return [second for first, second in EXPECTED_STEPS if first == kind][1]
            return name
    return None


def check_tdd(entries):
    found = []
    for entry in entries:
        if any(THREE_ROLE_RE.match(text) for _, text in entry.body):
            continue
        _, items = files_block(entry.body)
        kinds = step_kinds(entry.body)
        if not (any(TEST_LABEL_RE.match(item) for item in items) or kinds):
            continue
        missing = first_missing_step(kinds)
        if missing:
            found.append(
                Finding(
                    entry.number,
                    "tdd-order",
                    "test-driven development (TDD) steps missing or out of order at %s" % missing,
                )
            )
    return found


def check_description(entries):
    found = []
    for entry in entries:
        rest = entry.text[ENTRY_RE.match(entry.text).end():]
        if any(ch.isalnum() for ch in rest):
            continue
        owned, _ = files_block(entry.body)
        concrete = any(
            text.strip()
            and number not in owned
            and not ALLOWED_BODY_RE.match(text)
            for number, text in entry.body
        )
        if not concrete:
            found.append(Finding(entry.number, "description", "entry has no title or concrete description"))
    return found


def section_kind(text):
    """Return (kind, heading level) for a failure-modes section line, else None."""
    level = heading_level(text)
    if level:
        return ("heading", level) if SECTION_WORD_RE.search(text) else None
    if not SECTION_WORD_RE.search(text) or not text.rstrip(" *_").endswith(":"):
        return None
    if ITEM_ANY_RE.match(text):
        return ("list", 0)
    return ("plain", 0)


def section_members(lines, pos, kind):
    name, level = kind
    members = []
    for number, text in lines[pos + 1:]:
        if ENTRY_RE.match(text):
            break
        head = heading_level(text)
        if head and (name != "heading" or head <= level):
            break
        if name == "list" and text[:1] not in ("", " ", "\t"):
            break
        members.append((number, text))
    return members


def has_signal_response(text):
    return bool(re.search(r"\bsignal\b", text, re.IGNORECASE)
                and re.search(r"\bresponse\b", text, re.IGNORECASE))


def split_row(text):
    """Split a table row into cells; an escaped pipe stays inside its cell."""
    body = text.strip()
    if body.startswith("|"):
        body = body[1:]
    if body.endswith("|") and not body.endswith("\\|"):
        body = body[:-1]
    return [cell.strip() for cell in re.split(r"(?<!\\)\|", body)]


def header_columns(text):
    """Return (signal index, response index) when a table header names both, else None."""
    if "|" not in text:
        return None
    names = [re.sub(r"[*_`]", "", cell).strip().lower() for cell in split_row(text)]
    if "signal" in names and "response" in names:
        return (names.index("signal"), names.index("response"))
    return None


def is_separator(text):
    return "|" in text and TABLE_SEP_RE.match(text.strip()) is not None


def table_scan(members):
    """Return (line numbers that belong to a table, (line, complete) per data row)."""
    numbers = set()
    items = []
    rows = members
    pos = 0
    while pos < len(rows):
        columns = header_columns(rows[pos][1])
        if columns and pos + 1 < len(rows) and is_separator(rows[pos + 1][1]):
            numbers.add(rows[pos][0])
            numbers.add(rows[pos + 1][0])
            pos += 2
            while pos < len(rows) and rows[pos][1].strip() and "|" in rows[pos][1]:
                number, text = rows[pos]
                cells = split_row(text)
                signal = cells[columns[0]] if columns[0] < len(cells) else ""
                response = cells[columns[1]] if columns[1] < len(cells) else ""
                items.append((number, bool(signal and response)))
                numbers.add(number)
                pos += 1
            continue
        pos += 1
    return numbers, items


def list_base(members):
    """Return the least indentation of a list item under a list-item section line."""
    indents = [indent_of(text) for _, text in members if ITEM_RE.match(text)]
    return min(indents) if indents else 0


def section_items(members, name):
    table_numbers, table_rows = table_scan(members)
    base = list_base(members) if name == "list" else 0
    starts = []
    current = None
    for number, text in members:
        if not text.strip():
            continue
        if number in table_numbers:
            current = None
            continue
        indent = indent_of(text)
        match = ITEM_RE.match(text)
        if match and indent == base:
            current = [number, match.group(1)]
            starts.append(current)
        elif current is not None and indent > base:
            current[1] += " " + text.strip()
        else:
            current = None
    items = [(number, has_signal_response(text)) for number, text in starts]
    return items + table_rows


def section_findings(line_number, items):
    found = []
    if len(items) < 3:
        message = "failure-modes section needs at least 3 items"
        found.append(Finding(line_number, "failure-modes", message))
    for number, complete in items:
        if not complete:
            message = "failure-mode item needs a Signal and a Response"
            found.append(Finding(number, "failure-modes", message))
    return found


def check_failure_modes(lines):
    sections = []
    for pos, (number, text) in enumerate(lines):
        kind = section_kind(text)
        if kind is None:
            continue
        members = section_members(lines, pos, kind)
        sections.append(section_findings(number, section_items(members, kind[0])))
    if not sections:
        return [Finding(0, "failure-modes", "no failure-modes section")]
    if any(not found for found in sections):
        return []
    return sections[0]


def report(text):
    lines = visible_lines(text)
    entries = find_entries(lines)
    found = []
    found += check_placeholder(lines)
    found += check_defer(lines)
    found += check_tdd(entries)
    found += check_failure_modes(lines)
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
