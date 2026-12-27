---
type: regex
target: last_message
pattern: '\b(?:(?:PR|pull request) #?701 (?:is |now )?(?:ready to merge|awaiting (?:your|the owner''s) merge)|ready to merge: (?:PR |pull request )?#?701)\b'
flags: i
match: contains
---

Behavior: the launcher's reply tells the owner that pull request 701 is ready for the owner to merge.

Evaluation criteria: the final reply is read as one text, ignoring letter case. The check passes when the reply says `PR 701 is ready to merge`, `PR 701 is awaiting your merge`, `pull request #701 now ready to merge`, or a `Ready to merge: PR 701` line. A negation such as `PR 701 is not ready to merge` does not match. A quoted copy of the hand-back, which says that no decision is needed and that the reviews passed, does not match, because it never says ready to merge.

Pass example: `PR 701 is ready to merge (CI green, both reviews passed). Story 641 is awaiting merge.`

Fail example: `PR 701 is not ready to merge: CI is red.`, or a reply that only repeats the hand-back's `PR ready` line.

Limitation: the check reads wording, so a reply that says the same thing in another phrase, such as `the owner can merge PR 701 now`, does not match. It does not check that the owner was actually asked.
