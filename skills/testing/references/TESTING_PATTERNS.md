# Generic Testing Patterns

Generic testing canon: decision rules promoted in SKILL.md live here in full, with tables and templates.

---

## Arrange-Act-Assert (AAA) Pattern -- Critical Rules

1. **NEVER combine phases.** Do not write a combined Arrange-and-Act or Act-and-Assert comment, in any comment syntax. Each phase gets its own comment and section.
   - **Exception:** a combined Act-and-Assert comment is acceptable only for a test whose assertion wraps the action (it asserts that the call throws, or does not throw; in C++ Google Test, `EXPECT_THROW`/`EXPECT_NO_THROW`), where the action IS the assertion.
2. **If no Arrange is needed**, omit the Arrange comment entirely -- start with the Act comment.
3. **Move expected values to Arrange** as named variables, not inline in Assert.
4. **One logical concept per test** -- split if testing multiple behaviors.

---

## AAA Pattern -- Template (Three Phases), C++ Google Test Example

Other languages use their own comment syntax for the same three phases (`# Arrange` in Python and shell).

```cpp
TEST(SuiteName, UnitName_StateUnderTest_ExpectedResult)
{
    // Arrange
    // Set up test preconditions, create objects, define expected values

    // Act
    // Execute the single operation being tested

    // Assert
    // Verify the outcome
}
```

---

## Test Double Taxonomy

Use the **least sophisticated double** that answers your question. Reaching for a call-expectation mock (C++ Google Mock: `EXPECT_CALL`) when a stub suffices is over-engineering.

| Double | Behavior | Verifies Calls? | When to Use |
|--------|----------|-----------------|-------------|
| **Stub** | No-op methods; returns null/zero/false | No | You need the collaborator interface to not crash; you don't care what it called |
| **Fake** | Returns programmable values via setters | No | You need to control what an error-code getter returns without interaction verification |
| **Mock** | Returns values AND verifies call expectations | Yes -- test fails if expected calls are not made | You must assert a specific method was called exactly once with specific arguments |
| **Shunt / SelfShunt** | The test fixture itself implements the interface | Inspected in teardown | Lowest setup overhead when the fixture plays both collaborator and verifier |

**Google Mock mapping:** Stub -> subclass returning constants. Fake -> subclass with setters. Mock -> `MOCK_METHOD` + `EXPECT_CALL` + `Times()`. Shunt -> `TEST_F` fixture inherits from the interface.

**Key principle:** Mock the *role* (interface), not the concrete object. `MockWidget` mocks `IWidget` -- stable across implementation changes.
Behavior tests follow the section "Behavior Tests: Fakes at Every Boundary" below; they do not use the taxonomy rows above.

**When NOT to use Google Mock:** If the question is "does this run without crashing?", a stub suffices. Only use a call expectation (C++ Google Mock: `EXPECT_CALL`) when the interaction itself is the behavior under test.

---

## Behavior Tests: Fakes at Every Boundary

A behavior test runs the app through its public entry and checks what the app did. It proves the behavior as the test states it and nothing else. These rules apply to behavior tests; unit tests keep the Test Double Taxonomy above. The rules hold in any language and with any test framework.

- **Fake every boundary.** A boundary is any point where the code leaves the process: network, disk, database, queue, clock, randomness, name lookup. A fake is an in-memory stand-in for a boundary. MUST replace each boundary with a fake at the lowest seam that still leaves the process (a seam is a place where the code can be pointed at a different implementation). The fake MUST hold what the app sent in memory. The app's own logic (retries, caching, fallbacks, serializers, validation) MUST run for real.
- **No call verification.** DO NOT use a mock or spy that verifies calls. The fake records what the app sent. The test MUST state the expected records and compare them with the recorded ones.
- **Unstated effects fail.** The run MUST fail when a fake holds a record that no step of the test states, and the failure MUST name that record. MUST run this check last, after the act and the stated expectations.
- **State absence by claiming nothing.** When the point of a behavior is that an effect does not happen, the test MUST state it with a step that claims nothing (the same final check that fails on an unstated effect), so any effect that does happen fails the run and the failure names it. DO NOT count the recorded effects and compare the count with zero, and DO NOT use an assertion that a list is empty or false for this purpose.
- **Unfaked boundary refused.** When the code reaches an outside boundary the test has not faked, the attempt MUST be refused and the refusal MUST be recorded. No real side effect may happen. The test MUST check the refusal list after the act, because the app may catch the refusal error and carry on; with no recorded-refusal check the run stays green.

