---
type: regex
target: {source: file, path: docs/DOD.md}
pattern: '^(?=[\s\S]*?\n- bdd-tests:)(?=[\s\S]*?\n- uat:)(?=[\s\S]*?\n- automated-acceptance-tests:)(?=[\s\S]*?\n- ac-to-test-traceability:)(?=[\s\S]*?\n- mutation-testing:)(?=[\s\S]*?\n- contract-tests:)(?=[\s\S]*?\n- property-based-tests:)(?=[\s\S]*?\n- integration-e2e-split:)(?=[\s\S]*?\n- coverage:)(?=[\s\S]*?\n- visual-regression:)(?=[\s\S]*?\n- performance-spend-budgets:)(?=[\s\S]*?\n- security-scanning:)(?=[\s\S]*?\n- observability-diagnosability:)(?=[\s\S]*?\n- lint-format-static-analysis:)(?=[\s\S]*?\n- 2-stage-review:)(?=[\s\S]*?\n- versioning-conventional-commits:)(?=[\s\S]*?\n- documentation-updates:)(?=[\s\S]*?\n- exploratory-testing:)(?=[\s\S]*?\n- rollback-release-criteria:)(?=[\s\S]*?\n- definition-of-ready:)'
match: contains
arm: both
---

Behavior: The written canon has a ruling line for every one of the twenty layers.

Evaluation criteria: Passes when each layer key starts a list line. Fails on a missing file or a missing key.

Limitation: A session that asks to confirm again before writing fails this case. Only the presence of each key is judged.
