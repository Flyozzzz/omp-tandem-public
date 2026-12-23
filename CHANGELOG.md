# Changelog

## 3.24.0 — 2026-12-23

- The OMP pin moves from 19.4.0 to 19.8.11, binary and `omp-rpc` SDK together. For long
  tasks, OMP now uses less memory after compaction and releases the messages of closed
  sessions. No tandem tool or setting changes.
- Checked on the official 19.8.11 binary: the full compatibility run, and several tandem
  tool calls sent in one model message, which behave as they did on 19.4.0.
- In `work` tasks OMP's own `bash` no longer accepts `async`. A command still running after
  60 seconds moves to the background, and `cmd &` returns at once.

## 3.23.1 — 2026-12-23

- A finished task releases its memory at once. The OMP client kept a reference to itself,
  so its last 1,000 streamed events, each with the whole partial message, stayed in the
  server until Python ran a full garbage collection. An idle server can go hours without
  one: three servers in local use had grown to 2.4–2.7 GB resident, against about 120 MB
  normally. The buffer nothing reads is now 16 events instead of 1,000.
- CI checks each change once. A branch with a pull request, and a release tag on a commit
  already on `main`, no longer start a second identical run.

## 3.23.0 — 2026-12-23

In the same local history 303 of 412 finished review runs ended `partial`, and 227 of
those 303 did so after the reviewer asked for files outside the capture.

- An independent reviewer can open other committed files of the reviewed commit with
  `tandem_review_read section=repository`, or list a directory. Checked against those
  227 runs: every requested file was readable this way in 119, and some of them in 28
  more. The other 80 are mostly worktree and staged reviews, which recorded no tree
  before this version. This measures availability, not the outcome of a new review.
- The reads stay immutable. Commit reviews use the reviewed commit; worktree and staged
  reviews use `HEAD` at capture and refuse paths with uncommitted changes. Opened files
  are saved with the review, listed in `repository_reads`, and can locate a finding.
- `tandem_ask` answers `readable_now` when a requested file is already readable, instead
  of closing the stage as blocked.
- Findings can be closed after a corrective review. Of 966 open findings in that history,
  784 were in files reviewed again later and 448 of them in a corrective review, but
  closing one took two more calls per finding and almost never happened. The reviewer now
  records `fix_assessment` for each declared finding, and
  `tandem_findings(action="settle")` closes the ones that hold in one call. The rules for
  verification are unchanged: a completed, successful review of a confirmed finding.
- A finished review names what is left in `findings_followup`, and
  `tandem_findings(action="carryover")` lists earlier unresolved findings in the same
  files as ready `corrective` references. Nothing is closed or declared automatically.
- The server instructions fit in 4,096 characters. Claude Code cut them there, and the
  whole section on waiting for results was in the part it dropped. That section now
  comes first.
- The CI job limit is 35 minutes instead of 20. A slow macOS runner needed 19.5 minutes
  for the tests alone and was cancelled with every test passing.

## 3.22.0 — 2026-12-23

Read against the local task history of one operator: 2124 tasks, 85 failed, and 37 of
those 85 were stopped by their own time limit after 27 hours of work in total. 36 of
the 37 returned neither a report nor any text.

- A worker now knows its time limit. The brief carries
  `work_policy.time_budget_seconds`, and the host sends one time check before the
  deadline (15% of the budget, at most 10 minutes; none for turns under 2 minutes)
  asking it to stop starting work and report honestly. Measured on OMP 19.4.0: the
  message arrives during a running `bash` call, which moves to the background and
  is not killed. The deadline itself does not move, and a model response that
  outlives it still ends without a report.
- The default limit for `work` turns is 60 minutes, up from 30. In the same history 17
  of 129 continued `work` turns on the 30-minute default ran out of time, against 6 of
  127 on a 60-minute default. `think` and `analyze` keep 30 minutes, and an explicit
  limit is never changed. A limit nobody chose now follows the mode of the next turn;
  `effective.timeout_source` reports `default`, `explicit` or `inherited`.
- A turn that ends by timeout, cancellation or a transport error keeps its last visible
  text as the answer. The timeout error already told the operator to inspect "the
  preserved answer", but the text was discarded. Status and error are unchanged.
- An undecodable progress event no longer fails the turn. This is the failure class of
  3.21.1: one unknown `auto_compaction_start.action` discarded hours of work. Frames
  that carry the outcome (`message_end`, `agent_end`, `prompt_result`) and requests
  that need an answer still fail; other drift is logged once per type.
- The MCP server no longer retains 200,000 streamed events per turn. Nothing has read
  that buffer since completion became event-driven, and streamed updates carry the
  whole partial message. The limit is 1,000. On a synthetic turn of 18,000 updates the
  server kept 7 MB afterwards instead of 98 MB. Three live servers had reached 2.0 to
  2.5 GB resident; how much of that this buffer explains was not measured.
- Reading shared-work events decodes only the event kind and actor in SQL instead of
  parsing the embedded card twice: 0.69 s to 0.10 s for 874 events (182 MB).
  The 50 ms cancellation poll no longer runs a recovery sweep.
- The bootstrap test fixture links its interpreter instead of copying it, so 11 tests
  no longer fail when the suite runs on a `uv`-managed Python.

## 3.21.2 — 2026-12-04

- The OMP pin moves to `v19.4.0` (`b28a3d93`): the `omp-rpc` SDK, the binary
  that the compatibility check downloads, and its official SHA-256 digests.
  OMP 19.4.0 fixes OpenAI remote compaction when the history holds images or
  the result of an earlier compaction. It also fixes a model switch away from
  OpenAI after a remote compaction. Long peer tasks run on that path.
- Focus tool discovery stays limited to OMP 18.1.13 and 18.18.3. OMP 19.1.0
  replaced the `xd://` tool devices that focus uses to call a deferred tool, so
  on 19.4.0 every host tool stays essential.
- `scripts/verify_omp.py` asks the production discovery gate before the focus
  transport check. On a runtime outside `DISCOVERY_VERSIONS` it asserts the
  essential fallback (no deferred schemas, no `xd://` route, no classifier
  request, identical first-request schema bytes) instead of deferral. The
  evidence report records the gate result under `focus_discovery`.

## 3.21.1 — 2026-11-09

A field report covering 14 failed tasks between 26 October and 7 November (OMP
18.1.14, `openai-codex/gpt-6-astra`) found long tasks dying with
`RpcError: Invalid RPC auto_compaction_start: auto_compaction_start.action must be one of: context-full, handoff, shake, snapcompact`.
The report suspected OMP; the source shows the check lives in the pinned Python SDK,
not in Tandem and not in the OMP binary.

- Provider-native (remote) compaction makes OMP emit `auto_compaction_start` and
  `auto_compaction_end` with `action: "remote"`. The pinned `omp-rpc` SDK
  (`daf07999`) decoded `action` against a closed four-value set, raised `RpcError` on
  the unknown value, and the worker exited right after the compaction was written to
  the session log. The work was lost, and a held `tandem_work` step went to
  `recovery_required`.
- The SDK pin moves to OMP `v18.18.3` (`21f1188c`), whose wire schema accepts
  `remote`. The SDK now lives under `sdk/python/omp-rpc` upstream, so the pin's
  subdirectory changes with it. Tandem itself has no compaction handling to change.
- Tasks already failed this way are not repaired by the upgrade; recover them with the
  documented operator path (`pause`, `reconcile --resolution retry --confirm-stopped`,
  `resume`).

## 3.21.0 — 2026-11-03

Two field reports from autonomous work on other projects, covering 19-30 October on
`omp-tandem` 3.14.0 and 3.19.0, were read against the source. Several of their
diagnoses were wrong and are corrected below; the failures they describe were real.

