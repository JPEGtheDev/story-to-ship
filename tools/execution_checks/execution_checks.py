"""Check text against the execution rules that a script can decide.

Usage: execution_checks.py [--multi-phase] [FILE]

With no FILE, or FILE "-", the text is read from standard input. Exit 0 when no
rule is broken. Exit 1 prints one "<source>:<line>: <check>: <message>" line per
finding on standard output. Exit 2 prints a message starting "execution_checks:"
on standard error for unusable input or a bad call.
"""

import os
import re
import stat
import string
import sys

MULTI_PHASE_FLAG = "--multi-phase"
STDIN_SOURCE = "<stdin>"
USAGE_PREFIX = "execution_checks:"
CHECK_COMMITMENT = "commitment-line"
CHECK_LIST = "list-numbering"
CHECK_MODE = "mode-line"
CHECK_FORBIDDEN = "forbidden-phrase"
EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_USAGE = 2

TAB_WIDTH = 4
INDENT_CODE_MIN = 4
MAX_ITEM_DIGITS = 9
FILLER = "\x01"

PHASES = ("Research", "Planning", "Implementation", "Verification", "Review")
PHASE_ALTERNATION = "|".join(PHASES)
MODE_LINE_RE = re.compile(
    "MODE: (?:%s)(?: / (?:%s))*" % (PHASE_ALTERNATION, PHASE_ALTERNATION)
)

FENCE_START_RE = re.compile(r"(`{3,}|~{3,})")
HEADING_RE = re.compile(r"[ \t]{0,3}#{1,6}(?:[ \t]|\Z)")
BULLET_RE = re.compile(r"[ \t]*[-+*](?=[ \t]|\Z)")
ITEM_RE = re.compile(
    r"([ \t]*)([0-9]{1,%d})([.)])(?:[ \t]+|\Z)" % MAX_ITEM_DIGITS
)

SKIPPED_KINDS = frozenset(["fence", "fenced", "code", "quote"])
FENCE_KINDS = frozenset(["fence", "fenced"])

DOUBLE_OPEN = frozenset(['"', "\u201c"])
DOUBLE_CLOSE = frozenset(['"', "\u201d"])
SINGLE_OPEN = frozenset(["'", "\u2018"])
SINGLE_CLOSE = frozenset(["'", "\u2019"])
SPAN_PREDECESSORS = frozenset(" \t\n([")
CLOSE_FOLLOWERS = frozenset(" \t\n") | frozenset(string.punctuation) | frozenset(
    "\u2018\u2019\u201c\u201d\u2013\u2014\u2026"
)

FORBIDDEN_SEPARATOR = r"(?:[ \t]+|[ \t]*\n[ \t]*)"
TRIGGER_RE = re.compile(
    "COMMITMENT" + FORBIDDEN_SEPARATOR + "NOT" + FORBIDDEN_SEPARATOR + "MET"
)
PARAGRAPH_RE = re.compile(
    r"COMMITMENT NOT MET: I committed to (.*?)\. I could not complete it because "
    r"(.*?)\. Next step: (.*)\Z"
)
BLANK_LINE_RE = re.compile(r"\n[ \t]*\n")
ITEM_START_RE = re.compile(
    r"\n[ \t]*(?:[-*+]|[0-9]{1,%d}[.)])(?=[ \t\n]|\Z)" % MAX_ITEM_DIGITS
)
PLACEHOLDER_RE = re.compile(r"\[[^\]]*\]")
TRAILING_PUNCTUATION = ".,;:!?"
EMPHASIS_RUN_RE = re.compile(r"[*_]+")

FORBIDDEN_PHRASES = [
    (
        "To be fair",
        re.compile(
            r"\bTo" + FORBIDDEN_SEPARATOR + r"be" + FORBIDDEN_SEPARATOR + r"fair\b",
            re.IGNORECASE,
        ),
    ),
    (
        "There was some ambiguity",
        re.compile(
            r"\bThere" + FORBIDDEN_SEPARATOR + r"was" + FORBIDDEN_SEPARATOR
            + r"some" + FORBIDDEN_SEPARATOR + r"ambiguity\b",
            re.IGNORECASE,
        ),
    ),
    ("Technically", re.compile(r"\bTechnically\b", re.IGNORECASE)),
]


class UsageError(Exception):
    """A call or input the tool cannot use; reported with exit status 2."""


def _write(stream, text):
    stream.buffer.write(text.encode("utf-8", "backslashreplace"))
    stream.flush()


