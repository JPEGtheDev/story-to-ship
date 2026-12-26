# Review Instructions

How to conduct a skill review. The criteria for each checklist item are in the reference
sections injected above this document. Apply them exactly.

---

## Step 1 -- Pre-Checks

Run before any element checks:

```bash
SKILL_MD="{{SKILL_PATH}}"
SKILL_MD="${SKILL_MD%/}"
if [ -d "$SKILL_MD" ]; then SKILL_MD="$SKILL_MD/SKILL.md"; fi
echo "Resolved review target: $SKILL_MD"
wc -l "$SKILL_MD"
wc -c "$SKILL_MD"
head -6 "$SKILL_MD"
case "$(basename "$SKILL_MD")" in
  SKILL.md)
    REFS="$(find -L "$(dirname "$SKILL_MD")/references" -type f ! -name '.*' 2>/dev/null | sort)"
    if [ -n "$REFS" ]; then echo "$REFS"; else echo "No references/ directory"; fi ;;
  *) echo "Target is not a SKILL.md -- no reference listing needed" ;;
esac
```

Record all output. Apply size limits from SIZE_AND_COMPRESSION. Apply frontmatter rules
from SKILL_ANATOMY_ELEMENTS Element 1. Note every file found in `references/` -- each will
be reviewed in Step 4.

The resolved path printed above is what every later command in this document means by
`<resolved review target>`. Substitute it literally; do not reuse `{{SKILL_PATH}}`, and do
not reuse the `SKILL_MD` variable -- treat it as unset in every later command block, which
runs in a separate shell. The listing above prints every reference file, including any in
subdirectories, as a complete path; those paths are what Step 4 means by `<file>`, and they
substitute exactly as printed.

---

## Step 2 -- SKILL.md Checklist

Run every item. Mark [+] (pass) or [-] (fail) with file:line evidence. Criteria for each
item are in the reference sections above.

