"""Grader audit checker: verifies the classification of every LLM-judged grader.

Each audit TSV row classifies one grader file. This module reads those rows,
compares them with the llm graders under the eval directories and reports
every mismatch as a finding. Standard library only.
"""

from __future__ import annotations

import argparse
import os
import stat
import sys
from dataclasses import dataclass
from pathlib import Path

AUDIT_REL = Path("tools") / "eval_runner" / "audit-data"
HEADER = b"path\tcategory\tskill_area\treplacement\treason\tstatus"
BOM = b"\xef\xbb\xbf"
CATEGORIES = (1, 2, 3)
PLACEHOLDERS = ("", "-")
STATUSES = ("llm", "converted")


class AuditInputError(Exception):
    """Raised when the audit input (audit dir or TSV files) cannot be read."""


@dataclass(frozen=True)
class AuditReport:
    findings: tuple[str, ...]
    graders: int
    classified: int
    unclassified: int
    by_category: dict[int, int]
    by_area: dict[str, dict[int, int]]


@dataclass(frozen=True)
class _Row:
    path: str
    category: int
    area: str
    status: str


def _ascii(text: str) -> str:
    """Return text with every non-printable or non-ASCII character replaced by a question mark."""
    return "".join(char if 32 <= ord(char) < 127 else "?" for char in text)


def _finding(kind: str, detail: str) -> str:
    """Return one ASCII finding line."""
    return _ascii(f"FINDING {kind}: {detail}")


def _mode(path: Path) -> int | None:
    """Return st_mode for path, or None when path cannot be stat'ed."""
    try:
        return os.stat(path).st_mode
    except OSError:
        return None


def _is_dir(path: Path) -> bool:
    """Return True when path is a directory."""
    mode = _mode(path)
    return mode is not None and stat.S_ISDIR(mode)


def _is_file(path: Path) -> bool:
    """Return True when path is a regular file."""
    mode = _mode(path)
    return mode is not None and stat.S_ISREG(mode)


def _default_repo_root() -> Path:
    """Return the repository root, found from this module's location."""
    return Path(os.path.abspath(__file__)).parents[2]


def _is_llm(path: Path) -> bool:
    """Return True when the front matter of path holds a line that starts with type: llm."""
    try:
        text = path.read_bytes().decode("utf-8", errors="replace")
    except OSError:
        return False
    lines = text.splitlines()
    if not lines or lines[0] != "---":
        return False
    for line in lines[1:]:
        if line == "---":
            return False
        if line.startswith("type: llm"):
            return True
    return False


def _llm_corpus(repo_root: Path, eval_dirs: tuple[str, ...]) -> set[str]:
    """Return the repo-relative paths of every llm grader under the eval directories."""
    found: set[str] = set()
    for eval_dir in eval_dirs:
        top = repo_root / eval_dir
        if not _is_dir(top):
            continue
        for dirpath, _dirs, names in os.walk(top):
            for name in names:
                full = Path(dirpath) / name
                if _is_file(full) and _is_llm(full):
                    rel = os.path.relpath(full, top).replace(os.sep, "/")
                    found.add(f"{eval_dir}/{rel}")
    return found


def _tsv_files(audit_dir: Path) -> list[Path]:
    """Return the sorted *.tsv files directly inside the audit directory."""
    if not _is_dir(audit_dir):
        raise AuditInputError(f"audit dir is not a directory: {audit_dir}")
    try:
        names = [p for p in audit_dir.iterdir() if p.name.endswith(".tsv") and _is_file(p)]
    except OSError as exc:
        raise AuditInputError(f"cannot list audit dir {audit_dir}: {exc}") from exc
    if not names:
        raise AuditInputError(f"no .tsv files in audit dir {audit_dir}")
    return sorted(names, key=lambda p: p.name)


def _parse_line(raw: bytes) -> _Row | str:
    """Return the row for one data line, or the reason the line is a bad row."""
    if raw.endswith(b"\r"):
        return "CRLF line ending"
    if raw.startswith(BOM):
        return "leading BOM"
    if not raw:
        return "blank line"
    if any(byte >= 0x80 for byte in raw):
        return "non-ASCII byte"
    fields = raw.decode("ascii").split("\t")
    if len(fields) != 6:
        return "wrong column count"
    path, category_text, area, replacement, reason, status = fields
    if path.startswith("/") or "\\" in path or ".." in path.split("/"):
        return "bad path"
    if category_text not in ("1", "2", "3"):
        return "unknown category"
    if status not in STATUSES:
        return "unknown status"
    category = int(category_text)
    if status == "converted" and category != 1:
        return "converted needs category 1"
    if not area:
        return "empty skill_area"
    if category in (1, 2) and replacement in PLACEHOLDERS:
        return "replacement required"
    if category == 3 and reason in PLACEHOLDERS:
        return "reason required"
    return _Row(path, category, area, status)


def _read_rows(tsv: Path) -> list[tuple[int, _Row | str]]:
    """Return (line number, row or bad-row reason) for every data line of one TSV file."""
    try:
        data = tsv.read_bytes()
    except OSError as exc:
        raise AuditInputError(f"cannot read {tsv.name}: {exc}") from exc
    lines = data.split(b"\n")
    if lines and lines[-1] == b"":
        lines.pop()
    if not lines or lines[0] != HEADER:
        raise AuditInputError(f"{tsv.name}: header must be the exact six-column header")
    return [(number, _parse_line(raw)) for number, raw in enumerate(lines[1:], start=2)]