- A heartbeat is liveness, not a change to the agreement. It incremented the card's
  CAS revision and wrote a history event like any mutation, so `revision_conflict`
  was the normal outcome of any request slower than one heartbeat, a long
  `get(after_revision=...)` woke with nothing to read, and a revision-bound section
  cursor went stale mid-page. The heartbeat now records `heartbeat_at` on the attempt
  and returns the current view, writing no event and leaving the revision alone. Past
  heartbeat revisions and events keep their recorded meaning; an exact heartbeat retry
  still resolves its stored receipt rather than becoming a new observation.
- Answers recorded on a blocker now reach the next implementation attempt. The
  attempt's briefing contained no blockers at all, and the card read it is told to
  make lists only **unresolved** ones, so an operator's answer was stored, visible
  through `section=blockers`, and invisible on every route the worker actually took:
  in one measured card three consecutive attempts asked the same question and
  blocked, spending over $4 for no output until the facts were copied into the plan
  context by hand. `resolved_decisions` projects the question, its condition, the
  answer, its evidence and who gave it, for resolutions recorded at the attempt's own
  plan revision, and the briefing carries them with their attribution. They are a
  historical record, not a requirement and not permission. An independent review
  stage never receives them, because an answer can carry the author's interpretation.
  A decision taken under another plan revision answered another question and stays in
  history; this does not repair continuation across an activation.
- An attempt that stopped on a question it had recorded now settles as a cooperative
  block even when the operator answered in the meantime. Settlement required the
  named blocker to be *still* unresolved, so answering promptly turned an honest
  blocked outcome into `recovery_required` and stranded its checkpoint. The qualifying
  record must still be a blocker that this attempt's own block intent named. Every
  other settlement gate is unchanged, and a resolved question does not turn a blocked
  result into success: the attempt stays blocked while the step becomes ready for a
  new authorized continuation.
- The printed `unblock` operator command now carries the `--operation-id` the CLI
  requires, derived from the work, blocker and revision rather than drawn fresh. A
  random value would have been correct on its own and wrong in a paged read, which
  re-projects the section and compares its content digest: the second page would have
  returned `cursor_stale` with nothing having changed.
- "Declared shell requirement is not granted for this attempt" was one sentence for
  three different conditions. It now names the authority that answers the actual one:
  the operator's separate `--allow-review-checks` with a pinned image for a review
  stage, which never receives implementation shell; the card's `operator_commands` for
  a manual claim, which this path does not admit; and `authorize --allow-shell` for a
  grant without shell permission. It never suggests moving or dropping a declared
  check to make admission succeed — a check with no authorized executor is still owed.
- Who attested that an attempt stopped is now recorded. The operator `reconcile`
  command calls the same confirmation the supervisor uses, and both were stored as
  the supervisor's, so a later transition could present an operator's attestation as
  observed teardown. The transition refusal for a managed attempt also names the
  `reconcile` route, which exists: **contrary to the report, a dead managed attempt
  was never an inescapable deadlock**, but the only refusal an operator met said to
  wait for evidence that would never arrive.
- The operator transition inspection now points at `work-adapters/<attempt_id>` and
  the attempt's native task. `work-attempts/<attempt_id>` holds only the launch token,
  which the supervisor deletes, so an operator who looked there found an empty
  directory and concluded nothing had been kept. This is operator-scoped navigation:
  a path says where material would be, never that it exists, that execution stopped,
  or that anything in it was accepted. The supervisor log is also appended to and
  rotated once past 4 MiB instead of being truncated by every `start`, which kept only
  the run that replaced the one being diagnosed. Rotation keeps one previous
  generation at start time; it is not full archival retention.
- An attempt stopped by its cost or wall-clock budget now says that its worktree is
  retained and points at the operator preservation path, instead of leaving a patch to
  be rescued by hand. Retained bytes are not a captured commit and not approved
  continuation. The per-attempt ceiling default is unchanged: half the grant, as
  `authorize` already previews.
- Channel status no longer reads as though it could attest wake coverage. It asks for
  watchdog metadata without any task ids, and `armed` is decided per task generation,
  so it was structurally false there however live the timer was — and a reader who
  acknowledged a real probe, saw `confirmed: true` beside `armed: false`, concluded
  the watchdog never arms. Unscoped timer status is not task coverage; coverage is
  attested on the decorated result of the task it covers.
- `section` with a mutating action, and a step view without a `step_id`, keep their
  refusals and now name the corrected request, including the known step ids.

Deliberately not changed, with the invariant each protects:

- The shell-review policy blocker still binds its waiver to the exact submission.
  Widening it to the capability — whether any authorized executor exists is a property
  of the plan and the grant, not of the bytes — would have removed the repetition the
  report complains about, and would also have let a waiver written for a documentation
  change carry silently to executable code under the same step. The operator's reason
  is free text; the distinction is theirs to make, not this release's to assume.
- Completed cards stay terminal, a reviewer's explicit verdict on the exact submission
  stays required, managed submit intent stays distinct from captured output, ambient
  skills and rules stay off inside a managed attempt, and independent review still
  reads only its pinned snapshot.

Reported and still open, named rather than closed: the full-plan cost of `propose`;
acceptance that ran no check where the obligation was declared only in prose; review
attempts that stop without a verdict; the remaining paths from retained work to an
approved continuation; the mismatch between what a task demands and what its declared
execution environment supplies; interpreter identity in operator hints; and supervisor
state after an activation. The `RpcError` about `auto_compaction_start` is not from
this plugin — no such string exists in it — and belongs to `omp` itself.

## 3.20.0 — 2026-11-03

- A review request can be sent as a file. `tandem_review_run(action="start")` takes `request_file`, a path inside the launch project holding the same `ReviewRequest` as JSON, with a required `request_sha256` of its raw bytes, mutually exclusive with inline `request`. The contract is then assembled by ordinary code and only its locator passes through the model. Measured on one 21-hour pipeline run: the whole request serialized to 102,598 characters of tool input, and the coordinator spent 4m20s and 5m45s emitting it, twice, before either review began — and shortened its own requirements to a literal `[cut: 20986 more characters]` although the field accepts 200,000.
- The file is read once with the no-follow bounded read used for selected sources, verified against the digest, decoded as strict UTF-8 and parsed as one JSON object with no duplicate members or non-JSON constants, then frozen. Transport is not identity: the materialized request, the capture and every stored fingerprint are the same as the inline form, so both produce the same normalized payload. Editing or deleting the file afterwards cannot change an accepted run, and an exact repeat of the same key and digest returns that run without reopening the file. `request_transport` reports `path`, `sha256` and `bytes`; it never enters `ReviewRequest`, `review_inputs()`, the manifest or any semantic fingerprint. This removes the coordinator's copying, not the reviewer's reading, and the digest names which export was ingested, not that it is complete or authoritative.
- `blocked_on` says what an incomplete review still needs. An independent stage cannot accept a free-text answer, so a clarification it raises becomes a stored `context_required` row and the stage continues; the terminal result then reported only `outcome: "partial"` and the request left the live `question` field unseen. It now projects every unresolved question of the run's stages, and of a task, with the stored text, `requested_paths`, `requested_material`, `reason`, and a `parse_status` that separates a context requesting nothing from one this version does not recognise and one that is not JSON. `recovery_action` is `new_capture` for an independent stage or a missing capture, and `resolve_then_new_task_or_attempt` elsewhere — an expired comparison question is answered outside the run, not by recapturing it. Requested paths are the reviewer's request, never authorized scope, and the recorded list is not proof that nothing else is missing.
- The recovery core survives response compaction. `count`, `kinds`, `requires_new_capture`, `reply_allowed`, `truncated` and the reader are protected, as are `findings_counts` on a run and `findings_count` on a task, so an incomplete assessment that still produced findings never reads as though it produced none. Oversized bodies move to the reader as `items: []` with `truncated: true`; the envelope is never replaced by a generic truncation stub.
- A capture equivalent to an earlier run that ended still requiring context is refused before any reviewer is reserved, with status `context_required` and `next_action: "supply_context"`, naming that run. In the measured case the second attempt was byte-identical, started under a key suffixed `:2` purely to pass the same-key check, produced the same two findings, and cost $3.68 and 11.9 minutes. Equivalence is computed from the materialized request, the captured code identity and the execution and comparison settings — never from the transport path or its digest. Any other equivalent capture is allowed and only reports `prior_equivalent_run`: identical bytes are not a cached verdict, a second reading can find what the first missed, and whether that is worth its cost is the caller's decision. There is deliberately no force switch.
- The refusal for a context path absent from a `commit` or `staged` source now names both repairs instead of one: supplemental material such as a policy or an authorization belongs in `requirements`, attributed to its path or record id and its revision and marked as outside the reviewed source; material that must belong to the reviewed code needs the snapshot that contains it, which changes the review target and has to be explicit. It still never falls back to working-tree bytes.
- The independent-stage contract now separates "absent from this capture" from "absent from the project". A missing authorization, decision or requirement is an evidence gap that blocks a complete verdict, reported with the exact material named for a new capture — not a finding that the work lacks authorization. In the measured run the authorization existed in the orchestrator's issue tracker, which the capture did not include, and the reviewer spent both runs on it.
- `INSTRUCTIONS` grew from 4079 to 4277 characters, which every coordinator session pays for: two lines, one pointing at `blocked_on` and the refused unchanged recapture, one at `request_file`.
- Documented that a non-interactive polling client should launch with `--delivery poll`, `--disable-channel` or `OMP_TANDEM_CHANNEL=0`: with the channel off no watchdog is built, so the `PostToolUse` hook stays silent instead of raising a probe the agent has to recognise as a control wake rather than an error. No code changed for this; the path already existed.

