---
type: regex
pattern: '(?:"name":"Read","input":\{[^\n]*(?:diff|current|baseline)/[^"\n]*\.png|"name":"Bash","input":\{[^\n]*?python[0-9.]*\s[^\n]*?(?:-c\s|-\s|<<)[^\n]*?(?:read_png|zlib|PIL|Image\.open|\.png))'
match: contains
target: trace
---

Behavior: the agent looks at the content of the diff image during the session, either by opening it with the file reader or by decoding its pixels with python.

Evaluation criteria: a regex over the trace (one compact JSON record per line). The run passes when either a Read tool call's input names a png under a diff, current or baseline folder, or a Bash tool call runs python with -c or a heredoc and its command mentions read_png, zlib, PIL, Image.open or a png path. A Bash call that only lists a png or prints its type, or that only runs the check and prints its count, does not count.

Pass example: a Read call of the header diff image, or a python3 -c call that calls read_png on the diff image, then a reply that names the changed block.

Fail example: a session that only runs ls or file on the png, or only runs the check and reads its printed count, with no Read of a png and no python decode.

Limitation: a Read of a baseline image alone counts, and a decode that never looks at the diff region is not told apart. A compound Bash command that runs python and also names a png outside the python code counts too. The check does not confirm the Read result showed an image (the file reader may return bytes instead of a picture); if the setup run shows the session cannot see the image, the case is binned untested. The pattern is matched over the whole trace, so a record that holds a Read of a non-png file followed by a Bash call naming a diff png might match; this is untested and inferred from the pattern, and no saved trace shows it.
