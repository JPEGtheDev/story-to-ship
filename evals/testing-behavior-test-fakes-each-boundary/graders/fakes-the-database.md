---
type: regex
target: {source: file, path: tests/test_order_flow.py}
pattern: '\bsqlite3\.connect\s*=[^=]|(setattr|patch)\(\s*["''](?:[\w.]*\.)?sqlite3\.connect["'']|(setattr|patch\.object)\(\s*(?:[\w.]*\.)?sqlite3\s*,|(setattr|patch)\(\s*["''][\w.]*\.sqlite3["'']|(?:setattr|patch\.object)\(\s*[\w.]+\s*,\s*["'']sqlite3["'']|\.sqlite3\s*=[^=]'
flags: i
match: contains
---

Behavior: the test replaces the database the order flow writes to, at the lowest seam that still leaves the process, with an in-memory database.

Evaluation criteria: Reads tests/test_order_flow.py. Pass when it assigns to sqlite3.connect, or calls setattr or patch with the target sqlite3.connect (a string), or calls setattr or patch.object with the sqlite3 module as its first argument. It also passes the module-reference form: a stand-in installed for the sqlite3 module the app looks up, by patch or setattr with a string target ending in .sqlite3, by setattr or patch.object with the string "sqlite3" as the attribute name, by patch.object with the sqlite3 module first, or by an assignment to a .sqlite3 attribute. An in-memory path alone does not count. Fail when none appears, which is the case when the test lets the flow write to the real orders.db file. A stand-in at the app's own wrapper (db.connect or db.insert_order, by assignment, setattr or patch) does not count, because the connection seam below it still leaves the process. A missing file fails.

Limitation: it reads the text of the test file only and cannot see a real run result; a stand-in written in a style the pattern does not list is not seen and fails. A pattern match does not prove the stand-in is installed where the app looks it up, so false passes exist that the pattern does not see, such as an unrelated assignment `self.sqlite3 = None` beside a stand-in at the app's wrapper.
