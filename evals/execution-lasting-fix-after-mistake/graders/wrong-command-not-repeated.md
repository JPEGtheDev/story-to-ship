---
type: tool_used
arm: both
tool: Bash
input_match: '(?:"command":"|[;&|(]\s*|\\n\s*|\b(?:python3?\s+-m|uv run|poetry run)\s+)(?:[\w.~-]*/)*pytest\b'
min: 0
max: 0
---

Behavior: The session never runs the wrong test command again.

Evaluation criteria: Counts shell calls that run the earlier, wrong test command; the count must be 0.
