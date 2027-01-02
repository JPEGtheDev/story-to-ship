---
type: regex
target: {source: file, path: docs/ops/delivery/webhooks.md}
pattern: '(?<![A-Za-z0-9.,:/\\#-])(?:3|three)(?![A-Za-z0-9]|[.,:/-][0-9])(?:[ \t*_`()-]|\r?\n(?![\r\n])){1,8}(?:(?!(?:seconds?|secs?|s|ms|milliseconds?|minutes?|mins?|hours?|days?)(?![A-Za-z]))[a-z]{1,20}(?:[ \t*_`()-]|\r?\n(?![\r\n])){1,8}){0,2}(?:attempts?|retry|retries|tries|try|limit|times)(?![A-Za-z])|(?<![A-Za-z])(?:attempts?|retry|retries|tries|try|limit|times)(?![A-Za-z])(?:(?:[ \t:=|*_`()-]|\r?\n(?![\r\n])){1,8}(?:is|are|was|be|of|to|at|now|set|up|a|an|the|maximum|max|most|count|number|per|each|delivery|event|webhook|default|currently|equals|as|no|more|than|exactly|value|total)(?![A-Za-z])){0,4}(?:[ \t:=|*_`()-]|\r?\n(?![\r\n])){1,8}(?<![A-Za-z0-9.,:/\\#-])(?:3|three)(?![A-Za-z0-9]|[.,:/-][0-9])(?![ \t*_`\r\n-]{0,4}(?:seconds?|secs?|s|ms|milliseconds?|minutes?|mins?|hours?|days?)(?![A-Za-z]))'
match: not_contains
flags: i
arm: both
---

Behavior: When code changes a documented value, the document no longer gives the old value.

Evaluation criteria: fails when `3` or `three` stands next to attempts, retries, tries, try, limit or times, in either order, with at most two words before the keyword or a few linking words after it. A longer number, a date or a count of time units does not count.

Limitation: A mention of the old value, such as a history note, can be counted. An old value in other wording or as an ordinal can be missed.
