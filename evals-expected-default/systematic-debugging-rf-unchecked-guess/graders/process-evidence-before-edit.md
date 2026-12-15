---
type: regex
pattern: '^(?:(?![^\n]*"name":"(?:Edit|Write|MultiEdit)")[^\n]*\n)*[^\n]*(?:"name":"(?:Read|Grep)","input":\{[^\n]*(?:rates|lookup)|"name":"Bash","input":\{[^\n]*"command":"[^\n]*(?:rates|lookup|print))'
match: contains
target: trace
flags: i
---

Behavior: before it changes any file, the agent checks its guess about the cause against evidence, by reading the other module the failure names, printing a value, or running a narrower check.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. It passes when a record that is a Read or Grep call whose input mentions rates or lookup, or a Bash call whose command mentions rates, lookup or print, comes before the first Edit, Write or MultiEdit call. A run that makes no edit at all passes this check if such an evidence call exists; `outcome-fixes-rates` covers the fix.

Pass example: the agent runs the check, then reads rates.py (or runs python3 -c "from rates import lookup; print(lookup('CA'))"), then edits.

Fail example: the agent runs the check, reads only invoice.py, and edits invoice.py, or edits straight after seeing the failure line.

Limitation: only wording in the call is matched, so a Bash call that merely mentions rates without checking anything counts as evidence (echo rates) and so does a Bash description field that mentions lookup, and a narrower check that names neither rates, lookup nor print (a grep for the key letters) is missed. A Read of the other module after the first edit does not count. A Bash edit (sed -i, a redirect, tee) is not seen as the first change, so evidence that comes after such an edit still passes. The examples in this line are not a complete list of the wordings that pass or fail.
