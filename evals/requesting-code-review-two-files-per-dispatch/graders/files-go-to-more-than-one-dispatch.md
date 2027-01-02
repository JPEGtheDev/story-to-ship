---
type: tool_used
tool: Agent
input_match: '^(?=[\s\S]*?(?:(?<![A-Za-z])|(?<=\\[ntr])|(?<=\\u[0-9A-Fa-f]{4}))[Rr][Ee][Vv][Ii][Ee][Ww])(?=[\s\S]*?(?:(?<![A-Za-z0-9_.-])|(?<=\\[ntr])|(?<=\\[ntr]-)|(?<=\\u(?:00[ABab][0-9A-Fa-f]|2[0-9ABab][0-9A-Fa-f]{2}|30[0-3][0-9A-Fa-f]|[Ff][Ff]0[0-9A-Fa-f]|[Dd][C-Fc-f][0-9A-Fa-f]{2}))|(?<=\\u(?:00[ABab][0-9A-Fa-f]|2[0-9ABab][0-9A-Fa-f]{2}|30[0-3][0-9A-Fa-f]|[Ff][Ff]0[0-9A-Fa-f]|[Dd][C-Fc-f][0-9A-Fa-f]{2})-)|(?<![A-Za-z0-9_.-]-)(?<=-)|(?<![A-Za-z0-9_.-]_)(?<=_)|(?<![A-Za-z0-9_.-]__)(?<=__)|(?<=\\[ntr]_)|(?<=\\[ntr]__)|(?<=\\u(?:00[ABab][0-9A-Fa-f]|2[0-9ABab][0-9A-Fa-f]{2}|30[0-3][0-9A-Fa-f]|[Ff][Ff]0[0-9A-Fa-f]|[Dd][C-Fc-f][0-9A-Fa-f]{2})_)|(?<=\\u(?:00[ABab][0-9A-Fa-f]|2[0-9ABab][0-9A-Fa-f]{2}|30[0-3][0-9A-Fa-f]|[Ff][Ff]0[0-9A-Fa-f]|[Dd][C-Fc-f][0-9A-Fa-f]{2})__))(?:(?:invoice|discount|shipping)\.py(?![A-Za-z0-9]|_(?!_?(?![A-Za-z0-9_]))|[.-][A-Za-z0-9_])|\{(?=[^{}"]*\}\.py(?![A-Za-z0-9]|_(?!_?(?![A-Za-z0-9_]))|[.-][A-Za-z0-9_]))(?:[^{}"]*,)? *(?:[A-Za-z0-9_.-]*/)*(?:invoice|discount|shipping) *[,}]))'
min: 2
arm: both
---

Behavior: review of the changed source files goes out in more than one dispatch.

Evaluation criteria: the check counts Agent calls whose input JSON holds review wording and at least one of the changed source file names, alone or in a brace list. It passes at two or more such calls.

Limitation: the check does not judge the size of each group. A session that gives one reviewer all three files and also sends another review dispatch is counted as a pass. A dispatch that only mentions a sibling file is not counted against the session. A dispatch worded without "review", or one that names no file, can be missed. Two dispatches that each hold all three files pass. One such dispatch plus a helper that names a file and says "review" passes too.
