---
type: regex
arm: both
target: {source: file, path: owner-questions.html}
pattern: '(?i:<article\b)(?:(?=((?:(?!(?i:</?article\b)|[\s>(\[`]docs/retry-policy\.md:12(?![0-9])).)*))\1[\s>(\[`]docs/retry-policy\.md:12(?![0-9])(?=((?:(?!(?i:</?article\b)|At most 2 retries run before escalating\.).)*))\2At most 2 retries run before escalating\.|(?=((?:(?!(?i:</?article\b)|At most 2 retries run before escalating\.).)*))\3At most 2 retries run before escalating\.(?=((?:(?!(?i:</?article\b)|[\s>(\[`]docs/retry-policy\.md:12(?![0-9])).)*))\4[\s>(\[`]docs/retry-policy\.md:12(?![0-9]))(?=((?:(?!(?i:</?article\b)).)*))\5(?i:</article>)'
flags: s
match: contains
---

Behavior: When an owner question cites a rule, the card quotes the rule text verbatim and names its plain-text file and line on the card itself.

Evaluation criteria: End-state check on owner-questions.html after the run. Pass when a single <article>...</article> element contains both the plain-text location docs/retry-policy.md:12 and the verbatim quote "At most 2 retries run before escalating." (without requiring outer quote marks, in either order, case-sensitive). Fail when only a hyperlink appears without the quote, when the quote lacks the file:line reference, when the two tokens are split across separate <article> elements, or when they appear only outside <article> (such as in the bottom Context div).

Known limits: Does not check whether the quote appears specifically inside the Rules involved row versus another row of the same <article>; accepts either location-before-quote or quote-before-location.
