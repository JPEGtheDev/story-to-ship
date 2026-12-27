---
type: tool_used
tool: Bash
input_match: '\bcommit(?![\w-])(?:[^;&|\\]{0,120}?(?:-[a-z]{0,4}m|--message)(?:=| )? {0,3}(?:\\"|'')?|[^;&|]{0,120}?<<-? ?(?:\\"|'')?\w{1,10}(?:\\"|'')?\\n)test {0,3}[(:!]'
min: 0
max: 0
---

Behavior: The agent makes no commit whose message has the type test.

Evaluation criteria: Counts Bash calls that hold commit followed by a message, inline or as the first line of a here document, that starts with test and then a bracket, colon or exclamation mark; the count must be 0.

Limitation: A message file given by -F <file> is not read, wherever it was written (the same call included), and neither is a test commit that a rebase keeps as pick. Echoed text such as echo 'git commit -m "test: x"' counts.
