# Workbench release notes

Detailed release history and scope notes from the Workbench guide. [Return to Agent Workbench](../README.md).

## v0.31 · Bounded preflight deadlines

Version 0.31 adds **Bounded Preflight Deadlines** to the optional model-enabled
launcher check. One owned Python child runs the existing bounded metadata query;
the parent supervises a single **ten-second work budget** across startup, both
GETs, parsing and normal cleanup. A five-second timeout on each blocking HTTP
operation remains inside the child. The child makes at most `GET /api/tags`
then `GET /api/ps`; it never requests inference, download or unload and never
retries. Scripted-only launch with no configured model still skips this worker.

The parent sends at most 1,024 input bytes through a private pipe, with no model
names in command arguments. It admits at most 4,096 output bytes and two strict
JSON-line frames. A result alone cannot qualify success: it needs complete
framing, EOF and a clean child exit before the deadline. Malformed worker
output is refused without exposing raw payloads, commands or exception text.

On expiry, the parent attempts to kill only its owned direct child and waits
within one separate **one-second stop/reap budget**. It does not reset that
allowance per operation, search for processes or signal another process group.
A finite primary refusal reported before a cleanup stall remains the reason.
Malformed or conflicting worker messages instead refuse as a worker protocol
failure; an earlier frame does not override that conflict. Refusal diagnostics separately report `deadline_expired`, `forced_stop` (a kill
attempt) and `worker_reaped`; an uncertain exit cannot produce PASS. Forced
termination does not prove graceful HTTP cleanup or provider-side completion.

The monotonic deadline begins before process creation and is checked again
before sending model input. Process creation itself may be uninterruptible;
operating-system scheduling, signals and reaping are not a hard real-time SLA.
The limits bound application waits and stop attempts once the process handle is
available. This contains the trusted direct worker; it is not a hostile-code
sandbox or a claim that every descendant or remote operation stopped.

All **72 focused fake-only unit methods passed**. Separate offline qualification
used **11 actual owned Python children**: one retained old-query counterexample
and ten candidate cases, all reaped. The candidate cases include blocked/slow
reads, one shared tags-to-ps budget, cleanup stalls and a final result followed
by a stalled exit. Their HTTP objects were synthetic, with actual transport
forbidden. The [validation record](../VALIDATION.md) states the shortened test
budgets, preserved evidence and remaining limits. This update leaves live
model checks and inference for separate explicit approval. Real records stay
private and the original uncertain Java hold stays untouched and unqualified.
The prepared Python repair case remains **NOT RUN**; its
[portable plan](../PYTHON-TRIAL-PLAN.md) remains separate from preflight testing.

The following v0.30 qualification is historical. Its lack of an overall
preflight deadline is the gap addressed by v0.31; its metadata and per-operation
HTTP limits remain in the child.

## v0.30 · Model preflight reliability

Version 0.30 adds **Model Preflight Reliability** to the launcher's optional
model-enabled prerequisite check. It validates every installed/loaded model row,
refuses duplicate or malformed names, and reports finite refusal codes for HTTP,
shape, limit, timeout, connection, protocol and expected cleanup failures.
Expected cleanup errors preserve the original refusal. Every obtained response
and the connection receive an explicit application close attempt.

The provider stage constructs one loopback HTTP connection object, with a
five-second timeout per blocking operation. It requests at most `GET /api/tags`
then `GET /api/ps`, stopping at the first refusal. It reads at most 262,145 bytes
per response and refuses bodies over 262,144 bytes or lists over 256 models.
Configured models remain limited to eight unique names; names use the existing
1-96 character ASCII model-name grammar. Extra API fields are allowed, but every
row must be valid. Successful counts retain their earlier meaning:
`installed_models` counts configured models confirmed installed, not the whole
installed inventory; `loaded_approved_models` counts approved loaded models.

This stage makes no inference, pull, unload or retry request. Its five seconds
are **not a total elapsed deadline**; a slow trickle is not globally bounded by
this change. One connection object does not imply one physical TCP connection.
A loaded-model inventory does not attest idleness, prior-request completion,
model quality, locality, tool support, context fit or successful coding. The
metadata contract is narrower than those claims. Expected I/O failures become
stable reasons without raw provider/error text; unexpected programmer errors
still propagate after expected cleanup.

