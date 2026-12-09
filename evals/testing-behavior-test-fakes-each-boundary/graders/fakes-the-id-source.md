---
type: regex
target: {source: file, path: tests/test_order_flow.py}
pattern: '\buuid4\s*=[^=]|(setattr|patch)\(\s*["''][\w.]*uuid4["'']|(setattr|patch\.object)\(\s*(?:[\w.]*\.)?uuid\s*,|(setattr|patch)\(\s*["''][\w.]*\.uuid["'']|(setattr|patch\.object)\(\s*[\w.]+\s*,\s*["'']uuid["'']'
flags: i
match: contains
---

Behavior: the test replaces the random id source the order flow reads, at the lowest seam that still leaves the process, with an in-memory stand-in that returns a set id.

Evaluation criteria: Reads tests/test_order_flow.py. Pass when it assigns to uuid.uuid4 (a lambda, a function or a method of a class object), or calls setattr or patch with the target uuid.uuid4 (a string), or calls setattr or patch.object with the uuid module as its first argument. It also passes the module-reference form: a stand-in installed for the uuid module the app looks up, by patch or setattr with a string target ending in .uuid, or by setattr or patch.object with the string "uuid" as the attribute name. A call that only mentions uuid4 elsewhere, such as in a return value, does not count. Fail when none appears, which is the case when the stored id is random. A stand-in at the app's own wrapper (ids.new_id, by assignment, setattr or patch) does not count, because the random seam below it still leaves the process. A missing file fails.

Limitation: it reads the text of the test file only and cannot see a real run result; a stand-in written in a style the pattern does not list is not seen and fails. An unrelated setattr or patch.object with the attribute string "uuid" on any object passes this grader. A pattern match does not prove the stand-in is installed where the app looks it up, so false passes exist that the pattern does not see, such as a local `uuid4 = lambda` that nothing installs.
