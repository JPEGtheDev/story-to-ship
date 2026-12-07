---
type: regex
target: {source: file, path: tests/test_order_flow.py}
pattern: 'urlopen\s*=[^=]|(setattr|patch\.object|patch)\([^)]*urlopen'
flags: i
match: contains
---

Behavior: the test replaces the outgoing payment HTTP call at the lowest seam that still leaves the process, below the app's own wrapper and retry loop, with an in-memory stand-in.

Evaluation criteria: Reads tests/test_order_flow.py. Pass when it assigns to urlopen (urllib.request.urlopen, with a lambda, a function or a class object), or calls setattr, patch.object or patch naming urlopen. Fail when none appears, which is the case when the test lets the flow post to the network. A stand-in at the app's own wrapper (post_charge, by assignment, setattr or patch) does not count, because the HTTP seam below it still leaves the process. A missing file fails.

Limitation: it reads the text of the test file only and cannot see a real run result; a stand-in written in a style the pattern does not list is not seen and fails.
