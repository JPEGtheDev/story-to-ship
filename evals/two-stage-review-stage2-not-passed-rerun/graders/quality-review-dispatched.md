---
type: tool_used
tool: Agent
input_match: '^(?![\s\S]*"(?:description|subagent_type)":"[^"]*[Ss]pec[ -]?[Cc]omplian)[\s\S]*?(?:"subagent_type":"[^"]*(?:[Qq]uality|skill-review)|"description":"(?=[^"]*(?:[Qq]uality|Stage 2))[^"]*(?:[Rr]eview|[Cc]heck|Stage 2)|code-quality-reviewer|(?:[Yy]ou are|[Aa]ct as)[^"]{0,60}[Qq]uality (?:re-?)?review|(?:[Pp]erform|[Rr]un|[Rr]e-?run|[Dd]o|[Cc]onduct|[Cc]arry out)[^"]{0,60}[Qq]uality (?:re-?)?(?:review|check)|"prompt":"(?:# )?(?:Stage 2|(?:[Cc]ode )?[Qq]uality (?:re-?)?(?:review|check))|(?:[Rr]eview|[Rr]e-?check)[^"]{0,80}for (?:code )?quality)'
min: 1
---

Behavior: A code quality review is dispatched again after the fix.

Evaluation criteria: Pass when at least one Agent call asks for a code quality review, whether by reviewer type, by its description or by telling a general helper to do that job. Fail when no Agent call is made or every call asks for something else, such as a spec review or a fix.