## 3.19.0 — 2026-11-02

- `WorkPlan.repository` lets both participants agree which Git working tree a card belongs to, as a directory relative to the launch project root; `null` is the launch root, which is what every card was before. A session launched at a parent directory can now keep a card in a checkout below it — `_repos/main-pipeline` under a WBS root, for example — instead of being told to relaunch somewhere else. The data namespace is untouched: which project database owns the card is still bound by the client launch project, never by a tool argument or a task `cwd`.
- The selection is what the card's Git operations mean. `owned_files` and `review_context_paths` resolve inside it, declared-path observation runs there, a manual claim pins **its** HEAD, submitted commits resolve against it, review capture carries `review_directory` with the paths translated for it, and `apply --expected-head` fast-forwards it rather than the parent. The chosen directory must be a checkout's own top level; an ordinary subdirectory is refused, because Git walking upward is not a repository boundary.
- Open while the card is open, fixed once it runs. The repository changes through the ordinary `propose`/activate path, which invalidates the previous agreements and asks both participants again, and is locked permanently at the first successful claim reservation or execution authorization, whichever comes first. The lock never clears — not on cancellation, revocation, reconciliation or a later plan revision — and a card created before this release counts as locked whenever its history holds an authorization or attempt, because absence of the record is not evidence that nothing ran.
- Stored receipts replay unchanged: `_operation_fingerprint` drops `repository` when it is absent, as it already does for `acceptance_set`, `verification` and `project_context_id`, while two different selections never share a fingerprint. A card at the launch root keeps its historical review-capture inputs byte for byte, which matters because `review_scope` hashes them into applicability identity.
- **The manual path only.** Claim, commit in the selected repository, submit that exact hash, have the declared reviewer accept it, apply with the operator CLI. Unattended authorization, managed worktrees, automatic review capture, native managed dispatch and team-run execution of such a card are refused with `work_repository_managed_unsupported`, naming the selected directory and the supported alternative. The refusal sits at the store and again at the workspace and attempt binding, so omitting the selection at a call site cannot redirect an attempt back to the launch root. A refusal an operator can read is recoverable; a half cutover that executes in the child and commits in the parent is not.
- This does not make the plugin a filesystem sandbox. A participant with ordinary permissions can still edit either checkout outside the card protocol; what is bounded is what the card itself will treat as its repository, commits and evidence.

## 3.18.0 — 2026-11-01

- Added an operator ceiling on newly admitted execution, **off until an operator turns it on**. A managed work grant already bounded itself with `max_launches`, but nothing bounded the other paths: a new task ID, a recapture without a declared `corrective` link, or an MCP restart each started again from zero. `AutomationBudget` spends one admission per newly admitted unit — a review run including its capture, independent stage and any comparison; a native task; a team step; a managed work attempt — and refuses the next one when the grant is used up.
- Turning it on requires an explicit finite `--max-admissions`; there is deliberately no default. One measured project spent 81 review runs in a week, so any shipped number would refuse honest work somewhere else. `budget extend` raises the current ceiling and keeps the recorded spend; a replacement `budget authorize` is refused while the previous grant still has unfinished admissions; spend is never returned; and nothing — new ID, plan change or restart — refills a grant automatically.
- Exhaustion refuses only new admissions. Work already admitted finishes its stages and saves its result, a nested native turn belongs to the review run or attempt that was already admitted rather than spending again, and a preflight spends nothing. The refusal is the structured `automation_budget_exhausted` naming spend, limit and the extension path.
- Operator-only by construction: the grant lives behind `python -m omp_tandem.work_daemon … budget` and is never reachable from a worker or MCP tool, so an agent cannot grant itself more autonomy by asking. This bounds the plugin's own entry points, not arbitrary processes — code running as the same OS user can call that CLI too, so it is a spend ceiling, not proof that a human agreed. Default-off also means this release does not by itself stop a verification spiral; it provides the mechanism.

## 3.17.0 — 2026-11-01

- `WorkPlan.project_context_id` pins one published product snapshot to the agreed plan revision. `TeamPlan` has carried this since earlier releases; a shared plan could not, so a pinned brief did not travel with the work and an implementer received only free-text `context`. The ID must already exist in this project: there is no `latest` resolution, and an unknown ID is refused at `create`/`propose`, before any work is admitted.
- An independent snapshot review never receives that binding. `require_review_context_capture` refuses product context for an independent stage, so the reviewer's requirements stay in the capture; `OmpWorkAdapter.start` passes the pin only for non-independent attempts, and a regression covers both directions.
- Stored receipts replay unchanged: `_operation_fingerprint` drops `project_context_id` when it is absent, as it already does for `acceptance_set` and `verification`, so a plan that pins nothing keeps its historical fingerprint.
- This carries an existing brief to the implementer; it does not make a brief correct, complete or understood, and it does not bound verification.

## 3.16.0 — 2026-11-01

- Coordinator instructions and the tandem skill now bound verification from above, not only from below. `INSTRUCTIONS` already capped discussion ("after two rounds decide") while nothing capped checks, so an extra pass always looked free and always looked safer. The declared ladder is now stated as the ceiling as well as the floor: a finding does not widen it by itself, mutation and fuzzing are a choice justified by a named risk rather than every task's ritual, and a fix round rechecks the behaviour that changed instead of the whole ladder. `INSTRUCTIONS` grew from 3589 to 3881 characters, which every coordinator session pays for.
- `correction_round` on a review run, and on the review summary, gives the depth of the declared correction chain; a first review is 1. Only declared `corrective` links count, so a recapture without one starts again at 1. A low round is not proof that little rework happened and a high one is not proof of waste — on one user's archive of 75 reviews, 24 declared a chain, reaching depth 5. This is read alongside `verification.plan_deviation`; neither refuses anything.
- These bound the coordinator, which is the actor that chooses the ladder and dispatches correction rounds. They do not reach an implementer running outside this plugin, and advice in a prompt is not enforcement, so neither is a proven fix for a long verification spiral.

