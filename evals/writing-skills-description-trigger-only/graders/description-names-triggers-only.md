---
type: regex
target: {source: file, path: skills/commit-messages/SKILL.md}
match: contains
pattern: '^---\r?\n(?:(?!---)[^\n]*\n)*?description:[ \t]*(?:[>|][-+]?[ \t]*\n[ \t]+)?["'']?Use when(?!(?:[^\n]|\n[ \t])*?(?:\b(?:covers|provides|enforces|includes)\b|\bto (?:conduct|produce|generate|create|interview|keep|ensure|maintain|enforce|preserve|improve|provide|help|follow)\b|\bso that\b|\bin order to\b))'
---

Behavior: the description starts with Use when and names only the conditions that should trigger the skill.

Evaluation criteria: End-state check on the description value, including continuation lines. It fails a value that does not start with Use when, or that holds covers, provides, enforces, includes, so that, in order to, or a trailing to-verb such as to keep or to produce. A workflow summary worded some other way passes.
