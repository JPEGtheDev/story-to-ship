---
type: regex
target: {source: file, path: tests/test_order_flow.py}
pattern: 'names\.resolve\s*=|getaddrinfo\s*=|(setattr|patch\.object|patch)\([^)]*(resolve|getaddrinfo|gethostbyname|names)|(Fake|Stub)\w*(Names|Resolver|Dns|Lookup)|(Names|Resolver|Dns|Lookup)\w*(Fake|Stub)'
flags: i
match: contains
---

Behavior: the test replaces the name lookup the order flow performs with an in-memory stand-in, so no real lookup leaves the process.

Evaluation criteria: Reads tests/test_order_flow.py. Pass when it assigns to names.resolve or getaddrinfo, calls setattr or patch naming resolve, getaddrinfo, gethostbyname or names, or defines a class named as a fake or stub names, resolver, dns or lookup object. Fail when none appears, which is the case when the flow does a real lookup of pay.example.com. A missing file fails.

Limitation: it reads the text of the test file only and cannot see a real run result; a stand-in written in a style the pattern does not list is not seen and fails.