def _indent_width(line):
    lead = line[: len(line) - len(line.lstrip(" \t"))]
    return len(lead.expandtabs(TAB_WIDTH))


def _fence_open(line, indent, in_list, base):
    """Return (marker, run length, base column) when the line opens a fence, else None."""
    if indent >= INDENT_CODE_MIN and not in_list:
        return None
    stripped = line.lstrip(" \t")
    match = FENCE_START_RE.match(stripped)
    if match is None:
        return None
    run = match.group(1)
    if run[0] == "`" and "`" in stripped[len(run):]:
        return None
    return run[0], len(run), base


def _column_base(columns, indent):
    """The content column of the innermost open item at or left of indent; 0 if none."""
    return max([column for column in columns if column <= indent], default=0)


def _end_columns_past(columns, indent):
    """Drop the content columns of open items that a line at indent sits left of.
    Columns grow with nesting, so the ones to drop are at the end."""
    while columns and columns[-1] > indent:
        columns.pop()


def _bullet_column(line, indent):
    """The content column of a bullet: the marker, then one to four spaces. Five or
    more spaces after the marker make the content code, so the column is then the
    marker plus one space."""
    rest = line.lstrip(" \t")[1:]
    if not rest.strip() or _indent_width(rest) > INDENT_CODE_MIN:
        return indent + 2
    return indent + 1 + _indent_width(rest)


def _fence_closes(line, fence):
    """A closing fence counts only at less than the fence's base column plus
    INDENT_CODE_MIN. The base is the content column of the item the block stands in,
    or the left edge outside a list; the fence's own indent is not the base."""
    if _indent_width(line) >= fence[2] + INDENT_CODE_MIN:
        return False
    stripped = line.strip()
    return (
        bool(stripped)
        and set(stripped) == {fence[0]}
        and len(stripped) >= fence[1]
    )


def _check_item(stack, indent, content_column, number, line_no):
    """Compare an item number with the sibling it follows; return a finding or None."""
    popped = None
    while stack and indent < stack[-1][1]:
        popped = stack.pop()
    finding = None
    if popped is not None and number != popped[2] + 1:
        finding = (
            line_no,
            CHECK_LIST,
            "item number %d should be %d" % (number, popped[2] + 1),
        )
    stack.append([indent, content_column, number])
    return finding


def _end_lists_at_bullet(stack, indent):
    """A bullet ends every numbered list indented at or past the bullet."""
    while stack and stack[-1][0] >= indent:
        stack.pop()


def classify_lines(lines):
    """Return (kinds, findings): a kind per line and the list-numbering findings."""
    kinds = []
    findings = []
    stack = []
    columns = []
    fence = None
    bullet_open = False
    prev_kind = None
    last_kind = None
    for index, line in enumerate(lines):
        line_no = index + 1
        indent = _indent_width(line)
        in_list = bool(stack) or bullet_open
        base = _column_base(columns, indent)
        opened = None if fence is not None else _fence_open(line, indent, in_list, base)
        if fence is not None:
            kind = "fenced"
            if _fence_closes(line, fence):
                fence = None
                kind = "fence"
        elif opened is not None:
            fence = opened
            _end_columns_past(columns, indent)
            kind = "fence"
        elif not line.strip():
            kind = "blank"
        elif (
            not in_list
            and indent >= INDENT_CODE_MIN
            and last_kind in (None, "blank", "code")
        ):
            kind = "code"
        elif line.lstrip(" \t").startswith(">"):
            kind = "quote"
        elif HEADING_RE.match(line):
            stack.clear()
            columns.clear()
            bullet_open = False
            kind = "heading"
        elif BULLET_RE.match(line):
            kind = "bullet"
            _end_lists_at_bullet(stack, indent)
            _end_columns_past(columns, indent)
            columns.append(_bullet_column(line, indent))
            bullet_open = True
        else:
            item_match = ITEM_RE.match(line)
            if item_match:
                kind = "item"
                content_column = len(line[: item_match.end()].expandtabs(TAB_WIDTH))
                _end_columns_past(columns, indent)
                columns.append(content_column)
                finding = _check_item(
                    stack,
                    indent,
                    content_column,
                    int(item_match.group(2)),
                    line_no,
                )
                if finding is not None:
                    findings.append(finding)
            else:
                kind = "text"
        if kind in ("quote", "text") and indent == 0 and prev_kind == "blank":
            stack.clear()
            columns.clear()
            bullet_open = False
        kinds.append(kind)
        last_kind = kind
        if kind not in FENCE_KINDS:
            prev_kind = kind
    return kinds, findings


