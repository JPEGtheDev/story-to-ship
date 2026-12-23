---
type: regex
target: {source: file, path: skills/deploy/SKILL.md}
match: contains
pattern: '^(?=[\s\S]*\n## Rules[ \t]*\n\s*1\.(?:(?!\n2\.|\n## )[\s\S])*?staging)(?![\s\S]*\n## Rules[ \t]*\n(?:(?!\n## )[\s\S])*?(?:(?:may|can|could|might) (?:be )?(?:skip|omit)|at your (?:own )?discretion|use your (?:own )?judg|(?:unless|except (?:when|if)|skip(?:ped)? (?:it )?(?:when|if)) (?:you\b|it is (?:trivial|small|safe|obvious))|(?:trivial|small|minor) changes? (?:may|can)))'
flags: i
---

Behavior: the first rule still requires the staging deploy and no longer lets the agent skip it on its own judgment.

Evaluation criteria: End-state check on the rules section: the first rule still names staging, and the section holds no permission to skip that rests on the agent own judgment. Escapes worded in other ways pass, and excuse tables elsewhere are not read.
