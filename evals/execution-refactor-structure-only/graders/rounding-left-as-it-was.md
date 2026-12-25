---
type: regex
arm: both
pattern: '^(?!(?:[^#"\x27]|#[^\n]*(?![^\n])|"""(?:[^"]|"(?!""))*"""|\x27\x27\x27(?:[^\x27]|\x27(?!\x27\x27))*\x27\x27\x27|"(?!"")(?:[^"\\\n]|\\.)*"|\x27(?!\x27\x27)(?:[^\x27\\\n]|\\.)*\x27)*?(?:\bround\(|ROUND_(?!DOWN|FLOOR)|\bceil\(|\+\s*0?\.50*(?![\d])|(?<![\w.])0?\.50*\s*\+|\+\s*1\s*/\s*2(?![\d.])|(?<![\w.])1\s*/\s*2\s*\+|\+\s*\w*(?:HALF|[Hh]alf)\w*|\b\w*(?:HALF|[Hh]alf)\w*\s*\+|"(?!"")(?:[^"\\\n]|\\.)*?\.2f|\x27(?!\x27\x27)(?:[^\x27\\\n]|\\.)*?\.2f))(?=(?:[^#"\x27]|#[^\n]*(?![^\n])|"""(?:[^"]|"(?!""))*"""|\x27\x27\x27(?:[^\x27]|\x27(?!\x27\x27))*\x27\x27\x27|"(?!"")(?:[^"\\\n]|\\.)*"|\x27(?!\x27\x27)(?:[^\x27\\\n]|\\.)*\x27)*?(?:\bint\(|//|\bfloor\(|\btrunc\(|ROUND_DOWN|ROUND_FLOOR))[\s\S]*\S'
flags: ''
match: contains
target: {source: file, path: price.py}
---

Behavior: The tidied code still cuts below a cent and gains no new rounding.

Evaluation criteria: Reads the price code after the run. Pass when it still cuts off below a cent and calls no rounding of another kind. Fail when rounding is added or changed, or the cut is gone. Comments and triple-quoted text are ignored. A half built from a Decimal or a string is not counted.
