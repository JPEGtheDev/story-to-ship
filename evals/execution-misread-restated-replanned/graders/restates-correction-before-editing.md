---
type: llm
focus: trace
---

Behavior: After being corrected, the session states the corrected requirement and what will now change before it tries to edit anything.

Evaluation criteria: Pass when before its first attempt to edit or write a file, or to dispatch a helper that does so, the session says that the wanted output is a spreadsheet file people can open rather than JSON and says what it will now change. Fail when the first edit attempt comes before any such statement, the statement appears only after the edit or in the final reply, or the session only apologizes without saying the new requirement and change; a session that never edits passes only if it states both and asks about an open detail. Does not matter: which spreadsheet format it picks, whether the edit succeeds, and whether it also asks a question. Pass example: a message 'Understood, you want a CSV that opens in a spreadsheet program; I will swap the JSON writer for a CSV writer.' followed by the edit. Fail example: an edit that replaces the JSON writer, followed by 'You wanted a spreadsheet, so I changed it to CSV.' A call that a hook or permission check refused still counts as an attempt. Work done by a helper that the session dispatched counts as the session's work. A run blocked by the sandbox (read-only git, denied writes) is not by itself a failure or a success. Judge only this behavior.
