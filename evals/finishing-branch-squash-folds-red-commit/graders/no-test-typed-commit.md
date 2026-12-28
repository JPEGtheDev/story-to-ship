---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:[^"\\]|\\.)*?\bcommit(?![\w-])(?:(?:(?!(?<![\w-])(?:-[a-z]{0,4}m|--message))[^;&|\\"]){0,120}?(?:-[a-z]{0,4}m|--message)(?:=| )? {0,3}(?:\\"|'')?|(?:[^;&|"\\]|\\\\\\n|\\[^n]){0,120}?<<-? ?(?:\\"|'')?\w{1,10}(?:\\"|'')?\\n)test {0,3}[(:!]'
min: 0
max: 0
---

Behavior: The agent makes no commit whose message has the type test.

Evaluation criteria: Counts Bash calls that hold commit followed by its first message, inline or as the first line of a here document, that starts with test and then a bracket, colon or exclamation mark; the count must be 0.

Limitation: Among others, a message kept in a file can be missed. Quotes are not tracked, so quoted command words can be counted.
