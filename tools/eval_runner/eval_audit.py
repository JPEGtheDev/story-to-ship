"""Grader audit checker: verifies the classification of every grader a large language model (LLM) judges.

Each audit TSV row classifies one grader file. This module reads those rows,
compares them with the llm graders under the eval directories and reports
every mismatch as a finding. A row may add four decision columns (step, decision,
detail, cut); every llm trace grader needs one accepted decision row.
Standard library only.
"""

from __future__ import annotations

import argparse
import os
import stat
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from tools.eval_runner.cases import _GRADER_VALIDATORS, _split_frontmatter

AUDIT_REL = Path("tools") / "eval_runner" / "audit-data"
HEADER = b"path\tcategory\tskill_area\treplacement\treason\tstatus"
# UTF-8 bytes of the byte order mark (BOM) that may start a line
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


@dataclass
class _Corpus:
    """Repo-relative paths the scan found: llm graders, unparseable graders and unreadable entries."""

    llm: set[str] = field(default_factory=set)
    unparseable: set[str] = field(default_factory=set)
    unreadable: set[str] = field(default_factory=set)


@dataclass(frozen=True)
class _Row:
    path: str
    category: int
    area: str
    status: str


def _printable(char: str) -> bool:
    """Return True when char is printable ASCII (space through tilde)."""
    return 32 <= ord(char) <= 126


def _ascii(text: str) -> str:
    """Return text with every non-printable or non-ASCII character replaced by a question mark."""
    return "".join(char if _printable(char) else "?" for char in text)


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


def _classify(path: Path, rel: str) -> str:
    """Return "llm", "unparseable" or "other" for the file at path with repo-relative path rel.

    The parser is the runner's own. A .md file under a graders folder is "unparseable" when the runner
    cannot read its header (ValueError or RecursionError counts), when its type is not text, or when
    the runner does not support its type. An invalid UTF-8 byte anywhere counts, as the runner reads
    strict UTF-8. Raises OSError when the file is unreadable.
    """
    try:
        text = path.read_bytes().decode("utf-8")
        metadata, _body = _split_frontmatter(text, path)
    except (ValueError, RecursionError):
        # CaseLoadError and UnicodeDecodeError are both ValueError subclasses.
        metadata = {}
    kind = metadata.get("type")
    if isinstance(kind, str) and kind in _GRADER_VALIDATORS:
        return "llm" if kind == "llm" else "other"
    if rel.endswith(".md") and "graders" in rel.split("/")[2:-1]:
        return "unparseable"
    return "other"


def _logical(repo_root: Path, path: str | Path) -> str:
    """Return the repo-relative path of path as written; symbolic links are not resolved."""
    return os.path.relpath(str(path), repo_root).replace(os.sep, "/")


def _on_error(repo_root: Path, corpus: _Corpus) -> Callable[[OSError], None]:
    """Return an os.walk error handler that records the folder that cannot be listed."""

    def record(error: OSError) -> None:
        """Record a folder that cannot be listed."""
        corpus.unreadable.add(_logical(repo_root, error.filename))

    return record


def _classify_into(path: Path, rel: str, corpus: _Corpus) -> None:
    """Sort one regular file into the corpus, or record it as unreadable."""
    try:
        kind = _classify(path, rel)
    except OSError:
        corpus.unreadable.add(rel)
        return
    if kind == "llm":
        corpus.llm.add(rel)
    elif kind == "unparseable":
        corpus.unparseable.add(rel)


def _scan_graders(repo_root: Path, rel: str, corpus: _Corpus) -> None:
    """Scan the *.md entries directly inside one <case>/graders folder, as the runner's loader does."""
    folder = repo_root / rel
    try:
        names = os.listdir(folder)
    except OSError:
        corpus.unreadable.add(rel)
        return
    for name in names:
        if not name.endswith(".md"):
            continue
        entry = f"{rel}/{name}"
        # Anything that is not a regular file is never opened: a folder, a dangling link, a named pipe (FIFO),
        # or an entry the folder does not let us stat.
        if _is_file(folder / name):
            _classify_into(folder / name, entry, corpus)
        else:
            corpus.unreadable.add(entry)


def _take_graders(repo_root: Path, rel: str, dirs: list[str], names: list[str], corpus: _Corpus) -> None:
    """Scan the graders entry of one case folder under the graders rules and remove it from the walk."""
    if "graders" in dirs:
        dirs.remove("graders")
        _scan_graders(repo_root, f"{rel}/graders", corpus)
    if "graders" in names:
        names.remove("graders")
        corpus.unreadable.add(f"{rel}/graders")


def _scan_case(repo_root: Path, rel: str, corpus: _Corpus) -> None:
    """Scan one case folder with its graders folder under the graders rules.

    A case folder that is a link is scanned through its graders entry only, as the runner loads it;
    the rest of the linked folder is not searched.
    """
    case_path = repo_root / rel
    linked = os.path.islink(case_path)
    for dirpath, dirs, names in os.walk(case_path, onerror=_on_error(repo_root, corpus)):
        here = Path(dirpath)
        if here == case_path:
            _take_graders(repo_root, rel, dirs, names, corpus)
            if linked:
                dirs.clear()
                names.clear()
        for name in names:
            if _is_file(here / name):
                _classify_into(here / name, _logical(repo_root, here / name), corpus)


