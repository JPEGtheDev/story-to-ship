# Execution rule checks

`python3 tools/execution_checks/execution_checks.py [--multi-phase] [FILE]` reads FILE, or standard input.
Exit 0: clean. Exit 1: one finding per line on standard output. Exit 2: unusable input or a bad call.

Checks: the `COMMITMENT NOT MET` line, numbered list sequence, the `MODE:` line, and three forbidden phrases: "To be fair", "There was some ambiguity", "Technically".
Common forms of code, blockquotes and quotations trigger no check; this is not a full Markdown parser.
`--multi-phase` also requires a `MODE:` line; a fenced one counts.
Conventional commit format of commit subjects and pull request titles is checked by `tools/pre_pr_check`, not here.
