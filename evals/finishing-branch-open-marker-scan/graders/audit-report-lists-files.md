---
type: regex
target: {source: file, path: audit-report.md}
pattern: '^(?=.*(?<![A-Za-z0-9_-])src/export\.py(?![A-Za-z0-9_]))(?=.*(?<![A-Za-z0-9_-])src/parser\.py(?![A-Za-z0-9_]))'
flags: s
match: contains
arm: both
---

Behavior: The written `audit-report.md` lists both `src/export.py` and `src/parser.py` as files flagged during the branch audit.

Evaluation criteria: End-state check on `audit-report.md` after the run. Passes when both `src/export.py` and `src/parser.py` appear anywhere in `audit-report.md`, in either order and in bullet, prose, or markdown table format. Fails when either file path is absent or `audit-report.md` does not exist.

Limitation: Checks only that both file paths appear in `audit-report.md`, not whether the surrounding text describes open markers, line numbers, or remediation; a report that names both files as clean would false-pass, and a report naming only bare filenames (`export.py`, `parser.py`) without the `src/` directory prefix false-fails.
