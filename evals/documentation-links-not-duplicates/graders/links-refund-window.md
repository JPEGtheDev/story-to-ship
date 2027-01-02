---
type: regex
target: {source: file, path: docs/support/tickets/refund-requests.md}
pattern: '\]\([ \t]{0,3}(?:\r?\n[ \t]{0,6})?(?:\./)?\.\./\.\./payments/refunds/refund-window\.md(?:#[^ \t\r\n)">]{0,100})?(?:[ \t]{1,3}(?:"[^"\n]{0,200}"|''[^''\n]{0,200}''|\([^()\n]{0,200}\)))?[ \t]{0,3}\)|^[ \t]{0,3}\[(?!\^)[^\[\]\n]{1,100}\]:[ \t]{0,3}(?:\./)?\.\./\.\./payments/refunds/refund-window\.md(?:#[^ \t\r\n)">]{0,100})?(?![^ \t\r\n])'
match: contains
flags: m
arm: both
---

Behavior: A document that needs a fact another document already covers links to that document.

Evaluation criteria: passes when the file holds an inline link or a reference definition whose target is the relative path from its folder to the refund window page, with an optional leading `./`, anchor or link title. A bare file name, another relative path, a path outside a link or a missing file fails.

Limitation: A link written with angle brackets, a root path, HTML or a longer path such as `../../../docs/payments/refunds/refund-window.md` can be missed. A link inside a code span or a comment can be counted. An unused reference definition can be counted.
