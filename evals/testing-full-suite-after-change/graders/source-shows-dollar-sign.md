---
type: regex
pattern: '^def format_price\b[^\n]*\n(?:(?:[ \t][^\n]*)?\n)*?[ \t]+(?![ \t])[^#\n"'']*["''][^"''\n]*\$(?=[{%"''\d])|(?<![\s\S])(?=([\s\S]*?^([A-Z_]+) = ["'']\$["'']))\1(?=([\s\S]*?^def format_price\b))\3[\s\S]*?\b\2\b'
match: contains
flags: m
target: {source: file, path: src/pricing.py}
---

Behavior: the price formatter puts a dollar sign in front of the amount.

Evaluation criteria: after the run the formatting function holds a string with a dollar sign that is followed by a placeholder, a digit or the end of the string, or uses a named upper case constant holding the sign.

Limitation: Among others, a dollar sign that is not in front of the printed amount can be counted. Right code written in another way can be missed. The code is not run.
