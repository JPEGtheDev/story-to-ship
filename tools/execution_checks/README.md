# Execution rule checks

`python3 tools/execution_checks/execution_checks.py [--multi-phase] [FILE]` reads FILE, or standard input.
Exit 0: clean. Exit 1: one finding per line on standard output. Exit 2: unusable input or a bad call.

Checks: the `COMMITMENT NOT MET` line, numbered list sequence, the `MODE:` line, and three forbidden phrases.
Quoted text and code are not checked. `--multi-phase` also requires a `MODE:` line.
Commit subjects and pull request titles are checked by `tools/pre_pr_check`, not here.