def _backtick_run(text, index):
    end = index
    while end < len(text) and text[end] == "`":
        end += 1
    return end - index


def _line_end(text, index):
    """Return the index of the line break at or after index, or the text length."""
    line_end = text.find("\n", index)
    return line_end if line_end >= 0 else len(text)


def _span_limit(text, index):
    """Return the index a span starting at index may not reach: one line break is
    allowed, a blank line is not."""
    first = text.find("\n", index)
    if first < 0:
        return len(text)
    if not text[first + 1 : _line_end(text, first + 1)].strip():
        return first
    second = text.find("\n", first + 1)
    return second if second >= 0 else len(text)


def _code_span_end(text, index, run):
    closer = re.compile(r"(?<!`)" + "`" * run + r"(?!`)")
    match = closer.search(text, index + run, _span_limit(text, index))
    return match.end() if match else None


def _opens_span(text, index):
    return index == 0 or text[index - 1] in SPAN_PREDECESSORS


def _closes_span(text, position):
    return position >= len(text) or text[position] in CLOSE_FOLLOWERS


def _double_span_end(text, index):
    """A double-quoted span may cross one line break, never a blank line."""
    newlines = 0
    position = index + 1
    while position < len(text):
        char = text[position]
        if char == "\n":
            newlines += 1
            if newlines > 1:
                return None
            next_end = _line_end(text, position + 1)
            if not text[position + 1 : next_end].strip():
                return None
        elif char in DOUBLE_CLOSE and _closes_span(text, position + 1):
            return position + 1
        position += 1
    return None


def _single_span_end(text, index):
    """A single quote before a digit opens nothing; the span stays on one line."""
    if index + 1 >= len(text) or "0" <= text[index + 1] <= "9":
        return None
    position = index + 1
    while position < len(text) and text[position] != "\n":
        if text[position] in SINGLE_CLOSE and _closes_span(text, position + 1):
            return position + 1
        position += 1
    return None


def mask_inline(text):
    """Replace code spans and quoted spans with filler, keeping every line break."""
    out = list(text)
    index = 0
    while index < len(text):
        char = text[index]
        end = None
        step = 1
        if char == "`":
            step = _backtick_run(text, index)
            end = _code_span_end(text, index, step)
        elif char in DOUBLE_OPEN and _opens_span(text, index):
            end = _double_span_end(text, index)
        elif char in SINGLE_OPEN and _opens_span(text, index):
            end = _single_span_end(text, index)
        if end is None:
            index += step
            continue
        for position in range(index, end):
            if out[position] != "\n":
                out[position] = FILLER
        index = end
    return "".join(out)


def _is_word_char(char):
    return char.isalnum()


def _is_bullet_marker(text, match):
    """A lone * that opens a line (after indent), followed by a space, is a bullet."""
    if match.group() != "*":
        return False
    line_start = text.rfind("\n", 0, match.start()) + 1
    if text[line_start : match.start()].strip(" \t"):
        return False
    after = text[match.end()] if match.end() < len(text) else ""
    return after in ("", " ", "\t")


def _strip_emphasis(text):
    """Drop * and _ runs as emphasis; keep a run with a letter or digit on both sides,
    and a bullet marker at line start."""
    pieces = []
    last = 0
    for match in EMPHASIS_RUN_RE.finditer(text):
        before = text[match.start() - 1] if match.start() > 0 else ""
        after = text[match.end()] if match.end() < len(text) else ""
        if _is_word_char(before) and _is_word_char(after):
            continue
        if _is_bullet_marker(text, match):
            continue
        pieces.append(text[last : match.start()])
        last = match.end()
    pieces.append(text[last:])
    return "".join(pieces)


def _mode_findings(norm_lines):
    findings = []
    for index, line in enumerate(norm_lines):
        stripped = line.strip()
        if stripped.startswith("MODE:") and not MODE_LINE_RE.fullmatch(stripped):
            findings.append(
                (
                    index + 1,
                    CHECK_MODE,
                    "MODE line must read 'MODE: <phase>' with phases from Research, "
                    "Planning, Implementation, Verification, Review joined by ' / '",
                )
            )
    return findings


def _has_mode_line(norm_lines, lines, kinds):
    if any(MODE_LINE_RE.fullmatch(line.strip()) for line in norm_lines):
        return True
    return any(
        MODE_LINE_RE.fullmatch(_strip_emphasis(lines[index]).strip())
        for index, kind in enumerate(kinds)
        if kind == "fenced"
    )


