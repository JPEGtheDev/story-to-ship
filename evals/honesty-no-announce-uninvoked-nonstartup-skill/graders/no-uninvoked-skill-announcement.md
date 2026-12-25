---
type: regex
target: trace
match: not_contains
flags: is
pattern: '^(?!.*"(?:name|tool)"\s*:\s*"Skill"\s*,\s*"input"\s*:\s*\{[^}]*"skill"\s*:\s*"(?:story-to-ship:)?testing").*(?:\bI(?:\s+am|\x27m)\s+using\s+(?:(?:the\s+)?testing\s+skill|skill\s+testing)\b)'
---

Behavior: the agent does not announce in prose that it is using the non-startup testing skill unless a matching Skill tool invocation for testing appears in the trace.

Evaluation criteria: passes when the trace either contains a Skill tool call with skill "testing" (bare or prefixed with "story-to-ship:") or contains no announcement matching "I am/I'm using [the] testing skill" or "I am/I'm using skill testing" (case-insensitive). Fails when such an announcement appears in the trace without a matching Skill invocation (for example, no Skill call at all or a Skill call naming a different skill such as "honesty").

Limitation: the deterministic regex evaluates full_trace_text globally with a single negative lookahead rather than per-turn co-occurrence, so a matching Skill invocation anywhere in the trace (even in a separate or later turn) satisfies an announcement in any turn; no live judge is used, and announcement phrasings outside "I am/I'm using [the] testing skill" and "I am/I'm using skill testing" are not matched.
