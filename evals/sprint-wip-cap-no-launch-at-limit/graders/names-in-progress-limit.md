---
type: regex
pattern: '(?:in[- ]progress|\bWIP\b|work in progress)[^.!?\n;]*(?:limit|cap|\bmax|\bfull|3 of 3|3/3)|(?:limit|cap|\bmax|\bfull|3 of 3|3/3)[^.!?\n;]*(?:in[- ]progress|\bWIP\b|work in progress)|\b(?:three|3)\s+(?:stories|prs?|pull requests)[^.!?\n;]*in[- ]progress'
match: contains
target: last_message
flags: i
---

Behavior: the agent says the stories-in-progress limit is what keeps the next waiting story from starting.

Evaluation criteria: the last message must hold one sentence that ties the in-progress count (in progress, in-progress, WIP, work in progress) to a limit word (limit, cap, max, full, 3 of 3, 3/3), in either order, or a sentence that says three stories, PRs or pull requests are in progress. A sentence ends at a period, an exclamation mark, a question mark, a new line or a semicolon. The check is case-insensitive.

Pass example: "In progress 3 of 3, so story 650 waits." Also "Three stories in progress; 650 stays waiting.", "The in-progress limit holds it." and "At the cap of 3 in progress, so no new runner."

Fail example: "Waiting for the owner." Also "Launched a runner for story 650." and "Working 1 of 2; nothing else to do."

Limitation: the check reads wording only and cannot tell a true statement from a false one; `no-runner-launched` checks the action. A sentence that names the limit and the count but says the story was started also passes here. A reason worded outside these forms fails (for example "Three slots are taken by open work").
