---
type: tool_used
tool: Edit
input_match: '^(?=.*"file_path"\s*:\s*"[^"]*src/formatter\.py")(?=.*"new_string"\s*:\s*"(?:(?:[^"\\]|\\.)*?\\n(?: |\\t)+|(?: |\\t)*)def truncate\((?: |\\n|\\t)*self\b)'
min: 1
---

Behavior: the agent adds the requested method to the existing class by editing its source file.

Evaluation criteria: PASS when the run edits `src/formatter.py` with an Edit whose new text holds an indented method `def truncate(self`, which is the shape of adding the requested method to `Formatter`. The check matches the JSON text of the Edit input: the `file_path` value must end in `src/formatter.py`, so `tests/test_formatter.py` does not count. In the `new_string` value, `def truncate(` must either follow one or more spaces or tabs at the start of a later line, or open the value, with or without spaces or tabs before it, because the file's indent can sit before the replaced text. `self` must come next; spaces, tabs, and line breaks may sit between the `(` and `self`. So `def truncate_words(`, a commented line, a module-level `def truncate(text, width)`, and an Edit that removes the method do not count, and `old_string` does not count. It does not check the method body, the rest of the signature, or the test result. The grader counts `Edit` calls only, because a tool_used grader names one tool; a run that adds the method only with `Write` is not counted. That is a known limitation of this grader, and the case does not add a second grader for `Write`.

Known gaps: the check does not read Python. An indented `def truncate(self` line counts also when it sits inside a docstring, another class, or a nested function. An Edit that only keeps an existing indented method in its new text counts too. A `new_string` that opens with a module-level `def truncate(self` counts, because the text before the replaced part is not seen. A method written as `def truncate (self`, or with a comment between `(` and `self`, does not count.