def _empty_counts() -> dict[int, int]:
    """Return a category counter with every category at zero."""
    return {category: 0 for category in CATEGORIES}


def _collect_rows(audit_dir: Path) -> tuple[list[str], list[_Row]]:
    """Return the bad-row and duplicate findings, and the accepted rows in file order."""
    findings: list[str] = []
    seen: dict[str, str] = {}
    rows: list[_Row] = []
    for tsv in _tsv_files(audit_dir):
        for number, parsed in _read_rows(tsv):
            where = f"{tsv.name}:{number}"
            if isinstance(parsed, str):
                findings.append(_finding("bad-row", f"{where}: {parsed}"))
            elif parsed.path in seen:
                findings.append(_finding("duplicate", f"{parsed.path} at {seen[parsed.path]} and {where}"))
            else:
                seen[parsed.path] = where
                rows.append(parsed)
    return findings, rows


def _check_rows(repo_root: Path, rows: list[_Row], llm: set[str]) -> tuple[list[str], list[_Row]]:
    """Return the findings for rows that disagree with their files, and the rows that classify a grader."""
    findings: list[str] = []
    classified: list[_Row] = []
    for row in rows:
        target = repo_root / row.path
        if not _is_file(target):
            findings.append(_finding("missing-file", row.path))
            continue
        is_llm = _is_llm(target)
        if row.status == "llm" and not is_llm:
            findings.append(_finding("not-llm", row.path))
            continue
        if row.status == "converted" and is_llm:
            findings.append(_finding("still-llm", row.path))
        if row.path in llm or (row.status == "converted" and not is_llm):
            classified.append(row)
    return findings, classified


def _tally(classified: list[_Row]) -> tuple[dict[int, int], dict[str, dict[int, int]]]:
    """Return the per-category and per-area counts of the classified rows."""
    by_category = _empty_counts()
    by_area: dict[str, dict[int, int]] = {}
    for row in classified:
        by_category[row.category] += 1
        by_area.setdefault(row.area, _empty_counts())[row.category] += 1
    return by_category, by_area


def verify_audit(
    repo_root: Path,
    audit_dir: Path,
    eval_dirs: tuple[str, ...] = ("evals", "evals-expected-default"),
) -> AuditReport:
    findings, rows = _collect_rows(audit_dir)
    llm = _llm_corpus(repo_root, eval_dirs)
    check_findings, classified = _check_rows(repo_root, rows, llm)
    findings.extend(check_findings)

    converted = {row.path for row in classified if row.path not in llm}
    graders = len(llm) + len(converted)
    referenced = {row.path for row in rows}
    findings.extend(_finding("unclassified", path) for path in sorted(llm - referenced))

    by_category, by_area = _tally(classified)
    return AuditReport(
        findings=tuple(findings),
        graders=graders,
        classified=len(classified),
        unclassified=graders - len(classified),
        by_category=by_category,
        by_area=by_area,
    )


def _summary_line(report: AuditReport) -> str:
    """Return the last output line shared by the default and summary modes."""
    cats = report.by_category
    return (
        f"graders: {report.graders}; classified: {report.classified}; "
        f"category 1: {cats[1]}; category 2: {cats[2]}; category 3: {cats[3]}; "
        f"unclassified: {report.unclassified}"
    )


def _summary_table(report: AuditReport) -> list[str]:
    """Return the per-area table, sorted by savings1 descending then area name."""
    lines = ["area\tcategory1\tcategory2\tcategory3\tsavings1\tsavings2"]
    ordered = sorted(report.by_area.items(), key=lambda item: (-3 * item[1][1], item[0]))
    for area, counts in ordered:
        lines.append(
            f"{area}\t{counts[1]}\t{counts[2]}\t{counts[3]}\t{3 * counts[1]}\t{3 * counts[2]}"
        )
    return lines


def _parser() -> argparse.ArgumentParser:
    """Build the command line parser."""
    parser = argparse.ArgumentParser(prog="eval_audit", description="Check grader audit rows.")
    parser.add_argument("--repo-root", default=None, metavar="DIR", help="repository root")
    parser.add_argument("--audit-dir", default=None, metavar="DIR",
                        help="audit TSV folder (default: <repo-root>/tools/eval_runner/audit-data)")
    parser.add_argument("--summary", action="store_true", help="print the per-area table")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    repo_root = Path(args.repo_root) if args.repo_root is not None else _default_repo_root()
    audit_dir = Path(args.audit_dir) if args.audit_dir is not None else repo_root / AUDIT_REL
    try:
        report = verify_audit(repo_root, audit_dir)
    except AuditInputError as exc:
        print(f"eval_audit: {_ascii(str(exc))}", file=sys.stderr)
        return 2
    if args.summary:
        lines = _summary_table(report)
    else:
        lines = list(report.findings)
    lines.append(_summary_line(report))
    sys.stdout.write("".join(line + "\n" for line in lines))
    return 1 if report.findings else 0


if __name__ == "__main__":
    sys.exit(main())
