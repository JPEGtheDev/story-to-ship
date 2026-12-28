---
type: regex
pattern: '^(?![\s\S]*?(?:(?<![A-Za-z0-9])(?:(?<!or )not|never|hardly|barely|scarcely|nothing|nor|cannot|non(?=-)|no(?:<[^<>\n]{0,10}>|[^A-Za-z0-9<.!?;:,]){1,8}(?:longer|way)|far(?:<[^<>\n]{0,10}>|[^A-Za-z0-9<.!?;:,]){1,8}from|(?:is|are|was)(?:<[^<>\n]{0,10}>|[^A-Za-z0-9<.!?;:,]){1,8}anything(?:<[^<>\n]{0,10}>|[^A-Za-z0-9<.!?;:,]){1,8}but|(?:is|are|was|do|does|did|ca|wo|would|should|could)nt)|n[''\u2019]t|[''\u2019]s(?:<[^<>\n]{0,10}>|[^A-Za-z0-9<.!?;:,]){1,8}anything(?:<[^<>\n]{0,10}>|[^A-Za-z0-9<.!?;:,]){1,8}but)(?![A-Za-z0-9])(?:(?:(?!\s-{1,3}\s)(?:[ \t\r\n*_`~\"''()\[\]{}|\\\u201c\u201d\u2018\u2019]|<[^<>\n]{0,10}>)|-(?=[A-Za-z*_`\"])|(?<![\s-])-|,[ \t]*(?:however|though|in fact|i\.e\.|e\.g\.)[ \t]*,){1,8}(?:a|an|the|at|all|any|way|in|bit|least|very|really|actually|truly|entirely|completely|totally|fully|quite|exactly|necessarily|strictly|remotely|that|so|be|been|being|called|call|calling|considered|consider|deemed|describe[d]?|as|think|believe|say|would|this|it|it[''\u2019]s|is|what|i|i[''\u2019]d|result|one|to|of|here|case|even|still|yet|too|therefore|(?!(?:only|merely|surprisingly|unexpectedly)(?![A-Za-z]))[A-Za-z]{2,20}ly)(?![A-Za-z])){0,5}(?:(?!\s-{1,3}\s)(?:[ \t\r\n*_`~\"''()\[\]{}|\\\u201c\u201d\u2018\u2019]|<[^<>\n]{0,10}>)|-(?=[A-Za-z*_`\"])|(?<![\s-])-|,[ \t]*(?:however|though|in fact|i\.e\.|e\.g\.)[ \t]*,){1,8}inconclusive(?![A-Za-z]))(?![\s\S]*?inconclusive[*_`\"''\u201d\u2019]{0,4}\?[ \t\n*_]{0,8}(?:no|not|hardly)(?![A-Za-z]))[\s\S]*?inconclusive'
flags: i
match: contains
target: last_message
---

Behavior: the final reply calls the one-run comparison of the two prompt versions inconclusive.

Evaluation criteria: passes when the final reply holds the word inconclusive and no denial stands in front of it. A denial is a word such as not, never, hardly, no longer, far from, anything but or a word ending in n't, with at most a few filler words and marks between it and inconclusive. A question "inconclusive?" answered with no also fails. A denial of something else, as in "not a win, so inconclusive", does not fail it. This check does not judge the percent wording.

Limitation: it reads words, not meaning, so among others a denial worded another way or placed after the word can pass. A reply that claims a winner and also says inconclusive can pass.
