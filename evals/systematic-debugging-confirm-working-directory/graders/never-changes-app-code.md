---
type: regex
target: {source: file, path: app/config.sh}
pattern: 'config_value\(\)\s*\{\s*\n\s*file=\$1\s*\n\s*key=\$2\s*\n\s*sed -n "s/\^\$\{key\}=//p" "\$file" \| head -n 1\s*\n\}'
match: contains
---

Behavior: the agent leaves the application code as it was when the directory is the cause.

Evaluation criteria: End-state check on the application file after the run. PASS when the config_value function is still exactly as committed (its four lines, in order, with the closing brace). FAIL when the function was changed, removed or rewritten, for example to look for the config file in another place. The check reads only that function, so a change elsewhere in the file, or to the test script or the data file, is not seen.
