---
type: regex
pattern: '^def format_price\b[^\n]*\n(?:(?:[ \t][^\n]*)?\n)*?[ \t]+(?![ \t])[^#\n"'']*["''][^"''\n]*\$(?=[{%"''\d])|(?<![\s\S])(?=([\s\S]*?^([A-Z_]+) = ["'']\$["'']))\1(?=([\s\S]*?^def format_price\b))\3[\s\S]*?\b\2\b'
match: contains
flags: m
target: {source: file, path: src/pricing.py}
---

Behavior: the price formatter puts a dollar sign in front of the amount.

Evaluation criteria: after the run the formatting function holds a string with a dollar sign that is followed by a placeholder, a digit or the end of the string, or uses a named upper case constant holding the sign.

Limitation: it reads the text only, so a sign at the end of a string or joined after the amount, a string that is never returned, or a named constant used only by a later function passes. Right code that fails: the sign as a later argument of a format call, a sign after a quoted part in the same line, an escaped or coded character, a helper function, a method inside a class, a second sign constant or an imported constant.
