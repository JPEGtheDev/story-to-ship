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
CODE_SPAN_RE = re.compile(r"`[^`]*`")
FENCE_RE = re.compile(r"^ *(`{3,}|~{3,})")
FENCE_CLOSE_RE = re.compile(r"^ *(`{3,}|~{3,}) *$")
ENTRY_RE = re.compile(r"^[ #]*(?:Todo|Task) +[0-9]+(?![A-Za-z0-9])")
HEADING_RE = re.compile(r"^ *(#{1,6})(?:[ \t]|$)")
THREE_ROLE_RE = re.compile(r"^\s*loop:\s*three-role\b")
FILES_RE = re.compile(r"^Files:(.*)$")
FILES_ITEM_RE = re.compile(r"^\s+-\s+(.*)$")
ALLOWED_BODY_RE = re.compile(r"^\s*(?:loop:|Depends on:|lane:)")
STEP_RE = re.compile(
    r"^\s*(?:(?:[-*]|[0-9]+[.)]|\[ \])\s+)*\**\s*(?:Step\s+[0-9]+[:.]?\s*)?\**"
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
ITEM_COLUMN0_RE = re.compile(r"^(?:[-*]|[0-9]+[.)])\s+(.*)$")
TABLE_SEP_RE = re.compile(r"^\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)*\|?\s*$")
UNCLEAR_PHRASE_RE = re.compile(
    r"requirements are clear|nothing is unclear|discovery is not needed"
    r"|clarification is not needed",
    re.IGNORECASE,
)
UNCLEAR_BLOCK_RE = re.compile(r"\b(?:until|before|once|if|not)\b", re.IGNORECASE)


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
    """Return (number, text) pairs with the trailing CR removed."""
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
    return CODE_SPAN_RE.sub(" ", text)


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


def unclear_phrase_counts(plain):
    """True when a clear-requirements phrase on the line is not quoted or negated."""
    for match in UNCLEAR_PHRASE_RE.finditer(plain):
        before = plain[:match.start()]
        if before.count('"') % 2 == 1:
            continue
        cut = max(before.rfind("."), before.rfind("!"), before.rfind("?"))
        if UNCLEAR_BLOCK_RE.search(before[cut + 1:]):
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


def first_missing_step(kinds):
    for index, (kind, name) in enumerate(EXPECTED_STEPS):
        if index >= len(kinds) or kinds[index] != kind:
            return name
    return None


def check_tdd(entries):
    found = []
    for entry in entries:
        if any(THREE_ROLE_RE.match(text) for _, text in entry.body):
            continue
        _, items = files_block(entry.body)
        kinds = step_kinds(entry.body)
        if not (any(item.startswith("Test:") for item in items) or kinds):
            continue
        missing = first_missing_step(kinds)
        if missing:
            found.append(
                Finding(entry.number, "tdd-order", "TDD steps missing or out of order at %s" % missing)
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


def table_items(members):
    items = []
    columns = None
    for number, text in members:
        stripped = text.strip()
        if not stripped.startswith("|"):
            columns = None
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if columns is None:
            lowered = [cell.lower() for cell in cells]
            if "signal" in lowered and "response" in lowered:
                columns = (lowered.index("signal"), lowered.index("response"))
            continue
        if TABLE_SEP_RE.match(stripped):
            continue
        signal = cells[columns[0]] if columns[0] < len(cells) else ""
        response = cells[columns[1]] if columns[1] < len(cells) else ""
        items.append((number, bool(signal and response)))
    return items


def section_items(members, name):
    item_re = ITEM_ANY_RE if name == "list" else ITEM_COLUMN0_RE
    starts = []
    current = None
    for number, text in members:
        if not text.strip():
            continue
        if text.strip().startswith("|"):
            current = None
            continue
        match = item_re.match(text)
        if match:
            current = [number, match.group(1)]
            starts.append(current)
        elif current is not None and text[:1].isspace():
            current[1] += " " + text.strip()
        else:
            current = None
    items = [(number, has_signal_response(text)) for number, text in starts]
    return items + table_items(members)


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
