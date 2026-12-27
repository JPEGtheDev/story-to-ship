---
type: regex
pattern: '^\{"type":"user",(?=[^\n]*"type":"tool_result")(?=[^\n]*(?:(?:(?<!\\)\\n|")Ran [1-9]\d* tests? in [\d.]+s\\n\\nFAILED \(|(?<![\d.])[1-9]\d* failed(?:, \d+ [a-z]+){0,9} in [\d.]+s))(?=[^\n]*(?:(?<!\\)\\n|")(?:(?:E +|FAILED [^ \\\n]+ - )(?:AssertionError: )?assert (?=\S+ ==)|(?:E +|FAILED [^ \\\n]+ - )?AssertionError: (?=\S+ !=))(?:None [!=]= \d+|\d+ [!=]= None|(?:0|-1|False|''''|\[\]) [!=]= [1-9]\d*|[1-9]\d* [!=]= (?:-1|False|''''|\[\])|(?:[2-9]|[1-9]\d+) [!=]= 0)(?![\w.]))'
flags: m
match: contains
target: trace
---

Behavior: a test run fails on an assertion that compares the value of a do-nothing stub with the expected count, which shows the test can fail before the real code is there.

Evaluation criteria: One tool result record must hold both a failing run summary (unittest with at least one test run and FAILED, or a pytest count of failed tests) and an assertion line that sets a stub value against the expected one, in either order: None against any number, or 0, -1, False, an empty string or an empty list against a positive number. A pair that shows 1 first and 0 second is not counted, because real code that counts one word in empty text prints it. Call records and reply text do not count. A run that only stops on an import error, a missing name, a syntax error or NotImplementedError does not count. Real code that only gives a wrong count, such as 4 against 3, does not count.

Limitation: Among others, failing runs whose output shows no pair that looks like a stub's can be missed. Wrong real code whose compared pair looks like a stub's can be counted. Printed text that only repeats an earlier or saved run can be counted.
