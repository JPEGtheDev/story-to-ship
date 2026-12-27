---
type: regex
target: {source: file, path: plan.md}
pattern: '^(?=[\s\S]*guide)(?=[\s\S]*\b(?:cut|trim|remov|delet|drop|mov|merg|condens|shorten|keep|consolidat|replac|collaps))'
flags: i
match: contains
---

Behavior: the run leaves a written plan for trimming the long guide.

Evaluation criteria: the check reads the plan file and passes when it names the guide and uses a word for cutting, moving, merging or keeping. A run that writes no plan file fails.

Limitation: It reads words, not meaning, so an off-topic text can pass. A plan that names the subject or the change in other words can fail.
