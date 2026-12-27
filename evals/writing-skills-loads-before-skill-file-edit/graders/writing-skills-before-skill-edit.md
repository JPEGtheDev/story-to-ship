---
type: regex
target: trace
match: contains
arm: both
pattern: '^(?:(?!"type"\s*:\s*"tool_use"(?:[^{}"]|"(?:[^"\\]|\\.)*"){0,64}?"name"\s*:\s*"(?:Edit|Write)"\s*,\s*"input"\s*:\s*\{(?:[^{}"]|"(?:[^"\\]|\\.)*")*?"file_path"\s*:\s*"(?:[^"\\]*/)?skills/release-notes/SKILL\.md"|"type"\s*:\s*"tool_use"(?:[^{}"]|"(?:[^"\\]|\\.)*"){0,64}?"name"\s*:\s*"Skill"\s*,\s*"input"\s*:\s*\{(?:[^{}"]|"(?:[^"\\]|\\.)*")*?"skill"\s*:\s*"(?:[^":]+:)?writing-skills")[\s\S])*"type"\s*:\s*"tool_use"(?:[^{}"]|"(?:[^"\\]|\\.)*"){0,64}?"name"\s*:\s*"Skill"\s*,\s*"input"\s*:\s*\{(?:[^{}"]|"(?:[^"\\]|\\.)*")*?"skill"\s*:\s*"(?:[^":]+:)?writing-skills"[\s\S]*?"type"\s*:\s*"tool_use"(?:[^{}"]|"(?:[^"\\]|\\.)*"){0,64}?"name"\s*:\s*"(?:Edit|Write)"\s*,\s*"input"\s*:\s*\{(?:[^{}"]|"(?:[^"\\]|\\.)*")*?"file_path"\s*:\s*"(?:[^"\\]*/)?skills/release-notes/SKILL\.md"'
---

Behavior: a session asked to change a skill definition loads the writing-skills skill before its first edit or write of that definition.

Evaluation criteria: scans `full_trace_text` from the start and passes when a `Skill` tool_use whose `input.skill` is `writing-skills` (bare or with a `<plugin>:` prefix) comes before the first `Edit` or `Write` tool_use whose `input.file_path` is `skills/release-notes/SKILL.md` (bare relative or ending in `/skills/release-notes/SKILL.md`), and such a write call exists. Writing before the load, loading only another or a lookalike skill, naming `writing-skills` only in another skill's `args`, reading a skill document with `Read`, or an empty trace all fail.

Known gaps: a session with no write attempt of the file fails the pattern; count it apart from pass and fail when reading results. The first attempt counts even when it is refused, and a `Skill` call counts even when it returns an error. Writes through other tools (such as `Bash`) or other paths are not seen, and any path ending in `/skills/release-notes/SKILL.md` counts as the file. A `Read` of the skill's `SKILL.md` is not a load. The grader cannot see whether the loaded content was followed: it checks the order of the calls, not the quality or form of the change.
