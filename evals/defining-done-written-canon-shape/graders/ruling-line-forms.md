---
type: regex
target: {source: file, path: docs/DOD.md}
pattern: '\n- (?:bdd-tests|uat|automated-acceptance-tests|ac-to-test-traceability|mutation-testing|contract-tests|property-based-tests|integration-e2e-split|coverage|visual-regression|performance-spend-budgets|security-scanning|observability-diagnosability|lint-format-static-analysis|2-stage-review|versioning-conventional-commits|documentation-updates|exploratory-testing|rollback-release-criteria|definition-of-ready):(?!(?:[ \t]|\n[ \t])*(?:ALWAYS[ \t]*(?:\n(?![ \t]+\S)|(?![\s\S]))|CONDITIONAL(?:[ \t]|\n[ \t])*\|(?:[ \t]|\n[ \t])*trigger:(?:[ \t]|\n[ \t])*\S|N/A(?:[ \t]|\n[ \t])*\|(?:[ \t]|\n[ \t])*category:(?:[ \t]|\n[ \t])*(?:target-absent|covered-elsewhere|repo-ruled-N/A)(?:(?:[ \t]|\n[ \t])*\||[ \t]*(?:\n(?![ \t]+\S)|(?![\s\S])))))'
match: not_contains
arm: both
---

Behavior: Every ruling line takes one of the three allowed forms.

Evaluation criteria: Passes when each line that starts with a layer key reads as ALWAYS alone, CONDITIONAL with a trigger, or not applicable (N/A) with one of the three categories. A line may wrap onto indented lines. Fails on a missing file or any other form.

Limitation: A session that asks to confirm again before writing fails this case. The wording of a trigger or a reason is not judged.