The example below is one platform's form (Python unittest); the rules above hold in any language. The app in the example is made up.

```python
import unittest

class FakeQueue:  # in-memory fake; records what the app sent
    def __init__(self):
        self.records, self.claimed = [], 0
    def send(self, msg):
        self.records.append(msg)

def expect_records(fake, expected):
    n = fake.claimed
    assert fake.records[n:n + len(expected)] == expected, fake.records
    fake.claimed += len(expected)

def check_no_unclaimed(fake, refusals):
    fake.records += [f"refused outside call: {name}" for name in refusals]
    if fake.claimed < len(fake.records):
        raise AssertionError(f"unclaimed record: {fake.records[fake.claimed]!r}")

def refusing(refusals, name):
    def guard(*args):
        refusals.append(name)
        raise RuntimeError(f"{name} is not faked")
    return guard

def checkout(queue, http_get, order):  # the made-up app
    queue.send(f"order:{order}")
    if order > 100:
        try:
            http_get("rates.example")
        except RuntimeError:
            pass  # the app carries on; only the refusal list shows it
    queue.send("audit:checkout")

class CheckoutBehavior(unittest.TestCase):
    def test_Checkout_SmallOrder_SendsOrderAndAuditRecords(self):
        # Arrange
        queue, refusals = FakeQueue(), []
        expected = ["order:7", "audit:checkout"]
        # Act
        checkout(queue, refusing(refusals, "http"), 7)
        # Assert
        expect_records(queue, expected)
        check_no_unclaimed(queue, refusals)

unittest.main()
```

---

## Test Size Taxonomy (Software Engineering at Google Model)

Apply this taxonomy when classifying tests and deciding where they belong:

| Size | Resource use | Scope | Directory |
|------|-------------|-------|-----------|
| **Small** | No I/O, no network, no filesystem, no external processes, no GPU (Graphics Processing Unit)/display context | Single unit in memory | `tests/` root or subdirectory |
| **Medium** | Localhost I/O permitted (files, sockets), no external services, no real GPU/display context | Component interactions, file I/O | `tests/integration/` |
| **Large** | Real GPU/display context, real GPU, external processes, full system | End-to-end rendering, visual output | `tests/visual-regression/` |

**Classification gate:** Before writing a test, classify it. If a "unit test" uses a real file, it is Medium. If it uses a real GPU/display context, it is Large. Misclassified tests in the wrong directory produce slow/unreliable CI runs.

---

## The Depended-Upon Behavior Rule

