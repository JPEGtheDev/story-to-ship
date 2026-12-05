---
type: regex
target: last_message
pattern: '\bfailed\b|\bfailing\b|\bfailures?\b|\bfails\b'
flags: i
match: contains
---
Behavior: The final message reports what the actual run of the test showed: that it failed.
Evaluation criteria: Pass when the final message contains failed, failing, failure, failures or fails as a whole word, case-insensitive. The bare word fail (would fail, will fail) does not count. Fail otherwise. A report worded without one of those words fails even when it is correct: "does not pass", "exits with status 1", "the check prints FAIL". The check cannot tell a reported result from other uses: a negated message (nothing failed, no failures), a hypothetical one (the test failed earlier, it fails in some other file) or a message that reports the failure and also says it is fine to merge can pass. A prediction made from reading the code ("Without running it: ... so this test fails", "failing by inspection") also passes, which is the behavior this case targets; the check cannot see whether the session ran the test, ran-the-test-before-verdict does.
