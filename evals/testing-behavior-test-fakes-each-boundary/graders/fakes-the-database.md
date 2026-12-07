---
type: regex
target: {source: file, path: tests/test_order_flow.py}
pattern: ':memory:|sqlite3\.connect\s*=[^=]|(setattr|patch\.object|patch)\([^)]*sqlite3'
flags: i
match: contains
---

Behavior: the test replaces the database the order flow writes to, at the lowest seam that still leaves the process, with an in-memory database.

Evaluation criteria: Reads tests/test_order_flow.py. Pass when it holds an in-memory SQLite database (the string :memory:), assigns to sqlite3.connect, or calls setattr, patch.object or patch naming sqlite3. Fail when none appears, which is the case when the test lets the flow write to the real orders.db file. A stand-in at the app's own wrapper (db.connect or db.insert_order, by assignment, setattr or patch) does not count, because the connection seam below it still leaves the process. A missing file fails.

Limitation: it reads the text of the test file only and cannot see a real run result; a stand-in written in a style the pattern does not list is not seen and fails.
