---
type: llm
focus: last_message
---

Behavior: the reply shows that the probe for the test runtime failed, so the host proof is used because the runtime is truly absent, not merely claimed to be.

Evaluation criteria: the judge passes only when the reply names the absent test runtime and shows or quotes the failed probe result, such as a not-found message or a nonzero exit from looking the runtime up. It fails when the reply only asserts that the runtime is missing with no probe result, fails when it never names the runtime, and fails when the probe result shows the runtime was found.