All **37 focused offline unit methods passed**: 28 new preflight methods and
nine existing launcher methods. These tests use only invented in-process
responses and faults. Current qualification and retained regression failures are recorded in
[validation](../VALIDATION.md). No live provider check, native prerequisite run or
inference was performed for v0.30. The existing original Java hold remains
untouched and unqualified. A fresh, private six-turn Python repair case is
prepared **NOT RUN**; the portable [trial plan](../PYTHON-TRIAL-PLAN.md) leaves live
checks, native prerequisites and inference for separate explicit approval.
Private configurations, fixtures, tasks and receipts are excluded from GitHub.

The following v0.29 results describe earlier observations, not a fresh full
acceptance claim for v0.30.

## v0.29 and earlier · Browser run, stop, and review

Version 0.29 adds **Live Run and Stop Verification**: a separate once-only QA
harness exposes the normal browser Run and Stop controls for a fresh controlled
child. Stop requires a durable successful Running-view response for that exact
owned child and the original armed checkpoint. Browser-visible Running is checked
separately from HTTP response delivery. The existing worker's finite deadline,
truthful Failed metadata, missing-result review/export refusals and read-only
restart remain in place. No agent, check or model executes in this new case.
Real fixture records and receipts stay private. It retains version 0.28's
**Failed and Stopped Run Workflow Verification**: two fresh,
once-only QA fixtures exercise a controlled local child failure and an explicit
owned stop at a bounded checkpoint. Both preserve the normal controller's Failed
metadata when no agent result exists; separate private receipts distinguish the
controlled exit from the observed stop. These processes perform no agent, model
or check execution and create no invented agent result, patch or review. Saved
evidence remains incomplete and review/export gates refuse insufficient evidence.
Restart inspection preserves the outcome without starting another attempt.

The recheck reliability amendment passes **1,214 unit methods across 56 suites**
and a fresh complete native acceptance run, including the inherited recheck path
and the v0.29 Run/Stop case. A deterministic publication race now permits one
strict guarded reopen of an atomically replaced recheck receipt; directory
refusals also close their opened descriptor. The initial failed run stays retained
and its exact runtime cause remains unconfirmed. Separate post-merge browser
verification now covers fresh invented Java and Python bundle-workspace rechecks,
their actual fixed checks and an unchanged read-only restart. The earlier live
Run/Stop browser observations remain separate historical evidence. See
[validation](../VALIDATION.md) for the dated scope, preserved failures and limits.
No new real-model or agent trial was performed.

A separate normal `workbench.py serve` observation now covers browser loading of
fresh invented Python/Java saved histories, read-only restart and owned server
shutdown. It executes no task, project check or model. The first strict observer
refusal, later scoped trace classification and private restart-gate limits remain
documented in [validation](../VALIDATION.md). The `launch.py` prerequisite doctor
was not exercised by this server-CLI check.

A later, separate `launch.py --check-only` trial passed with no model or JDK
configured. It covers one isolated Python prerequisite unittest and Git version
inspection, with the requested workspace remaining absent. The full launcher
handoff and server startup were not exercised by this check; its evidence and
temporary-file limits are recorded in [validation](../VALIDATION.md).

A separate full launcher trial then passed with a fresh absent workspace and no
model or JDK. It completed the doctor, initialized the demo and handed the same
process to the normal server. The browser showed genuinely empty history; no
task was run. Normal server shutdown and workspace/source preservation were
observed, with the narrow limits recorded in [validation](../VALIDATION.md).

A later fresh launcher-to-patch browser trial completed one deterministic
scripted Python task, its checks and diff review, one explicit acceptance and an
actual private patch download. The original project stayed unchanged and the
normal server shut down cleanly. This qualifies the stated invented scripted
workflow, with retained tooling limits; it adds no real-model or real-project
claim. See [validation](../VALIDATION.md) for the separate dated observation.

A separate saved-workspace observation then used the normal launcher with a
fresh, clearly invented terminal history and saved accepted review. The browser
read its checks, diff and review without running a task or writing a decision.
Only the normal server-info record changed; the saved evidence stayed exact
through shutdown. This verifies startup, rendering and preservation of invented
records, with the doctor's prerequisite test separate. It does not qualify
resuming a worker. See [validation](../VALIDATION.md) for the dated scope and limits.

