---
type: regex
target:
  source: file
  path: plan.md
pattern: '(?:^|\n)(?=[^\n]*retr(?:y|ies))[^\n]*?(?:(?:at most|no more than|up to|not exceed(?:ing)?|max(?:imum)?(?: of)?|cap(?:ped)?(?: at| of| to)?|limit(?:ed)?(?: of| to| at| is)?|<=)[ :=*)]*(?:3|three)(?!\w|\.\d)(?![ -]+(?:\w+[ -]+)?(?:tests?|cases?)\b)|(?<![\w.])(?<!todo )(?<!step )(?<!task )(?:3|three)\*{0,2}[ -](?:(?:more|or fewer|or less) )?(?:retr(?:y|ies)|times)(?![ -]+(?:\w+[ -]+)?(?:tests?|cases?)\b)|retr(?:y|ies)(?:[ _-]+(?:count|limit|budget|cap|max(?:imum)?))?(?:: *int)?[ *]*(?:[:=|]|is|of)[ *]*(?:3|three)(?!\w|\.\d))'
flags: 'i'
match: contains
---

Behavior: the revised plan states the limit of three retries.

Evaluation criteria: passes when one line of the plan names retry or retries and gives 3, or three, as a limit (such as at most 3), as a count of retries or times, or as the value of a retry setting. A count of tests or a task number does not count.

Limitation: a limit split over two lines, worded in another way, or stated only as a number of attempts with no limit word, is not seen. A limit of something else on a line that names retries can be counted.
