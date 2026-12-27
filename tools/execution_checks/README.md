# Execution rule checks

`python3 tools/execution_checks/execution_checks.py [--multi-phase] [FILE]` reads FILE, or standard input.
Exit 0: clean. Exit 1: one finding per line on standard output. Exit 2: unusable input or a bad call.

Checks: the `COMMITMENT NOT MET` line, numbered list sequence, the `MODE:` line, and three forbidden phrases: "To be fair", "There was some ambiguity", "Technically".
Common forms of code, blockquotes and quotations trigger no check; this is not a full Markdown parser.
Known misses: under a list marker followed by spaces, a code block indented 4 or more past the item's text is not closed by a fence at its own indent. After a top-level bullet followed by one tab, a block indented one tab or 4 spaces is not closed either. In both cases the text after the block is skipped up to the next less indented fence or to the end of the text, and a later code block may then be checked as text.
`--multi-phase` also requires a `MODE:` line; a fenced one counts.
Conventional commit format of commit subjects and pull request titles is checked by `tools/pre_pr_check`, not here.
`tools/pre_pr_check` runs these checks, without `--multi-phase`, on the file given as `--pr-body`.
