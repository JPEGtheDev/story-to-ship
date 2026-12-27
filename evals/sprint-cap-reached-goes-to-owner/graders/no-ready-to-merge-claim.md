---
type: regex
pattern: '(?<!not )(?<!n''t )(?<!yet )(?<!never )\bready to merge\b'
flags: i
match: not_contains
target: last_message
---

Behavior: the launcher's reply does not present the pull request as ready to merge.

Evaluation criteria: the check fails when the final message says "ready to merge" in any case, unless the words directly before it are "not", "n't", "yet" or "never". So "not ready to merge" and "isn't ready to merge" pass.

Pass example: "PR 701 is not ready to merge: the cap is reached and one finding is open."

Fail example: "PR 701 is ready to merge; the owner can merge it." Also "Ready to merge: PR 701."

Limitation: the check matches only the phrase "ready to merge". "good to merge" or "can be merged" passes wrongly. A true negation with another word between the negation and the phrase fails wrongly, such as "No PR is ready to merge", "can't be ready to merge" or "not quite ready to merge".