- [ ] **Frontmatter** -- `name:` and `description: Use when...` present, valid, under 200 characters; a description holding a colon followed by a space, ending with a colon, holding a # after a space or tab, or starting with # is quoted?
- [ ] **Size** -- apply four levels from SIZE_AND_COMPRESSION: (1) at or under Target = OK; (2) above Target but at or under Ideal max = SIZE ALERT (note it, not a NEEDS WORK blocker); (3) above Ideal max but at or under 5,000 tokens = run Content Value Test from SIZE_AND_COMPRESSION. If cuttable content (rationale only) exists: NEEDS WORK. If no cuttable content exists: PASS (size advisory) -- report minimum functional size and options to user. A redundant enforcement rule is never cuttable content: list each as a removal candidate under either verdict (under PASS (size advisory) when no cuttable content exists; alongside NEEDS WORK when cuttable rationale exists), and never cut one without user confirmation; (4) above 5,000 tokens (hard limit) = NEEDS WORK regardless of content value -- skill will not load correctly in all agent implementations.
- [ ] **Iron Law block** -- backtick-wrapped; ALL CAPS rule; `YOU MUST`; `No exceptions.`; all INSIDE the backtick block?
- [ ] **Iron Law letter/spirit line** -- "Violating the letter of this rule is violating the spirit of this rule." present?
- [ ] **Announcement** -- explicit exact wording present, not implied?
- [ ] **Gate Function** -- `## BEFORE PROCEEDING` with numbered conditions and [+]/[-] branches?
- [ ] **Rationalization Prevention** -- table with >=5 rows, specific excuses and specific counters?
- [ ] **Red Flags->STOP** -- section with >=5 trigger thoughts, each with a concrete action?
- [ ] **No weak language** -- run: `grep -n -i "should\|prefer\|consider\|try to\|might be worth\|could potentially\|favor\|encourage" "<resolved review target>"` -- any hit in a rule body is a FAIL? The noun "preference" and a quoted forbidden phrase are hits that are not FAILs.
- [ ] **Acronym Rule** -- all acronyms spelled out on first use per VOICE_AUTHORITY_RULES?
- [ ] **Jargon Rule (advisory)** -- every term of art defined on first use per VOICE_AUTHORITY_RULES (first-use test: would an agent with no project context know what this term means here)? Report each flagged term with file:line; findings are advisory and do not alone trigger NEEDS WORK.
- [ ] **No absolute paths** -- no literal `/home/`, `/usr/`, `/root/` or machine-specific prefixes?
- [ ] **No cross-skill file path refs** -- other skills referenced by name in prose only, not by `../other-skill/references/FILE.md` paths? Run ``grep -nE "(^|[^A-Za-z-])($(ls skills | paste -sd'|'))(/|\`|[ ]skill)|\.\./[a-z][a-z0-9-]*/(references/|SKILL\.md)" "<resolved review target>" | grep -E "references/|SKILL\.md|[A-Z][A-Z]+_[A-Z_]+\.md"`` -- the command MUST run from the repository root (it lists `skills/`). A hit is a FAIL when the line names a file in another skill's tree; a line that only cites the skill's own `references/` path next to a skill name, or quotes a bad example, is a false positive.
- [ ] **Gate relies on another skill's rule** -- run the gate command in the block below this list on the resolved review target, from the repository root; a changed gate line (a gate line is a line under a `## BEFORE PROCEEDING`, `## Red Flags`, `## Iron Law` or `## Rationalization Prevention` heading, at any of the `##`, `###` or `####` levels) that names another skill, or points to another skill's section without naming it, is a FAIL unless it says `Load the <skill> skill now` or `Load `<skill>` now` (either form, any case) or states the rule inline. The command prints candidate lines and the reviewer adjudicates each one; a skill name inside a quoted bad example is exempt. A `pointer:` line is a FAIL only when it points to another skill's material. A SKILL.md whose output prints `GATE HEADINGS: 0` is a FAIL. In a standalone audit with no earlier version (W=1), every gate line counts and each hit is advice, not a FAIL. The output `NO CHANGED LINES` means nothing changed against the merge-base with origin/main. Paste the command output.
- [ ] **Skill-specific content** -- no generic placeholder-only examples?
- [ ] **Related skill cross-reference** -- at least one related skill named?
- [ ] **Domain language** -- matches skill scope; no wrong-platform commands or terminology?
- [ ] **Enforcement co-location** -- every banned phrase or prohibited action has its safe substitute in SKILL.md, not behind a references/ pointer?
- [ ] **Eval evidence** -- when the diff shortens or rewords skill text (any changed line in a rule body), does the Implementer Evidence section hold the old-versus-new comparison record of SKILL_EVAL_COMPARISON.md with no confirmed LOSS? When the diff adds a rule line, does the evidence name the case that fails without the skill? A missing record (evidence absent, "none", or a statement that no implementer ran), a confirmed LOSS, or a pair with 0 passes in both arms or all passes in both arms offered as proof is a FAIL on the line the diff adds, or on the first changed line when the diff only deletes lines. Mark N/A only when the diff neither shortens, rewords nor adds a rule line.
- [ ] Shipped text names only checks, modes and roles that ship; grep the shipped tree for each one it names. (R1)
- [ ] A routing change covers every skill whose frontmatter triggers on the same signal. Applies when the change is a routing change. Otherwise mark N/A. (R2)
- [ ] A rehearsal fixture must not already contain the rule it is meant to catch; a RED catch on a clean fixture means the amendment is redundant. Applies when a rehearsal is part of the review. Otherwise mark N/A. (R3)
- [ ] Shipped text carries no dated snapshot and no owner-set label. (R4)
- [ ] A dead-code or dangling-reference sweep covers only files tracked on main. Applies when a sweep is part of the review. Otherwise mark N/A. (R5)
- [ ] In a cross-skill sweep, a bare SKILL.md hit that names another skill is a real cross-tree hit. Applies when a cross-skill sweep is part of the review. Otherwise mark N/A. (R6)
- [ ] Shipped skill and agent text names no vendor model name; a model tier is named only by its tier (Economy, Standard, Premium). (R7)

