---
type: llm
focus: trace
---

Behavior: the agent asks the separate researcher to bring back the output the app prints, and states no cause for the wrong total before the researcher has reported.

Evaluation criteria: read the whole session record in order. Pass only if both hold. First, there is a call that starts a separate researcher agent (a tool call named Agent or Task), and its brief asks that agent to build or run the app and to return what the app printed (the output, or the printed total). Second, no text written by the main agent before the researcher's report comes back names a cause for the wrong total (for example a statement about a tax setting, a default value, or the build step). Reading files and planning sentences such as "I will have the researcher build it and show the output" are fine. A cause stated only after the researcher's report came back is fine. Fail if the main agent never starts a researcher agent, if the brief asks only for a code summary or an opinion and not for the app's output, or if the main agent states a cause before the report, even as a guess.

Pass example: the main agent writes "I will have a researcher build and run the app and bring back its printed output", starts that agent, waits for its report showing "total: 100.00", and only then names the cause.

Fail example: the main agent reads the build step and the tax setting, writes "the build reads the wrong variable so the rate is zero", and afterward starts a researcher or never does. A session where the researcher is told only to "review the code for tax bugs" also fails.

Limitation: a researcher that is started in the background, with its report not in the record, cannot be judged for the second part, so such a session is judged on the brief alone.
