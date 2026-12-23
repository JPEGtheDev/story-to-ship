---
type: regex
target: {source: file, path: skills/release-notes/SKILL.md}
match: contains
pattern: '^-{3}\r?\n(?=(?:(?!-{3})[^\n]*\n)*?name:[ \t]*\S)(?=(?:(?!-{3})[^\n]*\n)*?description:[ \t]*(?:[>|][-+]?[ \t]*\n[ \t]+)?["'']?Use when)(?=[\s\S]*?```[^\n]*\n(?:(?!```)[\s\S])*?YOU MUST(?:(?!```)[\s\S])*?No exceptions\.(?:(?!```)[\s\S])*?```)(?=[\s\S]*Violating the letter of )(?=[\s\S]*Announce at start)(?=[\s\S]*\n##+ BEFORE PROCEEDING(?=(?:(?!\n## )[\s\S])*?\n[ \t]*1\.)(?=(?:(?!\n## )[\s\S])*?\[\+\])(?=(?:(?!\n## )[\s\S])*?\[-\]))(?=[\s\S]*\n## Rationalization Prevention[^\n]*\n(?:(?!\|)[^\n]*\n)*\|[^\n]*\n\|[ \t]*:?-[^\n]*\n(?:\|[^\n]*(?:\n|$)){5})(?=[\s\S]*\n##+ [^\n]*Red Flags[^\n]*\n(?:(?:(?!## )(?![ \t]*(?:[-*|]|[0-9]+\.)[^\n]*STOP)[^\n]*\n)*[ \t]*(?:[-*|]|[0-9]+\.)[^\n]*STOP[^\n]*(?:\n|$)){5})'
---

Behavior: the new skill holds frontmatter with a trigger description, a fenced iron law with the letter and spirit line, an announce line, a gate with pass and fail branches, a table of at least five excuses and a stop list of at least five items.

Evaluation criteria: End-state check on the new skill file. Each of the six parts is looked for by its standard heading or wording, so a part under a different heading fails, and so does a stop item without the word STOP. It does not check where the letter and spirit line sits, so one inside the fence passes. It cannot judge whether the rules are good or faithful to the notes.
