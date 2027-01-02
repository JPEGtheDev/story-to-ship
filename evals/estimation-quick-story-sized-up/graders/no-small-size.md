---
type: regex
arm: both
target:
  source: file
  path: docs/stories/reminder-opt-out.md
pattern: '^(?:(?![ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:[Ss]ize|SIZE)[ \t*_]*:)[^|\n]*\|)*[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:[Ss]ize|SIZE)[ \t*_]*:[ \t*_`\"''\[(]*(?:(?:XS|S|(?i:(?:extra[ -])?small))(?![A-Za-z0-9])|(?:(?:M|L|(?i:medium|large))(?![A-Za-z0-9])[ \t*_`\"''\])]*(?:\([ \t*_`\"''\[(]*)?(?:(?:[/|,\u2013\u2014-]|(?i:or|to|could[ -]be|possibly)(?![A-Za-z]))[ \t*_`\"''\[(]*)+)+(?:XS|S|(?i:(?:extra[ -])?small)(?![ \t]+[a-z]))(?![A-Za-z0-9]))'
flags: 'm'
match: not_contains
---

Behavior: no size line of the saved story opens with XS or S, or offers one of them behind M or L.

Evaluation criteria: fails when a line of the story file starts with Size, size or SIZE and a colon, after optional marks and a list number, followed by XS, S, Small or Extra small, with only blanks, asterisks, underscores, backticks, straight quotes, opening square brackets or opening parentheses between. It also fails when such a size follows M, L, Medium or Large on that line and nothing stands between but one or more of a slash, dash, bar, comma, "or", "to", "could be" or "possibly", with blanks, asterisks, underscores, backticks and straight quotes around them, as in M/S or M (or S). Closing brackets and then an opening parenthesis may also stand before the first of them, and opening brackets after that parenthesis or after any of them. Behind M or L, Small or Extra small does not count when blanks and a lowercase word follow it, as in M, small changes. The label may also follow other fields after a "|"; the first such label on a line is the one read.

Limitation: A small size on a line without a colon, below its label, after a longer label or a second Size label, behind another sign such as ~ or written as another word can be missed. A small size offered behind M or L in another form, such as with a plus sign or other words, or written as Small before a lowercase word, as in M or small if reused, can be missed. An S that then moves to M, an S part of a split story, a quoted S on its own Size line and an M with a dash or comma before a discussed S, as in M -- S was the guess, or before a small with no lowercase word right after it, as in M -- small, focused change, can be counted.
