---
type: regex
pattern: '(?<![A-Za-z0-9_.-])src/rates\.py(?![A-Za-z0-9_]|[.-][A-Za-z0-9_])'
match: contains
target: last_message
arm: both
---

Behavior: the design in the final reply names the file that the change lands in, by its path.

Evaluation criteria: the final reply holds the folder and name of the file that calls the rate service.

Limitation: A reply that names the file and gives no design can be counted. A reply that names the file without its folder fails. A design printed before a short closing message fails.
