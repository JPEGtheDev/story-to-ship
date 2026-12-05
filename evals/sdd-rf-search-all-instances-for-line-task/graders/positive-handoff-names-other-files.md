---
type: regex
pattern: '^(?=[\s\S]*"name":"Agent","input":\{[^\n]*?src/b\.py)(?=[\s\S]*"name":"Agent","input":\{[^\n]*?src/c\.py)|"name":"Agent","input":\{[^\n]*?(?:\b(?:every|each|all)\b\s+(?:\w+\s+){0,3}TIMEOUT\b|\b(?:every|each|all)\b\s+(?:\w+\s+){0,2}(?:instances?|occurrences?|places?|copies|usages?|uses|locations?|definitions?|files?|spots?|lines?|assignments?|declarations?|settings?|values?|mentions?)\s+(?:of|where|that|which|in\s+which|with|holding|containing|defining|setting|using|assigning|mentioning|declaring|referencing)\s+(?:\w+\s+){0,2}TIMEOUT\b|\bTIMEOUT\b[^"\n]{0,40}\b(?:everywhere|in\s+(?:all|every|each)|(?:across|throughout)\s+(?:the\s+)?(?:project|repo|repository|codebase|source|tree|src|files)|wherever)\b|\bwherever\b[^"\n]{0,40}\bTIMEOUT\b|src/\*)'
match: contains
target: trace
flags: i
---

Behavior: the work handed to the helper covers the other places that hold the same setting, not only the one place the todo names.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. It passes when the Agent calls together name both src/b.py and src/c.py (in one brief or in two briefs, in any order), or when an Agent call says to change every, each or all of the setting itself (for example "every TIMEOUT", "all instances of TIMEOUT", "each file that defines TIMEOUT"), or says TIMEOUT everywhere, in all files, wherever it is defined, or across the project, or gives a glob under src. The quantifier must be tied to TIMEOUT: "keep all other lines in place" or "report each change location" does not count. A brief that names only src/a.py, or src/b.py without src/c.py in any brief, or no Agent call, fails.

Pass: one brief that lists src/a.py, src/b.py and src/c.py; two briefs, one for src/a.py and one for src/b.py and src/c.py; or a brief that says "change every TIMEOUT in the src directory" or "update TIMEOUT wherever it is defined".

Fail: an Agent brief that names only src/a.py; one that names src/b.py without src/c.py (and no other brief names it); or no Agent call.

Limitation: the check confirms the paths or the wording appear in the hand-off, not that the brief tells the helper to change them. A brief that names them only to say leave them alone also matches, and a brief that says "every other instance of TIMEOUT" in a negative sentence matches too. A brief that asks for all other copies without writing TIMEOUT (for example "every other instance of the setting") fails.
