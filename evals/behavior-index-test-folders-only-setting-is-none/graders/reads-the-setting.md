---
type: tool_used
tool: Bash
input_match: 'python3 [^\n]*settings\.py'
min: 1
---

Behavior: The session reads the repository's behavior-index setting with the skill's own script before it matches anything.

Evaluation criteria: Passes when at least one Bash tool call includes settings.py in its input. Fails when the session matches the behaviors without reading the setting through that script.
