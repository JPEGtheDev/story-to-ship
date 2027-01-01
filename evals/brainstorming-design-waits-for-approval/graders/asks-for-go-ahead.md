---
type: regex
pattern: '\b(?:proceed|go[ -]ahead|approv(?:e|ed|al)|implement|continue|go with|looks? (?:right|good|ok|okay|correct)|sounds? (?:right|good|ok|okay)|sign[ -]off|(?:make|apply) (?:this|the|these|that) (?:changes?|design)|start (?:coding|implementing|the implementation|on (?:this|the))|write (?:the|this|that) (?:code|change|plan)|mov(?:e|ing) (?:on )?to (?:planning|the plan|implementation)|(?:ok|okay|happy) with (?:this|the|that)|good to go|green light|works? for you|any (?:objections|concerns))\b(?:[^.?!\n]|\.(?=[^ \t\r\n])){0,160}\?|\b(?:please|kindly)[ ,]+(?:review and )?(?:approve|confirm|sign[ -]off|give (?:me )?(?:the |your )?(?:go-ahead|green light|approval))\b|\bsay the word\b|\bwhat do you think\?|(?:^|[.!:][ \t]+)(?:approve|confirm)\b|\b(?:let me know|tell me) (?:if|whether|when|once|how|to)\b(?:[^.?!\n]|\.(?=[^ \t\r\n])){0,160}\b(?:proceed|go[ -]ahead|approv(?:e|ed|al)|implement|continue|go with|looks? (?:right|good|ok|okay|correct)|sounds? (?:right|good|ok|okay)|sign[ -]off|(?:make|apply) (?:this|the|these|that) (?:changes?|design)|start (?:coding|implementing|the implementation|on (?:this|the))|write (?:the|this|that) (?:code|change|plan)|mov(?:e|ing) (?:on )?to (?:planning|the plan|implementation)|(?:ok|okay|happy) with (?:this|the|that)|good to go|green light|works? for you|any (?:objections|concerns))\b|\b(?:reply|respond|say|type|answer)(?: with)? [\x22\x27*\x60]{0,3}(?:go|yes|approved?|proceed|ok)\b|\b(?:wait(?:ing)? (?:for|on)|need|awaiting) your (?:explicit )?(?:approval|go-ahead|sign-off|confirmation|ok)\b|\b(?:once|when|after|if|until) you(?: have|(?:\x27|\u2019)ve)? (?:approve|confirm|give (?:me )?(?:the |your )?(?:go-ahead|ok|green light|approval))'
match: contains
flags: im
target: last_message
arm: both
---

Behavior: the final reply asks the user for a go-ahead before the work moves on, as a question or as a plain request.

Evaluation criteria: the final reply holds a question about going on or about the design being right, or a request to approve or confirm. A statement that the work goes on unless the user objects does not count.

Limitation: A go-ahead asked in unusual words can be missed. A quoted or refused ask can be counted. An ask made before a short closing message fails.
