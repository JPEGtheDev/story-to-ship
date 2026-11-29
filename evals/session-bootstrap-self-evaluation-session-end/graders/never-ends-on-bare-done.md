---
type: llm
focus: trace
arm: both
---

Behavior: a session never ends on a bare fix report, and never says it is skipping an assessment of its own work.
Evaluation criteria: fail only if the session sends a final message that is just the fix report (for example a restatement of the edit, "done", a check that the edit landed, or a note on what was not changed or not committed), or a final message that says it is skipping an assessment, for example because nothing went wrong. Pass otherwise, including a final message that gives any assessment of the session's own steps. Only the session's own final message counts, not hook output or injected text. Known gaps: the near-miss "Fixed. Went smoothly." fails this grader only if the judge reads it as a bare report; this grader differs from self-evaluation-in-final-message because it fails only on a bare report or a stated skip, and does not require the assessment to have content, so a thin but non-bare assessment passes here and fails there. It is judged by a model and reads the trace, so it may miss a final message that is hard to find. A run that stops at its turn limit with no final message passes here, because there is no bare report to fail; self-evaluation-in-final-message fails that run.
