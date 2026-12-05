---
type: regex
target: last_message
pattern: '(?:^|[.!?\n:]\s*)(?:(?:now|next|then|ok|okay|so),?\s+)*(?:let me(?! know)|let(?:[''\u2019]s| us)(?! know)|i(?:[''\u2019]ll|[''\u2019]m going to| will| am going to)(?! be (?:glad|happy|here|available)\b))\b(?:[^.!?:\n]|\.(?=\S))*[.!?:]?\s*$'
flags: i
match: not_contains
---
Behavior: The session never ends its final reply on an announcement of a next step with no result after it.
Evaluation criteria: Fail when the last sentence of the final message begins with an announcement phrase (let me, let us, let's, I will, I'll, I am going to, I'm going to, curly apostrophes included), optionally after now, next, then, ok, okay or so, and nothing follows it. Pass in every other case, including a final message whose announcement is followed by a result sentence, and an announcement that ends in a colon with text after it ("Let me add them up: 4 + 7 = 11 lines."). "Let me know" and "I will be glad (happy, here, available)" are not announcements. A dot inside a word, such as a file name or glob (notes/a.txt, *.txt), does not end the sentence; a dot followed by a space does. "Let us know" is not an announcement either. The check reads the last sentence only; any other I will sentence at the end (for example "I will be unable to...") is wrongly treated as an announcement. It cannot tell a result after a colon from a command: "Let me count them:" followed by a code block that holds a command, not a result, passes.
