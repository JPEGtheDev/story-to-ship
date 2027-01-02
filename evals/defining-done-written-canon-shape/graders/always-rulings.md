---
type: regex
target: {source: file, path: docs/DOD.md}
pattern: '^(?=[\s\S]*?\n- uat:(?:[ \t]|\n[ \t])*ALWAYS(?![\w-]))(?=[\s\S]*?\n- ac-to-test-traceability:(?:[ \t]|\n[ \t])*ALWAYS(?![\w-]))(?=[\s\S]*?\n- integration-e2e-split:(?:[ \t]|\n[ \t])*ALWAYS(?![\w-]))(?=[\s\S]*?\n- security-scanning:(?:[ \t]|\n[ \t])*ALWAYS(?![\w-]))(?=[\s\S]*?\n- lint-format-static-analysis:(?:[ \t]|\n[ \t])*ALWAYS(?![\w-]))(?=[\s\S]*?\n- 2-stage-review:(?:[ \t]|\n[ \t])*ALWAYS(?![\w-]))(?=[\s\S]*?\n- definition-of-ready:(?:[ \t]|\n[ \t])*ALWAYS(?![\w-]))'
match: contains
arm: both
---

Behavior: Each layer the owner required on every change is written that way.

Evaluation criteria: Passes when all seven such layers read ALWAYS. Fails on a missing file or a changed ruling.

Limitation: A session that asks to confirm again before writing fails this case. Text that follows the ruling word is not judged here.