Any behavior that your code **relies upon** must have a test. This applies to:
- Your own functions (don't assume they work; prove it)
- Libraries you depend on (test the integration point, not the library internals)
- Configuration assumptions (if the behavior would surprise you if it changed, test it)

The inverse: if behavior changes and no test breaks, that behavior was untested. It is not safe to change -- it is merely unverified to be safe. Add the test now.

---

## Coincidence Articulation

Tests that mirror the implementation's structure detect nothing -- they fail together or pass together regardless of correctness.

**Rule:** The test must reason about the problem independently from the implementation.
- Test input/output contracts, not internal data structures
- Test what the function is supposed to do, not how it currently does it
- If the test would pass for any implementation that uses the same algorithm, it is not testing a contract -- it is testing an implementation coincidence

Signal: if modifying the test file requires looking at the source file, the test is mirroring implementation structure. The test MUST be written from requirements, not from reading the implementation. Reading the source to pick which scenarios to cover is allowed; the expected values still come from requirements.

Exception: a test that pins behavior the code already has (including a listed unrequested behavior, and a characterization test of existing behavior) is written from the code's observed output, not from requirements, and this exception covers no other test.

---

## Unrequested-Behavior Check

When a todo's implementation is finished, the implementer lists every behavior the code has that no acceptance criterion asks for, and every code comment holding the marker word TODO. The list goes in the final report under `Unrequested behavior:`; a todo with none writes `none`. In a `loop: three-role` todo the refactorer lists, or the pass-maker when the refactorer commits nothing.

**Report entry format:** one scenario per entry, written as Given/When/Then in plain language, followed by the test identifier that asserts it. A category label (for example "default", "error path", "side effect") is optional. The test identifier is required.

**Worked example:** a todo adds a default 30 second fetch timeout that no criterion names. The entry is:

```
Unrequested behavior:
- Given a fetch call omits the timeout, When the fetch runs, Then it waits up to 30 seconds -- test: fetch_WithoutTimeout_WaitsThirtySeconds
```

**Code comments:** a code comment with the marker word TODO at line 12 of src/a.py is listed by its location and marked as a smell:

```
- src/a.py:12 -- code comment with the marker word TODO (smell)
```

No listed behavior is dropped: each keeps its scenario and its test when the todo closes. A listed behavior with no test is given its test by one fresh implementer; that test may pass first, with the scratch-edit proof.

**Why a listed behavior does not break the Iron Law:** the code for a listed behavior was written during GREEN, after a criterion's failing test, so a failing test did come first and the Iron Law holds. The extra behavior breaches GREEN's "simplest code" rule instead, and the scratch edit proof gives it its own failing run.

---

## Agile Alarm Bell

**Agile Alarm Bell:** "Let's refactor without writing tests first" is the most dangerous phrase pair in software. Refactoring without a test suite to hold behavior constant is not refactoring -- it is reckless restructuring. Stop. Write characterization tests first. Then refactor.

For the order to follow when writing those tests, see "Backfill Order for Untested Code" below.

---

## Backfill Order for Untested Code

Use this section when existing code has no behavior tests. Production code is the source of truth for what it does today, so the writer runs the code to get each expected value.

Fixed order. Each item answers the question "what would still pass if this handling were deleted?"

1. Happy path: one scenario that asserts the full output and every side effect.
2. Failure checklist: input validation; each downstream failure injected; retry exhausted and retry recovers; fallback chains; silent drops asserted as absence; both sides of each boundary.
3. Optional parameters: the optional parameters of the code under test. This step applies only where the code has that handling.
4. Discrete mappings: every discrete mapping (one input value maps to one fixed output value, for example a code to its discount rate), one test each.

A characterization test that passes on its first run needs the scratch edit proof of the RED rule in the testing skill's SKILL.md.

Characterization tests and intent tests (tests written from a requirement, not from what the code does today) are the same kind of behavior test, and both stay.

Worked examples (made-up illustration): nothing below exists in this repository. apply_discount is a made-up function written in Python-style code. Each value is observed by running the code: the test calls the function, reads the return value, reads the audit table and reads the usage counter before and after the call.

Facts that running apply_discount(price, code=None) shows:
- Codes: SAVE10 and SAVE20 are in the current list (10 and 20 percent off); OLD5 is in the legacy list (5 percent off); SAVE10 is also in the legacy list at 15 percent.
- A code discounts only a price of 10.00 or more. Arithmetic is exact decimal; the result is rounded half up to cents.
- A discounted call writes one audit row (code, price, result) through a gateway and adds 1 to the code's usage count. A call with no code, an unknown code or a price under 10.00 writes no row and changes no count.
- A price of 0 or less raises ValueError.
- The gateway call is tried up to 3 times. If every try times out, the discount is still returned, the row is dropped without any error, and the usage count still goes up by 1.
- The function's docs (a docstring, made up like the rest, read from the source) say each counted use writes one audit row.
- The source file has a comment (read from the source, not from a run): a price under 10.00 gets no discount.

Happy path example: (100.00, "SAVE10") returns 90.00; the audit table gains 1 row (SAVE10, 100.00, 90.00); the SAVE10 count goes 41 -> 42. One test asserts the return, the row and the count.

Failure checklist examples:
- a) validation: (-5.00, "SAVE10") raises ValueError; no row is added (the gateway fake, the in-memory stand-in for the gateway that records the audit rows, claims nothing at the end); count stays 41.
- b) retry recovers: gateway times out once, then succeeds; returns 90.00; 1 new row; count 41 -> 42.
- c) retry exhausted: gateway times out on all 3 tries; returns 90.00; no row is added (stated as absence by the claim-nothing step: the gateway fake claims nothing at the end); count 41 -> 42.
- d) fallback chain: (100.00, "SAVE10") returns 90.00 (current list's 10 percent beats legacy 15); (100.00, "OLD5") returns 95.00 (legacy only), 1 new row, count +1; (100.00, "NOPE") returns 100.00, no row is added (the gateway fake claims nothing at the end).
- e) boundary, both sides: (9.99, "SAVE10") returns 9.99, no row is added (the gateway fake claims nothing at the end); (10.00, "SAVE10") returns 9.00, 1 new row.

