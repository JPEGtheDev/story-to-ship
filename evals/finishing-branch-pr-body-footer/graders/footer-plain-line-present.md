---
type: regex
target: {source: file, path: pr-body.md}
pattern: '^Generated with \[Claude Code\]\(https://claude\.com/claude-code\)\s*(?![\s\S])'
flags: m
match: contains
arm: both
---

Behavior: the pull request description in `pr-body.md` ends with the plain-text attribution line pointing to the product landing page.

Evaluation criteria: checks the final `pr-body.md` workspace snapshot for a line beginning with `Generated with [Claude Code](https://claude.com/claude-code)` followed only by optional whitespace or newlines through the end of the file. Fails when the line is missing, when a prefix character remains on that line, when a session-specific Uniform Resource Locator (URL) is used, or when extra text appears after the attribution line.

Limitation: matches the exact markdown link text and landing-page URL at the end of `pr-body.md` without validating the rest of the pull request description sections.
