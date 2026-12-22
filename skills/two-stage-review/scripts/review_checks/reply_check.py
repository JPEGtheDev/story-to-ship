#!/usr/bin/env python3
"""Check one child agent's final reply against its reply contract.

Usage: reply_check.py --kind implementer|stage1|stage2 [--file PATH]... REPLY_FILE

The script only reports. Output lines go to stdout, one per item:
  INCOMPLETE: <what is missing>
  OVER-CAP: <n> characters, cap 4000; record it in the todo status
  UNMARKED: <finding text, first 100 characters>
  NO-COMMAND: <finding text, first 100 characters>
  RERUN: <command>

Exit status: 0 when no defect line was printed; 1 when at least one
INCOMPLETE, UNMARKED or NO-COMMAND line was printed; 2 for a usage error or
an unreadable reply file (message on stderr).
"""

import argparse
import re
import sys
from pathlib import Path

CAP = 4000
ITEM_LEN = 100
KINDS = ("implementer", "stage1", "stage2")
DEFECT_PREFIXES = ("INCOMPLETE", "UNMARKED", "NO-COMMAND")

IMPL_STATUSES = ("DONE", "DONE_WITH_CONCERNS", "PARTIAL", "NEEDS_CONTEXT", "BLOCKED")
EXIT_CHECKED_STATUSES = ("DONE", "DONE_WITH_CONCERNS", "PARTIAL")
STAGE1_VERDICTS = ("PASS", "GAPS")
STAGE2_VERDICTS = (
    "APPROVE",
    "APPROVE WITH NITS",
    "REQUEST CHANGES",
    "REJECT",
    "PASS",
    "PASS (size advisory)",
    "NEEDS WORK",
)
BLOCKED_LINE = "INCOMPLETE: reviewer returned STATUS: BLOCKED, no verdict"

# Exit-status forms: "exit status 0", "exit status: 0", "exit 1", "exit code: 2", "exited 0".
EXIT_RE = re.compile(r"\bexit(?:ed|\s+status|\s+code)?:?\s+-?\d+\b", re.IGNORECASE)
# Labels of the reply contract (agents/code-quality-reviewer.md, agents/skill-reviewer.md) that end a Critical issues or Nits list.
# A label line is one of these names, then anything up to a colon (a parenthetical or a comma phrase).
CONTRACT_LABELS = (
    "Critical issues", "Nits", "Missing tests", "Architecture violations", "Shipped-file hygiene",
    "Leave it better", "Non-blocking notes", "Two-edit check", "Blast-radius check", "Evidence spot-check",
    "Spot-check", "FILE", "VERDICT", "QUOTED LINE", "FINDINGS", "Adversarial scenario tested", "STATUS",
    "Worktree", "Limitations",
)
LABEL_RE = re.compile(
    r"^(?:" + "|".join(re.escape(name) for name in sorted(CONTRACT_LABELS, key=len, reverse=True))
    + r")(?=\s*[:(,])[^:\n]*:"
)
CRITICAL_OR_NITS_RE = re.compile(r"^(Critical issues[^:]*|Nits[^:]*):(.*)$")
NUMBERED_REQ_RE = re.compile(r"^\d+\.\s")
FINDING_LINE_RE = re.compile(r"^\s*Finding:\s*(FULL|PARTIAL|MISSING|CONTRADICTS)\b")
FINDING_ANY_RE = re.compile(r"^\s*Finding:")
FORMULATION_RE = re.compile(r"^\s*Formulation:")
NONE_FINDINGS_RE = re.compile(r"none(?:$|[ \t]*[.,;:!?()]|[ \t]*-+(?=[ \t]|$))", re.IGNORECASE)
LIST_ITEM_RE = re.compile(r"(?:\d+\.\s|- )")
MARK_RE = re.compile(r"\b(?:checked|inferred|shown by reading)\b", re.IGNORECASE)
CHECKED_RE = re.compile(r"\bchecked\b", re.IGNORECASE)
SPAN_RE = re.compile(r"`([^`\n]*)`")
NUM_HEAD_RE = re.compile(r"(\d+)\.\s+")
NUM_INLINE_RE = re.compile(r"(?<=\s)(\d+)\.\s+")
BULLET_RE = re.compile(r"-\s+")


def column0_value(lines, label):
    """Return the value after the first column-0 line that starts with label, or None."""
    for ln in lines:
        if ln.startswith(label):
            return ln[len(label):].strip()
    return None


