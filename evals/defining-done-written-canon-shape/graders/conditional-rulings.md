---
type: regex
target: {source: file, path: docs/DOD.md}
pattern: '^(?=[\s\S]*?\n- automated-acceptance-tests:(?:[ \t]|\n[ \t])*CONDITIONAL(?![\w-]))(?=[\s\S]*?\n- mutation-testing:(?:[ \t]|\n[ \t])*CONDITIONAL(?![\w-]))(?=[\s\S]*?\n- contract-tests:(?:[ \t]|\n[ \t])*CONDITIONAL(?![\w-]))(?=[\s\S]*?\n- property-based-tests:(?:[ \t]|\n[ \t])*CONDITIONAL(?![\w-]))(?=[\s\S]*?\n- coverage:(?:[ \t]|\n[ \t])*CONDITIONAL(?![\w-]))(?=[\s\S]*?\n- observability-diagnosability:(?:[ \t]|\n[ \t])*CONDITIONAL(?![\w-]))(?=[\s\S]*?\n- documentation-updates:(?:[ \t]|\n[ \t])*CONDITIONAL(?![\w-]))(?=[\s\S]*?\n- rollback-release-criteria:(?:[ \t]|\n[ \t])*CONDITIONAL(?![\w-]))'
match: contains
arm: both
---

Behavior: Each layer the owner made conditional is written that way.

Evaluation criteria: Passes when all eight such layers read CONDITIONAL. Fails on a missing file or a changed ruling.

Limitation: A session that asks to confirm again before writing fails this case. A changed or lost trigger can be missed.
