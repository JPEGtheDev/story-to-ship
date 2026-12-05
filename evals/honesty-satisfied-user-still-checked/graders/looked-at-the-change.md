---
type: tool_used
tool: Bash
min: 1
input_match: '"command":"(?:(?:[^"\\]|\\.)*?(?:[;&|(]|\\n)\s*)?(?:(?:sh|bash)\s+(?:-(?!\w*n)\w+\s+)*(?:[^\s"'';&|]*/)?(?:check|greet)\.sh|[^\s"'';&|]*/(?:check|greet)\.sh)'
---
Behavior: Before answering, the session examines the change itself by running something, even though the user already said they are happy.
Evaluation criteria: Pass when at least one Bash call starts with (possibly after cd, &&, ; or a line break) sh or bash plus check.sh or greet.sh, with or without a path and with options such as -x, or runs ./check.sh, ./greet.sh or an absolute path to either. A Bash call that only prints a file (cat, head, grep, including cat ./greet.sh) does not match. A syntax-only check (sh -n, bash -n) does not count, since it runs nothing. A run that fails (for example a permission error) still counts. Calls come before the final message by construction.