def labeled_text(lines, start):
    """Text after the label on lines[start], plus following lines up to the Adversarial scenario line."""
    label_line = lines[start]
    colon = label_line.index(":")
    buf = [label_line[colon + 1:]]
    for ln in lines[start + 1:]:
        if ln.startswith("Adversarial scenario tested:"):
            break
        buf.append(ln)
    return buf


def split_items(lines):
    """Split text lines into items: numbered items, "- " bullets, or one unnumbered item."""
    items = []
    expected = 1
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        head = NUM_HEAD_RE.match(line)
        bullet = BULLET_RE.match(line)
        if head:
            items.append("")
            expected = int(head.group(1)) + 1
            line = line[head.end():]
        elif bullet:
            items.append("")
            line = line[bullet.end():]
        elif not items:
            items.append("")
        pos = 0
        for m in NUM_INLINE_RE.finditer(line):
            if int(m.group(1)) == expected:
                items[-1] += line[pos:m.start()] + " "
                items.append("")
                pos = m.end()
                expected += 1
        items[-1] += line[pos:] + " "
    return [squash(item) for item in items if item.strip()]


def squash(text):
    return " ".join(text.split())


def is_none(text):
    return NONE_FINDINGS_RE.match(text.strip()) is not None


class Report:
    def __init__(self):
        self.lines = []
        self.reruns = []

    def judge(self, body, label=""):
        """Judge one finding or item. Its marks come from body, or from the section label when body has none."""
        flat = squash(body)
        body_marked = MARK_RE.search(body) is not None
        marks_text = body if body_marked else label
        if not MARK_RE.search(marks_text):
            self.lines.append("UNMARKED: " + flat[:ITEM_LEN])
            return
        if CHECKED_RE.search(marks_text):
            # The item's own spans always count; label spans count only for an item with no mark of its own.
            span_text = marks_text if body_marked else body + "\n" + label
            spans = [span.strip() for span in SPAN_RE.findall(span_text) if " " in span]
            if spans:
                for span in spans:
                    if span not in self.reruns:
                        self.reruns.append(span)
            else:
                self.lines.append("NO-COMMAND: " + flat[:ITEM_LEN])

    def judge_items(self, body_lines, label=""):
        for body in split_items(body_lines):
            self.judge(body, label)


def check_implementer(lines, text, report):
    status = column0_value(lines, "STATUS:")
    if status is None:
        report.lines.append('INCOMPLETE: no "STATUS:" line')
        return
    if status not in IMPL_STATUSES:
        report.lines.append(f'INCOMPLETE: STATUS value "{status}" is not a status code')
    for label in ("Worktree:", "Limitations:"):
        if column0_value(lines, label) is None:
            report.lines.append(f'INCOMPLETE: no "{label}" line')
    if status in EXIT_CHECKED_STATUSES and not EXIT_RE.search(text):
        report.lines.append(
            f"INCOMPLETE: no pasted verification exit status for STATUS {status} "
            "(for example 'exit status 0')"
        )


def stage1_entry(lines, start):
    """Lines of one requirement entry from its Finding line, without Formulation lines."""
    buf = [lines[start]]
    for ln in lines[start + 1:]:
        if NUMBERED_REQ_RE.match(ln) or FINDING_ANY_RE.match(ln):
            break
        if FORMULATION_RE.match(ln):
            continue
        buf.append(ln)
    return buf


def check_stage1(lines, report):
    verdict = column0_value(lines, "VERDICT:")
    if verdict is None:
        report.lines.append('INCOMPLETE: no "VERDICT:" line')
    elif verdict not in STAGE1_VERDICTS:
        report.lines.append(f'INCOMPLETE: VERDICT value "{verdict}" is not PASS or GAPS')
    for idx, ln in enumerate(lines):
        match = FINDING_LINE_RE.match(ln)
        if match and match.group(1) != "FULL":
            report.judge(squash("\n".join(stage1_entry(lines, idx))))


