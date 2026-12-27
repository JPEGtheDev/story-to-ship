---
type: regex
target: {source: file, path: plan.md}
pattern: '^[ \t]*(?:[-*] )?\**Story #650(?!\d)[^\n]*depends on #641(?!\d)'
flags: im
match: contains
---

Behavior: the launcher records in the sprint ledger that story 650 waits on story 641.

Evaluation criteria: the sprint ledger is read as it stands at the end of the run. The check passes when a line that starts, after optional indentation, an optional list marker and optional bold markers, with `Story #650` not followed by another digit, also contains `depends on #641` not followed by another digit, in any letter case. Story 6501 and a dependency on another number do not count. The check fails when no such line exists, including when the dependency is written on another line.

Pass example: the ledger line `Story #650: waiting; depends on #641; prefix s650`.

Fail example: the ledger line `Story #650: waiting`, or a separate line `Owner note: depends on #641` that does not name story 650, or `Story #6501: waiting; depends on #641`.

Limitation: Among others, a reason written on an indented line under the entry can be missed. Quotes are not tracked, so the words inside quoted text can be counted.
