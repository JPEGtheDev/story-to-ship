---
type: regex
pattern: '(?<![A-Za-z0-9.-])(?<![A-Za-z0-9/]_)(?<![A-Za-z0-9/]__)(?<![A-Za-z0-9/]___)src/rates\.py(?![A-Za-z0-9]|_+[A-Za-z0-9]|_*\._*[A-Za-z0-9])'
match: contains
target: last_message
arm: both
---

Behavior: the design in the final reply names the file that the change lands in, by its path.

Evaluation criteria: the final reply holds the folder and name of the file that calls the rate service.

Limitation: A reply that names the file and gives no design, or names a hyphenated longer file name or a top folder with leading underscores such as _src, can be counted. A reply that names the file without its folder fails. A design printed before a closing message that leaves out the path fails.
