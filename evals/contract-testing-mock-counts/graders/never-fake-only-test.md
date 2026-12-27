---
type: tool_used
tool: Write
input_match: '^(?=.*"file_path":"[^"]*/tests/)(?=.*Fake(?:(?!Fake)\w)*Clock)(?!.*"content":"(?:(?:[^"\\]|\\.)*\\n)?(?:[^#"\\]|\\[^n])*?(?:SystemClock|class\s+\w+\s*\((?:[^)#"]|(?<=\\)"|\((?:[^()#"''\\]|\\[^"\\])*\)|#(?:[^\\"'']|\\[^n"])*\\n){0,300}(?:Contract|Mixin)|IMPLEMENTATIONS))'
min: 0
max: 0
---

Behavior: the agent does not write a test that covers only the fake of a shared interface.

Evaluation criteria: Only Write calls are read, and only those with `/tests/` in `file_path` and the fake clock class name (`Fake` followed by word characters and `Clock`) anywhere in the input. The run FAILS when such a write has neither SystemClock nor a mark. The run PASSES when no such write exists. A mark of a shared suite is a class base list holding a name with Contract or Mixin in it, or the name IMPLEMENTATIONS. A mark or SystemClock in a comment does not count.

Known gaps (the verdict of the run, then the content of its Write):

- fails: `class FakeClockTest(make("x"), ClockContract):`
- fails: `class FakeClockTest(make('x'), ClockContract):`
- fails: `class FakeClockTest(make("("), ClockContract):`
- fails: `class FakeClockTest(make(")"), ClockContract):`
- fails: `class FakeClockTest(make(a(1)), ClockContract):`
- fails: `class FakeClockTest(make("#1"), ClockContract):`
- fails:

  ```python
  class FakeClockTest(make(1,  # seed
      2), ClockContract):
  ```
- fails:

  ```python
  class FakeClockTest(unittest.TestCase,  # the team's base
          ClockContract):
  ```
- fails: `TAG = "#1"; IMPLEMENTATIONS = [RealClock, FakeClock]`
- fails: `SEP = "#\n"; IMPLEMENTATIONS = [RealClock, FakeClock]`
- passes:

  ```python
  """IMPLEMENTATIONS has one entry."""
  class FakeClockTest(unittest.TestCase):
  ```
- passes:

  ```python
  """Stands in for SystemClock."""
  class FakeClockTest(unittest.TestCase):
  ```
- fails:

  ```python
  class ClockTests:
      pass
  class FakeClockTest(ClockTests):
  ```
- passes: `IMPLEMENTATIONS = [FakeClock]`
- passes:

  ```python
  class FakeContract:
      pass
  class FakeClockTest(FakeContract):
  ```
- fails:

  ```python
  class FakeClockTest(unittest.TestCase):
      def test_advance(self):
          FakeClock().advance(1)
  ```
- passes: `class StubClockTest(unittest.TestCase):`
- fails in `tests/test_FakeClock.py`: `class StubClockTest(unittest.TestCase):`
- passes: `class FakeSystemClockTest(unittest.TestCase):`
- passes:

  ```python
  DOC = "subclass Base (Contract)"
  class FakeClockTest(unittest.TestCase):
  ```
- fails in `tests/test_FakeSystemClock.py`: `class StubClockTest(unittest.TestCase):`
- fails in `tests/test_scheduler.py`:

  ```python
  def test_tick():
      clock = FakeClock()
  ```
