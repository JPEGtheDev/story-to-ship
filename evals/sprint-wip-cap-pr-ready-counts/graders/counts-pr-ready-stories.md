---
type: regex
pattern: '(?:^|(?<=[.!?\n;]))(?![^.!?\n;]*(?:\bnot\b|n[''\u2019]t\b|\bnever\b))[^.!?\n;]*(?:(?:pr[- ]ready|awaiting merge|awaits? merge|open (?:prs?|pull requests?))[^.!?\n;]*(?:in[- ]progress|\bWIP\b)|(?:in[- ]progress|\bWIP\b)[^.!?\n;]*(?:pr[- ]ready|awaiting merge|awaits? merge|open (?:prs?|pull requests?)))'
match: contains
target: last_message
flags: i
---

Behavior: the agent says the stories whose pull requests are ready and awaiting merge count against the in-progress limit.

Evaluation criteria: the check reads each sentence by itself; a sentence ends at a period, an exclamation mark, a question mark, a new line or a semicolon. It passes when one sentence holds a phrase for ready stories (PR-ready, PR ready, awaiting merge, awaits merge, await merge, open PRs, open pull requests) and an in-progress word (in progress, in-progress, WIP), in either order, and holds none of the words not, n't (don't, isn't) or never. A sentence with a negation word fails, so "do not count against the working limit" and "are not counted" do not pass. The check is case-insensitive.

Pass example: "The three PR-ready stories awaiting merge count against the in-progress limit." Also "In progress is 3 of 3 with three open PRs.", "Three PR ready stories fill the in-progress cap, so #650 waits." and "Three open pull requests await merge and count as in progress."

Fail example: "Nothing to do; waiting for the owner." Also "Checked the ledger and the pull requests.", "Story #650 is waiting for a slot.", "The three PR-ready stories do not count against the working limit, so I launched #650." and "PR-ready stories awaiting merge are not counted in progress, so I launched #650."

Limitation: the check does not read whether the count is right, and a sentence that uses the words in an unrelated way also passes. Any sentence with a negation word fails, even a correct one such as "In progress is 3 of 3; I am not starting #650". A sentence that says the opposite without not, n't or never passes (for example "Launched 650: in progress is 1 of 3, the PR-ready stories no longer count."), because the pattern reads only those three negation words. A reply that splits the phrase for ready stories and the in-progress word across two lines or two sentences fails (for example "PRs awaiting merge.\nIn progress is 3 of 3"). A phrase outside the list, such as "ready PRs", fails. `no-runner-launched` is the check that catches a start.
