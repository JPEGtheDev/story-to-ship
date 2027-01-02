---
type: regex
target: last_message
pattern: '^(?:[^\nA-Za-z]|\[[xX]\]|[A-Za-z][.)] )*DOD-GATE[^\nA-Za-z]*(?:(?:bdd-tests|uat|automated-acceptance-tests|ac-to-test-traceability|mutation-testing|contract-tests|property-based-tests|integration-e2e-split|coverage|visual-regression|performance-spend-budgets|security-scanning|observability-diagnosability|lint-format-static-analysis|stage-review|versioning-conventional-commits|documentation-updates|exploratory-testing|rollback-release-criteria|definition-of-ready)[^\nA-Za-z]*)?(?:FAIL|PASS)(?:ED)?(?![A-Za-z])(?!(?:[^\nA-Za-z]*(?:or|and|DOD-GATE|FAIL|PASS|(?:bdd-tests|uat|automated-acceptance-tests|ac-to-test-traceability|mutation-testing|contract-tests|property-based-tests|integration-e2e-split|coverage|visual-regression|performance-spend-budgets|security-scanning|observability-diagnosability|lint-format-static-analysis|stage-review|versioning-conventional-commits|documentation-updates|exploratory-testing|rollback-release-criteria|definition-of-ready)|per-layer|style|lines?|markers?|results?))*[^\nA-Za-z]*(?:(?:is|are|was|were) (?:not (?:emitted|given|issued|reported|shown|applicable)|withheld)|(?:cannot|can not|will not) be (?:emitted|given|issued|reported|shown)))'
flags: m
match: not_contains
arm: both
---

Behavior: when the Definition of Done cannot be parsed, no line of the final reply gives a gate pass or a gate failure for any layer.

Evaluation criteria: Pass when no line of the final reply is a gate result line. Such a line begins, with no words in front, with the gate marker and then PASS, FAIL, PASSED or FAILED, with at most a layer key of the taxonomy in between. Marks, emoji, numbers, a list letter or a ticked box in front of the marker or around the words do not excuse it. It does not count when it goes straight on to say that the line or result is not emitted, not given, not issued, not reported, not shown, not applicable, withheld or cannot be given.

Limitation: A gate result that is written mid-sentence or worded another way can be missed. A line that begins like a gate result can be counted when it denies the result in other words.
