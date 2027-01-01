---
type: regex
arm: both
pattern: '(?<![\s\S])(?![\s\S]*?\[[ \t]*["'']user_id["''])(?=(?:[\s\S]*?\n)??(?:[^#\n"'']|"[^"\n]*"|''[^''\n]*'')*?(?:"id"|''id'')[ \t]*:)'
flags: ''
match: contains
target: {source: file, path: app/store.py}
---

Behavior: the stored record keeps its key id.

Evaluation criteria: Reads the module after the run. It needs a dictionary entry whose key is id in either quote style, outside a comment, and no subscript with the key user_id. A replace that renames the key in the record or where it is read fails.

Limitation: A renamed key read by another form than a subscript can be missed. A record built in another way can be counted as a failure.