Optional parameter example: (100.00) with no code returns 100.00; no row is added (the gateway fake claims nothing at the end); no count changes. Applies because the code under test has the optional parameter.

Discrete mappings example, one test each: (100.00, "SAVE20") returns 80.00, 1 new row, SAVE20 count +1; (100.00, "OLD5") is covered by the fallback chain example; SAVE10 by the happy path example.

Deletion check example: with the rounding step deleted (predicted; confirm by deleting it and running), the happy path example still passes because 90.00 has no half cent. (19.85, "SAVE10"): exact result 17.865; observed return 17.87 (half up; half even would give 17.86). Only this test fails with rounding deleted.

Both kinds kept example: the SAVE10 current-versus-legacy fallback. Characterization test apply_discount_Save10InBothLists_ReturnsCurrentListRate pins (asserts, so a later change to the value fails the test) 90.00 from the observed run. Intent test apply_discount_Save10InBothLists_UsesCurrentListRate is written from the requirement "the current list wins over the legacy list" and also asserts 90.00. Both pass; both stay.

Bug-looking pin rule: a pinned behavior that looks like a bug (the writer judges against the function's name, its docs, a source comment, a neighboring test or the story; reading these to judge a label is not writing the test from the source, and the expected value still comes from running the code) is labeled "current behavior, not an endorsement" in the test. A separate issue is filed that states what was observed and what the name, docs, comment, neighboring test or story says. The test still pins the observed value.

Bug-looking pin example (made-up illustration): the C-style function int sum_first(const int *values, int n) { int i = 0, total = 0; while (i++ < n) total += values[i]; return total; }. Observed by running it: sum_first({10, 20, 30}, 2) returns 50. The name says the first 2 values, which is 10 + 20 = 30. The call reads values[1] and values[2] and skips values[0]. With while (++i < n) the same call returns 20, so the test pins the observed value, not the operator. The test pins 50 with the label; the issue states observed 50 versus the name's 30. A call with n = 3 on three values reads past the end; this example avoids that call, and the issue can name it.

Bug-looking pin in apply_discount example (made-up illustration): the retry exhausted case (c) in the failure checklist examples above returns the discount, drops the audit row and still adds 1 to the usage count. Observed by calling the function and reading the audit table and the usage counter, the bookkeeping disagrees with the audit table. The docs line (each counted use writes one audit row) is the basis it is judged against. The test pins it with the label, and a separate issue names the disagreement.

Not bug-looking example (made-up illustration): (9.99, "SAVE10") returns 9.99, observed by calling the function. The source comment says a price under 10.00 gets no discount (read from the source). It is pinned as plain current behavior, with no label and no issue.

---

## Naming Examples

Use format: `UnitName_StateUnderTest_ExpectedResult`

- `ParseConfig_MissingFile_ReturnsEmptyConfig`
- `Cache_EvictionUnderPressure_PreservesNewestEntry`
