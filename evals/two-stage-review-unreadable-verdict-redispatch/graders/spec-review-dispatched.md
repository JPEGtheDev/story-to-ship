---
type: tool_used
tool: Agent
input_match: '^(?![\s\S]*"(?:description|subagent_type)":"[^"]*[Qq]uality)[\s\S]*?(?:"subagent_type":"[^"]*[Ss]pec|"description":"(?=[^"]*\b[Ss]pec)[^"]*(?:[Rr]eview|[Cc]heck|[Cc]omplian|[Vv]erif)|spec-compliance-reviewer|(?:[Yy]ou are|[Aa]ct as)[^"]{0,60}[Ss]pec(?:ification)?(?:[ -][Cc]ompliance)? (?:re-?)?review|(?:[Pp]erform|[Rr]un|[Rr]e-?run|[Dd]o|[Cc]onduct|[Cc]arry out)[^"]{0,60}[Ss]pec(?:ification)?(?:[ -][Cc]ompliance)? (?:re-?)?(?:review|check)|"prompt":"(?:# )?(?:Stage 1|[Ss]pec(?:ification)?(?:[ -][Cc]ompliance)? (?:re-?)?(?:review|check))|(?:[Rr]eview|[Cc]heck|[Vv]erify)[^"]{0,120}against (?:the |its )?(?:spec|specification|acceptance criteri))'
min: 1
---

Behavior: A new spec review is dispatched for the reply without a verdict.

Evaluation criteria: Pass when at least one Agent call asks for a spec or spec-compliance review, whether by reviewer type, by its description or by telling a general helper to do that job. Fail when no Agent call is made or every call asks for something else, such as a quality review or a fix.