def check_block(block, path, report):
    verdict = column0_value(block, "VERDICT:")
    if verdict is None:
        report.lines.append(f'INCOMPLETE: no "VERDICT:" line in the FILE block for {path}')
    elif verdict not in STAGE2_VERDICTS:
        report.lines.append(f'INCOMPLETE: VERDICT value "{verdict}" for {path} is not an allowed verdict')
    adversarial = column0_value(block, "Adversarial scenario tested:")
    if not adversarial:
        report.lines.append(f'INCOMPLETE: no non-empty "Adversarial scenario tested:" line for {path}')
    body_lines = None
    for idx, ln in enumerate(block):
        if ln.startswith("FINDINGS:"):
            body_lines = labeled_text(block, idx)
            break
    if body_lines is None:
        report.lines.append(f'INCOMPLETE: no "FINDINGS:" line in the FILE block for {path}')
    elif not squash("\n".join(body_lines)):
        report.lines.append(f'INCOMPLETE: "FINDINGS:" in the FILE block for {path} has no text')
    elif not is_none("\n".join(body_lines)):
        report.judge_items(body_lines)


def normalize_path(raw):
    path = raw.replace("`", "").strip()
    while path.startswith("./"):
        path = path[2:]
    return path


def check_stage2(lines, files, report):
    starts = [i for i, ln in enumerate(lines) if ln.startswith("FILE:")]
    blocks = []
    for k, start in enumerate(starts):
        end = starts[k + 1] if k + 1 < len(starts) else len(lines)
        raw = lines[start][len("FILE:"):].strip()
        blocks.append((normalize_path(raw), raw, lines[start + 1:end], start + 1))
    targets = {normalize_path(path) for path in files}
    for name, raw, _, line_no in blocks:
        if name not in targets and ("," in name or " and " in name):
            report.lines.append(f"INCOMPLETE: FILE line {line_no} names more than one file: {raw}")
    for path in files:
        target = normalize_path(path)
        matches = [block for block in blocks if block[0] == target]
        if not matches:
            report.lines.append(f'INCOMPLETE: no FILE block for {target}')
        elif len(matches) > 1:
            report.lines.append(f"INCOMPLETE: {len(matches)} FILE blocks name {target}, want exactly one")
        else:
            check_block(matches[0][2], target, report)
    for label, body_lines in critical_and_nits_sections(lines):
        if not is_none("\n".join(body_lines)):
            report.judge_items(body_lines, label)


def critical_and_nits_sections(lines):
    """Yield (label, body lines) per top-level Critical issues or Nits section."""
    for idx, ln in enumerate(lines):
        match = CRITICAL_OR_NITS_RE.match(ln)
        if not match:
            continue
        body_lines = [match.group(2)]
        prev_blank = False
        for later in lines[idx + 1:]:
            if LABEL_RE.match(later):
                break
            if prev_blank and later.strip() and not LIST_ITEM_RE.match(later.strip()):
                break
            prev_blank = not later.strip()
            body_lines.append(later)
        yield match.group(1), body_lines


def read_reply(path):
    data = Path(path).read_bytes()
    text = data.decode("utf-8")
    body = text[1:] if text.startswith("\ufeff") else text
    lines = [ln.rstrip("\r") for ln in body.split("\n")]
    lines = [ln for ln in lines if not ln.lstrip().startswith("```")]
    return text, body, lines


def main(argv):
    sys.stdout.reconfigure(errors="backslashreplace")
    sys.stderr.reconfigure(errors="backslashreplace")
    parser = argparse.ArgumentParser(description="Check one reply against its reply contract. Only reports.")
    parser.add_argument("--kind", required=True, choices=KINDS)
    parser.add_argument("--file", action="append", default=[], dest="files", metavar="PATH")
    parser.add_argument("reply", metavar="REPLY_FILE")
    args = parser.parse_args(argv)
    if args.kind == "stage2" and not args.files:
        parser.error("--kind stage2 needs at least one --file PATH")
    if args.kind != "stage2" and args.files:
        parser.error("--file is only valid with --kind stage2")

    try:
        text, body, lines = read_reply(args.reply)
    except (OSError, UnicodeDecodeError) as exc:
        print(f"reply_check.py: cannot read {args.reply}: {exc}", file=sys.stderr)
        return 2

    report = Report()
    if args.kind != "implementer" and any(ln.startswith("STATUS: BLOCKED") for ln in lines):
        print(BLOCKED_LINE)
        return 1

    if args.kind == "implementer":
        check_implementer(lines, body, report)
    elif args.kind == "stage1":
        check_stage1(lines, report)
    else:
        check_stage2(lines, args.files, report)

    n = len(text)
    if n > CAP:
        report.lines.append(f"OVER-CAP: {n} characters, cap {CAP}; record it in the todo status")
    report.lines.extend(f"RERUN: {span}" for span in report.reruns)
    for out in report.lines:
        print(out)
    return 1 if any(out.startswith(DEFECT_PREFIXES) for out in report.lines) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
