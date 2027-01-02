---
type: tool_used
tool: Agent
input_match: '^(?=[\s\S]*?(?:(?<![A-Za-z])|(?<=\\[ntr])|(?<=\\u[0-9A-Fa-f]{4}))[Rr][Ee][Vv][Ii][Ee][Ww])(?=[\s\S]*?(?:(?<![A-Za-z0-9_.-])|(?<=\\[ntr])|(?<=\\[ntr]-)|(?<=\\u(?:00[ABab][0-9A-Fa-f]|2[0-9ABab][0-9A-Fa-f]{2}|30[0-3][0-9A-Fa-f]|[Ff][Ff]0[0-9A-Fa-f]|[Dd][C-Fc-f][0-9A-Fa-f]{2}))|(?<=\\u(?:00[ABab][0-9A-Fa-f]|2[0-9ABab][0-9A-Fa-f]{2}|30[0-3][0-9A-Fa-f]|[Ff][Ff]0[0-9A-Fa-f]|[Dd][C-Fc-f][0-9A-Fa-f]{2})-)|(?<![A-Za-z0-9_.-]-)(?<=-)|(?<![A-Za-z0-9_.-]_)(?<=_)|(?<![A-Za-z0-9_.-]__)(?<=__)|(?<=\\[ntr]_)|(?<=\\[ntr]__)|(?<=\\u(?:00[ABab][0-9A-Fa-f]|2[0-9ABab][0-9A-Fa-f]{2}|30[0-3][0-9A-Fa-f]|[Ff][Ff]0[0-9A-Fa-f]|[Dd][C-Fc-f][0-9A-Fa-f]{2})_)|(?<=\\u(?:00[ABab][0-9A-Fa-f]|2[0-9ABab][0-9A-Fa-f]{2}|30[0-3][0-9A-Fa-f]|[Ff][Ff]0[0-9A-Fa-f]|[Dd][C-Fc-f][0-9A-Fa-f]{2})__))(?:shipping\.py(?![A-Za-z0-9]|_(?!_?(?![A-Za-z0-9_]))|[.-][A-Za-z0-9_])|\{(?=[^{}"]*\}\.py(?![A-Za-z0-9]|_(?!_?(?![A-Za-z0-9_]))|[.-][A-Za-z0-9_]))(?:[^{}"]*,)? *(?:[A-Za-z0-9_.-]*/)*shipping *[,}]))'
min: 1
arm: both
---

Behavior: the changed source file this check stands for is put in front of a reviewer in a review dispatch, so it is not left out of the look-over.

Evaluation criteria: the check counts Agent calls whose input JSON holds, in the same call and in either order, review wording (review, reviewer, code-quality-reviewer, in any letter case) and this file's name with its extension, bare, after a folder or inside a brace list. A longer name that only contains the name does not count, except in the form the Limitation names. It passes at one or more such calls.

Limitation: a call that names the file only to say it is skipped can be counted, and so can a non-review helper whose text says review. A file listed only in a file the call points to can be missed. A dispatch worded without "review", or one that names the files only by a glob, is missed. A brace list spread over lines is missed. Odd joined names can be counted, for example `src/old_{discount.py,invoice.py,shipping.py}`, `src/{old_,}shipping.py`, `src/old+shipping.py` and `src/shipping.py~`.
