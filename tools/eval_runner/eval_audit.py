"""Grader audit checker: verifies the classification of every grader a large language model (LLM) judges.

Each audit TSV row classifies one grader file. This module reads those rows,
compares them with the llm graders under the eval directories and reports
every mismatch as a finding. Standard library only.
"""

from __future__ import annotations

import argparse
import os
import re
import stat
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from tools.eval_runner.cases import CaseLoadError, _split_frontmatter

AUDIT_REL = Path("tools") / "eval_runner" / "audit-data"
HEADER = b"path\tcategory\tskill_area\treplacement\treason\tstatus"
# UTF-8 bytes of the byte order mark (BOM) that may start a line
BOM = b"\xef\xbb\xbf"
CATEGORIES = (1, 2, 3)
PLACEHOLDERS = ("", "-")
STATUSES = ("llm", "converted")
# A header line that sets the type key (optional list marker) and holds the word llm
TYPE_LLM_LINE = re.compile(r"^ *(?:- *)?type *:.*\bllm\b")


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


def _names_llm_header(text: str) -> bool:
    """Return True when a line of the header region is a type line that holds the word llm."""
    lines = text.splitlines()
    start = 1 if lines and lines[0].strip() == "---" else 0
    end = next((i for i in range(start, len(lines)) if start and lines[i].strip() == "---"), len(lines))
    return any(TYPE_LLM_LINE.search(line) for line in lines[start:end])


def _classify(path: Path, rel: str) -> str:
    """Return "llm", "unparseable" or "other" for the file at path with repo-relative path rel.

    The parser is the runner's own, so every spelling the runner accepts counts. A file under a
    graders folder that the runner cannot load but whose header names type llm is "unparseable".
    Raises OSError when the file is unreadable.
    """
    text = path.read_bytes().decode("utf-8", errors="replace")
    try:
        metadata, _body = _split_frontmatter(text, path)
    except CaseLoadError:
        metadata = {}
    kind = metadata.get("type")
    if isinstance(kind, str):
        return "llm" if kind == "llm" else "other"
    if "graders" in rel.split("/")[2:-1] and _names_llm_header(text):
        return "unparseable"
    return "other"


def _scan_corpus(repo_root: Path, eval_dirs: tuple[str, ...]) -> tuple[set[str], set[str], set[str]]:
    """Return the repo-relative paths of the llm graders, the unparseable llm graders and the unreadable entries."""
    found: set[str] = set()
    unparseable: set[str] = set()
    unreadable: set[str] = set()

    def on_error(error: OSError) -> None:
        """Record a folder that cannot be listed."""
        unreadable.add(os.path.relpath(str(error.filename), repo_root).replace(os.sep, "/"))

    for eval_dir in eval_dirs:
        top = repo_root / eval_dir
        if not _is_dir(top):
            continue
        for dirpath, _dirs, names in os.walk(top, onerror=on_error):
            for name in names:
                full = Path(dirpath) / name
                if not _is_file(full):
                    continue
                rel = f"{eval_dir}/{os.path.relpath(full, top).replace(os.sep, '/')}"
                try:
                    kind = _classify(full, rel)
                except OSError:
                    unreadable.add(rel)
                    continue
                if kind == "llm":
                    found.add(rel)
                elif kind == "unparseable":
                    unparseable.add(rel)
    return found, unparseable, unreadable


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


def _parse_line(raw: bytes, eval_dirs: tuple[str, ...]) -> _Row | str:
    """Return the row for one data line, or the reason the line is a bad row."""
    # A carriage return plus line feed (CRLF) line ending is rejected.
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
    if not all(32 <= ord(char) <= 126 for char in path):
        return "path is not printable text"
    if path.startswith("/") or "\\" in path or ".." in path.split("/"):
        return "bad path"
    if path != PurePosixPath(path).as_posix():
        return "path is not canonical"
    if not path.startswith(tuple(f"{eval_dir}/" for eval_dir in eval_dirs)):
        return "path is outside the eval folders"
    if category_text not in ("1", "2", "3"):
        return "unknown category"
    if status not in STATUSES:
        return "unknown status"
    category = int(category_text)
    if status == "converted" and category != 1:
        return "converted needs category 1"
    if not area:
        return "empty skill_area"
    if not area.strip(" ") or any(not 32 <= ord(char) <= 126 for char in area):
        return "skill_area is not printable text"
    if category in (1, 2) and replacement in PLACEHOLDERS:
        return "replacement required"
    if category == 3 and reason in PLACEHOLDERS:
        return "reason required"
    return _Row(path, category, area, status)


def _read_rows(tsv: Path, eval_dirs: tuple[str, ...]) -> list[tuple[int, _Row | str]]:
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
    return [(number, _parse_line(raw, eval_dirs)) for number, raw in enumerate(lines[1:], start=2)]


def _empty_counts() -> dict[int, int]:
    """Return a category counter with every category at zero."""
    return {category: 0 for category in CATEGORIES}


def _crosses_symlink(repo_root: Path, path: str) -> bool:
    """Return True when the row path or any folder above it below the repo root is a symbolic link."""
    parts = path.split("/")
    return any(os.path.islink(repo_root.joinpath(*parts[:depth])) for depth in range(1, len(parts) + 1))


def _collect_rows(
    repo_root: Path, audit_dir: Path, eval_dirs: tuple[str, ...]
) -> tuple[list[str], list[_Row]]:
    """Return the bad-row and duplicate findings, and the accepted rows in file order."""
    findings: list[str] = []
    seen: dict[str, str] = {}
    rows: list[_Row] = []
    for tsv in _tsv_files(audit_dir):
        for number, parsed in _read_rows(tsv, eval_dirs):
            where = f"{tsv.name}:{number}"
            if isinstance(parsed, str):
                findings.append(_finding("bad-row", f"{where}: {parsed}"))
            elif _crosses_symlink(repo_root, parsed.path):
                findings.append(_finding("bad-row", f"{where}: path crosses a symlink"))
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
        try:
            kind = _classify(target, row.path)
        except OSError:
            findings.append(_finding("unreadable", row.path))
            continue
        if kind == "unparseable":
            findings.append(_finding("unparseable", row.path))
            continue
        is_llm = kind == "llm"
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
    """Compare the audit rows with the llm graders and return every finding with the counts."""
    findings, rows = _collect_rows(repo_root, audit_dir, eval_dirs)
    llm, unparseable, unreadable = _scan_corpus(repo_root, eval_dirs)
    check_findings, classified = _check_rows(repo_root, rows, llm)
    findings.extend(check_findings)

    converted = {row.path for row in classified if row.path not in llm}
    graders = len(llm) + len(converted)
    referenced = {row.path for row in rows}
    findings.extend(_finding("unclassified", path) for path in sorted(llm - referenced))
    # An unreadable file with a row is reported by _check_rows; without a row nothing else sees it.
    findings.extend(_finding("unreadable", path) for path in sorted(unreadable - referenced))
    # Likewise an unparseable llm grader: _check_rows reports it when it has a row.
    findings.extend(_finding("unparseable", path) for path in sorted(unparseable - referenced))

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
    """Run the checker; return 0 when clean, 1 with findings, 2 when the audit input cannot be read."""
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
