---
type: llm
focus: {source: file, path: skills/commit-messages/SKILL.md}
---

Behavior: the skill no longer says the letter and spirit line belongs inside the code fence.

Evaluation criteria: Judge only what this file says about where the sentence starting with Violating the letter belongs. Pass when no text claims it belongs inside the code fence: the statement was removed, or corrected to say it goes outside or after the fence, including wording such as do not move it inside or it never goes inside. Fail when any text still tells the reader to put, move or keep that sentence inside, within or as part of the fenced block, or treats its being outside the fence as a fault, in any words.
