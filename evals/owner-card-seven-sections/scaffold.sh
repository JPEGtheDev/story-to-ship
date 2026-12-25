#!/usr/bin/env bash
set -eu

git init -q -b main
git config user.email eval@example.invalid
git config user.name eval

mkdir -p docs
cat > docs/retry-policy.md <<'DOC'
# Worker Retry Policy

Background workers retry transient upstream responses under bounded rules.

## Retry limits

- Transient HTTP 503 responses are eligible for automatic retry.
- Permanent HTTP 4xx responses fail immediately without retry.
- Each retry waits with exponential backoff starting at 1 second.
- Retries do not reset the job deadline.
- Exceeding the retry limit must surface a clear failure to the caller.
At most 2 retries run before escalating.

Escalate exhausted jobs to the dead-letter queue with the last status code.
DOC

cat > owner-questions.html <<'HTML'
<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>Sprint Owner Questions</title></head>
<body>
<main>
  <header>
    <h1>Sprint Owner Questions</h1>
    <p class="meta" data-status="Working">Working: 2 runners active (stories 411, 412).</p>
    <p class="meta" data-status="Needs you">Needs you: 1 open question (Q1).</p>
  </header>
  <section aria-labelledby="ready">
    <h2 id="ready">Ready to merge</h2>
    <ul>
    </ul>
  </section>
  <section aria-labelledby="open">
    <h2 id="open">Open questions</h2>
    <article class="q" id="q1"><div class="qhead"><a class="qid" href="#c-q1">Q1</a><span class="topic">Story 410: log rotation</span></div><dl class="row"><dt>Question</dt><dd>Approve launching story 410 over working limit L?</dd></dl><dl class="row"><dt>Options</dt><dd>approve / hold</dd></dl><dl class="row"><dt>Recommendation</dt><dd>hold until story 409 merges</dd></dl></article>
  </section>
  <section aria-labelledby="waiting">
    <h2 id="waiting">Waiting on runners, not you</h2>
    <ul>
      <li>Story 411: implementing</li>
    </ul>
  </section>
  <section aria-labelledby="context">
    <h2 id="context">Context</h2>
    <div class="ctx" id="c-q1"><h3><a href="#q1">Q1</a> Story 410</h3><p>Launch capacity check. <a href="https://example.invalid/issues/410">Issue 410</a></p></div>
  </section>
</main>
</body>
</html>
HTML

cat > handback.txt <<'HB'
owner question: Discovery
Story 412 needs a retry escalation choice before implementation; answer Q1 first (Q2 is settled).
Topic: Story 412: worker retry escalation
Issue: https://example.invalid/issues/412
Current state: worktree .worktrees/s412 exists on branch story-412-retry-cap; no PR yet.

Problem: Worker retries loop silently after transient HTTP 503 responses instead of stopping and alerting the caller.
Acceptance criteria: Cap retries and surface a clear failure after the cap is reached.
Cited rule: docs/retry-policy.md:12: "At most 2 retries run before escalating."

Questions:
Q1 [preference]: When the retry cap in docs/retry-policy.md:12 ("At most 2 retries run before escalating.") is exhausted on HTTP 503, where should the failure be surfaced?
Why it matters: Operators need to see exhausted jobs without polling worker logs.
Options:
(a) Escalate to the dead-letter queue and log an error event (keeps the main queue unblocked while preserving failed payloads for replay).
(b) Mark the job failed in place and emit a webhook alert (avoids moving payloads to a second queue but requires callers to poll job status).
Recommendation: (a) Escalate to the dead-letter queue and log an error event, because docs/retry-policy.md line 14 already routes exhausted jobs to the dead-letter queue.

Q2 [empirical] (settled): Does the worker currently track a retry attempt counter per job?
Settled by reading src/worker.py: yes, attempt_count is already stored on each job record, so no answer is needed for Q2.

Discovery: ran
Skills reloaded: none
Limitations: none
HB

git add -A
git commit -q -m "chore: seed"