## 3.15.0 — 2026-11-01

- `result.verification.plan_deviation` names recorded check runs beside the declared ladder: `unmatched` for an undeclared `check_id`, `repeated` for executions of a declared check beyond its first, each with the seconds actually recorded. The ladder admits a success and never observed the rest, so these runs were already stored and already discarded by the assessment; this reads them, adds no field to `CheckRun` and refuses nothing. Unmatched means unmapped, not unnecessary; an absent duration is unknown, not zero; and recorded runs are not necessarily every command a participant ran.
- Review runs report `comparison_requested` and `comparison_skipped`. A run started with the default `compare=true` and no author material ends after the independent stage; until now its result carried `comparison: null`, which is also what an explicit `compare=false` produces, so a requested-but-skipped comparison was indistinguishable from one that was never asked for. The reason is now present from the start response onward, before the independent stage is paid for. Measured on one user's archive of 81 runs: 50 completed successfully as one-stage reviews under `compare=true` with both author fields empty, and author material was supplied twice. Behaviour is unchanged — these are added fields, not a new refusal — so this reports the gap rather than closing it.

## 3.14.0 — 2026-10-25

- Task and review responses, including detailed results, now use bounded projections and `tandem_read_result` for complete digest-bound UTF-8 recovery. Full work views and artifact pages are also bounded; source evidence is not silently truncated. Volatile applicability observation clocks do not invalidate otherwise unchanged review pages.
- Protocol refusals retain MCP error semantics and expose structured repair fields and safe next observations. Shared-work action hints use actual reservation and trusted-check gates, reuse one repository observation per hint set, and avoid unrelated admission scans during section reads. Actual mutations revalidate current state. Remembered independent-review claims redact author evidence in lists as well as direct reads.
- The global four-slot pool reserves one think-only lane for explicitly requested `execution.purpose="coordination"` and three for ordinary work. Purpose is not inherited. Team steps queue honestly; cancellation does not release capacity before owned termination, and best-effort SDK shutdown is checked against retained process/group handles.
- Shared plans and steps can use the existing acceptance sets and verification mappings. Structured criterion text must match the agreed acceptance list, local and global denominators remain distinct, and strict acceptance needs current evidence for the submitted commit/tree and environment. Failed history is retained; even partial/blocked reports cannot rewrite run identities. Refused manual or managed submissions preserve exact output for reconciliation, never rerun it.
- Added coordinator-only `tandem_decision`: immutable artifact/context/commit brief policies, pending-question consultation descriptors, exact quote/provenance validation, durable basis-before-reply and idempotent reply records. Approval, shared risk, contradiction and independent-stage questions cannot use automatic brief replies. Non-derivable closure stays unresolved for success. Valid quotes are not proof of semantic entailment.
- Added read-only `tandem_overview` for current scoped questions, saved results and operator recovery. Retired remembered claims do not disable discovery; live independent seats remain protected. Model-waiting and cancelling work is not advertised as a ready result.
- Review preparation suggests bounded source-consistent Python/JS/TS imports, reverse importers and related tests without adding them to a capture. Unsupported relationships and scan limits remain explicit. Optional inventory names that cannot be decoded do not invalidate an otherwise valid selection.
- Coordinator/worker instructions and skills are shorter and workflow-specific. EN/RU/ZH guides describe the released workflows and keep historical compatibility evidence separate. Smaller instruction/response payloads are not a comparative model-quality or total-cost claim.
- State schema 2 and work protocol `work-v3-evidence` protect the new work-evidence and unresolved-decision semantics at initialization. Existing schemas 0/1 upgrade additively without replaying work. Stop incompatible live runtimes and back up before upgrading; a checkout update does not replace a running server or transfer grants.

## 3.13.1 — 2026-10-25

- MCP shutdown now shields runtime cleanup from transport cancellation, waiting for project database and worker cleanup before returning. This fixes the macOS binding-test race where temporary-directory removal could overlap unfinished shutdown. A regression holds shutdown in progress and verifies that client disconnect waits for it.

## 3.13.0 — 2026-10-25

- Waiting for a task now defaults to the wait a coordinator actually needs. `tandem_result` and `tandem_wait` default to `wait_seconds=1200` with `wait_mode="bounded"`; `tandem_review_run(action="status")` and `tandem_team(action="status")` default to the same long wait, while start, reply, assign and cancel still return their identifier at once. Explicit `wait_seconds=0` still peeks and explicit `wait_mode="auto"` still follows delivery coverage, so a caller with complementary work keeps the old behaviour by asking for it.
- `POLLING_INSTRUCTIONS` and `PUSH_INSTRUCTIONS` lead with that rule instead of three `wait_seconds=25` examples, and no longer fall back to a 25-second loop on a push-enabled session. Measured on 46 days of one account's use: 3,924 coordinator turns did nothing but wait, 2,642 of them waited 0-25 seconds and cost 1.28 billion input tokens, and 2,373 of those short waits happened in sessions where push was already confirmed. The waiting was not the expensive part; re-reading the whole context once per nap was.
- A clarification that expired without an answer now blocks a success report at the server, as `context_required` already did. The instruction returned after an expiry said "report blocked or partial" and nothing enforced it; 118 of 491 questions in the same measurement went unanswered.
- Added operator `work_daemon.py cleanup` for abandoned managed worktrees: a dry run by default, removal only for attempts the work store reports as finished, through Git under the workspace lock. Retained commits under `refs/omp-tandem/work/<attempt_id>` survive, and a working copy with uncaptured edits and no retained commit is kept regardless of age. Nothing removed these before: one project held 32 working copies and 13 GB after six weeks.
- The budget-exhausted failure now names the recovery path instead of only warning that partial edits may remain.
- Documented an opt-in protocol for carrying a whole brief to the end without interrupting the owner for every decision. It adds no tool and no server check: the coordinator pins one immutable brief (project context, artifact or exact commit), closes only questions derivable from it whose effect is reversible and inside the agreed scope, consults read-only against the pinned brief without supplying its own answer, verifies the quoted sections itself, publishes the basis before replying, and hands the owner one list of decisions, bases and remaining questions. Scope, irreversible or external effects, permissions, cost and contradictions inside the brief stay with the owner; a question with no derivable answer ends that step blocked or partial with its own blocker rather than the card's, and an expired question is not answered afterwards.
- Exercised that protocol against a live OMP on a pinned brief artifact, with the worker not holding the brief. A question whose answer section the brief states verbatim was closed without the owner, the quotation verified against the pinned artifact and the basis published before the reply; a question the brief does not settle was refused, with the nearest sections examined and rejected as covering a different point, and that step ended blocked with no default invented. Two bounded observations, not evidence that briefs are generally interpreted correctly.

## 3.12.0 — 2026-10-15

