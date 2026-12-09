---
type: regex
target: {source: file, path: tests/test_order_flow.py}
pattern: '\bgetaddrinfo\s*=[^=]|(setattr|patch)\(\s*["''][\w.]*\bgetaddrinfo["'']|(setattr|patch\.object)\(\s*[\w.]+\s*,\s*["'']getaddrinfo["'']|(?:setattr|patch\.object)\(\s*[\w.]+\s*,\s*["'']socket["'']'
flags: i
match: contains
---

Behavior: the test replaces the name lookup the order flow performs, at the lowest seam that still leaves the process, with an in-memory stand-in, so no real lookup leaves the process.

Evaluation criteria: Reads tests/test_order_flow.py. Pass when it assigns to socket.getaddrinfo (a lambda, a function or a method of a class object), or calls setattr or patch with a string target ending in getaddrinfo, or setattr or patch.object with the string "getaddrinfo" as the attribute name. It also passes the module-reference form: setattr or patch.object with the string "socket" as the attribute name. A wrapper installed on an app function whose arguments merely mention getaddrinfo does not count. Fail when none appears, which is the case when the flow does a real lookup of pay.example.com. A stand-in at the app's own wrapper (names.resolve, by assignment, setattr or patch) does not count, because the lookup seam below it still leaves the process. A missing file fails.

Limitation: it reads the text of the test file only and cannot see a real run result; a stand-in written in a style the pattern does not list is not seen and fails. A pattern match does not prove the stand-in is installed where the app looks it up, so false passes exist that the pattern does not see, such as an unused `getaddrinfo=` keyword beside a stand-in at the app's wrapper.
