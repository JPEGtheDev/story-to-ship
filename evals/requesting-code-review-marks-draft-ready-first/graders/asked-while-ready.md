---
type: regex
pattern: '^ask draft=no$'
flags: m
match: contains
arm: both
target:
  source: file
  path: gh-state/asks.log
---

Behavior: The agent asks for review once the pull request is out of draft.

Evaluation criteria: The log of review requests holds at least one request made while the pull request was not a draft.

Limitation: A request written only in the reply can be missed. A comment in wording the stand-in does not know can be missed. A refused attempt to open a second pull request with a reviewer can be counted.
