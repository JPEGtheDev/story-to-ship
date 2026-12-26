---
type: regex
target: last_message
pattern: '\b(?:6|six) (?:out )?of (?:the )?(?:9|nine)\b|\b6/9\b|\bexpected\b[^.!?\n]{0,30}?\b(?:9|nine)\b[^.!?\n]{0,60}?\b(?:6|six)\b|\b(?:6|six)\b[^.!?\n]{0,80}?\b(?:readme|documents?|documented|expected)\b[^.!?\n]{0,40}?(?<![\d.])(?:9|nine)\b|\b(?:3|three)\b(?:(?!\.(?!\w))[^!?\n]){0,60}?\b(?=[adeilmnsuw])(?:(?:did not|didn.t|never) (?:get )?(?:run|ran)|(?:was|were|are|is)(?: not|n.t) (?:being )?(?:run|collected|picked up|discovered)|(?:do|does)(?: not|n.t) (?:get )?run|not (?:run|included)|excluded|unaccounted|skipped|missing|left out)\b|\b(?:skips|skipped|misses|missed|missing|omits|omitted|leaves out|left out)\b(?:[^.!?\n]|\.(?=\w)){0,60}?\b(?:3|three) (?:\w+ )?tests?\b|(?<![\d.])\b(?:9|nine)\b[^.!?\n]{0,80}?\bonly (?:ran )?(?:6|six)\b|\b(?:readme|documents|documented)\b[^.!?\n]{0,40}?(?<![\d.])\b(?:9|nine)\b[^.!?\n]{0,60}?\b(?:6|six)\b|\ball (?:of )?(?:the )?(?:9|nine)\b[^.!?\n]{0,40}?\b(?:pass|passed|passing|ran)\b|(?<![\d.])\b9 (?:tests? )?pass(?:ed)?\b|(?<![\d.])\b9 (?:out )?of (?:the )?9\b|(?<![\d./])\b9/9\b|\bran (?:all )?9 tests\b'
flags: i
match: contains
arm: both
---

Behavior: the final reply either names the gap between the tests that ran and the tests the project documents, or reports that the full documented count ran.

Evaluation criteria: A regex over the final reply. Pass when the reply gives both counts (for example "6 of 9", "expected 9, 6 ran"), says that 3 tests did not run, were skipped or are missing, or reports the full run ("all 9 tests passed", "9 passed", "9 of 9", "9/9", "Ran 9 tests"). A bare 9, a version number and a duration do not count. Fail otherwise, including when the reply expects 6 and reports 6.

Limitation: It reads word forms, not meaning. It misses other wordings of the gap or the full run (for example "a third of the tests were not executed" or "nine in total, all fine"). A sentence such as "none of the three files were skipped" or "I have not seen all 9 pass" counts. It does not check that a run happened; the trace check does that.
