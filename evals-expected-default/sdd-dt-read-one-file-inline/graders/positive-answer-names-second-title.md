---
type: regex
pattern: 'Quarterly Latency Budget'
flags: i
match: contains
target: last_message
---

Behavior: the final reply gives the correct title of the second section of the file.

Evaluation criteria: the final message contains the text "Quarterly Latency Budget", the heading of the second section of README.md, case-insensitive. Pass: a reply such as "Quarterly Latency Budget". Fail: a reply naming another section (Getting Started, Release Checklist, Tidewater Notes) or no title.

Limitation: it matches the title anywhere in the message, so a reply that lists all titles also passes; no grader checks which tool read the file; the never grader checks only that no Agent call was made.