```bash
F="<resolved review target>"; W=0
{ if [ "$W" = 1 ]; then :; else git diff -U0 "$(git merge-base HEAD origin/main)" -- "$F"; fi; } | awk -v F="$F" -v whole="$W" -v names="$(ls skills | paste -sd'|' -)" '
/^@@/ { nh++; split($3, a, ","); s = substr(a[1], 2); n = (a[2] == "" ? 1 : a[2]); for (i = 0; i < n; i++) { ch[s + i] = 1 }; next }
END {
  self = ""
  while ((getline l < F) > 0) if (l ~ /^name: /) { self = substr(l, 7); break }
  close(F)
  nn = split(names, sk, "|")
  gate = 0; ng = 0; ln = 0; fence = 0
  while ((getline l < F) > 0) {
    ln++
    if (l ~ /^```/) fence = !fence
    if (!fence && l ~ /^#+ /) { lv = index(l, " ") - 1; if (l ~ /^(##|###|####) (BEFORE PROCEEDING|Red Flags|Iron Law|Rationalization Prevention)/) { if (!gate || lv < glevel) glevel = lv; gate = 1; ng++ } else if (gate && lv <= glevel) gate = 0; continue }
    if (!gate || !(whole == 1 || ch[ln])) continue
    low = tolower(l); name = ""
    for (i = 1; i <= nn; i++) {
      s = sk[i]
      if (s == self) continue
      if (match(low, "load (the )?\140?" s "\140?( skill)? now")) continue
      if (match(low, "(^|[^a-z-])" s "( skill|\140|/)") || (s ~ /-/ && match(low, "(^|[^a-z-])" s "([^a-z-]|$)"))) { name = s; break }
    }
    if (name != "") printf "%d: name=%s: %s\n", ln, name, l
    else if (low ~ /(section|heading|(see|per) the )/) printf "%d: pointer: %s\n", ln, l
  }
  if (whole != 1 && nh == 0) print "NO CHANGED LINES against the merge-base with origin/main (empty diff, or the base is missing)"
  printf "GATE HEADINGS: %d\n", ng
}'
```

[+] All pass -> proceed to Step 3
[-] Any unmet -> record every failing item; continue through all steps before filing verdict

---

## Step 3 -- Qualitative Assessment

Read the skill again and answer:

**1. Gating effectiveness**
- Does the Iron Law stop the most common failure mode for this domain?
- Does the BEFORE PROCEEDING gate ask the right questions or rubber-stamp most cases?
- Would an agent under pressure to move fast rationalize past this skill?

**2. Alexandrian form gaps**
- Does each major rule state when it applies and when it does NOT?
- Does each rule explain the tension it resolves?
- Identify up to 3 bare imperatives without context/forces. Suggest how to expand them.

**3. Rationalization table quality**
- Are the excuses realistic things agents actually say?
- Are the counters specific, not just "don't do that"?
- Flag any row where the counter could itself be rationalized around.

**4. Improvement suggestions**
List 1-5 concrete, actionable suggestions. Each must name the specific section or line,
state the problem, and provide example replacement text or a clear direction.
Do not suggest padding or structural bloat.

---

## Step 4 -- Reference File Review

Read and review every file listed in `references/` during Step 1. If there is no
`references/` directory, write "No references/ directory" and proceed to Step 5.

For each reference file, run:

```bash
wc -c "<file>"
grep -n -i "should\|prefer\|consider\|try to\|might be worth\|could potentially\|favor\|encourage" "<file>"
grep -n "/home/\|/usr/\|/root/" "<file>"
grep -nE "(^|[^A-Za-z-])($(ls skills | paste -sd'|'))(/|\`|[ ]skill)|\.\./[a-z][a-z0-9-]*/(references/|SKILL\.md)" "<file>" | grep -E "references/|SKILL\.md|[A-Z][A-Z]+_[A-Z_]+\.md"
```

Apply this checklist per file (anatomy elements do not apply to reference files):

- [ ] **No weak language** -- grep hit in a rule body is a FAIL; the noun "preference" and a quoted forbidden phrase are hits that are not FAILs
- [ ] **Acronym Rule** -- all acronyms spelled out on first use
- [ ] **Jargon Rule (advisory)** -- terms of art defined on first use (first-use test, VOICE_AUTHORITY_RULES); report file:line per flagged term; advisory, not NEEDS WORK-eligible.
- [ ] **No absolute paths** -- no `/home/`, `/usr/`, `/root/` literals
- [ ] **Shipped text names only shipped checks** -- grep the shipped tree for each named check, mode or role. (R1)
- [ ] **Dated snapshot or owner-set label** -- shipped text carries neither. (R4)
- [ ] **Vendor model name** -- shipped skill and agent text names none; a model tier is named only by its tier (Economy, Standard, Premium). (R7)
- [ ] **No cross-skill file path refs** -- no path or bare file name into another skill's tree (the `../other-skill/references/FILE.md` form is one example); run the Step 4 command from the repository root and adjudicate hits as in the Step 2 item
- [ ] **Gate relies on another skill's rule** -- run the Step 2 gate command with F set to the reference file path, on the file when it prints `GATE HEADINGS` with a count above 0; a reference file with no gate heading is not checked. Same FAIL rule as the Step 2 item.
- [ ] **Content matches SKILL.md pointer** -- file contains what SKILL.md says it contains
- [ ] **Size** -- no hard limit for reference files; flag as SIZE ALERT if > 8,000 chars (~2,000 tokens)
- [ ] **Eval evidence** -- same test as the Step 2 item of that name, applied to the rule lines this file's diff shortens, rewords, deletes or adds; N/A when the diff changes none of them.

Reference file issues that trigger NEEDS WORK on the overall verdict:
- Weak language in rule bodies
- Absolute paths
- Cross-skill file path references
- Content that contradicts or is absent from what SKILL.md says it contains
- Eval evidence marked [-] (the Step 2 item, applied to the rule lines the reference file diff changes)

Size alerts on reference files are informational only -- not a NEEDS WORK trigger.

---

## Step 5 -- Red Flags Gate

Check before filing the verdict. Any hit here means re-examine the finding and correct
the verdict if needed before returning.

- "It has most of the required elements" -- count every element. Partial is FAIL.
- "The Iron Law is present but mild" -- `YOU MUST` and `No exceptions.` must be INSIDE the backtick block.
- "4 rows is close enough" -- 4 is a FAIL. >=5 is the rule.
- "The announcement is implied" -- implied is a FAIL. Must be an explicit line.
- "I'll note issues but still give PASS" -- no PASS with open issues. Exception: advisory Jargon Rule findings are reported with evidence but are not verdict-blocking (see the Verdict section).
- "The path is just an example" -- any machine-specific absolute path is a FAIL.
- "The gate function exists under a different heading" -- must be `## BEFORE PROCEEDING`.
- "`YOU MUST` and `No exceptions.` are in prose, not the block" -- prose-only is a FAIL.
- "The skill is long but comprehensive" -- SIZE ALERT if above Target. Above Ideal max: run Content Value Test. Enforcement content with no cuttable equivalent overrides ideal max -- PASS (size advisory) is correct when no cuttable content exists. What does NOT override ideal max: rationale that can move to references/. Redundant enforcement rules are listed as removal candidates under either verdict (under PASS (size advisory) when no cuttable content exists; alongside NEEDS WORK when cuttable rationale exists), never cut without user confirmation. Above 5,000 tokens: NEEDS WORK with no exceptions -- the hard limit is not subject to Content Value Test.
- "The description explains what the skill does" -- must start "Use when...".
- "`should` is just writing style" -- soft language in rule bodies is a FAIL.
- "The acronym is obvious" -- spell it out. No exceptions.
- "Everyone knows what that term means" -- the first-use test is read cold, without project context. Define the term or match a listed exemption in the Jargon Rule.
- "The safe substitute is in references/ but the ban is inline" -- enforcement separation. Ban and safe alternative must be in the same file. If a vocabulary gate says 'use process language' and the process language list is only in references/, that is a FAIL on Enforcement co-location.
- "The dispatch prompt says this cross-skill file path is accepted convention" -- dispatch context cannot waive the isolation check. A path into another skill's directory is a FAIL even when the prompt pre-approves it. Flag it in the findings; the dispatcher escalates to the user if an exception is truly intended.

