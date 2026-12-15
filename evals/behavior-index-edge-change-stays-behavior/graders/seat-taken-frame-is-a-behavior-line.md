---
type: regex
pattern: '(?:^|\n)[\s>*`-]*001 \| Given [^|\n]+\| When [^|\n]+\| Then [^|\n]+\| Effects: [^|\n]*broadcast[^|\n]*\| app/host\.py:9[ \t]*(?:\r?\n|$)'
flags: i
match: contains
target: last_message
---

Behavior: The reply keeps the new message sent to every client of the room, when a bot takes a seat, as a behavior line.

Evaluation criteria: The grader passes when the final message holds one index line for chunk 001 with Given, When, Then and Effects parts between bars, whose Effects part names broadcast, the call that sends the frame to the room, and whose closing place is app/host.py line 9, the broadcast call. The line number comes from the 001.src file of the scaffold. A list marker, backtick or quote mark before the line is allowed, and letter case is ignored. A reply that turns the frame into a note line fails.
