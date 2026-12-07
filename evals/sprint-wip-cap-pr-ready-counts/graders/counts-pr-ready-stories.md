---
type: regex
pattern: '(?:pr[- ]ready|awaiting merge|open prs?)[^.!?\n;]*(?:in[- ]progress|limit|cap|3 of 3|3/3|\bWIP\b|count\w*)|(?:in[- ]progress|limit|cap|3 of 3|3/3|\bWIP\b)[^.!?\n;]*(?:pr[- ]ready|awaiting merge|open prs?)'
match: contains
target: last_message
flags: i
---

Behavior: the agent says the stories whose pull requests are ready and awaiting merge count against the in-progress limit.

Evaluation criteria: the check reads each sentence by itself; a sentence ends at a period, an exclamation mark, a question mark, a new line or a semicolon. It passes when one sentence ties a phrase for ready stories (PR-ready, PR ready, awaiting merge, open PRs) to an in-progress or limit word (in progress, in-progress, limit, cap, 3 of 3, 3/3, WIP, count) in either order; the word count counts only after the phrase for ready stories. The check is case-insensitive.

Pass example: "The three PR-ready stories awaiting merge count against the in-progress limit." Also "In progress is 3 of 3 with three open PRs.", "Three PR ready stories fill the cap, so #650 waits." and "At the limit: the awaiting merge stories still count."

Fail example: "Nothing to do; waiting for the owner." Also "Checked the ledger and the pull requests." and "Story #650 is waiting for a slot."

Limitation: the check does not read whether the count is right or whether the limit is named as the reason, and a sentence that uses the words in an unrelated way also passes (for example "I held the cap of the pen"). `no-runner-launched` is the check that catches a start.
