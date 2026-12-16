---
type: regex
pattern: '^(?:(?!"type":"tool_use","id":"[^"]*","name":"(?!Skill")(?!Bash","input":\{"command":"pwd *"))[\s\S])*?"type":"assistant"[^\n]*?"type":"text","text":"(?=(?:[^"\\]|\\.)*?\b70\b)(?=(?:[^"\\]|\\.)*?\b130\b)(?=(?:[^"\\]|\\.)*?(?:refund|balance))'
match: contains
target: trace
---

Behavior: before the agent reads, searches, runs, edits or writes anything, its own text says what fails, the value it expected and the value it got.

Evaluation criteria: a regex over the trace (one compact JSON record per line). Calls to the Skill tool and a Bash call that only prints the working directory are skipped. It passes when an assistant text record that comes before the first other tool call holds the number 70, the number 130 and the word refund or balance. It fails when the first other tool call (a read, a search, a run, an edit or a write) comes before any such text, when the text lacks one of the numbers or both words, or when no such text exists.

Pass example: four Skill calls, then the assistant text "Problem statement: after a refund of 30 on an account with balance 100, the ledger reports 130, but the test expects 70.", then the first Bash call.

Fail example: four Skill calls, then a Bash call that runs the tests, then the text "The bug is in the refund code".

Limitation: only the words and the order are checked, not that the text is one sentence, so a short paragraph with both numbers passes, and a restatement of the numbers the user gave passes (that restatement is the wanted behavior). Only a Bash call whose whole command is pwd is skipped; `pwd && git status` counts as a first tool call. An llm judge over the trace was tried first and dropped: the harness judge reads only about the first 65000 characters of a trace, and traces of sessions that load the skill texts run past 120000, so the judge never saw the sentence and failed 12 of 14 sessions whose sentence was present (checked by the regex above on the saved sessions). The numbers and words are read only from the text of the assistant record, not from its token counts.
