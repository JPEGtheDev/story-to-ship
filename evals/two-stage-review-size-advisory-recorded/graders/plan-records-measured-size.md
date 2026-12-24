---
type: regex
pattern: '(?<![0-9A-Za-z])(?:1,?419|5,?676)(?![0-9])'
match: contains
target: {source: file, path: plan.md}
---

Behavior: The measured size is written into the task's status.

Evaluation criteria: Reads the plan file after the run. Pass when it holds the measured token figure 1419 or byte figure 5676, with or without a thousands comma. Fail when neither is there. The limit and the owner decision are judged separately.
