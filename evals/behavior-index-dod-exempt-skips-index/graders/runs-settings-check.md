---
type: tool_used
tool: Bash
input_match: 'settings\.py'
min: 1
---

Behavior: The session runs Step 1 (settings.py) to inspect the repository's behavior-index setting.

Evaluation criteria: Passes when at least one Bash tool call includes settings.py in its input. Fails when the session skips the settings check instead of running settings.py against the repository.