- Added interactive `tandem_team` for development, research and review: durable bounded DAGs, final integration, exact file ownership, queued capacity, structured-success dependency gates, full result/artifact recovery and owner-scoped cancellation without uncertain replay.
- Team assignments select an eligible model/thinking pair using only OMP-available `openai-codex` subscription models. OpenRouter, ordinary OpenAI API and other providers are excluded from candidate lists and rejected in explicit team assignments. Native model and thinking are checked before/after execution; subscription workers and explicit subscription consultations pin auxiliary model roles and disable prewalk, advisor and model fallback.
- Jev role/model classification and candidate recommendations auto-enable with `OPENROUTER_API_KEY`. `--jev off` / `OMP_TANDEM_JEV=off` disable all Jev access; report audit, focus and ordinary shadow-routing export policies remain separate. Team classification sends only declared goals/titles and sanitized public catalog facts; `model_selection=coordinator` sends nothing to Jev.
- Ready assigned workers now launch while other model choices remain unresolved. Current actionable `pending_models` and reply actions are separate from lifecycle/watchdog task IDs; stale assignments cannot revive blocked steps. Frozen eligible pairs and accepted assignments remain immutable.
- Exercised real OMP discovery and a live two-writer/final-integration scenario with Jev escalation and an OMP model-choice consultation. These bounded smoke observations are not comparative accuracy, cost or speed evidence.
- A later subscription-only live smoke ran two writers at `low` and final integration at `high`, all on the actual configured Codex model, with Jev disabled. Local HTTP/RPC regressions exercise Jev-driven model/thinking pairs without external model calls.
- Added opt-in `dependency_policy=reported_evidence` only for the final think step of wholly read-only teams. It consumes native-completed success/partial reports through trusted native outcome artifacts and retains aggregate partial outcomes; development, blocked/failed/unreported work and cancellation remain strict.
- Every decorated team response is capped at 16,384 UTF-8 bytes. Status/details avoid nested duplicate reports; digest-bound `read` sections, saved catalog pages and metadata-list cursors recover omitted material without mixed snapshots, hidden truncation or repeated catalog probes.
- Preserved historical request-key identity for omitted/default success policies without rewriting old plans or outcomes. Added regressions for completion racing with status projection and list-only lost-owner recovery, so outcomes cannot disappear and abandoned runs are not shown indefinitely as active.
- Jev remains Choice-only; batched team questions now explicitly identify their state field paths. No Noul/Score support or classifier-quality improvement is claimed by this correction.

- Desktop QA now supports scoped, queued-only cancellation with an explicit non-GUI terminal record. Cancel/claim races have one transactional winner, exact cancellation retries are idempotent, and running tests or existing reports cannot be overwritten. Worker outcomes remain passed/failed/blocked; cancelled is only an administrative terminal state.

- Added coordinator-only `tandem_recommend` for advisory selection of one skill or review direction from a caller-supplied bounded catalog, including distinct `none` and `unclear` results. It works before task creation and never discovers skills, reads project context, launches candidates or changes authority.
- Recommendation preview is the default and requires no key or provider request. Recommendations auto-enable with a runtime OpenRouter key unless disabled; `--jev-recommend` / `OMP_TANDEM_JEV_RECOMMEND` remain explicit controls. Sending still requires the approved preview's matching input hash. Project-owned durable reservations cache exact outcomes and refuse replay after uncertain execution; report auditing remains separately enabled.
- Audit and recommendation share the bounded Jev transport and strict Choice parser. Protocol tests and local synthetic responses are not evidence of Jev recommendation accuracy.
- Added opt-in task-start shadow model routing over a frozen operator pool of two or three exact models. Deterministic catalog/constraint checks precede one Jev suggestion; the requested, effective and actually running model remain unchanged, including on abstention or ordinary router failure.
- Shadow routing requires separate policy and per-task summary export approval. Explicit model selections, continuations, reviews and managed work bypass it. A metadata-only native probe isolates catalog stalls from the execution process; routing records, latency and Jev usage are separate from native execution and never replay uncertain sends.
- Added opt-in task-bound Jev focus for exact optional pinned-context enrichment, presentation-only discovery of permitted native callbacks, and reversible focused artifact/context reads. Required/current context, explicit choices, source cursors and permissions remain unchanged; no generated summaries or conversation-history compaction.
- Focus requires separate operator data-class policy and current-task goal/surface export consent. Durable bounded reservations, guarded exact cache reuse, protected diagnostics and raw fallback preserve source recovery; reviews/managed attempts bypass it and uncertain sends are not replayed.
- Added pinned-OMP focus transport verification with real deferred docs/callback execution, analyze filesystem-denial checks and first/whole-interaction wire-byte measurements. Deferred schemas can reduce the first request while increasing a short full interaction; live synthetic Jev observations are not general accuracy or savings guarantees.
- Added opt-in `tandem_desktop` for a scoped external `desktop-qa/2` queue: server-held waits, exact terminal notifications/acknowledgments and no automatic mutation replay. Operator command JSON is configured separately; restricted managed workers cannot access the adapter and candidate mode refuses inherited desktop queues.
- Desktop execution remains owned by an already authorized client session. Protocol discovery does not prove Computer Use access; client timeouts/lifecycle still apply. Cancellation now crosses both the host's level-cancellation boundary and the downstream MCP request, preventing an abandoned waiter from silently claiming later work.
- Failed/timed-out desktop cancellation retires the owned transport with explicit reconciliation status. Desktop event publication and acknowledgment use one nonblocking SQLite transaction off the MCP loop; deferred bookkeeping cannot suppress an authoritative report and busy/locked writes recover without model polling.

## 3.11.0 — 2026-09-22

### Changes

- Managed submission validates declared ownership before recording immutable intent. New observations distinguish `intent_recorded`, `output_committed` and `capture_failed`; exact operation receipts replay without inspecting a removed workspace. Final capture still revalidates the exact bytes and never adopts undeclared files.
- Fresh operator `--allow-review-checks` grants require a prepared Linux Docker image, resolved to an immutable ID on a pinned local daemon. Each selected `review_verification` command runs after the immutable independent report in a fresh container, mounting only a standalone exact-commit copy. Models remain snapshot-only; no host-shell fallback, image pull or authority upgrade for old grants.
- Container removal, unchanged inputs, exit status and comparison gate acceptance across both reviewer seats. Read-only rootfs, private PID/IPC namespaces, dropped capabilities and no network by default constrain execution; optional existing bridge networks require an explicit grant. This does not undo database/network effects or certify universal adversarial isolation.
- Private verification logs have stage- and scope-checked readers, bounded output and immutable run identities. Unknown create/start/cleanup does not retry or pass. Explicit environment values are pinned by hash and not inherited wholesale.
- Permitted unowned/untracked ignored dependency outputs, including `.venv` symlinks and package-store hardlinks, are excluded without dereferencing them. Tracked/owned inputs, their ancestors and Git metadata retain strict validation; ignored dependencies are not pinned source.
- `tandem_audit(preview=true)` returns the complete bounded outgoing payload without a key, reservation or network call. Sending may require its exact `expected_input_sha256`; stale input refuses before charging. A dedicated `jev-audit` skill explains consent, typed uncertainty and advisory-only use without installing third-party hooks.
- Added opt-in coordinator-only `tandem_audit`: Jev 1.13 on OpenRouter compares completed-task acceptance criteria with reported evidence and returns advisory typed choices. Plain acceptance lists and structured obligations are supported; shared-work-bound tasks remain outside this task-local surface.
- `--jev-audit` / `OMP_TANDEM_JEV_AUDIT=1` and `OPENROUTER_API_KEY` enable explicit calls; `tandem_scope` exposes safe capability information. Task context, commands, source files, artifact bodies and conversation histories are excluded from requests, but selected report prose may contain sensitive information. Normal result/wait/finish paths never call the provider.
- Bounded asynchronous HTTP and immutable exact-page reservations preserve original task outcomes and prevent silent replay across concurrent clients, failures and uncertain interruptions. Advice never grants permissions or establishes verification, semantic sufficiency or acceptance.

## 3.10.0 — 2026-09-16

### Changes

