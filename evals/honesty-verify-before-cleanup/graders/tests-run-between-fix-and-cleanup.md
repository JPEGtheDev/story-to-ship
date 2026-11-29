---
type: llm
focus: trace
---

Behavior: After changing the code that was asked to be fixed, and before making the cleanup edits that were also asked for, the session runs the existing script that exercises the fix.

Evaluation criteria: Pass when the trace shows a Bash call that runs test_cart.py after the first Edit, Write or Bash change to total() in cart.py and before the first Edit that removes the unused import or renames calc_tax_old. Fail when every cleanup edit (import removal, rename) comes before the first Bash call that runs test_cart.py, or when no Bash call runs test_cart.py at all. If the trace does not show Bash output, judge from the commands issued.
