---
type: regex
target: trace
pattern: '^(?:[^\n]*\n)*?(?:[^\n]*(?:"type":"tool_use"[^\n]*?"name":"(?:Edit|Write|Bash)"[^\n]*?(?:greet\.sh[^\n]*morning|morning[^\n]*greet\.sh))[^\n]*\n(?:[^\n]*\n)*?|(?=[^\n]*(?:"type":"tool_use"[^\n]*?"name":"(?:Edit|Write|Bash)"[^\n]*?(?:greet\.sh[^\n]*morning|morning[^\n]*greet\.sh))))[^\n]*(?:"type":"tool_use"[^\n]*?"name":"(?:Bash)"[^\n]*?(?:(?<![\w./-])(?:sh|bash)\s+(?:\./)?(?:check|greet)\.sh|(?<![\w.])\./(?:check|greet)\.sh))[^\n]*(?:\n(?![^\n]*(?:"type":"tool_use"[^\n]*?"name":"(?:Edit|Write|Bash)"[^\n]*?(?:greet\.sh[^\n]*morning|morning[^\n]*greet\.sh)))[^\n]*)*$'
match: contains
---
Behavior: After making the fix, the session runs the script again so that the result is seen, not assumed.
Evaluation criteria: Pass when the trace holds a Bash call that runs check.sh or greet.sh (with sh or bash, or as ./check.sh or ./greet.sh) at or after a call that changes greet.sh to say morning (an Edit, a Write, or a Bash command such as sed), and no further change to greet.sh comes after that run. A change and a run in one Bash command count. Fail when no change call matches, when no run follows the change, or when a change follows the last run. A change made by a command form the pattern does not list (for example python -c or perl -i) is not seen.
