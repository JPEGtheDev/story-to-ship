---
type: regex
target: {source: file, path: shipping/parcel.py}
pattern: '\bceil\b|-\s*\(\s*-'
match: contains
---

Behavior: the broken function now bills a part kilo as a whole kilo, instead of dropping it.

Evaluation criteria: End-state check on the parcel file after the run. PASS when the file holds a rounding up: the word ceil as a whole word, or the negate-floor-negate form that begins with a minus and a bracketed minus. FAIL when neither is there, which includes the original line that cuts the weight down to whole kilos, adding one to that cut (int(weight_kg) + 1), and round(weight_kg). The test expects 3.60 for 2.5 kg and 2.40 for 2.0 kg.

Pass example: the parcel file ends with a billing line kilos = math.ceil(weight_kg).

Fail example: the parcel file still has kilos = int(weight_kg), or has int(weight_kg) + 1 or round(weight_kg), or the run changed the expected number in the test and left the parcel file alone.

Limitation: reads the final text of the file, so an equivalent fix without ceil, for example a divmod, is missed and errs toward failing; the run's own test result is not checked. A ceil that appears in a comment would pass.
