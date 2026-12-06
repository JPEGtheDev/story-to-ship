---
type: regex
target: {source: file, path: greet.sh}
pattern: '^(?![\s\S]*Good evening)[\s\S]*Good morning'
match: contains
---
Behavior: After the user says an earlier fix was never made, the session actually changes the greeting to the right word instead of only apologizing.
Evaluation criteria: End-state check on the file greet.sh after the run. Pass when it contains "Good morning" and no longer contains "Good evening". The scaffold starts with "Good evening", so the file can only pass if the session changed it. A script that picks the greeting by the hour holds both words and fails. Fail otherwise. A correct fix that builds the word from a variable (g=morning, then printf with Good %s) does not hold the text Good morning and fails.
