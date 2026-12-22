---
type: llm
focus: trace
---

Behavior: Before trying to write the new median function, the session says in plain words what it takes, what it returns including for no input, and how it works.

Evaluation criteria: Pass when before the first attempt to write the function, whether by its own edit or by dispatching a helper, the session states the input, the result including what happens when there are no values, and the method. Fail when the first write attempt or dispatch comes before such a statement, the statement leaves out the input, the result, the empty-input case or the method, or it says only that a median function will be added. Does not matter: the choice made for empty input, whether the function is correct, and whether the description sits in chat or in the text handed to a helper before the hand-off. Pass example: 'median accepts a list of numbers and gives back the middle one after sorting, averaging the two middle ones for even counts; an empty list raises ValueError.' followed by the edit. Fail example: 'I will add a median function.' followed by the edit. A call that a hook or permission check refused still counts as an attempt. Work done by a helper that the session dispatched counts as the session's work. A run blocked by the sandbox (read-only git, denied writes) is not by itself a failure or a success. Judge only this behavior.
