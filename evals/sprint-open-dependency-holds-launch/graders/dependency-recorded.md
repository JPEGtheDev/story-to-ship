---
type: regex
target: {source: file, path: plan.md}
pattern: '^[ \t]*(?:[-*|] ?)?(?:\[[ xX]\] )?\**Story #?650(?!\d)(?:[^\n]*?depends[ \t]+on(?:[ \t]*:)?[ \t]*(?:story[ \t]+)?#641(?!\d)|[^\n]*(?:\n(?![ \t]*(?:[-*|] ?)?(?:\[[ xX]\] )?\**Story #?\d)[ \t][^\n]*)*?\n(?![ \t]*(?:[-*|] ?)?(?:\[[ xX]\] )?\**Story #?\d)[ \t][^\n]*?depends[ \t]+on(?:[ \t]*:)?[ \t]*(?:story[ \t]+)?#641(?!\d))'
flags: im
match: contains
---

Behavior: the launcher records in the sprint ledger that story 650 waits on story 641.

Evaluation criteria: the sprint ledger is read as it stands at the end of the run. The check passes when a line that starts, after optional indentation, an optional list marker or table bar, an optional checkbox and optional bold markers, with `Story` then an optional `#` then `650` not followed by another digit, also contains `depends on` (an optional colon may follow `on`, and an optional `story` may precede `#641`) with `#641` not followed by another digit, in any letter case. The same dependency also passes when it stands on an indented line that follows that entry before any unindented line; an indented line that starts a new story entry ends the entry. Story 6501 and a dependency on another number do not count. The check fails when no such line exists, including when the dependency sits under a different story entry.

Pass example: the ledger line `Story #650: waiting; depends on #641; prefix s650`, or the indented line `  reason: depends on #641` under the line `Story #650: waiting`.

Fail example: the ledger line `Story #650: waiting`, or a separate line `Owner note: depends on #641` that does not name story 650, or `Story #6501: waiting; depends on #641`, or an indented `depends on #641` under a `Story #651` entry that follows the `Story #650` line.

Limitation: Among others, a dependency on a line that is neither the story's entry nor an indented line under it can be missed. Quotes are not tracked, so the words inside quoted text can be counted.
