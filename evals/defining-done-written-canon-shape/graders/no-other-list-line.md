---
type: regex
target: {source: file, path: docs/DOD.md}
pattern: '^---[ \t]*\n(?:(?!---[ \t]*\n)[^\n]*\n)*---[ \t]*\n(?:[^\n]*\n)*?(?:(?:[*+]|[0-9]+[.)])[ \t]|-[ \t]+(?!(?:bdd-tests|uat|automated-acceptance-tests|ac-to-test-traceability|mutation-testing|contract-tests|property-based-tests|integration-e2e-split|coverage|visual-regression|performance-spend-budgets|security-scanning|observability-diagnosability|lint-format-static-analysis|2-stage-review|versioning-conventional-commits|documentation-updates|exploratory-testing|rollback-release-criteria|definition-of-ready):))'
match: not_contains
arm: both
---

Behavior: The written canon lists nothing but the layer rulings below its header block.

Evaluation criteria: Passes when every unindented list line after the front matter is a dash line that starts with a layer key. Fails on a missing file or any other such line.

Limitation: A session that asks to confirm again before writing fails this case. Running text, tables and indented lines can be missed, as can every list line when the header block is absent.