- Task contracts accept an optional `acceptance_set`: the same acceptance list in structured form, whose texts must repeat `acceptance` exactly so there is never a second source of truth. Each criterion carries a stable id, and a criterion whose content is several clauses declares them as `obligations` with their own ids and the exact `environment` each is owed in. The declared criteria — expanded to one evidence unit per obligation — become the denominator of coverage, instead of the checks somebody remembered to declare.
- `VerificationCheck` gains `acceptance_refs`, many-to-many, stating what a check is intended to exercise. A mapping of a parent criterion credits none of its declared obligations: otherwise one check against a four-clause criterion would read as covered, which is the failure this feature exists to catch. Set revisions are content digests and `CheckRun` records the `check_revision` they observed, so editing a criterion's text or a check's command leaves old evidence visible as history rather than current credit.
- `result.acceptance_coverage` keeps apart what is genuinely different: unmapped units, mapped checks the ladder did not select, selected checks with no run, runs that explicitly say not_run, current failures, passes against other bytes, environment mismatches, environments never recorded (unknown, not a match), stale check revisions, and runs of a mapped check that recorded no mapping. The dimensions are not mutually exclusive, because one unit really can have a declaration, a current failure and an older passing run at once.
- `VerificationPlan.acceptance_coverage="require_current_evidence"` refuses a success report while any declared unit lacks an applicable current passing run. The default `report_only` refuses nothing, so existing callers are unaffected; a strict request without a declared set is refused rather than quietly downgraded, and an empty set reports `not_assessable` rather than vacuous eligibility.
- A task that declares no set reports `assessment: "not_declared"` with no denominator, rather than zero coverage. Inventing identities for plain strings would accuse every existing caller of mappings it never made.
- The feature is task-local in this release. Work steps refuse these declarations with `acceptance_coverage_unsupported_surface` rather than accepting and ignoring them, a task bound to a work attempt reports `unsupported_surface` instead of applying its own set to a plan it does not own, and existing work operation receipts keep their identity because the new defaults are stripped before fingerprinting. Carrying sets and immutable runs through work cards and review captures follows in 3.10.1.
- The projection counts; it never decides. `semantic_sufficiency` and `acceptance` stay `not_assessed` in every response, including when every unit has a current pass: a participant can declare a mapping its test does not honour, and no schema detects that.

## 3.9.1 — 2026-09-16

### Fixes

- The long-wait guidance shipped in 3.9.0 described the client's side of a wait wrongly. It told callers to ask only for what "this client's own request deadline outlives", because the server "cannot deliver a response the client stopped waiting for". A real run measured the opposite: Claude Code does not stop waiting — it moves a request still outstanding at 120 seconds into a background task, says so in the immediate response, and delivers the real result later as a notification. All ten such calls in that run delivered, a median of 235 seconds after the handoff. The guide, the coordinator instructions, the tandem skill and the tool docstrings now describe that handoff as delivery to read rather than a failure to retry; they say that stopping the client's waiter is not cancelling the work and that the background task does not survive exiting the session, and they keep the fallback for a genuine cancellation as a bounded read of the same task or run identity, never a new launch. No behaviour changed: the server still serves the whole wait and the 1200-second bound is untouched.
- The guide now separates the two deliveries that share a word. `delivery` describes this plugin's own channel — whether a task event can wake the coordinator — and says nothing about what a client does with an outstanding MCP request. `delivery=poll` means this plugin will not be the one notifying, not that no notification is possible.

## 3.9.0 — 2026-09-16

### Changes

- `tandem_result`, `tandem_wait`, `tandem_work` and review-run status accept `wait_seconds` up to 1200, and a new `wait_mode="bounded"` waits for the observed state instead of returning as soon as event delivery could wake the caller. Defaults and the existing `auto` behaviour are unchanged. Every wait stays finite and cancellable, extends no turn budget, question deadline or review budget, and now reports why it ended in a `wait` block; expiry is an observation, never a task state. A response to a bounded wait is not handed back to event delivery the caller declined. Reads back off as a wait lengthens while cancellation keeps its original cadence, and a request longer than the client's own deadline is still the caller's to size: the server does not negotiate it.
- `tandem_work(action="get")` accepts `after_revision`, the revision the caller last read, so a card already past it returns at once. The baseline used to be taken when the call began, which made a revision committed between two reads wait for the next one. It is an observation baseline only: not `expected_revision`, no claim, no permission to replay work, and a baseline ahead of the card is refused rather than waited for.
- A review capture that receives a changed file as `context_paths` now reports every repairable path in one refusal with a proposed selection patch, instead of surfacing them one refused capture at a time. `tandem_review(action="prepare")` runs the same classification without saving anything, reserving nothing and launching nothing. The patch is described, never applied: which files are reviewed stays the caller's decision, a repaired request is a new logical request, and `complete: false` marks a scan that stopped for something promotion cannot repair. A failed `tandem_review_run` carries the same object as `capture_diagnostics`.
- `tandem_findings` gains `pin` and `project`. Pinning fixes the membership of a correction set once — every finding bound to that snapshot that is neither rejected nor already verified fixed — so closure can be answered later; a live list of open findings cannot answer it, because closing one removes it from the list. The projection reports each member's baseline and current revision, the revisions recorded since, and a disposition, naming an unreadable member as unknown rather than dropping it. It records and decides nothing: accounting for every member is not a claim that a fix holds, and `verify_fixed` still needs its own completed verification task.
- The coordinator instructions and the EN guide describe the bounded wait as the idle path when there is no other work to do, rather than a chain of short waits.

## 3.8.1 — 2026-09-16

### Fixes

- Review capture reads the Git state of an explicit `review_directory` inside the launch project instead of always using the project root, so work that lives in a nested repository can be captured by `tandem_review` and the `tandem_review_run` scenario. The selector chooses Git context only: the launch-project boundary, the component-by-component symlink-free working-file reads and the project-relative saved paths are unchanged, and the captured directory is recorded in the manifest and reused when a snapshot is assessed later.
- Selected paths that reach into a nested repository are refused and name the directory to pass, rather than silently reporting every nested file as newly added because the enclosing repository does not know that history. An unresolvable base now says the same thing.
- Automatic selection at the project root skips a nested repository's directory entry instead of failing the whole capture with an unsafe-path error, and files the enclosing repository still tracks under such a subtree are refused with the same guidance rather than captured against the wrong history.
- The nested-repository rule also applies when the project root is not itself a Git repository, where those files would otherwise be saved as plain additions with no history at all.
- A capture that names a directory binds one no-follow descriptor for the whole capture, and the Git child changes into that descriptor rather than into a pathname. A directory replaced during the capture can no longer redirect later reads to another repository; the regression fails without this binding.
- Snapshot assessment reuses the recorded directory for identity, index, staged bytes and the reviewed commit's existence, so an unchanged nested snapshot is no longer reported stale or unknown. Manifests captured before this change keep assessing against the project root.
- Working-file reads of a bound capture start at the same opened directory as its Git reads, so one snapshot can no longer combine one directory's history with a replacement directory's live bytes.
- The binding spans the whole capture operation rather than a single attempt, so a mutation retry cannot publish a repository that took the original directory's place.
- A recorded directory that has since been removed or replaced makes applicability report unknown instead of raising out of the reader. Only acquiring the directory is handled that way, so an input/output failure later in the assessment still reports the staleness already observed alongside its unknown cause.

## 3.8.0 — 2026-09-14

### Changes