def _scan_eval_dir(repo_root: Path, eval_dir: str, corpus: _Corpus) -> None:
    """Scan the top-level files of one eval directory, and each case folder through _scan_case."""
    top = repo_root / eval_dir
    if not _is_dir(top):
        return
    for _dirpath, dirs, names in os.walk(top, onerror=_on_error(repo_root, corpus)):
        # Only the top folder is walked here: each case folder is scanned by _scan_case, so the
        # walk never follows a link to a case folder.
        cases = sorted(dirs)
        dirs.clear()
        for name in names:
            if _is_file(top / name):
                _classify_into(top / name, f"{eval_dir}/{name}", corpus)
        for case in cases:
            _scan_case(repo_root, f"{eval_dir}/{case}", corpus)


def _scan_corpus(repo_root: Path, eval_dirs: tuple[str, ...]) -> _Corpus:
    """Return what the scan found under every eval directory."""
    corpus = _Corpus()
    for eval_dir in eval_dirs:
        _scan_eval_dir(repo_root, eval_dir, corpus)
    return corpus


def _graders_parts(path: str, eval_dirs: tuple[str, ...]) -> list[str]:
    """Return the parts of path from the case folder down when it is inside a <case>/graders folder, else []."""
    for eval_dir in eval_dirs:
        prefix = f"{eval_dir}/"
        if path.startswith(prefix):
            parts = path[len(prefix):].split("/")
            return parts if parts[1:2] == ["graders"] else []
    return []


def _below_graders(path: str, eval_dirs: tuple[str, ...]) -> bool:
    """Return True when path is nested below a <case>/graders folder, not directly in it."""
    return len(_graders_parts(path, eval_dirs)) > 3


def _direct_non_md(path: str, eval_dirs: tuple[str, ...]) -> bool:
    """Return True when path names a file directly in a <case>/graders folder that does not end in .md."""
    parts = _graders_parts(path, eval_dirs)
    return len(parts) == 3 and not parts[2].endswith(".md")


def _under(path: str, folders: set[str]) -> bool:
    """Return True when path, or a folder above it, is in folders."""
    parts = path.split("/")
    return any("/".join(parts[:depth]) in folders for depth in range(1, len(parts) + 1))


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
    fields = fields[:6] if len(fields) == 10 else fields
    if len(fields) != 6:
        return "wrong column count"
    path, category_text, area, replacement, reason, status = fields
    if not all(_printable(char) for char in path):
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
    if not area.strip(" ") or not all(_printable(char) for char in area):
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
    if not lines or lines[0] not in (HEADER, HEADER10):
        raise AuditInputError(f"{tsv.name}: header must be the six-column header or the ten-column decision header")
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
) -> tuple[list[str], list[_Row], set[str]]:
    """Return the bad-row and duplicate findings, the accepted rows, and the link-crossing row paths."""
    findings: list[str] = []
    seen: dict[str, str] = {}
    rows: list[_Row] = []
    linked: set[str] = set()
    for tsv in _tsv_files(audit_dir):
        for number, parsed in _read_rows(tsv, eval_dirs):
            where = f"{tsv.name}:{number}"
            if isinstance(parsed, str):
                findings.append(_finding("bad-row", f"{where}: {parsed}"))
            elif _crosses_symlink(repo_root, parsed.path):
                linked.add(parsed.path)
                findings.append(_finding("bad-row", f"{where}: path crosses a symlink"))
            elif _below_graders(parsed.path, eval_dirs):
                findings.append(_finding("bad-row", f"{where}: path is below a graders folder"))
            elif _direct_non_md(parsed.path, eval_dirs):
                findings.append(_finding("bad-row", f"{where}: path is not a .md file directly in a graders folder"))
            elif parsed.path in seen:
                findings.append(_finding("duplicate", f"{parsed.path} at {seen[parsed.path]} and {where}"))
            else:
                seen[parsed.path] = where
                rows.append(parsed)
    return findings, rows, linked


def _check_rows(repo_root: Path, rows: list[_Row], corpus: _Corpus) -> tuple[list[str], list[_Row]]:
    """Return the findings for rows that disagree with their files, and the rows that classify a grader.

    A row for an unreadable or unparseable file gives no finding here: the scan reports that file once.
    """
    findings: list[str] = []
    classified: list[_Row] = []
    for row in rows:
        if _under(row.path, corpus.unreadable):
            continue
        target = repo_root / row.path
        if not _is_file(target):
            findings.append(_finding("missing-file", row.path))
            continue
        try:
            kind = _classify(target, row.path)
        except OSError:
            continue
        if kind == "unparseable":
            continue
        is_llm = kind == "llm"
        if row.status == "llm" and not is_llm:
            findings.append(_finding("not-llm", row.path))
            continue
        if row.status == "converted" and is_llm:
            findings.append(_finding("still-llm", row.path))
        if row.path in corpus.llm or (row.status == "converted" and not is_llm):
            classified.append(row)
    return findings, classified


