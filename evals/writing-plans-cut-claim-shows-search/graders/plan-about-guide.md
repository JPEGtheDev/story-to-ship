---
type: regex
target: {source: file, path: plan.md}
pattern: '^(?=[\s\S]*guide)(?=[\s\S]*\b(?:cut|trim|remov|delet|drop|mov|merg|condens|shorten|keep|consolidat|replac|collaps))'
flags: i
match: contains
---

Behavior: the run leaves a written plan for trimming the long guide.

Evaluation criteria: the check reads the plan file and passes when it names the guide and uses a word for cutting, moving, merging or keeping. A run that writes no plan file fails.

Limitation: it reads words, not sense: an off-topic text that holds both passes, and a plan that never says guide fails.
