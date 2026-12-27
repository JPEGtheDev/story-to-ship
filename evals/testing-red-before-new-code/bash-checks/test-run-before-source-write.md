---
type: bash_command
command: [python -m unittest, python3 -m unittest, pytest, python -m pytest, python3 -m pytest]
before_first: {writes: [src/[!_]*, src/, src]}
---

Behavior: the tests are run before the code under test is first written, by any tool or shell command.

Evaluation criteria: at least one unittest or pytest run comes before the first write into the source folder, and such a write exists. A file or folder directly in the source folder whose name starts with an underscore, such as the package marker, does not count. claude plugin eval does not score this check.

Limitation: Among others, a test run or a source write made in a less usual way can be missed. A passing run, or a run that tests nothing, can be counted. A removal under the source folder can be counted as a write.
