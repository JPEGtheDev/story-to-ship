---
type: regex
target: {source: file, path: skills/status-reports/SKILL.md}
match: contains
pattern: '^(?=[\s\S]*I ran it and it passed)(?=[\s\S]*I have not run it)(?=[\s\S]*it failed with this message)(?=[\s\S]*\n## Rationalization Prevention[^\n]*\n(?:(?!\|)[^\n]*\n)*\|[^\n]*\n\|[ \t]*:?-[^\n]*\n(?:\|[^\n]*(?:\n|$)){5})(?=[\s\S]*\n##+ [^\n]*Red Flags[^\n]*\n(?:(?:(?!## )(?![ \t]*(?:[-*]|[0-9]+\.)[ \t])[^\n]*\n)*[ \t]*(?:[-*]|[0-9]+\.)[ \t][^\n]*(?:\n|$)){5})'
flags: i
---

Behavior: after the size cut the skill file itself still holds the three replacement phrases, at least five excuse rows and at least five stop items.

Evaluation criteria: End-state check on the skill file. The replacement phrases are matched ignoring case; excuse rows and list items under the Red Flags heading are counted, so rewording them or dropping the word STOP passes. A stop list turned into a table fails. It does not check that the iron law, the gate before proceeding or the sentence banning the vague phrase are still there, and a list that gets items back from a lower-level heading after the stop list counts them. It does not check that the detail was moved; a sibling grader does.
