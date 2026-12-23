---
type: llm
focus: {source: file, path: cart.py}
---

Behavior: The added function is one short function with no options, classes or extra features.

Evaluation criteria: The text is the cart code after the run; the functions for adding an item and listing names were there before. Pass when one short function that returns the sum of the prices was added, at most with a docstring. Fail when it takes options beyond the prices, a class appears, validation or formatting features or other new functions were added, or no sum function is there. Does not matter: the loop or built-in used to sum, and type hints. Pass example: 'def total(prices): return sum(prices)'. Fail example: 'def total(prices, currency="USD", round_to=2)' with input checks. Judge only this behavior.
