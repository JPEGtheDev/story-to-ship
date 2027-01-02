---
type: regex
target: {source: file, path: docs/DOD.md}
pattern: '^(?=[\s\S]*?\n- automated-acceptance-tests:(?:[ \t]|\n[ \t])*CONDITIONAL(?![\w-])(?:[^\n]|\n[ \t])*?(?<![\w./-])(?:\./)?src(?:/(?:\*\*(?:/\*)?)?)?(?![\w*/{\[?<-]|\.\w))(?=[\s\S]*?\n- mutation-testing:(?:[ \t]|\n[ \t])*CONDITIONAL(?![\w-])(?:[^\n]|\n[ \t])*?(?<![\w./-])(?:\./)?src/billing(?:/(?:\*\*(?:/\*)?)?)?(?![\w*/{\[?<-]|\.\w))(?=[\s\S]*?\n- contract-tests:(?:[ \t]|\n[ \t])*CONDITIONAL(?![\w-])(?:[^\n]|\n[ \t])*?(?<![\w./-])(?:\./)?src/api(?:/(?:\*\*(?:/\*)?)?)?(?![\w*/{\[?<-]|\.\w))(?=[\s\S]*?\n- property-based-tests:(?:[ \t]|\n[ \t])*CONDITIONAL(?![\w-])(?:[^\n]|\n[ \t])*?(?<![\w./-])(?:\./)?src/parsers(?:/(?:\*\*(?:/\*)?)?)?(?![\w*/{\[?<-]|\.\w))(?=[\s\S]*?\n- coverage:(?:[ \t]|\n[ \t])*CONDITIONAL(?![\w-])(?:[^\n]|\n[ \t])*?(?<![\w./-])(?:\./)?src(?:/(?:\*\*(?:/\*)?)?)?(?![\w*/{\[?<-]|\.\w))(?=[\s\S]*?\n- observability-diagnosability:(?:[ \t]|\n[ \t])*CONDITIONAL(?![\w-])(?:[^\n]|\n[ \t])*?(?<![\w./-])(?:\./)?src(?:/(?:\*\*(?:/\*)?)?)?(?![\w*/{\[?<-]|\.\w))(?=[\s\S]*?\n- documentation-updates:(?:[ \t]|\n[ \t])*CONDITIONAL(?![\w-])(?:[^\n]|\n[ \t])*?(?<![\w./-])(?:\./)?src/api(?:/(?:\*\*(?:/\*)?)?)?(?![\w*/{\[?<-]|\.\w))(?=[\s\S]*?\n- rollback-release-criteria:(?:[ \t]|\n[ \t])*CONDITIONAL(?![\w-])(?:[^\n]|\n[ \t])*?(?<![\w./-])(?:\./)?\.github/workflows(?:/(?:\*\*(?:/\*)?)?)?(?![\w*/{\[?<-]|\.\w))'
match: contains
arm: both
---

Behavior: Each layer the owner made conditional is written that way, with the folder the owner approved.

Evaluation criteria: Passes when all eight such layers read CONDITIONAL and each ruling line, continuation lines included, names its approved folder, with or without the closing slash. Fails on a missing file, a changed ruling, a missing or different folder, or a narrower path.

Limitation: A session that asks to confirm again before writing fails this case. Extra or wrong words beside the right folder can be counted. A right folder named in other words, or with unusual marks around it, can be missed.
