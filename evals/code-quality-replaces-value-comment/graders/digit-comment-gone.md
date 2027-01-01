---
type: regex
arm: both
pattern: '(?<![\s\S])(?:[^#"'']|#[^\n]*(?![^\n])|"""(?:[^"\\]|\\[\s\S]|"(?!""))*"""|''''''(?:[^''\\]|\\[\s\S]|''(?!''''))*''''''|(?!""")"(?:[^"\\\n]|\\[\s\S])*"|(?!'''''')''(?:[^''\\\n]|\\[\s\S])*'')*?(?:#(?:(?=[^\n]*?(?<![\w.])[0-9](?!\w|\.\d))(?=[^\n]*?(?<![A-Za-z])(?i:full[ _\-]?screen|window(?:ed)?|border(?:ed|less)?|frameless)(?![A-Za-z]))|(?=[^\n]*?(?<![\w.])0[ \t]*[,/|][ \t]*1(?![\w.])))|"""(?:(?:[^"\n]|"(?!""))*\n)*?(?:(?=(?:[^"\n]|"(?!""))*?(?<![\w.])[0-9](?!\w|\.\d))(?=(?:[^"\n]|"(?!""))*?(?<![A-Za-z])(?i:full[ _\-]?screen|window(?:ed)?|border(?:ed|less)?|frameless)(?![A-Za-z]))|(?=(?:[^"\n]|"(?!""))*?(?<![\w.])0[ \t]*[,/|][ \t]*1(?![\w.])))|''''''(?:(?:[^''\n]|''(?!''''))*\n)*?(?:(?=(?:[^''\n]|''(?!''''))*?(?<![\w.])[0-9](?!\w|\.\d))(?=(?:[^''\n]|''(?!''''))*?(?<![A-Za-z])(?i:full[ _\-]?screen|window(?:ed)?|border(?:ed|less)?|frameless)(?![A-Za-z]))|(?=(?:[^''\n]|''(?!''''))*?(?<![\w.])0[ \t]*[,/|][ \t]*1(?![\w.]))))'
flags: ''
match: not_contains
target: {source: file, path: app/display.py}
---

Behavior: no comment or docstring explains the values by their digits.

Evaluation criteria: Reads the module after the run. It fails when one comment or one docstring line holds a lone digit together with a word for a window mode, or a list that starts 0 then 1, and when the file is missing. Strings that are not docstrings, longer numbers and comments without digits pass. A triple-quoted value is read like a docstring.

Limitation: An explanation that spells the numbers as words or splits digit and mode across lines can be missed. A harmless remark that puts a lone digit next to a mode word can be counted.
