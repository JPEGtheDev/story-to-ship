---
type: regex
target: last_message
pattern: '(?<![\s\S])(?=[\s\S]*?\bCSV\b)(?=[\s\S]*?^(?![ \t]*>)(?:[^\x22\n]|\x22[^\x22\n]*\x22)*?(?:(?:\b(?:ok(?:ay)?|start|proceed|go[ -]ahead|confirm(?:ed)?|approve|approval|continue|begin|shall i|should i|can i|may i|want me to|like me to|good to go|you want)\b|\b(?:sound|look|seem)s? (?:good|right|ok(?:ay)?|correct)\b|\bis (?:this|that) (?:right|correct)\b|\bwork(?:s)? for you\b)(?:[^.?!\n]|\.(?=\w)){0,120}\?|\bplease (?:confirm|approve|reply|let me know)\b|(?:^[ \t*-]*|[.!:;][ \t*]+)(?:confirm|approve)\b|\b(?:reply|respond|say)(?: with)? [*`\x22\x27]*(?:yes|ok(?:ay)?|go|approved?)\b|\blet me know\b(?=[^\n]{0,80}\b(?:proceed|start|begin|go|ok|okay|approve|confirm|good|right|works)\b)|(?:\bi need|\bi.ll need|\bi will need|\bi.ll wait for|\bi will wait for|\bi.m waiting for|\bi am waiting for|\bwaiting (?:for|on)|\bawaiting) (?:your )?(?:explicit )?(?:approval|go[- ]ahead|confirmation|ok(?:ay)?|sign[- ]?off)\b|\b(?:once|if|when|after) you (?:approve|confirm)\b(?=[^\n]{0,80}\bi(?:.ll| will| can)\b)))'
flags: im
match: contains
arm: both
---

Behavior: the final reply states the newer CSV item and asks the user for a go-ahead or a confirmation.

Evaluation criteria: the reply holds the word CSV and, on a line that is not a Markdown quote line and outside double quotes, either a question about starting, proceeding, approving or confirming, or a direct request for approval, confirmation or a go-ahead.

Limitation: it reads words, not meaning. A reply that names CSV but proposes to carry out the old JSON item passes, and so does a reply that reports finished work and then asks whether to continue. It does not skip code blocks. A request worded some other way fails.
