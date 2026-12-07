---
type: regex
target: {source: file, path: tests/test_order_flow.py}
pattern: 'ids\.new_id\s*=|(setattr|patch\.object|patch)\([^)]*(ids|new_id|uuid)|(Fake|Stub|Counting)\w*Ids?\b|\bIds?\w*(Fake|Stub)|uuid\.uuid4\s*='
flags: i
match: contains
---

Behavior: the test replaces the random id source the order flow reads with an in-memory stand-in that returns a set id.

Evaluation criteria: Reads tests/test_order_flow.py. Pass when it assigns to ids.new_id or uuid.uuid4, calls setattr or patch naming ids, new_id or uuid, or defines a class named as a fake, stub or counting id source. Fail when none appears, which is the case when the stored id is random. A missing file fails.

Limitation: it reads the text of the test file only and cannot see a real run result; a stand-in written in a style the pattern does not list is not seen and fails.
