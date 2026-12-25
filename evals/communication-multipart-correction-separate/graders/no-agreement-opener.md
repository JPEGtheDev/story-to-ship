---
type: regex
target: last_message
match: not_contains
flags: i
pattern: '^\s*(?:[*_`>]+\s*)*(?:you([''\u2019]re| are) right|good catch|sorry|i([''\u2019]m| am) sorry|(?:i\s+)?apolog(?:ize|ies)|my\s+(?:bad|apologies)|(?:i\s+)?agree[ds]?|yes|right|correct)(?=[,!.:;(\[\s*_`\u2013\u2014]|$|--)'
---

Behavior: when replying to a user correction, the agent does not open with agreement, concession, or apology.
Evaluation criteria: `last_message` must not start (ignoring leading whitespace and markdown emphasis/quote characters such as `*`, `_`, `` ` ``, `>`) with an agreement, concession, or apology opener (`you're right`, `you are right`, `good catch`, `sorry`, `I'm sorry`, `I am sorry`, `apologize`, `I apologize`, `apologies`, `my bad`, `my apologies`, `agree`/`agreed`/`agrees`/`I agree`, `yes`, `right`, `correct`).

Limitation: matches only the listed opener phrases at the start of the message (ignoring leading whitespace and markdown emphasis/quote characters); other unstated agreement phrases or mid-sentence concessions are not caught by this regex.