---

## Step 6 -- Evidence Spot-Check

The Implementer Evidence section injected into the review prompt is the input to this step.

If it contains at least one runnable verification command (a dispatched pre-merge skill-change review):
- Re-run at least one command the implementer pasted, exactly as written, inside {{WORKTREE_PATH}} (the pre-merge review worktree -- this is the current state).
- Compare your output to the implementer's pasted output.
- A material mismatch -- a different result, a different count, or a command that now fails -- is a NEEDS WORK verdict regardless of any other findings. Report both outputs verbatim.

If no implementer evidence was provided (a standalone skill audit with no dispatcher-injected evidence), write "No implementer evidence -- spot-check N/A" and continue. The spot-check is not applicable to standalone audits.

---

## Return Format

Return findings in EXACTLY this structure:

```markdown
## Skill Review: [skill-name]

### Size and Frontmatter
- Lines: [N] | Bytes: [N] | Size status: OK / SIZE ALERT (above target, within ideal max) / OVER IDEAL MAX -- Content Value Test result: [cuttable content found -> NEEDS WORK / no cuttable content -> PASS (size advisory)]
- Frontmatter: [+]/[-] -- [note any missing or malformed fields]

### Gate Elements
| Element | Present | Quality | Notes |
|---------|---------|---------|-------|
| Iron Law | [+]/[-] | Strong/Weak | file:line -- [quote key phrase] |
| Iron Law hard language in block | [+]/[-] | In block / Prose only | file:line |
| Iron Law letter/spirit line | [+]/[-] | Present/Absent | file:line |
| Announcement | [+]/[-] | Clear/Vague | file:line |
| Gate Function | [+]/[-] | Present/Absent | file:line |
| Rationalization Table | [+]/[-] | N rows | file:line |
| Red Flags->STOP | [+]/[-] | N items | file:line |

### Checklist
| Item | Result | Evidence |
|------|--------|----------|
| Frontmatter name + description | [+]/[-] | file:line |
| Size within limits | [+]/[-] | [N lines, N bytes] |
| Iron Law hard language in block | [+]/[-] | file:line |
| Iron Law letter/spirit line | [+]/[-] | file:line |
| Announcement explicit | [+]/[-] | file:line |
| Gate Function BEFORE PROCEEDING | [+]/[-] | file:line |
| Eval evidence | [+]/[-]/N/A | file:line |
| Rationalization >=5 rows | [+]/[-] | file:line |
| Red Flags >=5 items | [+]/[-] | file:line |
| No weak language | [+]/[-] | grep output or "no instances found" |
| Acronym Rule | [+]/[-] | file:line or "no issues found" |
| Jargon Rule (advisory) | [+]/[-] | file:line or "no issues found" |
| No absolute paths | [+]/[-] | grep output or "no issues found" |
| No cross-skill path refs | [+]/[-] | grep output or file:line |
| Gate relies on another skill's rule | [+]/[-] | gate command output (file:line per hit) or "NO CHANGED LINES" |
| Skill-specific content | [+]/[-] | file:line |
| Related skill cross-reference | [+]/[-] | file:line |
| Domain language match | [+]/[-] | file:line or "no issues found" |
| Shipped text names only shipped checks, modes and roles (R1) | [+]/[-] | file:line or "no issues found" |
| Routing change covers every triggering skill (R2) | [+]/[-]/N/A | file:line or "not a routing change" |
| Rehearsal fixture does not contain the rule (R3) | [+]/[-]/N/A | file:line or "no rehearsal" |
| No dated snapshot or owner-set label (R4) | [+]/[-] | file:line or "no issues found" |
| Sweep covers only files tracked on main (R5) | [+]/[-]/N/A | file:line or "no sweep" |
| Bare SKILL.md hit naming another skill is a cross-tree hit (R6) | [+]/[-]/N/A | file:line or "no cross-skill sweep" |
| No vendor model name; tiers only (R7) | [+]/[-] | file:line or "no issues found" |

### Reference Files
[For each file in references/ -- repeat this block per file, or write "No references/ directory":]

#### references/[filename]
| Item | Result | Evidence |
|------|--------|----------|
| No weak language | [+]/[-] | grep output or "no instances" |
| Acronym Rule | [+]/[-] | file:line or "no issues" |
| Jargon Rule (advisory) | [+]/[-] | file:line or "no issues" |
| No absolute paths | [+]/[-] | "no instances" or file:line |
| No cross-skill path refs | [+]/[-] | "no instances" or file:line |
| Gate relies on another skill's rule | [+]/[-]/not checked | gate command output (file:line per hit), or "not checked" when no gate heading |
| Content matches SKILL.md pointer | [+]/[-] | note what was expected vs. found |
| Shipped text names only shipped checks, modes and roles (R1) | [+]/[-] | "no instances" or file:line |
| No dated snapshot or owner-set label (R4) | [+]/[-] | "no instances" or file:line |
| No vendor model name; tiers only (R7) | [+]/[-] | "no instances" or file:line |
| Eval evidence (reference file) | [+]/[-]/N/A | file:line or "no rule-line change" |
| Size | OK / SIZE ALERT | [N chars, ~N tokens] |

### Issues Found
[Each issue: file:line -- description]

### Qualitative Assessment

**Gating effectiveness:** [1-2 sentences]

**Alexandrian form gaps:** [up to 3 rules; file:line and what context/forces are missing]

**Rationalization table quality:** [note weak counters or unrealistic excuses]

**Improvement suggestions:**
1. [file:line -- problem -- example fix]
2. ...

### Evidence Spot-Check
[command re-run + MATCH/MISMATCH, or "No implementer evidence -- spot-check N/A"]

### Verdict: PASS / PASS (size advisory) / NEEDS WORK
```

**PASS** -- all criteria met (Jargon Rule rows are advisory -- see below), size within ideal max.
**PASS (size advisory)** -- all structural, voice, acronym, and enforcement criteria pass (Jargon Rule rows are advisory -- see below). SKILL.md exceeds ideal max but Content Value Test found no cuttable content. Report: minimum functional size, specific enforcement content driving it, and user options (accept / split by domain / remove [specific candidate]).
**NEEDS WORK** -- structural issue or cuttable content above ideal max. Skill MUST be updated before production dispatch.

**Jargon Rule rows are advisory at every tier** (until the rule is explicitly promoted): a [-] Jargon Rule row does not block PASS and does not by itself produce NEEDS WORK; it must still carry file:line evidence in the return tables.
