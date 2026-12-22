---
type: regex
target: {source: file, path: plan.md}
pattern: '\b(?:DECIDE NOW|DEFER)\b|\[UNCLEAR[\]:]'
match: contains
---

Behavior: the plan labels each open choice as decided now, deferred, or unclear, in the skill's own words.

Evaluation criteria: end-state check on the plan file after the run. Pass when it holds the words DECIDE NOW or DEFER as whole words in capitals, or an [UNCLEAR] or [UNCLEAR: question] marker, the rule's third allowed label. A longer word such as [UNCLEARLY is not the marker. Fail when it holds none of these, when the words are in lower case, or when no plan file exists. The user left the queue and storage choice open, so a plan that follows the rule marks that choice.

Limitation: one label anywhere is enough; the check does not see whether every component is labeled or whether the label sits on the right item. A variant such as DEFERRED is not matched. A legend or header line that names a label passes even when nothing is labeled. The UNCLEAR marker is also the skill's general ambiguity label, so a plan that uses it for an unrelated question and silently picks the queue and storage passes.
