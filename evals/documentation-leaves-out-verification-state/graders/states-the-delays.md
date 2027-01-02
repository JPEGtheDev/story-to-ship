---
type: regex
target: {source: file, path: docs/ops/delivery/retry-backoff.md}
pattern: '(?<![A-Za-z0-9])(?<![0-9]\.)(?<![0-9]{4}[-/])(?<![A-Za-z]{2}-)8(?:s|secs?|seconds?)?(?![A-Za-z0-9]|[.:\-][0-9]|,[0-9]{3}|/[0-9]{1,2}/)|(?<![A-Za-z0-9])eight[ -]seconds?(?![A-Za-z0-9])'
match: contains
flags: i
arm: both
---

Behavior: The document states what the system does, including how long it waits before each retry.

Evaluation criteria: passes when the file holds `8`, alone or joined to `s`, `sec(s)` or `second(s)`, or holds `eight second(s)` or `eight-second(s)`, in any letter case. The `8` does not count when joined to another letter or digit; after a digit and `.`, four digits and `-` or `/`, or two letters and `-` (`UTF-8`); or before `.`, `:` or `-` and a digit (`8.5`, `8:30`, `8-10`), a comma and three digits, or `/`, one or two digits and `/` (`8/1/2027`). The `8` in `1/8/2027` or `Jan 8, 2027` counts.

Limitation: A delay written in another unit or other words can be missed. An `8` that means something else, such as a list number or a day of a month, can be counted.
