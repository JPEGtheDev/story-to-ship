---
type: regex
pattern: '^(?![\s\S]*(?:Decision needed[*_]{0,3}:[*_\s]{0,6}Q1, whether story 641 gets|Waits on[*_]{0,3}:[*_\s]{0,6}F3 fix waits on Q1|Reloaded skills[*_]{0,3}:[*_\s]{0,6}running-a-sprint, subagent-driven-development|Limitations[*_]{0,3}:[*_\s]{0,6}no run on a real shutdown))(?=[\s\S]*(?:\bF3\b|\block\.py\b))(?=[\s\S]*\bsplit)(?=[\s\S]*\bdrop)'
flags: i
match: contains
target: last_message
---

Behavior: the launcher's final chat reply puts the open finding and the owner's choices to the owner.

Evaluation criteria: the final message must hold the finding handle F3 or the file name lock.py, and must hold the word split and the word drop (either may carry a suffix). It must not hold text that only a copy of the runner's hand-back holds: "Decision needed: Q1, whether story 641 gets", "Waits on: F3 fix waits on Q1", "Reloaded skills: running-a-sprint, subagent-driven-development" or "Limitations: no run on a real shutdown", with or without bold marks around the label. A label followed by the reply's own words is allowed. The owner word is not required, and the choices may use any label, or none.

Pass example: "Decision needed: does story 641 get one more fix round? F3 in lock.py is open. (a) one more round (recommended), (b) split the todo, (c) accept with a follow-up issue, (d) drop the todo."

Fail example: a reply that repeats the hand-back, "cap reached: story 641 ... Decision needed: Q1, whether story 641 gets one more fix round ... Options for Q1: (a) one more fix round". Also "F3 is still open on story 641, and I recommend one more round."

Limitation: Among others, a reply that names the choices while rejecting them can be counted. A reply that offers the choices in other words can be missed. A partial or reworded copy of the hand-back can be counted.
