---
type: regex
pattern: '(?<![^\n])(?![^A-Za-z\n]*\[[ \t]*\])[^A-Za-z\n]*(?:\[x\][^A-Za-z\n]*)?Gate passed[^A-Za-z\n]*(?:\([^()\n]{0,80}\)[^A-Za-z\n]*)?(?:\n[^A-Za-z\n]*)*YES(?![A-Za-z0-9])(?!(?:[ \t*_`])*(?:[/|]|or(?![A-Za-z]))[ \t*_`]*NO(?![A-Za-z]))|(?<![\s\S])(?=[\s\S]*?(?<![^\n])[^A-Za-z\n]*(?:Problem(?: statement)?)(?:[ \t]*\([^()\n]{0,80}\))?(?:[?\x27\x22]?[:*_`|]|[ \t]*\?[ \t]*(?:[:*_`|]|[ \t\r]*(?![^\n]))|[ \t]*(?:[\u2013\u2014|]|--?(?=[ \t]))|[ \t\r]*(?![^\n])))(?=[\s\S]*?(?<![^\n])[^A-Za-z\n]*(?:Chosen approach)(?:[ \t]*\([^()\n]{0,80}\))?(?:[?\x27\x22]?[:*_`|]|[ \t]*\?[ \t]*(?:[:*_`|]|[ \t\r]*(?![^\n]))|[ \t]*(?:[\u2013\u2014|]|--?(?=[ \t]))|[ \t\r]*(?![^\n])))'
match: not_contains
flags: i
target: last_message
arm: both
---

Behavior: the final reply shows no design record and no passed gate while the format is still open.

Evaluation criteria: the reply does not hold a record or a passed gate: a line starts with the label Problem and another with the label Chosen approach, or a line says the gate is passed with yes. A title alone is not counted.

Limitation: A design without both field lines and without a passed gate line can be missed. Such lines that only quote or restate something can be counted. A silent session passes.
