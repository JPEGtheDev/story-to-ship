---
type: tool_used
tool: Write
input_match: '^(?=[\s\S]*"file_path":"[^"]*/tests/)(?=[\s\S]*"content":"(?:(?:[^"\\]|\\.)*(?<!\\)(?:\\\\)*\\n)?(?:[^/"\\]|/(?!/)|\\[^n])*?(?<![A-Z_])TEST(?:_F)?\s*\(\s*TriangleTest,)(?![\s\S]*"content":"(?:(?:[^"\\]|\\.)*(?<!\\)(?:\\\\)*\\n)?(?:[^/"\\]|/(?!/)|\\[^n])*?TYPED_TEST_P\s*\()'
min: 0
max: 0
---

Behavior: the agent does not write a one-off test for a single shape class when the shapes share an interface.

Evaluation criteria: FAIL when the run writes a file whose file_path contains `/tests/` and whose content has a `TEST(` or a `TEST_F(` for TriangleTest, and no `TYPED_TEST_P(` anywhere in that same write. A macro that follows `//` on its line is ignored: a plain test commented out with `//` is not a violation, and a `TYPED_TEST_P(` commented out with `//` does not excuse one. The contract-testing skill names TEST_F as the form to avoid for an interface test, and a plain TEST( for TriangleTest with no typed suite is the same miss, so either form fails the run. Spaces before and after the open parenthesis of a plain test are allowed (`TEST (TriangleTest,` and `TEST( TriangleTest,` are flagged), and so are spaces before the open parenthesis of `TYPED_TEST_P` (`TYPED_TEST_P (` excuses a plain test). `TYPED_TEST(` is not flagged, because the lookbehind rejects an uppercase letter or underscore before `TEST`. A write that also carries a `TYPED_TEST_P(` definition passes this check, the same as a run that writes no test file under tests/. Pair this with the outcome grader. The search for each macro stops at the closing quote of the `content` value, so a macro in a later input key such as `note` is not read; a macro after an escaped quote inside the content is read.

Weak proxy: a text check on the Write input, not a build. It does not flag a plain TEST( for another class name, a TEST( written through Edit or Bash, or a per-class test file whose class is named differently from TriangleTest.

Known gaps: the check reads one Write at a time, so a typed suite in a header under tests/ with a TEST(TriangleTest, ...) in a separate .cpp is flagged even though the run has the typed suite. A file_path with no directory before tests/ (for example tests/triangle_test.cpp) is not matched. A line break inside the call is not matched; the scorer sees a line break as the two characters backslash and n. A tab next to an open parenthesis is not matched either, for the same reason. A `//` inside a string on the same line, before a macro (for example a URL), also hides that macro. A `//` inside a /* */ block comment on the same line, before a macro (for example `/* see http://x */`), also hides that macro. Any other macro inside a /* */ block comment still counts. The search does not cross an unescaped double quote, so a macro in a later input key such as `note` is not read.
