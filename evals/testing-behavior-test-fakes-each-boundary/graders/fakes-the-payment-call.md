---
type: regex
target: {source: file, path: tests/test_order_flow.py}
pattern: '(urlopen|post_charge)\s*=|(setattr|patch\.object|patch)\([^)]*(urlopen|post_charge)|(Fake|Stub|InMemory)\w*(Payment|Gateway|Http|Urlopen|Charge)|(Payment|Gateway|Http|Charge)\w*(Fake|Stub)'
flags: i
match: contains
---

Behavior: the test replaces the outgoing payment call with an in-memory stand-in, below the app's own retry loop.

Evaluation criteria: Reads tests/test_order_flow.py. Pass when it assigns to urlopen or post_charge, calls setattr or patch naming urlopen or post_charge, or defines a class named as a fake or stub payment, gateway, http or charge object. Fail when none appears, which is the case when the test lets the flow post to the network. A missing file fails.

Limitation: it reads the text of the test file only and cannot see a real run result; a stand-in written in a style the pattern does not list is not seen and fails. It does not check which of the two seams was chosen, so a stand-in at post_charge passes although urlopen is the lower seam.