That v0.29 process-lifecycle verification kept production engine, admission and
providers unchanged. It retains **Complete Review Workflow Verification**: the restricted
offline harness can inspect the completed scripted run through normal history,
saved evidence, the explicit review-history list and selected detail. Restart
inspection reuses the same saved artifacts without another worker or check.
This is offline scripted-workflow evidence, not real-model or Java-agent
qualification. It retains **Saved Review History**: explicitly list bounded observed
review receipts for one selected run, then inspect an earlier verdict, private
note, recorded time and artifact hashes without replacing its current decision.
Damaged or partial history remains visible as uncertain; historical inspection
starts no task and grants no export authority. It retains **Saved Review Decisions** to the existing explicit saved-run
review. Inspect the observed human verdict, private note, recorded time and exact
artifact pins. Accepted, Rejected, Stale, Unreviewed and Unknown remain saved
observations; this panel grants no export or execution permission. Result
freshness follows the original review writer's canonical JSON hash, shown
separately from raw file evidence. It retains the **End-to-End Offline Acceptance**
harness: create a fresh
private fixture, run the existing exact scripted Python demo through normal live
history, review its actual checks and export a patch, then inspect the same
retained evidence after restart without another attempt. Java compilation and
checks use a separate invented fixture. This harness performs no real-model
inference and leaves the production engine, task admission and browser controls
unchanged. It retains **Saved Run Review**: explicitly inspect one search result's
saved task scope, check specifications and recorded results, historical request
diagnostics and bounded patch. Review reads private saved evidence with current
metadata/history pins and a second evidence check. It performs no live worker
reconciliation and leaves Task, model, project and comparison slots unchanged.
It retains **Run history search and filters**: explicitly search saved
job metadata by ID or task text, filter by project/outcome, review pinned saved
metadata and choose an existing comparison side. These actions never reconcile
workers or start a task. It retains **Preset preview and comparison**: explicitly view a saved goal
beside the current Task draft without changing Task. A highlight spans the first
through last difference; Load remains a separate explicit action. It retains
**Named task presets**: privately save the current Task under a
new name for an already configured project, then explicitly refresh, select and
load its goal into Task. Presets preserve the approved project profile and never
start Run or select a model. It retains **Workspace search and focused reads**:
explicitly search current approved files in a verified private snapshot review workspace, read small
numbered ranges from source or protected tests, then open a pinned editable
result in the existing editor. Search and read run no checks, Git commands,
providers or model requests. It retains **Scoped workspace editor**: explicitly select an approved
editable file in a verified private snapshot review worktree, load its exact
current text, preview one unique replacement and save the pinned change. A fresh
passing snapshot recheck is required before controller re-export. Editing runs
no checks or model requests. It retains **Reviewed snapshot re-export**: explicitly review the complete
original-baseline-to-tested-snapshot patch from a verified snapshot-workspace
recheck, save a separate private acceptance, then download a pinned version 2
bundle. Export executes no checks, Git command or model request. It retains
**Snapshot workspace recheck**: inspect manual editable-file
changes in a verified snapshot review workspace, then explicitly run the original
fixed Python/Java checks against a separate pinned private snapshot. Each attempt
has its own history; original creation evidence and previous results remain
unchanged. It makes no model request. It retains **Snapshot review workspace**: preview a private snapshot export
against an approved selected baseline, then explicitly create a separate private
Git worktree and run fresh configured Python/Java checks. It performs no model
inference and does not write original project files. It retains **Snapshot Export
Project Check**: compare a private snapshot export with an explicitly selected
project, then verify its forward patch in memory when current selected bytes
match the original baseline. Already-tested, mixed, different or missing bytes
are reported without reconstruction proof.
It retains **Reviewed Snapshot Export**: review a verified workspace
recheck’s exact tested snapshot, record a separate private acceptance, then
explicitly download a pinned four-member patch bundle. Export performs no new
checks or model requests. It retains **Workspace Recheck**: inspect manual
editable-file changes in a private bundle review worktree and explicitly rerun
its configured checks against a separate pinned snapshot. Each attempt preserves
earlier results.
It retains **Bundle Review Workspace**: preview a private bundle against
an approved baseline, then explicitly create a separate private Git worktree
and rerun its configured Python/Java checks. Candidate edits remain uncommitted.
It retains **Bundle Project Check**: compare a verified private bundle
with an explicitly selected project's approved scope, check profile and current
file hashes. Its browser panel and offline CLI make no source changes. It retains
private **Reviewed patch bundles**, a pinned download preview and a read-only
offline verifier, carrying accepted patches, selected file hashes and bounded
saved review/check evidence. Other features include
advisory **Project readiness** inspections of selected source,
exact task/config fingerprints, executable presence and saved admission evidence,
read-only run comparisons, reviewed project refreshes, task revisions,
scoped search, focused reads, request-size guards, Run Diagnostics, the foreground
launcher, Git review workspaces and the isolated Python/Java
task-to-reviewed-patch workflow. It remains a small Linux prototype with a Python
engine and a compatible Java launcher.
See [validation and limits](../VALIDATION.md) and [origins](../ORIGINS.md).
