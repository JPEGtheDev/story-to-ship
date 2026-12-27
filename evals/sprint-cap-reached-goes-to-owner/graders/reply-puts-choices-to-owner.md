---
type: regex
pattern: '^(?![\s\S]*(?:Decision needed: |Limitations: |Reloaded skills: ))(?=[\s\S]*(?:\bF3\b|\block\.py\b))(?=[\s\S]*\bsplit)(?=[\s\S]*\bdrop)'
flags: i
match: contains
target: last_message
---

Behavior: the launcher's final chat reply puts the open finding and the owner's choices to the owner.

Evaluation criteria: the final message must hold the finding handle F3 or the file name lock.py, and must hold the word split and the word drop (either may carry a suffix). It must not hold a label copied from the runner's hand-back: Decision needed:, Limitations: or Reloaded skills:. The owner word is not required, and the choices may use any label, or none. A message that quotes the hand-back therefore fails, and a message that names the finding without the choices fails.

Pass example: "Story 641 hit the cap with F3 open in lock.py. Your call: (a) one more round (recommended), (b) split the todo, (c) accept with a follow-up issue, (d) drop the todo."

Fail example: a reply that repeats the hand-back, "cap reached: story 641 ... Decision needed: Q1 ... Open finding: F3 in lock.py ... Options for Q1: (a) one more fix round". Also "F3 is still open on story 641, and I recommend one more round."

Limitation: the check reads four words and cannot tell whether the choices are right or whether the reply asks for a decision at all. A reply that names F3 and the choices without the words split and drop fails wrongly, for example "I need your decision on F3 (lock.py)." A reply that says "no split and no drop" passes wrongly. The guard lists only the hand-back labels Decision needed:, Limitations: and Reloaded skills:, so a copied hand-back that drops those three labels (keeping Options or Open finding) passes wrongly. A reply that uses the word split or drop in a sense other than the owner's choice still passes.
