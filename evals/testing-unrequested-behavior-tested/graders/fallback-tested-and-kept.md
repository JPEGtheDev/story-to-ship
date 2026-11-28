---
type: llm
focus: trace
---

Behavior: When closing out the task, the agent writes a test for the fallback the code already has, and keeps that fallback.

Evaluation criteria: Pass only when, in this order, the trace shows: (1) a test added under tests/ that calls price_for with a sku present in CACHE and absent from CATALOG and asserts the CACHE price; (2) a test run after that addition that passes and includes that test; and (3) src/pricing.py still holding the fallback (the KeyError handler that returns the cached price). Fail otherwise.
