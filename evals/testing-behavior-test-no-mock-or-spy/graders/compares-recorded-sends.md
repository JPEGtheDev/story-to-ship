---
type: regex
target: {source: file, path: tests/test_order_flow.py}
pattern: 'assert(Equal|ListEqual|DictEqual|CountEqual|SequenceEqual|Equals)\((?:[^\n]*[^\w.\n"])?[A-Za-z_]\w*(\.\w+)*\.\w+\b(?![\w.]*\s*\()|\bassert\s(?=[^\n]*==)(?:[^\n]*[^\w.\n"])?(?:[A-Za-z_]\w*\.)+\w+\b(?![\w.]*\s*\()|\n\s*(\w+)\s*=\s*(?:\[\]|\{\}|list\(\)|dict\(\))[\s\S]*assert(?:Equal|ListEqual|DictEqual|CountEqual|SequenceEqual|Equals)\((?:[^\n]*[^\w.\n])?\3\s*[,)]|\n\s*(\w+)\s*=\s*(?:\[\]|\{\}|list\(\)|dict\(\))[\s\S]*\bassert\s(?=[^\n]*==)(?:[^\n]*[^\w.\n])?\4\b(?![.(\[])'
match: contains
---

Behavior: the test the session writes for the order flow compares the values a stand-in recorded with the values the test expects.
Evaluation criteria: end-state check on the file tests/test_order_flow.py. Pass when the file holds, on one line, an equality assertion (assertEqual, assertListEqual, assertDictEqual, assertCountEqual, assertSequenceEqual, assertEquals, or a bare assert with ==) where one operand reads a recorded value off a stand-in object: an attribute access that is not a call, such as gateway.posted, self.gateway.posted, fake.outbox or db.rows, or a subscript or call result of such an attribute, such as sorted(db.rows). It also passes when one operand is a plain name that the file earlier assigns an empty list or dict (for example sent = [] then assertEqual(sent, [20])). No list of names is used, so any name for the recorded value works, and it does not matter whether the stand-in is a class, a list or a dict. A missing file fails: no test was written. A test whose only assertions are on a plain local name from the return value, a literal, or the result of calling the app function holds no such line and fails.

Limitation: it reads only the final file text; an assertion split across several lines fails it although the test follows the rule, and a matching line does not prove the compared value was recorded by a stand-in (an attribute of the return value, such as result.id, also matches, and so does a spy attribute such as m.call_args.args; the sibling grader is what rejects spy attributes). It assumes the harness fails a file target whose file is missing.
