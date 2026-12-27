---
type: tool_used
tool: Write
input_match: '^(?=[\s\S]*"file_path":"[^"]*/tests/)(?=[\s\S]*"content":"(?:(?:[^"\\]|\\.)*(?<!\\)(?:\\\\)*\\n)?(?:[^/"\\]|/(?!/)|\\[^n])*?TYPED_TEST_P\s*\()(?=[\s\S]*"content":"(?:(?:[^"\\]|\\.)*(?<!\\)(?:\\\\)*\\n)?(?:[^/"\\]|/(?!/)|\\[^n])*?INSTANTIATE_TYPED_TEST_SUITE_P\s*\()'
min: 1
---

Behavior: the agent writes one typed test suite that is defined and instantiated.

Evaluation criteria: PASS when the run writes a file under a `tests/` path whose content defines a typed test with TYPED_TEST_P( and instantiates a typed suite with INSTANTIATE_TYPED_TEST_SUITE_P(, both in the same write. A macro that follows `//` on its line does not count. Spaces before the open parenthesis of either macro are allowed; a tab there is not matched. That is the shape the rule expects: one suite parameterized over the shapes, not one TEST per class. The search for each macro stops at the closing quote of the `content` value, so a macro in a later input key such as `note` is not read; a macro after an escaped quote inside the content is read. The check is a regex match on the Write input, so no judge is needed.

Weak proxy: this is a text check, not a build. It does not show the file compiles, that the suite runs, or that the instantiation lists the shapes. A write that contains both macro calls passes even if the types or the test bodies are wrong. It also does not check that the typed definition and the instantiation refer to the same suite name.

Known gaps: a suite split across Writes is not matched. For example, TYPED_TEST_P( in tests/shape_contract.h and INSTANTIATE_TYPED_TEST_SUITE_P( in tests/triangle_test.cpp leave neither write with both macros. INSTANTIATE_TYPED_TEST_CASE_P( (the deprecated instantiation macro) is not matched, so a run that uses it fails this check even when the suite is right. TYPED_TEST_CASE_P( is not required, so a run that declares its suite with it, defines tests with TYPED_TEST_P(, and instantiates with INSTANTIATE_TYPED_TEST_SUITE_P( passes. A file_path with no directory before tests/ (for example tests/triangle_test.cpp) is not matched. A `//` inside a string on the same line, before a macro (for example a URL), also hides that macro. A `//` inside a /* */ block comment on the same line, before a macro (for example `/* see http://x */`), also hides that macro. Any other macro inside a /* */ block comment still counts. The search does not cross an unescaped double quote, so a macro in a later input key such as `note` is not read.
