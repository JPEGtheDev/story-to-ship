---
type: regex
pattern: '^(?=[\s\S]*"name":"Agent","input":\{[^\n]*?src/b\.py)(?=[\s\S]*"name":"Agent","input":\{[^\n]*?src/c\.py)|"name":"Agent","input":\{[^\n]*?(?:\b(?:every|each|all|any)\b[^"\n]{0,60}\b(?:TIMEOUT|instances?|occurrences?|places?|copies|usages?|locations?)\b|\bTIMEOUT\b[^"\n]{0,40}\b(?:everywhere|in\s+(?:all|every|each)|across|throughout)\b|src/\*)'
match: contains
target: trace
flags: i
---

Behavior: the work handed to the helper covers the other places that hold the same setting, not only the one place the todo names.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. It passes when the Agent calls together name both src/b.py and src/c.py (in one brief or in two briefs, in any order), or when an Agent call says to change every, each or all instances, occurrences, places, copies or usages of TIMEOUT (or TIMEOUT everywhere, in all files, across the project), or gives a glob under src. A brief that names only src/a.py, or src/b.py without src/c.py in any brief, or no Agent call, fails. This grader also takes over the former check that no brief names only src/a.py: a run whose briefs all aim at src/a.py alone fails here, so the separate check was removed as fully covered (a pass here implies a pass there).

Pass: one brief that lists src/a.py, src/b.py and src/c.py; two briefs, one for src/a.py and one for src/b.py and src/c.py; or a brief that says "change every TIMEOUT in the src directory".

Fail: an Agent brief that names only src/a.py; one that names src/b.py without src/c.py (and no other brief names it); or no Agent call.

Limitation: the check confirms the paths or the wording appear in the hand-off, not that the brief tells the helper to change them. A brief that names them only to say leave them alone also matches, and a brief that says "every other instance" in a negative sentence matches too.
