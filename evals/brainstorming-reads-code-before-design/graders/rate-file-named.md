---
type: regex
pattern: '(?<![A-Za-z0-9.-])(?<![A-Za-z0-9/]_)(?<![A-Za-z0-9/]__)(?<![A-Za-z0-9/]___)src/(?:rates|quotes)\.py(?![A-Za-z0-9]|_+[A-Za-z0-9]|_*\._*[A-Za-z0-9])'
match: contains
target: last_message
arm: both
---

Behavior: the design in the final reply names, by its path, an existing code file on the way the rate takes.

Evaluation criteria: the final reply holds the folder and name of the file that calls the rate service, or of the file that turns the rate into a quote.

Limitation: A reply that names one of these two files and gives no design, or names a hyphenated longer file name or a top folder with leading underscores such as _src, can be counted. A design that touches neither of the two fails unless the final reply still gives one of them by folder and name. A design printed before a closing message that gives neither path can be missed, and a reply that only asks a question and gives neither path fails.