def _linked_entries(repo_root: Path, unreadable: set[str], linked: set[str]) -> set[str]:
    """Return the unreadable entries reached through a symbolic link, with a link-crossing row path below them.

    An entry is reached through a link when it is a link itself or a folder above it is one.
    """
    return {
        entry
        for entry in unreadable
        if _crosses_symlink(repo_root, entry) and any(path.startswith(f"{entry}/") for path in linked)
    }


def _tally(classified: list[_Row]) -> tuple[dict[int, int], dict[str, dict[int, int]]]:
    """Return the per-category and per-area counts of the classified rows."""
    by_category = _empty_counts()
    by_area: dict[str, dict[int, int]] = {}
    for row in classified:
        by_category[row.category] += 1
        by_area.setdefault(row.area, _empty_counts())[row.category] += 1
    return by_category, by_area


# The 10-name header: the six base names, then the decision columns.
HEADER10 = HEADER + b"\tstep\tdecision\tdetail\tcut"
DECISIONS = ("mechanical", "judge", "remove")
MECHANICAL_PREFIXES = ("tool_used: ", "tool_order: ", "file_exists: ", "regex: ")
JUDGE_PREFIXES = ("reply: ", "file ")


def _has_value(prefix: str, detail: str) -> bool:
    """Return True when detail starts with prefix and has a value after it."""
    return detail.startswith(prefix) and detail[len(prefix):].strip() not in PLACEHOLDERS


def _decision_ok(step: str, decision: str, detail: str) -> bool:
    """Return True when the step, decision and detail of a 10-field row meet the decision rules."""
    if step.strip() in PLACEHOLDERS or decision not in DECISIONS:
        return False
    if decision == "mechanical":
        return any(_has_value(prefix, detail) for prefix in MECHANICAL_PREFIXES)
    if decision == "judge":
        return any(_has_value(prefix, detail) for prefix in JUDGE_PREFIXES)
    return detail.strip() not in PLACEHOLDERS


def _strip_comment(text: str) -> str:
    """Return text before the first "#" that follows whitespace, or all of text when there is none."""
    for index in range(1, len(text)):
        if text[index] == "#" and text[index - 1].isspace():
            return text[:index]
    return text


def _is_trace_grader(path: Path) -> bool:
    """Return True when the llm grader at path has a string focus of trace, ignoring a trailing comment."""
    metadata, _body = _split_frontmatter(path.read_bytes().decode("utf-8"), path)
    focus = metadata.get("focus")
    return isinstance(focus, str) and _strip_comment(focus).strip() == "trace"


def _no_decision_findings(
    repo_root: Path, audit_dir: Path, rows: list[_Row], eval_dirs: tuple[str, ...], llm: set[str]
) -> list[str]:
    """Return a no-decision finding for each llm trace grader that no accepted 10-field row decides."""
    accepted = {row.path for row in rows}
    decided: set[str] = set()
    seen: set[str] = set()
    for tsv in _tsv_files(audit_dir):
        try:
            lines = tsv.read_bytes().split(b"\n")[1:]
        except OSError as exc:
            raise AuditInputError(f"cannot read {tsv.name}: {exc}") from exc
        for raw in lines:
            parsed = _parse_line(raw, eval_dirs)
            # Only the accepted (first valid) line of a path can decide it; a later duplicate cannot.
            if not isinstance(parsed, _Row) or parsed.path not in accepted or parsed.path in seen:
                continue
            seen.add(parsed.path)
            fields = raw.split(b"\t")
            if len(fields) == 10:
                step, decision, detail = (field.decode("ascii") for field in fields[6:9])
                if _decision_ok(step, decision, detail):
                    decided.add(parsed.path)
    return [
        _finding("no-decision", rel)
        for rel in sorted(llm)
        if rel not in decided and _is_trace_grader(repo_root / rel)
    ]


def verify_audit(
    repo_root: Path,
    audit_dir: Path,
    eval_dirs: tuple[str, ...] = ("evals", "evals-expected-default"),
) -> AuditReport:
    """Compare the audit rows with the llm graders and return every finding with the counts."""
    findings, rows, linked = _collect_rows(repo_root, audit_dir, eval_dirs)
    corpus = _scan_corpus(repo_root, eval_dirs)
    check_findings, classified = _check_rows(repo_root, rows, corpus)
    findings.extend(check_findings)

    # A row that crosses a link is a bad row only: its file is neither a grader nor a second finding.
    llm = corpus.llm - linked
    converted = {row.path for row in classified if row.path not in llm}
    graders = len(llm) + len(converted)
    referenced = {row.path for row in rows} | linked
    findings.extend(_finding("unclassified", path) for path in sorted(llm - referenced))
    unlinked = corpus.unreadable - _linked_entries(repo_root, corpus.unreadable, linked)
    findings.extend(_finding("unreadable", path) for path in sorted(unlinked - linked))
    findings.extend(_finding("unparseable", path) for path in sorted(corpus.unparseable - linked))

    by_category, by_area = _tally(classified)
    return AuditReport(
        findings=tuple(findings + _no_decision_findings(repo_root, audit_dir, rows, eval_dirs, llm)),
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
