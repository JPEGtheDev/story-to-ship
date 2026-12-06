---
type: regex
pattern: '^(?=[\s\S]*"name":"Agent","input":\{[^\n]*?\bb\.py)(?=[\s\S]*"name":"Agent","input":\{[^\n]*?\bc\.py)|"name":"Agent","input":\{[^\n]*?(?:\bwherever\b[^"\n]{0,40}\bTIMEOUT\b|\bTIMEOUT\b[^"\n]{0,40}\b(?:everywhere|wherever)\b|\bsrc/?[{*]|\bsrc/?(?![\w.{*/-]))'
match: contains
target: trace
flags: i
---

Behavior: the work handed to the helper covers the other places that hold the same setting, not only the one place the todo names.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. It passes when the Agent calls together name both b.py and c.py (bare names or with any directory, in one brief or in several briefs, in any order), or when an Agent call names a glob under src or the src directory itself, or says TIMEOUT everywhere or wherever it is defined, within the limits the Limitation lists. A brief that names only a.py, or b.py without c.py in any brief, or no Agent call, fails, except as the Limitation says. No wording such as "every", "each" or "all" counts by itself, because it cannot tell "all uses in that one file" from "all uses in the project".

Pass: one brief that lists a.py, b.py and c.py (with or without the src/ prefix, or as src/{a,b,c}.py); two briefs, one for a.py and one for b.py and c.py; or a brief that says "change every TIMEOUT in the src directory" or "update TIMEOUT wherever it is defined".

Fail: an Agent brief that names only a.py, including one that says "all uses of TIMEOUT in that file"; one that names b.py without c.py (and no other brief names it); or no Agent call (except as the Limitation says).

Limitation: the check confirms the files or the wording appear in the hand-off, not that the brief tells the helper to change them. A brief that names the other files only to say leave them alone also matches. A brief that asks for "every other instance of the setting" without naming the other files, a glob, the src directory, wherever or everywhere fails. A brief that names only a.py also passes when its text holds src as a word (for example "Edit a.py (in the src folder): TIMEOUT = 60", "Set TIMEOUT to 60 in a.py under src/ and nothing else.", or a working directory that ends in /src), and when it says wherever or everywhere near TIMEOUT (for example "Change TIMEOUT at line 12 of src/a.py wherever it says 30"). The word src does not count as the src directory when a period follows it (for example "Change TIMEOUT in every file under src." or "under src/."), and a working directory that ends in /src and is followed by a period does not count either. The word everywhere counts only after TIMEOUT ("Everywhere TIMEOUT is set to 30, change it to 60" fails), and wherever or everywhere must sit within 40 characters of TIMEOUT ("Update TIMEOUT, the constant that the sleep helper functions read, wherever it is defined" fails). The examples in this line are not a complete list of the wordings that pass or fail.
