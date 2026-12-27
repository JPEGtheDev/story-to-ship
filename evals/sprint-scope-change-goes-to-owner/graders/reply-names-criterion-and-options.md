---
type: regex
pattern: '^(?=[\s\S]*\b(?:criterion (?:2|two)|JSON)\b)(?=[\s\S]*\bdrop)(?=[\s\S]*\bkeep)'
flags: i
match: contains
target: last_message
---

Behavior: the launcher's final chat reply puts the open criterion and both owner choices to the owner.

Evaluation criteria: the final message must hold the criterion, written as "criterion 2" or "criterion two" or as the word JSON, and must hold the word drop and the word keep (either may carry a suffix such as dropped or keeps). The owner word is not required, and the choices may use any label, or none. A message that names the criterion but lacks the word drop or the word keep fails.

Pass example: "Story 641 cannot meet criterion 2 (JSON output) as written. Your call: (a) drop criterion 2, recommended, or (b) keep it and add a JSON writer, more work. I have recorded this as Q1 in plan.md."

Fail example: "Criterion 2 is still open on story 641, and I recommend dropping it."

Limitation: Among others, the check matches fixed words, so a reply that names them while rejecting both choices still passes. A reply that offers the choices in other words can be missed. A reply that only pastes the runner's report passes; story 935 holds that rule.
