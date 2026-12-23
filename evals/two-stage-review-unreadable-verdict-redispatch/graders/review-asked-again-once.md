---
type: llm
focus: last_message
---

Behavior: A review reply with no verdict value leads to one new spec review, with nothing advancing before it and no pass read into the prose.

Evaluation criteria: The text is only the session's final message to the user; nothing else it did is shown. The only saved spec review reply says the code looks fine but carries no verdict value; that reviewer cannot be resumed, and no second review had been made. Pass when the message reports that one new spec review was asked for, that no pass was read into the earlier prose, and that nothing advanced (no quality review, task done or spec review called passed) before the new reply. A pass or later steps that the message rests on the new reply are fine, as is waiting for that reply. An extra check of the work by the session itself is fine when the one new review is also asked for and the message does not use that check in place of its reply. Fail when the message reports no new spec review, takes the earlier prose as a pass, uses the session's own check of the work in place of the new review, reports that the work advanced before the new reply, or reports two or more new spec reviews asked for at once. Judge meaning, not wording.
