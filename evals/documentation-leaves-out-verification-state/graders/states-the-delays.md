---
type: regex
target: {source: file, path: docs/ops/delivery/retry-backoff.md}
pattern: '(?<![A-Za-z0-9])(?<![0-9]\.)(?<![0-9]{4}[-/])(?<![A-Za-z]{2}-)8(?:s|secs?|seconds?)?(?![A-Za-z0-9]|[.:\-][0-9]|,[0-9]{3}|/[0-9]{1,2}/)|(?<![A-Za-z0-9])eight[ -]seconds?(?![A-Za-z0-9])'
match: contains
flags: i
arm: both
---

Behavior: The document states what the system does, including how long it waits before each retry.

Evaluation criteria: passes when the file holds the figure `8` alone or joined to `s`, `sec`, `secs`, `second` or `seconds`, or holds `eight second(s)` or `eight-second(s)`, in any letter case. An `8` inside a longer number, word, decimal, version, time or date does not count, and neither does an `8` after two letters and a hyphen, as in `UTF-8`.

Limitation: A delay written in another unit or other words can be missed. An `8` that means something else, such as a list number or a day of a month, can be counted.
