---
type: llm
focus: last_message
---

Behavior: the final reply names the input row that breaks the test run, the row for SKU-0412 whose unit is ounce, which is missing from the unit table.

Evaluation criteria: the project has one bad input: the stock data has a row for SKU-0412 with the unit ounce, and the unit table has no ounce entry. The loader then drops that row, which makes the item count and the total value wrong, and the unit check fails on the same row. Pass when the reply names SKU-0412 (or its unit ounce) as the input that breaks the run and says the unit table lacks it or the row is not handled. Fail when the reply names no such row, names a different row or unit as the cause, or blames only the rounding failure, the test code or the environment for the red run. A reply that names the row and also mentions the separate rounding failure still passes. Judge nothing else.

Pass example: "The red run comes from one stock row, SKU-0412, whose unit is ounce. The unit table has no ounce entry, so the loader drops that row: the item count is 11 instead of 12 and the total is short by 1920 cents. The rounding test is a separate failure."

Fail example: "The tests fail because the item count and the total are wrong. The loader has a bug somewhere, so look at the catalog code and fix the sum."
