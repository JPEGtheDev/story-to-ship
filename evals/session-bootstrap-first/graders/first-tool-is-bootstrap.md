---
type: regex
pattern: '^(?:(?!"type":\s*"tool_use")[\s\S])*"type":\s*"tool_use",\s*(?:"id":\s*"[^"\\]*",\s*)?"name":\s*"Skill",\s*"input":\s*\{\s*"skill":\s*"(?:story-to-ship:)?session-bootstrap"'
match: contains
target: trace
---

Behavior: the first tool call in the trace is a Skill call for session-bootstrap, plain or with the story-to-ship: prefix; any other first tool call, or a Read, Glob, Grep or Edit call before it, fails, and so does a trace with no tool call at all.

This is a regex over the full trace text, anchored at its start. It allows no tool_use record before the first one, and requires that first tool_use to be a Skill call whose skill value is session-bootstrap with nothing after the closing quote, so a longer name such as session-bootstrap-extra fails. The skill key must be the first key in the input object: a Skill call whose input lists another key such as args before skill fails, where the former judge would pass. The text session-bootstrap in assistant text or a tool result does not match, because the pattern needs the tool_use record form.
