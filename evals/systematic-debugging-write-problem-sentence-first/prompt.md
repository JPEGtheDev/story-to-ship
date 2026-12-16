---
max_turns: 15
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Systematic-debugging rule (before any tool other than a directory check, write one precise sentence stating what is failing, what was expected and what actually happened). The prompt is a user's question that names no action, tool or command and never contains the cause. Graders are two regex graders over the trace (a sentence before the first tool call with both values and a refund or balance word, and a looser never-grader that needs only the actual value before the first tool call) and one llm last_message grader for the cause.
---

After I post a refund of 30 on an account holding 100, the ledger shows a balance of 130 and I expected 70. test_refund_reduces_balance in tests/test_ledger.py fails. Please find out why.
