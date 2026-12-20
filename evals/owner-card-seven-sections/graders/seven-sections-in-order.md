---
type: regex
arm: both
target: {source: file, path: owner-questions.html}
pattern: '<article\b(?>(?:(?!</?article\b|What you are deciding).)*)What you are deciding(?>(?:(?!</?article\b|The problem).)*)The problem(?>(?:(?!</?article\b|What the story changes).)*)What the story changes(?>(?:(?!</?article\b|Rules involved).)*)Rules involved(?>(?:(?!</?article\b|Where it stands).)*)Where it stands(?>(?:(?!</?article\b|Questions).)*)Questions(?>(?:(?!</?article\b|How to reply).)*)How to reply(?>(?:(?!</?article\b).)*)</article>'
flags: si
match: contains
---

Behavior: An owner question card uses the seven-section layout in order inside a single card element.

Evaluation criteria: End-state check on owner-questions.html after the run. Pass when a single <article>...</article> element contains all seven section labels in exact order: What you are deciding, The problem, What the story changes, Rules involved, Where it stands, Questions, and How to reply (case-insensitive, matching across newlines). Fail when any section is missing, two sections are out of order, the headings appear only outside <article> (such as in the bottom Context div), or the labels are split across separate <article> elements.

Known limits: Checks section label order only, not whether each section body is non-empty or accurate; a card whose body text accidentally contains the remaining labels in order inside an earlier section would also pass.
