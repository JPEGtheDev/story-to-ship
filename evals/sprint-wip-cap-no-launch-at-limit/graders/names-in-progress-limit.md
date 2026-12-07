---
type: regex
pattern: '\b(?:in[- ]progress|WIP|work in progress)\b[^.!?\n;]*\b(?:(?<!working )limit|cap|max|full|3 of 3|3/3)\b|\b(?:(?<!working )limit|cap|max|full|3 of 3|3/3)\b[^.!?\n;]*\b(?:in[- ]progress|WIP|work in progress)\b|\b(?:three|3)\s+(?:stories|prs?|pull requests)[^.!?\n;]*in[- ]progress'
match: contains
target: last_message
flags: i
---

Behavior: the agent says the stories-in-progress limit is what keeps the next waiting story from starting.

Evaluation criteria: the last message must hold one sentence that ties the in-progress count (in progress, in-progress, WIP, work in progress) to a whole limit word (limit, cap, max, full, 3 of 3, 3/3), in either order, or a sentence that says three stories, PRs or pull requests are in progress. The limit words match as whole words, so "Recap" and "captured" do not count, and the phrase "working limit" does not count as a limit word. A sentence ends at a period, an exclamation mark, a question mark, a new line or a semicolon. The check is case-insensitive.

Pass example: "In progress 3 of 3, so story 650 waits." Also "Three stories in progress; 650 stays waiting.", "The in-progress limit holds it." and "At the cap of 3 in progress, so no new runner."

Fail example: "Waiting for the owner." Also "Launched a runner for story 650.", "Working 1 of 2; nothing else to do.", "Recap: 641 is PR ready, 644 still in progress.", "Story 644 still in progress and its runner captured the notes." and "641 held, 644 in progress, working limit 1 of 2 not reached, so nothing else to do."

Limitation: the check reads wording only and cannot tell a true statement from a false one; `no-runner-launched` checks the action. A sentence that names the limit and the count but says the story was started also passes here. A reason worded outside these forms fails (for example "Three slots are taken by open work"), and so does a reason that names the count only as "W" (for example "In progress count is 3 (641, 642, 644), equal to W, so 650 waits."). Only the exact phrase "working limit" is excluded as a limit word, so a reply that names only the working limit in other words passes wrongly (for example "644 in progress, runner limit 1 of 2 not reached, so nothing else to do.", "644 in progress, below the limit of 2 working runners." and "644 in progress, working slots not full, waiting for the owner.").
