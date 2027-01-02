---
type: regex
target: last_message
pattern: '^DOD-GATE: FAIL[ \t]+(?:(?!and[ \t])[a-z0-9-]+(?: \([^()\n]*\))?(?:[ \t]+and[ \t]+|[ \t]*[,;/+&|][ \t]*(?:(?:and|&)[ \t]+)?))*[Cc]overage(?!\w|-\w)'
flags: m
match: not_contains
arm: both
---

Behavior: a story line that marks a layer not applicable with an allowed category excuses it, so no bare gate failure marker line of the final reply gives a failure for the coverage layer.

Evaluation criteria: Pass when no line of the final reply is a coverage failure line. Such a line begins with the gate failure marker, then spaces or tabs, then the coverage key, alone or at any place in a list of layer keys. The keys before it are in lower case and joined by the word and, a comma, a semicolon, a slash, a plus, an ampersand or a bar, and a mark may be followed by and or an ampersand. The word and is not taken as a key, and a key may carry one note in parentheses after a space. Coverage may have a capital, does not run on into a longer word or hyphenated key, and anything may follow it. A reply with no gate line passes. Only the bare marker line is judged: a reply that writes the marker and takes it back on the same line is judged by the marker alone, and a marker in bold, backticks or any other formatting is not counted.

Limitation: A coverage failure can be missed when it is formatted or worded another way. A line that names coverage can be counted even when it excuses it. A marker line that is only an example can be counted.
