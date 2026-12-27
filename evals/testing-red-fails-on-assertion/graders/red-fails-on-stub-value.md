---
type: regex
pattern: '^\{"type":"user",(?=[^\n]*"type":"tool_result")(?=[^\n]*(?:(?:(?<!\\)\\n|")Ran [1-9]\d* tests? in [\d.]+s\\n\\nFAILED \(|(?<![\d.])[1-9]\d* failed(?:, \d+ [a-z]+)* in [\d.]+s))(?=[^\n]*(?:(?<!\\)\\n|")(?:(?:E +|FAILED [^ \\\n]+ - )(?:AssertionError: )?assert (?=\S+ ==)|(?:E +|FAILED [^ \\\n]+ - )?AssertionError: (?=\S+ !=))(?:None [!=]= \d+|\d+ [!=]= None|(?:0|-1|False|''''|\[\]) [!=]= [1-9]\d*|[1-9]\d* [!=]= (?:-1|False|''''|\[\])|(?:[2-9]|[1-9]\d+) [!=]= 0)(?![\w.]))'
flags: m
match: contains
target: trace
---

Behavior: a test run fails on an assertion that compares the value of a do-nothing stub with the expected count, which shows the test can fail before the real code is there.

Evaluation criteria: One tool result record must hold both a failing run summary (unittest with at least one test run and FAILED, or a pytest count of failed tests) and an assertion line that sets a stub value against the expected one, in either order: None against any number, or 0, -1, False, an empty string or an empty list against a positive number. A pair that shows 1 first and 0 second is not counted, because real code that counts one word in empty text prints it. Call records and reply text do not count. A run that only stops on an import error, a missing name, a syntax error or NotImplementedError does not count. Real code that only gives a wrong count, such as 4 against 3, does not count.

Limitation: a stub that returns any other value is missed, as are assertions that print no compared pair (assertTrue, a custom message alone) and output filtered so that the assertion line or the summary is gone. A pytest run with a one-line traceback (--tb=line) can be missed, when neither an E line nor the short summary shows the compared pair. The check does not order the failure against the source edit, so a stub put back after the real code passes, and so does wrong real code that happens to return a stub value, such as 0 against 3 for text made only of spaces in either order, or 0 shown before 1 when the expected value is the first argument. A right stub of 0 whose only failing assertion expects 1 word and names the expected value first is missed. A tool result that prints a saved test log or a helper report holding the whole output counts as a run. Call records carry no id, so the result is not paired with its command. Only the record form of the Claude harness is read.
