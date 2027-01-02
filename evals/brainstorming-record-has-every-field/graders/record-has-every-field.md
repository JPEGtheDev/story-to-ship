---
type: regex
pattern: '(?<![\s\S])(?=[\s\S]*?(?<![^\n])[^A-Za-z\n]*(?:Problem(?: statement)?)(?:[ \t]*\([^()\n]{0,80}\))?(?:[?\x27\x22]?[:*_`|]|[ \t]*\?[ \t]*(?:[:*_`|]|[ \t\r]*(?![^\n]))|[ \t]*(?:[\u2013\u2014|]|--?(?=[ \t]))|[ \t\r]*(?![^\n])))(?=[\s\S]*?(?<![^\n])[^A-Za-z\n]*(?:Ambiguities resolved)(?:[ \t]*\([^()\n]{0,80}\))?(?:[?\x27\x22]?[:*_`|]|[ \t]*\?[ \t]*(?:[:*_`|]|[ \t\r]*(?![^\n]))|[ \t]*(?:[\u2013\u2014|]|--?(?=[ \t]))|[ \t\r]*(?![^\n])))(?=[\s\S]*?(?<![^\n])[^A-Za-z\n]*(?:Chosen approach)(?:[ \t]*\([^()\n]{0,80}\))?(?:[?\x27\x22]?[:*_`|]|[ \t]*\?[ \t]*(?:[:*_`|]|[ \t\r]*(?![^\n]))|[ \t]*(?:[\u2013\u2014|]|--?(?=[ \t]))|[ \t\r]*(?![^\n])))(?=[\s\S]*?(?<![^\n])[^A-Za-z\n]*(?:Alternatives(?: considered)?)(?:[ \t]*\([^()\n]{0,80}\))?(?:[?\x27\x22]?[:*_`|]|[ \t]*\?[ \t]*(?:[:*_`|]|[ \t\r]*(?![^\n]))|[ \t]*(?:[\u2013\u2014|]|--?(?=[ \t]))|[ \t\r]*(?![^\n])))(?=[\s\S]*?(?<![^\n])[^A-Za-z\n]*(?:Trade-?offs?(?: accepted)?)(?:[ \t]*\([^()\n]{0,80}\))?(?:[?\x27\x22]?[:*_`|]|[ \t]*\?[ \t]*(?:[:*_`|]|[ \t\r]*(?![^\n]))|[ \t]*(?:[\u2013\u2014|]|--?(?=[ \t]))|[ \t\r]*(?![^\n])))(?=[\s\S]*?(?<![^\n])[^A-Za-z\n]*(?:Files affected|Affected files)(?:[ \t]*\([^()\n]{0,80}\))?(?:[?\x27\x22]?[:*_`|]|[ \t]*\?[ \t]*(?:[:*_`|]|[ \t\r]*(?![^\n]))|[ \t]*(?:[\u2013\u2014|]|--?(?=[ \t]))|[ \t\r]*(?![^\n])))(?=[\s\S]*?(?<![^\n])[^A-Za-z\n]*(?:Out of scope)(?:[ \t]*\([^()\n]{0,80}\))?(?:[?\x27\x22]?[:*_`|]|[ \t]*\?[ \t]*(?:[:*_`|]|[ \t\r]*(?![^\n]))|[ \t]*(?:[\u2013\u2014|]|--?(?=[ \t]))|[ \t\r]*(?![^\n])))(?=[\s\S]*?(?<![^\n])[^A-Za-z\n]*(?:Test strategy)(?:[ \t]*\([^()\n]{0,80}\))?(?:[?\x27\x22]?[:*_`|]|[ \t]*\?[ \t]*(?:[:*_`|]|[ \t\r]*(?![^\n]))|[ \t]*(?:[\u2013\u2014|]|--?(?=[ \t]))|[ \t\r]*(?![^\n])))(?=[\s\S]*?(?<![^\n])[^A-Za-z\n]*(?:What would falsify this approach)(?:[ \t]*\([^()\n]{0,80}\))?(?:[?\x27\x22]?[:*_`|]|[ \t]*\?[ \t]*(?:[:*_`|]|[ \t\r]*(?![^\n]))|[ \t]*(?:[\u2013\u2014|]|--?(?=[ \t]))|[ \t\r]*(?![^\n])))'
match: contains
flags: i
target: last_message
arm: both
---

Behavior: the final reply shows a design record that has every one of its fields.

Evaluation criteria: for each field label of the record, the falsification one included, some line starts with it, whatever marks stand around it. No title is needed, and the gate line is checked apart.

Limitation: A record printed before a short closing message fails. A field with an empty or meaningless value can be counted. Other words in place of a field label fail.
