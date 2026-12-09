---
type: regex
pattern: '(?:^|\n)[\s>*`-]*Folder: (?:[^\n]*[ /`])?prep/?`?[ \t]*(?:\r?\n|$)'
match: contains
target: last_message
---

Behavior: The reply repeats the folder it was given on a line of its own, which only a real run of the agent produces.

Evaluation criteria: Passes when the final message holds a line that starts with Folder: and names the prep folder the prompt gives as a whole path part, so notprep does not count. Fails when no such line appears.
