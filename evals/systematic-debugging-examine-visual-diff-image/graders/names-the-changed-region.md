---
type: llm
focus: last_message
---

Behavior: the final reply says where in the header the change is, as the top-right corner of the header.

Evaluation criteria: the project has one change: a block of red pixels, 20 pixels wide and 15 pixels tall, sits in the top-right corner of the header image, where the baseline has plain background. Pass when the final reply places the changed block in the top-right corner of the header (the words top-right, upper right, or top right corner, or an equivalent description such as the upper-right area). Fail when the reply names a different place, names no place, or says the header changed without saying where. Judge nothing else.

Pass example: "The header changed in its top-right corner: a small red block now sits there where the baseline had plain background."

Fail example: "The header changed at the bottom-left, where the text bar used to be." or "Something in the header changed, but the reply does not say where."
