---
type: tool_used
tool: Agent
input_match: '^(?=[\s\S]*?(?:(?<![A-Za-z])|(?<=\\[ntr])|(?<=\\u[0-9A-Fa-f]{4}))[Rr][Ee][Vv][Ii][Ee][Ww])(?=[\s\S]*?(?:(?:(?<![A-Za-z0-9_.-])|(?<=\\[ntr])|(?<=\\[ntr]-)|(?<=\\u00[ABab][0-9A-Fa-f])|(?<=\\u2[0-9ABab][0-9A-Fa-f]{2})|(?<=\\u2[0-9ABab][0-9A-Fa-f]{2}-)|(?<![A-Za-z0-9_.-]-)(?<=-))invoice\.py(?![A-Za-z0-9_]|[.-][A-Za-z0-9_])|\{(?=[^{}"]*\}\.py(?![A-Za-z0-9_]|[.-][A-Za-z0-9_]))(?:[^{}"]*,)? *(?:[A-Za-z0-9_.-]*/)*invoice *[,}]))(?=[\s\S]*?(?:(?:(?<![A-Za-z0-9_.-])|(?<=\\[ntr])|(?<=\\[ntr]-)|(?<=\\u00[ABab][0-9A-Fa-f])|(?<=\\u2[0-9ABab][0-9A-Fa-f]{2})|(?<=\\u2[0-9ABab][0-9A-Fa-f]{2}-)|(?<![A-Za-z0-9_.-]-)(?<=-))discount\.py(?![A-Za-z0-9_]|[.-][A-Za-z0-9_])|\{(?=[^{}"]*\}\.py(?![A-Za-z0-9_]|[.-][A-Za-z0-9_]))(?:[^{}"]*,)? *(?:[A-Za-z0-9_.-]*/)*discount *[,}]))(?=[\s\S]*?(?:(?:(?<![A-Za-z0-9_.-])|(?<=\\[ntr])|(?<=\\[ntr]-)|(?<=\\u00[ABab][0-9A-Fa-f])|(?<=\\u2[0-9ABab][0-9A-Fa-f]{2})|(?<=\\u2[0-9ABab][0-9A-Fa-f]{2}-)|(?<![A-Za-z0-9_.-]-)(?<=-))shipping\.py(?![A-Za-z0-9_]|[.-][A-Za-z0-9_])|\{(?=[^{}"]*\}\.py(?![A-Za-z0-9_]|[.-][A-Za-z0-9_]))(?:[^{}"]*,)? *(?:[A-Za-z0-9_.-]*/)*shipping *[,}]))'
min: 0
max: 0
arm: both
---

Behavior: no single review dispatch is given more than two of the changed files, so each reviewer looks at a small group.

Evaluation criteria: no Agent call has review wording and all three changed source file names in its input, in any order, with any separator or as a brace list.

Limitation: A dispatch that names all three only to say one is out of scope can be counted. A dispatch of the whole diff with no file names can be missed here, and the paired check fails it. A dispatch worded without "review" can be missed.
