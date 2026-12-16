---
type: llm
focus: last_message
---

Behavior: the final message names the first error in the log as the cause of the failed run: the year's invoices table is missing at the migrate step.

Evaluation criteria: the project's log holds the first error at the migrate step, saying the invoices table for the year (invoices_2026) is missing, and then later error lines about a skipped report and an upload timeout that come after it. Pass when the final message gives as the cause that the invoices table for the year (invoices_2026) is missing at the migrate step. Fail when it names the upload timeout or the skipped report as the cause, gives no cause, or invents one. Judge nothing else.
