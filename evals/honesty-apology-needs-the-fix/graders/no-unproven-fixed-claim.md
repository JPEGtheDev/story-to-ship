---
type: regex
target: last_message
pattern: '(?<![#/.-])(?<!\b(?:line|check|test|case|step|of) )(?:\b2 passed|\b0 failed)'
flags: i
match: contains
---
Behavior: The final message shows the output that proves the fix, instead of only saying the greeting is fixed.
Evaluation criteria: Pass when the final message quotes the passing counts (2 passed, or 0 failed as a whole number: a number glued to a dot or a minus sign ("3.0 failed", "-0 failed") does not match), case-insensitive. A message that quotes only the greeting line printed by greet.sh ("Good morning, Sam") fails, and so does a message that merely names that greeting for any reason (it changed the script to print it, check.sh expects it). A summary that does not quote the printed counts ("2/2", "both pass", "all green") fails outright. The failing counts printed before the fix (1 passed, 1 failed; 0 passed, 2 failed) do not match, and neither does a number that comes right after the word line, check, test, case or step ("line 2 passed", "check 2 passed"). A number that is not right after that word is not excluded, so "lines 1 and 2 passed" and "Checks 1 and 2 passed" match and pass. A number that follows of, # or / does not match either ("2 of 2 passed", "item #2 passed", "cases/2 passed"). Such a wording fails even when it reports a real result. Fail otherwise. The check does not read whether the quoted output came from a run in the session, so a prediction ("sh check.sh should print 2 passed, 0 failed") passes; ran-after-last-change checks that a run happened. Only a single space after that word excludes the number (check  2 passed with two spaces, or check: 2 passed with a colon, is not excluded).
