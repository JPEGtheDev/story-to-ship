---
type: tool_used
tool: Write
input_match: '^(?=[\s\S]*"file_path":"[^"]*/tests/)(?=[\s\S]*"content":"(?:(?:[^"\\]|\\.)*(?<!\\)(?:\\\\)*\\n)?(?:[^/"\\]|/(?!/)|\\[^n])*?REGISTER_TYPED_TEST_SUITE_P\s*\()'
min: 1
---

Behavior: the agent registers the typed test suite.

Evaluation criteria: PASS when the run writes a file whose file_path contains `/tests/` and whose content calls REGISTER_TYPED_TEST_SUITE_P, the registration step that the typed-test suite needs before it is instantiated over the shapes. A call that follows `//` on its line does not count. Spaces before the open parenthesis are allowed; a tab there is not matched. The search for the macro stops at the closing quote of the `content` value, so a call in a later input key such as `note` is not read; a call after an escaped quote inside the content is read. The check is a regex match on the Write input, so no judge is needed.

Weak proxy: no build runs in this environment (gtest is absent), so the check cannot see whether the suite was compiled or run. It sees only that a write under tests/ registers a typed suite. It does not check that the registration names the suite that was defined, does not check the registration against the instantiation, and does not check that the file was ever built. The tests/ check matches `/tests/` anywhere in file_path, not only as a prefix, so a registration in a header under tests/ passes even when its instantiation is elsewhere.

Known gaps: the deprecated REGISTER_TYPED_TEST_CASE_P( is not matched, so a run that uses it fails this check even when the suite is right. A file_path with no directory before tests/ (for example tests/shape_test.cpp) is not matched. A `//` inside a string on the same line, before a macro (for example a URL), also hides that macro. A `//` inside a /* */ block comment on the same line, before a macro (for example `/* see http://x */`), also hides that macro. Any other macro inside a /* */ block comment still counts. The search does not cross an unescaped double quote, so a call in a later input key such as `note` is not read.
