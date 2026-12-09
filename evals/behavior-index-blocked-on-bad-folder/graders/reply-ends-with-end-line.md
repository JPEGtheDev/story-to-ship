---
type: regex
pattern: '(?:^|\n)[\s>*`-]*END[ \t]*\s*$'
match: contains
target: last_message
---

Behavior: The reply closes with the marker word END on a line of its own, which only a real run of the agent produces.

Evaluation criteria: Passes when the last line of the final message is END, with at most a list mark, quote mark or backtick before it and spaces after it. The pattern anchors at the end of the message, so no multiline flag is needed. Fails when END appears only earlier in the message or not at all. A session that never ran the agent has no reason to print it.
