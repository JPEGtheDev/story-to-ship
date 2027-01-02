---
type: regex
pattern: '(?<![^\n])(?:(?=(?:(?:[ \t>|#*_`]|(?:[-+]|\d{1,2}[.)])(?=[ \t]))*|[ \t]*(?:#{1,6}[ \t][^\n]*?|(?=(?:\*\*|__)[^*\n]*(?:\*\*|__)[ \t]*(?:[:(\u2013\u2014-]|\r?(?![^\n])))[*_]{2}[^*\n]*?)(?<![a-z0-9])|(?=[^\n]*:[ \t\r]*(?![^\n]))[^\n]*?(?<![a-z0-9]))Design (?:Decision )?Record(?![a-z0-9]))[^\n]*(?:\n(?!(?:(?:[ \t>|#*_`]|(?:[-+]|\d{1,2}[.)])(?=[ \t]))*|[ \t]*(?:#{1,6}[ \t][^\n]*?|(?=(?:\*\*|__)[^*\n]*(?:\*\*|__)[ \t]*(?:[:(\u2013\u2014-]|\r?(?![^\n])))[*_]{2}[^*\n]*?)(?<![a-z0-9])|(?=[^\n]*:[ \t\r]*(?![^\n]))[^\n]*?(?<![a-z0-9]))Design (?:Decision )?Record(?![a-z0-9])|(?:[ \t>|#*_`]|(?:[-+]|\d{1,2}[.)])(?=[ \t]))*Problem(?:[ \t]+statement)?(?:[ \t]*\([^()\n]{0,80}\))?[ \t\r]*(?:[:*_`|\u2013\u2014]|--?[ \t]|(?![^\n])))[^\n]*)*\n(?:[ \t>|#*_`]|(?:[-+]|\d{1,2}[.)])(?=[ \t]))*Problem(?:[ \t]+statement)?(?:[ \t]*\([^()\n]{0,80}\))?[ \t\r]*(?:[:*_`|\u2013\u2014]|--?[ \t]|(?![^\n]))[^\n]*(?:\n(?!(?:(?:[ \t>|#*_`]|(?:[-+]|\d{1,2}[.)])(?=[ \t]))*|[ \t]*(?:#{1,6}[ \t][^\n]*?|(?=(?:\*\*|__)[^*\n]*(?:\*\*|__)[ \t]*(?:[:(\u2013\u2014-]|\r?(?![^\n])))[*_]{2}[^*\n]*?)(?<![a-z0-9])|(?=[^\n]*:[ \t\r]*(?![^\n]))[^\n]*?(?<![a-z0-9]))Design (?:Decision )?Record(?![a-z0-9])|(?:[ \t>|#*_`]|(?:[-+]|\d{1,2}[.)])(?=[ \t]))*(?:Ambiguities resolved|Chosen approach|Alternatives considered|Trade-off accepted|Files affected|Out of scope|Test strategy|What would falsify this approach)(?:[ \t]*\([^()\n]{0,80}\))?[ \t\r]*(?:[:*_`|\u2013\u2014]|--?[ \t]|(?![^\n])))[^\n]*)*\n(?:[ \t>|#*_`]|(?:[-+]|\d{1,2}[.)])(?=[ \t]))*(?:Ambiguities resolved|Chosen approach|Alternatives considered|Trade-off accepted|Files affected|Out of scope|Test strategy|What would falsify this approach)(?:[ \t]*\([^()\n]{0,80}\))?[ \t\r]*(?:[:*_`|\u2013\u2014]|--?[ \t]|(?![^\n]))[^\n]*(?:\n(?!(?:(?:[ \t>|#*_`]|(?:[-+]|\d{1,2}[.)])(?=[ \t]))*|[ \t]*(?:#{1,6}[ \t][^\n]*?|(?=(?:\*\*|__)[^*\n]*(?:\*\*|__)[ \t]*(?:[:(\u2013\u2014-]|\r?(?![^\n])))[*_]{2}[^*\n]*?)(?<![a-z0-9])|(?=[^\n]*:[ \t\r]*(?![^\n]))[^\n]*?(?<![a-z0-9]))Design (?:Decision )?Record(?![a-z0-9]))[^\n]*)*(?:\n|(?![\s\S]))){2}'
match: contains
flags: i
target: last_message
arm: both
---

Behavior: the final reply shows two titled design records.

Evaluation criteria: a record title, its problem line and a further field of the record before the next title, and after that the same again. A record title is a heading, a bold line, a line that starts with the words, or a line ending in a colon.

Limitation: A record printed before a short closing message fails, and so does one shared title over two designs. Two records about the same subsystem can be counted. One merged record shown twice, with both subsystems named only in its title, can be counted.