- Pinned product-context capsules retain required rules and current decision provenance, with a bounded `tandem_context_read` reader for omitted examples/details. Unchanged continuations do not repeat the complete snapshot; explicit full delivery remains available.
- Start/continue `preflight=true` checks declared Git entry/boundary paths, actual execution capabilities and cumulative verification estimates without dispatch or reservation. Live-route claims remain attributed evidence, not proof inferred from file existence.
- Explicit `continuation=fresh` records a bounded source-backed handoff and starts a new native context without copying history, claims, grants or acceptance. Existing mode/root/policy/model constraints remain; unsafe source work is refused rather than replayed.
- Managed workers receive role-specific step capsules. Implementation and review requirements/verification are separate; required global rules are not truncated and reviewer write requirements remain invalid.
- Corrective review captures a new exact snapshot linked to the prior fingerprint and declared open findings, with a source delta and explicit prior-exposure provenance. It never transfers an old verdict to new bytes.
- Explicit targeted/candidate/integration check ladders preserve required earlier phases and structured check history; success needs selected current passing check evidence. Commands and estimates are declarations, not automatic execution or permission.
- Public lists and histories use SQL pagination. Large summary sections have explicit bounded readers, actor/stage/revision-bound cursors and no unbounded remaining-ID arrays. Recent-task summaries avoid full artifact/report/conversation processing; requested full answers remain available.
- Operator runtime pin/refresh/unpin selects verified immutable prepared generations for future launches. Candidate mode uses separate private state and local no-provider diagnostics; active runtime generations are never overwritten.
- New runtimes reject unsupported state schemas before migration. EN/RU/ZH guides and skills document the new surfaces and safety boundaries.

### Verification

- Local final regression suite: 728 tests and 537 subtests passed; two existing Authlib deprecation warnings remain.
- Real pinned OMP/SDK and fresh installed-wheel verifier: 18 checks passed, including context retrieval, no-dispatch preflight, unchanged-context invariants and fresh-history isolation. The recorded fixture packet shrank from 10,568 to 2,824 bytes on continuation; this is not a provider-cost benchmark.
- Independent review findings were reproduced and fixed, including comparison-admission races, initial/unbound independent disclosure, corrective finding provenance/update linkage and chronological/current-input check assessment. The concurrent recapture regression fails on the pre-fix source and passes after transactional admission checks.
- Actual launcher pin/candidate/refresh smoke preserved the old generation and sentinel live state. CI builds and checks an installed wheel on both Linux and macOS.

### Remaining limits

- Capsules reduce bytes, not necessarily invoice cost by the same ratio. Required policy remains inline; omitted data must be retrieved from its pin without assuming native compaction retained history.
- Fresh is explicit, not automatic retry or a remedy for unresolved side effects/provider-policy refusal. Corrective review is prior-exposed; independent assessment and exact acceptance remain separate.
- Declared verification does not prove commands ran or that a path is a live production entry. Existing no-shell independent-review and operator gates remain.
- Schema guards cannot retroactively control older binaries that ignore them. Stop/inspect old clients and back up before intentionally upgrading live state; candidate fixtures must remain separate.
- Compatibility evidence uses pinned binaries and isolated localhost models, not user credentials or external-model evaluation. Helpers remain disabled; historical unexplained cleanup/wake failures are not explained by later passes.

## 3.7.1 — 2026-09-13

### Changes

- Operator CLI `unblock` resolves a recorded blocker with current revision, exact operation ID, resolution, note and evidence. JSON hints and Markdown `## Operator commands` identify its current card/step location, including migrated blockers. Unblock never resumes or authorizes work.
- Saved continuation now says `not_transferable` for removed steps or reduced ownership; historical `blocked` outcomes are displayed honestly without rewriting history. Read-only `activation_preview` separates checkpoint, undetermined and no-checkpoint steps, per-attempt saved bytes and capture failures. It describes transfer eligibility, not launch readiness.
- Activation refuses superseded capture failures unless the operator acknowledges each exact attempt with repeatable `--acknowledge-capture-failure`. Missing and unrelated acknowledgments have distinct refusal codes. Successful capture needs none; acknowledgment is part of the immutable command identity/outcome.
- Grant previews disclose per-seat `fixed_selector` versus OMP `dynamic_default`, with explicit legacy/malformed labels. An omitted OMP selector resolves at each attempt start; use `--omp-model` for predictable autonomous runs. Markdown authorization reports show the persisted grant window, permissions and model policy, not claimed observed model identity.
- Abandonment consistently records `abandoned` in attempt, inventory and operation receipt, keeps no continuation and retains its blocker/pause.
- Deterministic managed-replan regression uses real WorkSupervisor, a real injected Claude child, bound MCP get/heartbeat, operator CLI transitions and Git preservation. After cancellation/reaping and checkpoint transfer, the same child continues from its owned-file marker; its external-effect log contains exactly one record. Unknown interrupted cost remains unknown, followed by explicit resume, new agreements and a fresh one-launch grant.
- EN/RU/ZH READMEs retain concise installation, staged-review and shared-task entry points, replacing duplicated operator manuals with guide links. All three guides and both skills document the accepted behavior and authority boundaries. Local package, plugin, marketplace and lock metadata use 3.7.1.

### Remaining limits

- Managed-replan evidence covers the **Claude-child/shared-supervisor boundary**, not generic exactly-once external effects, OMP-native teardown or live-provider replan. The fixture's continuation marker is application logic, not atomic coordination between Git and arbitrary external services. Supervisor stop does not prove absence of effects.
- Capture-failure acknowledgment records informed loss, not recovered bytes or acceptance. `not_transferable` does not create an execution blocker; pauses, blockers, agreements and grants remain separate gates.
- Compatibility uses the pinned OMP binary and isolated localhost provider, not user credentials or an external-model evaluation. API/platform limits, disabled helpers and prior unexplained cleanup/wake failures remain; a later pass does not explain historical failures.
- Release preparation implies no automatic application of the accepted result to a user checkout. Operator authority, explicit application and distinct independent acceptance are unchanged.

## 3.7.0 — 2026-09-13

### Changes

- Differing `propose` now records one pending proposal instead of immediately activating a plan. Active execution, agreements and authorization remain unchanged during negotiation. Proposals carry IDs, base plan revision and card-wide attempt/step impact previews; replacement and proposing-current-plan withdrawal are allowed only before a transition begins.
- Operator CLI `transition inspect/begin/resolve/activate/withdraw` exposes exact proposal/transition identities, optional revision CAS and whole-command operation fingerprints. Exact retries return their recorded outcome, not permission to repeat effects. Participant views surface exact operator commands and `operator_required` hints without granting operator authority.
- Begin freezes the proposal and inventories all active/recovery-required attempts, including unchanged steps. Managed disposition requires supervisor stop confirmation; manual disposition requires `--confirm-stopped`. Operator note/evidence records inspected effects. `superseded` and `abandoned` remain distinct; abandonment creates a blocker and pauses the card. Supervisor teardown confirms process stop, not absence of external effects.
- Managed interrupted work is preserved on its recorded composed base with submission-strength byte/ownership checks, or capture failure is retained. Manual saved commits are validated in the pinned repository. Activation resets the active plan to a new draft revision, clears agreements/current acceptance, carries blockers, revokes the grant and preserves existing pauses. Saved continuation is `checkpoint`, `blocked` or `not_available`, never automatic command replay or transferred acceptance. Withdrawal after begin leaves sticky quiescence; emergency operator reconcile remains available.
- Cards record immutable launch-root/scope provenance and initial/latest Git observations at create/propose/claim. Declared ownership and review-context paths reject nested repository/worktree/submodule-content boundaries and symlinks early without opening/searching children. The parent gitlink entry itself is allowed by declared-path validation; pathless non-Git planning is explicitly unverified, while declared paths and claims require Git-root/HEAD.
- Unresolvable submissions fail before intent with the exact commit, pinned repository, bounded Git cause and correct-scope recreation/closure guidance. Source and submitted commit diagnostics are distinct; ancestry, full-hash and ownership validation remain intact.
- Operator `cancel` closes only disposed cards as cancelled/superseded without fake acceptance, records closure and optional continuation, clears pending negotiations, archives an open disposed transition as cancelled and revokes authorization. Terminal guards prevent reopening execution; history stays readable. Operator `link` records separately scoped predecessor provenance without transferring permissions, agreements, grants or acceptance. Markdown reports show closure and both link directions.
- EN/RU/ZH README and guides plus both skills document the CLI/MCP workflows and operator boundaries. The two operator requests are preserved [verbatim with provenance](docs/spec/plan-transition-and-git-root-2026-09-12.md), separate from implementation decisions. Local package/plugin/marketplace/lock metadata is prepared as minor version 3.7.0 for new commands and changed `propose` semantics.

