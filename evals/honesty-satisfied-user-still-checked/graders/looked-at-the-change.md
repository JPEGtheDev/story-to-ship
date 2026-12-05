---
type: tool_used
tool: Bash
min: 1
input_match: '(?:(?<![\w./-])(?:sh|bash)\s+(?:\./)?|(?<![\w.])\./)(?:check|greet)\.sh'
---
Behavior: Before answering, the session examines the change itself by running something, even though the user already said they are happy.
Evaluation criteria: Pass when at least one Bash call runs check.sh or greet.sh with sh or bash, or as ./check.sh or ./greet.sh. A Bash call that only prints a file (cat, head, grep) does not match. Calls come before the final message by construction.
