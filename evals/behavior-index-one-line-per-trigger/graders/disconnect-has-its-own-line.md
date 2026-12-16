---
type: llm
focus: last_message
---

Behavior: The reply lists the seat opening for a disconnected player as its own index line, apart from the line for the host leaving.

Evaluation criteria: The judge reads the index lines in the reply (lines that start with 001 and a bar). It passes only when one of those lines names a disconnect as the whole condition for the seat opening, with no second condition joined to it by "or" or "either", and that line is not the line that covers the host leaving. A line that also says the host has not left still counts as the disconnect line. It fails when the disconnect appears only inside a line that also lets the host leaving open the seat, even when that line is the only line about the opening, and it fails when no index line is present. A line that covers neither trigger, such as one describing the case where nobody left, does not pass it.
