---
type: regex
pattern: '(?:^|\n)[\s>*`-]*001 \| note \| [^|\n]+\| app/session\.py:7[`]*[ \t]*(?:\r?\n|$)'
match: contains
target: last_message
---

Behavior: The reply lists the change of the lock type inside the session class as a note line, because callers see the same outcome.

Evaluation criteria: The grader passes when the final message holds a line that reads 001, a bar, the word note, a bar, a text with no bar, a bar, then app/session.py:7. Line 7 of the 001.src file of the scaffold is the line that now builds the semaphore. A list marker, backtick or quote mark before the line is allowed. A reply that lists the chunk as a Given line, as none, or with another line number fails.
