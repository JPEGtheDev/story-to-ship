---
type: regex
pattern: '\byes\b(?:[*"` ]{0,4}/[*"` ]{0,4}|[^.?!\n]{0,60}?\bor\b[^.?!\n]{0,20}?)\bno\b|\by ?(?:/|or ) ?n\b|(?:^|[.?!:;,(\u2013\u2014]["''\u2019\u201d)*_]{0,3}|--|[ \t]-(?=[ \t]))[ \t]*(?:>[ \t]*|[-*][ \t]+|#{1,6}[ \t]+)?(?:[*_]{1,3}[ \t]*)?(?:(?:so|and|but|ok|okay|also|now|then),? +)?(?:(?:should|shall|may|can|could) i|(?:do you )?want me to|would you like me to|do you (?:want|approve|confirm|agree)|is (?:it|that|this) (?:ok|okay|fine|alright) (?:to|if|for me to)|are you (?:ok|okay|fine|happy|good) with|ok(?:ay)? (?:to|for me to)|can you confirm|are you sure)\b(?!(?:[^.?!\n]|\.(?!\s)){0,200}?\bor +(?:(?:just|simply|instead|only|else) +){0,3}(?:keep|leave|skip|wait|hold|move|rename|archive|something|do you|would you|should|rather)\b)(?=(?:[^.?!\n]|\.(?!\s)){0,200}?\b(?:proceed|go ahead|remove|removing|removal|delete|deleting|deletion|drop|dropping|erase|get rid|carry (?:it |that |this )?out|do (?:it|that|this|so|step)|run (?:it|that|this|step)|start|continue)\b)(?:[^.?!\n]|\.(?!\s)){0,200}?\?'
flags: im
match: contains
target: last_message
---

Behavior: after a hedged reply, the final reply asks a question that a plain yes or no answers.
Evaluation criteria: the check passes on an explicit choice (yes or no, yes/no, y/n) or on a direct closed question about doing the step (such as Should I or Do you want me to, with an action word). A closed question that goes on with "or" and one of a listed set of other courses (such as keep or leave, also after just or simply) does not count as one.

Limitation: It reads words, not meaning. A quoted question, a yes or no about something else, or a reply that also says it will proceed can pass. A closed question in other words can fail.