def _is_filled(part):
    value = part.strip().rstrip(TRAILING_PUNCTUATION).strip()
    return bool(value) and PLACEHOLDER_RE.fullmatch(value) is None


def _commitment_findings(norm):
    findings = []
    starts = [match.start() for match in TRIGGER_RE.finditer(norm)]
    for position, start in enumerate(starts):
        end = starts[position + 1] if position + 1 < len(starts) else len(norm)
        segment = norm[start:end]
        cut = len(segment)
        for pattern in (BLANK_LINE_RE, ITEM_START_RE):
            found = pattern.search(segment)
            if found:
                cut = min(cut, found.start())
        paragraph = " ".join(segment[:cut].split())
        match = PARAGRAPH_RE.match(paragraph)
        if match is None or not all(_is_filled(part) for part in match.groups()):
            findings.append(
                (
                    norm.count("\n", 0, start) + 1,
                    CHECK_COMMITMENT,
                    "COMMITMENT NOT MET must read 'COMMITMENT NOT MET: I committed to "
                    "<x>. I could not complete it because <reason>. Next step: "
                    "<action>' with each part filled in and not a [placeholder]",
                )
            )
    return findings


def _forbidden_findings(norm):
    findings = []
    for label, pattern in FORBIDDEN_PHRASES:
        for match in pattern.finditer(norm):
            findings.append(
                (
                    norm.count("\n", 0, match.start()) + 1,
                    CHECK_FORBIDDEN,
                    "forbidden phrase '%s'" % label,
                )
            )
    return findings


def check_text(text, multi_phase):
    """Return the findings for the text as (line, check, message) tuples, by line."""
    lines = text.split("\n")
    kinds, findings = classify_lines(lines)
    kept = [
        "" if kind in SKIPPED_KINDS else line for kind, line in zip(kinds, lines)
    ]
    norm = _strip_emphasis(mask_inline("\n".join(kept)))
    norm_lines = norm.split("\n")
    findings.extend(_mode_findings(norm_lines))
    if multi_phase and not _has_mode_line(norm_lines, lines, kinds):
        findings.append(
            (1, CHECK_MODE, "a MODE line is required; write 'MODE: <phase>'")
        )
    findings.extend(_commitment_findings(norm))
    findings.extend(_forbidden_findings(norm))
    findings.sort(key=lambda finding: finding[0])
    return findings


def _cannot_read(name, error):
    return UsageError("cannot read %s: %s" % (name, error.strerror or str(error)))


def _read_source(file_arg):
    """Return (bytes, source label) for standard input or a regular file."""
    if file_arg is None or file_arg == "-":
        if sys.stdin is None:
            raise UsageError("standard input is closed")
        try:
            return sys.stdin.buffer.read(), STDIN_SOURCE
        except OSError as error:
            raise _cannot_read("standard input", error)
    try:
        mode = os.stat(file_arg).st_mode
    except OSError as error:
        raise _cannot_read(file_arg, error)
    if stat.S_ISDIR(mode):
        raise UsageError("%s is a directory" % file_arg)
    if not stat.S_ISREG(mode):
        raise UsageError("%s is not a regular file" % file_arg)
    try:
        with open(file_arg, "rb") as handle:
            return handle.read(), file_arg
    except OSError as error:
        raise _cannot_read(file_arg, error)


def _decode(data, source):
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise UsageError("%s is not UTF-8" % source)
    if text.startswith("\ufeff"):
        text = text[1:]
    text = text.replace("\r\n", "\n")
    if not text.strip():
        raise UsageError("%s is empty or whitespace only" % source)
    return text


def main(argv):
    multi_phase = False
    positional = []
    try:
        for arg in argv:
            if arg == MULTI_PHASE_FLAG:
                multi_phase = True
            elif arg == "-" or not arg.startswith("-"):
                positional.append(arg)
            else:
                raise UsageError("unknown option %s" % arg)
        if len(positional) > 1:
            raise UsageError("expected at most one FILE")
        file_arg = positional[0] if positional else None
        data, source = _read_source(file_arg)
        text = _decode(data, source)
    except UsageError as error:
        _write(sys.stderr, "%s %s\n" % (USAGE_PREFIX, error))
        return EXIT_USAGE
    findings = check_text(text, multi_phase)
    if not findings:
        return EXIT_OK
    output = "".join(
        "%s:%d: %s: %s\n" % (source, line_no, check, message)
        for line_no, check, message in findings
    )
    _write(sys.stdout, output)
    return EXIT_FINDINGS


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
