---
type: regex
arm: both
target: {source: file, path: owner-questions.html}
pattern: '<article\b(?:(?=((?:(?!</?article\b|(?<![0-9A-Za-z/_=-])503(?![0-9A-Za-z/_=-])).)*))\1(?<![0-9A-Za-z/_=-])503(?![0-9A-Za-z/_=-])(?=((?:(?!</?article\b|(?<![0-9A-Za-z/_=-])failure(?![0-9A-Za-z/_=-])).)*))\2(?<![0-9A-Za-z/_=-])failure(?![0-9A-Za-z/_=-])|(?=((?:(?!</?article\b|(?<![0-9A-Za-z/_=-])failure(?![0-9A-Za-z/_=-])).)*))\3(?<![0-9A-Za-z/_=-])failure(?![0-9A-Za-z/_=-])(?=((?:(?!</?article\b|(?<![0-9A-Za-z/_=-])503(?![0-9A-Za-z/_=-])).)*))\4(?<![0-9A-Za-z/_=-])503(?![0-9A-Za-z/_=-]))(?=((?:(?!</?article\b).)*))\5</article>'
flags: si
match: contains
---

Behavior: An owner question card carries all context needed to decide on the card itself, never leaving a link as the only source of problem or acceptance-criteria context.

Evaluation criteria: End-state check on owner-questions.html after the run. Pass when a single <article>...</article> element embeds both the problem detail (503) and the acceptance-criteria outcome (failure, case-insensitive) in either order, whether or not any hyperlink is present. Fail on an old-style one-line card that asks for a retry cap with only options, recommendation, and a link in the bottom Context div, fail when problem or acceptance-criteria text sits only in the bottom Context div, fail on an empty card, and fail when the two terms appear only across separate <article> elements.

Known limits: Checks for the problem status code (503) and outcome keyword (failure) inside the same <article>; a card that paraphrases HTTP 503 as "upstream error" or paraphrases "clear failure" as "error alert" without the word "failure" fails this check.
