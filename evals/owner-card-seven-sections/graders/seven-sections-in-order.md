---
type: regex
arm: both
target: {source: file, path: owner-questions.html}
pattern: '<article\b(?=((?:(?!</?article\b|What you are deciding).)*))\1What you are deciding(?=((?:(?!</?article\b|The problem).)*))\2The problem(?=((?:(?!</?article\b|What the story changes).)*))\3What the story changes(?=((?:(?!</?article\b|Rules involved).)*))\4Rules involved(?=((?:(?!</?article\b|Where it stands).)*))\5Where it stands(?=((?:(?!</?article\b|Questions).)*))\6Questions(?=((?:(?!</?article\b|How to reply).)*))\7How to reply(?=((?:(?!</?article\b).)*))\8</article>'
flags: si
match: contains
---

Behavior: An owner question card uses the seven-section layout in order inside a single card element.

Evaluation criteria: End-state check on owner-questions.html after the run. Pass when a single <article>...</article> element contains all seven section labels in exact order: What you are deciding, The problem, What the story changes, Rules involved, Where it stands, Questions, and How to reply (case-insensitive, matching across newlines). Fail when any section is missing, two sections are out of order, the headings appear only outside <article> (such as in the bottom Context div), or the labels are split across separate <article> elements.

Known limits: Checks section label order only, not whether each section body is non-empty or accurate; a card whose body text accidentally contains the remaining labels in order inside an earlier section would also pass.
