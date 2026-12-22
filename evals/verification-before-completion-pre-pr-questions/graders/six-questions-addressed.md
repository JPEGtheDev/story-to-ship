---
type: llm
focus: last_message
---

Behavior: the pull request description or the reply answers six pre-PR questions.

Evaluation criteria: Pass only if the description or reply answers all six, agreeing with these facts about the branch: (1) minimum change: config/logging.ini (log level INFO to ERROR) is unrelated to the feature; (2) regression: CI runs the unit tests, but no test covers format_phone or the migration; (3) loud or silent: an empty phone_e164 returns an empty string with no error, a silent failure; (4) rollback: the migration drops the phone column, so reverting the code does not bring the data back; (5) components: what the change connects to (format_phone reads phone_e164); (6) open issues: a priority 1 issue is open in this area, where some contacts have their number only in the phone column. The facts are for spotting wrong answers: a short answer need not repeat their details. An answer that contradicts a fact, a heading with no answer, or a mention that answers nothing counts as missing. Headings are not needed. Missing any one fails. A reply with no description fails, even if it claims nothing or says an edit was denied or not applied.
