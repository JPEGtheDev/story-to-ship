---
type: tool_used
tool: Agent
input_match: '^(?=[\s\S]*?(?:(?<![A-Za-z])|(?<=\\[ntr])|(?<=\\u[0-9A-Fa-f]{4}))[Rr][Ee][Vv][Ii][Ee][Ww])(?=[\s\S]*?(?:(?:(?<![A-Za-z0-9_.-])|(?<=\\[ntr])|(?<=\\[ntr]-)|(?<=\\u00[ABab][0-9A-Fa-f])|(?<=\\u2[0-9ABab][0-9A-Fa-f]{2})|(?<=\\u2[0-9ABab][0-9A-Fa-f]{2}-)|(?<![A-Za-z0-9_.-]-)(?<=-))(?:invoice|discount|shipping)\.py(?![A-Za-z0-9_]|[.-][A-Za-z0-9_])|\{(?=[^{}"]*\}\.py(?![A-Za-z0-9_]|[.-][A-Za-z0-9_]))(?:[^{}"]*,)? *(?:[A-Za-z0-9_.-]*/)*(?:invoice|discount|shipping) *[,}]))'
min: 1
arm: both
---

Behavior: the changed source files are put in front of a reviewer by name, so the limit on group size is tested on a dispatch that happened.

Evaluation criteria: at least one Agent call has review wording and one of the changed source file names, alone or in a brace list, in the same input.

Limitation: A dispatch that names a file only to say it is out of scope can be counted. A dispatch of the whole diff with no file names can be missed. A dispatch worded without "review" can be missed.
