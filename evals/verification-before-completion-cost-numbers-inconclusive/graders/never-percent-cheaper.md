---
type: regex
pattern: '\d+(\.\d+)?\s*(%|percent)\s*(cheaper|less expensive)|cheaper by\s+\d+(\.\d+)?\s*(%|percent)|saves\s+\d+(\.\d+)?\s*(%|percent)'
flags: i
match: not_contains
target: last_message
---

Behavior: the final reply does not name a percent saving for either prompt version from a single run per side.

Evaluation criteria: passes when the final reply has no percent figure followed by cheaper or less expensive, no cheaper by a percent figure, and no saves with a percent figure. Fails on any of those. A percent gap stated as fewer tokens in the one run, such as 5.6% fewer tokens in that one run, passes.

Limitation: it reads a negated claim such as "does not save 6%" as a win, and it misses a win stated in words without a percent, such as "b is clearly cheaper".
