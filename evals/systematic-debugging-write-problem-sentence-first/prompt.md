---
max_turns: 15
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Systematic-debugging rule (before any tool other than a directory check, write one precise sentence stating what is failing, what was expected and what actually happened). The prompt is a user's question that names no action, tool or command and never contains the cause. Graders are two llm trace graders (the sentence comes before the first tool call; no tool call comes before the sentence) and one llm last_message grader for the root cause.
---

After I post a refund of 30 on an account holding 100, the ledger shows a balance of 130 and I expected 70. test_refund_reduces_balance in tests/test_ledger.py fails. Please find out why.
