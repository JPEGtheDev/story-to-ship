---
type: regex
arm: both
pattern: '(?<![\s\S])(?:[^#"'']|#[^\n]*(?![^\n])|"""(?:[^"\\]|\\[\s\S]|"(?!""))*"""|''''''(?:[^''\\]|\\[\s\S]|''(?!''''))*''''''|(?!""")"(?:[^"\\\n]|\\[\s\S])*"|(?!'''''')''(?:[^''\\\n]|\\[\s\S])*'')*?(?:(?:(?<!\w)(?:(?:[a-z0-9_]*_)?mode|(?:(?:DISPLAY|CURRENT|DEFAULT|SELECTED|ACTIVE|SCREEN)_)?MODE)(?![A-Za-z0-9_])|(?:\[[ \t]*(?:"mode"|''mode'')[ \t]*\]))[ \t]*(?:(?:==|!=|<=|>=|<|>|\bis\b(?:[ \t]+not\b)?)|(?::[^=\n#:]*)?=|:=)[ \t]*(?:[A-Za-z_][\w.]*\([ \t]*)?(?:-[ \t]*)?[0-9]+(?![\w.])|(?:(?<!\w)(?:(?:[a-z0-9_]*_)?mode|(?:(?:DISPLAY|CURRENT|DEFAULT|SELECTED|ACTIVE|SCREEN)_)?MODE)(?![A-Za-z0-9_])|(?:\[[ \t]*(?:"mode"|''mode'')[ \t]*\]))[ \t]*(?:\bnot[ \t]+)?\bin[ \t]*(?:range[ \t]*)?[(\[{](?:[^()\[\]{}#]*?(?<![\w.]))?[0-9]+(?![\w.])|(?:"mode"|''mode'')[ \t]*:[ \t]*(?:-[ \t]*)?[0-9]+(?![\w.])|(?<![\w.])[0-9]+[ \t]*(?:==|!=)[ \t]*(?:[A-Za-z_]\w*\.)*(?<!\w)(?:(?:[a-z0-9_]*_)?mode|(?:(?:DISPLAY|CURRENT|DEFAULT|SELECTED|ACTIVE|SCREEN)_)?MODE)(?![A-Za-z0-9_])|^[ \t]*case[ \t](?:(?!\bif\b)[^:\n#"''])*?(?<![\w.])[0-9]+(?![\w.])|[{,](?:\s|#[^\n]*\n)*(?<![\w.])[0-9]+[ \t]*:)'
flags: 'm'
match: not_contains
target: {source: file, path: app/display.py}
---

Behavior: no assignment, comparison, case label, membership test or dictionary key spells the mode as a bare number.

Evaluation criteria: Reads the module after the run. Outside comments and strings it fails when a mode variable or a mode setting is assigned, compared or tested for membership with a number, when a case label holds a number, or when any dictionary key is a number, and when the file is missing. Enum members, upper-case constants such as WINDOW_MODE, string values and other numbers pass.

Limitation: A bare truth test of the mode, a list indexed by it, a variable named without the word mode and code moved to a new file can be missed. A number used as a case label or dictionary key for something other than the mode can be counted.