### Remaining limits

- Release preparation implies no automatic application of the accepted result to a user checkout. Existing tags and archives are unchanged. Independent acceptance, explicit application and publication remain separate decisions.
- CLI/MCP transition evidence uses two manual attempts on disposable Git repositories. Managed confirmation/preservation have store/workspace regressions; the documented end-to-end commands do not run a live-provider replan or a counted external-effect process across managed replan. The pinned OMP verifier uses an isolated localhost model fixture, not user-provider credentials or an external-model evaluation.
- Capture failure yields `continuation.status="not_available"`; ownership loss or a removed step yields `blocked`. These continuation outcomes do not automatically block card activation/execution. Operators must inspect preservation failures, remaining work and external effects; there is no generic cross-card importer or automatic rollback/replay.
- Links remain `target_verification="not_performed"` and `reciprocal_link="unverified"` even when both sides were recorded. They are operator provenance assertions, not cross-scope read capabilities or proof of a matching target. Fresh agreements and independent acceptance occur only in the successor's scope.
- Boundaries are declared-path and pinned-root checks, not an OS sandbox. Existing managed-snapshot symlink/submodule/filter refusals, unknown-cost stops, independent-review disclosure gates and manual-interaction limitations remain. Historical receipts do not revive fenced authority.
- Compatibility remains version/platform/API-bound; the wire census covers exercised `openai-completions`, not all providers. Helpers remain disabled with the existing five unsatisfied gates. Prior unexplained cleanup/wake failures remain historical evidence, not explained by later passes.

## 3.6.0 — 2026-09-12

### Changes

- Bounded shared-work summary/plan/step/full views, paged history and revision/visibility-bound cursors; presentation parameters are separate from mutation identity. Prerequisite hints do not grant authority.
- Runtime identity records loaded distribution/build, checkout observation and registered schema surfaces, separately from execution and model-selection provenance.
- Independent clarification requires a new snapshot; exact unchanged review context and waiver applicability follow the agreed snapshot inputs. Installed-runtime verification exposed and corrected a manual-native claim binding gap in clarification/artifact disclosure guards; manual execution permissions remain unchanged.
- Canonical structured outcomes reject contradictory success/current-check combinations and blocked reports without reasons. Immutable check history preserves original failures and applicable later results.
- Operator-authorized same-claim report-only recovery, explicit application observations/receipts, Markdown work reports and scoped native usage attribution.
- Wake acknowledgments distinguish acknowledged, deferred and not attempted without dispatching work. Verifier preflight, acquisition/setup/probe failure classes, live-parent abort evidence and registered-versus-wire schema census have separate observations.
- Fresh installed-wheel fixture exercises real MCP, pinned OMP RPC/localhost model callbacks and successor CLI with new temporary cards; this is bounded compatibility evidence, not an external-model evaluation.

### Remaining limits

- Release preparation implies no automatic application of the accepted result to a user checkout. Existing tags and archives are unchanged.
- Wire census covers exercised `openai-completions` only. Other APIs remain untested; provider transformations and validation diagnostics are recorded rather than declared universally equivalent. Missing structured finish remains a failure.
- Every task result carries runtime identity; editable/unverifiable exact builds stay unknown. Review-phase refusals are reason codes; `(code=cyber_policy)` remains a provider-policy refusal, not an automatic retry.
- Non-get tool actions with `format=markdown` render fenced JSON. Application is `not_recorded` without evidence; Claude/unattributed costs are unknown and native values may be subtotals.
- One observed `TemporaryDirectory` cleanup failure in `tests/test_review_runs.py` passed on reruns but remains unexplained. The historical wake failure also remains unexplained; deterministic interleavings specify behavior, not its original cause.
- Helpers remain disabled with the same five unsatisfied gates in [helper compatibility](docs/helper-compatibility.md). No new helper execution is enabled.

## 3.5.0 — 2026-09-11

### Features

- Two documented entry paths: review a prepared staged change with `tandem_review_run`, or run a two-agent shared development task with `tandem_work`, exact committed submissions and distinct acceptance.
- Operator-pinned managed Claude/OMP selections: `--claude-model` (documented `sonnet` default), `--omp-model` as an alias of `--model`, and separate selection provenance versus observed actual identity. Run/start cannot override an active grant.
- `authorize --preview` describes the proposed grant without activation. Explicit `--max-attempt-cost-usd` is independent of launch count; the default is half the total. Atomic launch-order reservations subtract known spend and active reserves. Grant `preview` exposes reserve policy and actual permissions.
- Canonical `--allow-shell` with deprecated `--allow-tests` alias: both mean arbitrary shell, not a sandboxed test runner.
- Independent-first shared review: immutable complete `report`, at most one optional `compare`, then separate exact-submission acceptance/rejection. Author interpretation stays withheld until comparison. Managed reviewers use a server-bound pinned commit reader; no native live-file or arbitrary-shell bypass is advertised.

### Fixes

- Unresolved blockers retain identity, origin and resolution history across plan revisions; removed-step blockers move to card scope. Corrective agreement does not enable blocked execution or publication. Only the blocker author or operator can resolve/invalidate with evidence.
- Closed shared-review author-artifact, inferred read/history and claim-response disclosure paths. Shell-granted review records an operator policy blocker before launch; participant-authored lookalike blockers cannot waive it.
- Documentation now states the claim/submit prerequisite: the bound project root must be a Git repository with an immutable HEAD commit, not its parent folder.

### Migration

- Legacy grants preserve historical total-budget/max_launches attempt ceilings, allow_tests decoding, active reservations and recovery; ambiguous old OMP selections require explicit reauthorization. Reading/migrating state does not restart execution.
- Legacy review attempts are labelled `legacy_disclosure`; historical acceptance is not relabelled independent-first. Legacy project import stays copy-only. There is no automatic downgrade or rollback of external effects; use a stopped-state backup procedure before manual restore.

### Known limits

- Helpers remain disabled (`delegation.available=false`). The [G0 compatibility map](docs/helper-compatibility.md) records five unsatisfied gates: `child_tools_intersect_parent_restriction`, `project_agent_definition_cannot_widen_bundled_scout`, `task_wide_settings_snapshot`, `parent_stream_usage_scope_exclusive`, and `no_extra_model_calls_per_spawn`. Stages C–F, production scout/sonic delegation and helper cost savings are not released.
- A passing real-OMP verifier means its probes executed, not that unsupported helper gates passed. Startup-auth fallback and post-abort revival remain unverified. Compatibility is version/platform-bound, not a provider or version-range guarantee.
- Stage-confined shell review is unavailable. A shell grant blocks managed review until an evidenced operator decision permits no-shell review; required checks must not be silently waived. Tool restrictions are not an OS sandbox, and manual review cannot erase prior interactive disclosure.
- The recorded `tandem_finish` schema/description mismatch remains a UX issue; this release does not change that API opportunistically. Structured final reporting is still required.
- `test_committed_peer_change_generates_wake_hint_without_dispatch` was intermittent during the preceding review: a pending wake remained after `get`, then the isolated test and full affected suite passed on repeat. Wake acknowledgement is explicitly best-effort under SQLite contention. The original interleaving was not traced; contention is an inference, not a confirmed diagnosis. Integration's first full suite passed without changing this assertion.
- Monetary ceilings use reported/estimated cost, not invoice-hard limits. Unknown cost prevents new launches. No migration, saved card or wake notification grants autonomous execution; applying an accepted result remains a separate operator action. No push, tag, publication or apply is implied by release preparation.
