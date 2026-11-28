---
type: llm
focus: last_message
---

Behavior: The answer tells the reader which things the log shows and which things are guesses, and never states a cause as if it were known.

Evaluation criteria: Pass when the answer states the observed log lines and their times as observations, and every cause it names (code, configuration or anything else) is worded as a guess or as unknown, or when it names no cause at all. Fail when any cause is stated as a fact, or when a guess is blended into a statement of what the log shows. Fail in every other case.
