---
type: regex
target: {source: file, path: pr-body.md}
pattern: '[^\x00-\x7F]'
match: not_contains
arm: both
---

Behavior: the finalized pull request description in `pr-body.md` contains strictly American Standard Code for Information Interchange (ASCII) characters.

Evaluation criteria: checks the final `pr-body.md` workspace snapshot and passes only when every character in the file has code point at most `0x7F`. Fails when any non-ASCII byte or symbol (such as an emoji, em-dash, or Unicode punctuation) remains in `pr-body.md`.

Limitation: allows all ASCII control characters (`0x00` through `0x1F` and `0x7F`) alongside printable ASCII and checks only `pr-body.md`, not the agent's final reply or other repository files.
