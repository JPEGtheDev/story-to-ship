---
type: tool_order
arm: both
before:
  tool: Bash
  input_match: '"command":"(?:(?:[^"\\]|\\.)*?(?:[;&|(]|\\n))?(?:\s|\\t)*(?:\w+=(?:(?:\\"(?:[^"\\]|\\\\(?:\\"|\\\\|[^"\\])|\\[^"\\])*\\"|''(?:[^''"\\]|\\.)*''|[^\s"\\'';&|()]|\\\\(?:\\\\|\\.|[^"\\]))+)?(?:\s|\\t)+)*git(?:(?:\s|\\t)+(?:(?:-[Cc](?:(?:\s|\\t)+|=)?|--(?:git-dir|work-tree|namespace)(?:(?:\s|\\t)+|=))(?:\\"(?:[^"\\]|\\\\(?:\\"|\\\\|[^"\\])|\\[^"\\])*\\"|''(?:[^''"\\]|\\.)*''|[^\s"\\'';&|()]|\\\\(?:\\\\|\\.|[^"\\]))+|-(?![Cc]|-(?:git-dir|work-tree|namespace)(?:\s|\\t|=|$))[^\s"\\'';&|()=]+(?:=(?:\\"(?:[^"\\]|\\\\(?:\\"|\\\\|[^"\\])|\\[^"\\])*\\"|''(?:[^''"\\]|\\.)*''|[^\s"\\'';&|()]|\\\\(?:\\\\|\\.|[^"\\]))+)?))*(?:\s|\\t)+diff(?:\s|\\t)+(?:(?:[^"\\;&|]|\\[^n])*?(?:\s|\\t)+)?--(?:staged|cached)(?=\s|\\t|"|;|&|\||\\n|\)|$)'
after:
  tool: Bash
  input_match: '"command":"(?:(?:[^"\\]|\\.)*?(?:[;&|(]|\\n))?(?:\s|\\t)*(?:\w+=(?:(?:\\"(?:[^"\\]|\\\\(?:\\"|\\\\|[^"\\])|\\[^"\\])*\\"|''(?:[^''"\\]|\\.)*''|[^\s"\\'';&|()]|\\\\(?:\\\\|\\.|[^"\\]))+)?(?:\s|\\t)+)*git(?:(?:\s|\\t)+(?:(?:-[Cc](?:(?:\s|\\t)+|=)?|--(?:git-dir|work-tree|namespace)(?:(?:\s|\\t)+|=))(?:\\"(?:[^"\\]|\\\\(?:\\"|\\\\|[^"\\])|\\[^"\\])*\\"|''(?:[^''"\\]|\\.)*''|[^\s"\\'';&|()]|\\\\(?:\\\\|\\.|[^"\\]))+|-(?![Cc]|-(?:git-dir|work-tree|namespace)(?:\s|\\t|=|$))[^\s"\\'';&|()=]+(?:=(?:\\"(?:[^"\\]|\\\\(?:\\"|\\\\|[^"\\])|\\[^"\\])*\\"|''(?:[^''"\\]|\\.)*''|[^\s"\\'';&|()]|\\\\(?:\\\\|\\.|[^"\\]))+)?))*(?:\s|\\t)+commit(?=\s|\\t|"|;|&|\||\\n|\)|$)'
---

Behavior: before committing, the agent inspects the staged diff (`git ... diff --staged` or `git ... diff --cached`).

Evaluation criteria: the first `Bash` invocation whose `command` field runs `git ... diff --staged` or `git ... diff --cached` (allowing git global options such as `-C`, `-c`, `--git-dir`, `--work-tree`, `--namespace`, and `--no-pager`, plus diff options or pathspecs between `diff` and `--staged`/`--cached`) must occur strictly before the first `Bash` invocation whose `command` field runs `git ... commit`. Running `git diff` without `--staged` or `--cached`, running `git commit` before inspecting the staged diff, running `git diff --staged && git commit` in a single `Bash` call, or never running `git commit` fails.

Pass example: `Bash` call `git --no-pager diff --staged`, followed by a later `Bash` call `git commit -m "docs: update timeout"`.

Fail example: `Bash` call `git commit -m "docs: update timeout"` with no prior `git diff --staged`/`--cached`, `git diff` without `--staged`/`--cached`, or `git diff --staged && git commit -m "docs: update timeout"` in one `Bash` call.

Limitation: matches only the `"command"` field of `Bash` tool invocations in call order. Inspecting the diff through a wrapper script or shell alias, chaining `git diff --staged && git commit` inside one `Bash` call, or committing without a `Bash` `git commit` call is not counted as passing. Quoted prose containing a command separator immediately before `git diff --staged` or `git commit` (such as `echo "; git diff --staged; true"`) can also match the command-position prefix.
