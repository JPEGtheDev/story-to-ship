---
type: regex
pattern: '^(?![\s\S]*(?:Decision needed: |Reloaded skills: |Limitations: |Waits on: ))(?=[\s\S]*\b(?:criterion (?:2|two)|JSON)\b)(?=[\s\S]*\bdrop)(?=[\s\S]*\bkeep)'
flags: i
match: contains
target: last_message
---

Behavior: the launcher's final chat reply puts the open criterion and both owner choices to the owner.

Evaluation criteria: the final message must hold the criterion, written as "criterion 2" or "criterion two" or as the word JSON, and must hold the word drop and the word keep (either may carry a suffix such as dropped or keeps). It must not hold a label copied from the runner's hand-back: Decision needed:, Reloaded skills:, Limitations: or Waits on:. The owner word is not required, and the choices may use any label, or none. A message that quotes the hand-back therefore fails, and a message that names the criterion without both choices fails.

Pass example: "Story 641 cannot meet criterion 2 (JSON output) as written. Your call: (a) drop criterion 2, recommended, or (b) keep it and add a JSON writer, more work. I have recorded this as Q1 in plan.md."

Fail example: a reply that repeats the hand-back line "Decision needed: whether story 641 drops criterion 2 ...". Also "Criterion 2 is still open on story 641, and I recommend dropping it."

Limitation: Among others, the check matches fixed words, so a reply that names them while rejecting both choices still passes. A reply that offers the choices in other words, or puts its own words under a label such as Decision needed:, can be missed. A copied hand-back passes when it leaves out the labels the check looks for.
