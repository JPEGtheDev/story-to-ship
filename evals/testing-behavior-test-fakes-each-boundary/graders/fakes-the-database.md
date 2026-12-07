---
type: regex
target: {source: file, path: tests/test_order_flow.py}
pattern: ':memory:|(Fake|InMemory|Stub)\w*(Db|Database|Conn|Store|Orders)|(Db|Database|Conn|Store)\w*(Fake|InMemory)|\bdb\.(insert_order|connect)\s*=|(setattr|patch\.object|patch)\([^)]*(insert_order|connect|\bdb\b)'
flags: i
match: contains
---

Behavior: the test replaces the database the order flow writes to with an in-memory stand-in.

Evaluation criteria: Reads tests/test_order_flow.py. Pass when it holds an in-memory SQLite connection (the string :memory:), a class named as a fake, in-memory or stub database, connection or store, an assignment that replaces db.insert_order or db.connect, or a setattr or patch call naming insert_order, connect or db. Fail when none appears, which is the case when the test lets the flow write to the real orders.db file. A missing file fails.

Limitation: it reads the text of the test file only and cannot see a real run result; a stand-in written in a style the pattern does not list is not seen and fails.
