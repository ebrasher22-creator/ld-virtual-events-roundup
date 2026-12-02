# ChatGPT editorial agent implementation

## Audit and delivery

The implementation starts from main at `f09d0c8`, the merge of PR #21. Its current-date validation, delayed-run handling, diagnostics, conditional review uploads and protected data persistence remain in place. The existing schedule continues running the deterministic path pending owner activation. No discovery, Jarvis or publication schedule was changed.

The historical Work material describes hand-picked, owner-approved inputs and a manual file return. The current production exporter already calls the automatic qualification evaluator. The Cloud path reuses that evaluator, the registration checker, heading and fact block renderer, the version-one submission schema, exact block validation, protected PR persistence and Jarvis CLI. Historical exports and drafts retain their existing contract. The new input adds a preparation timestamp, source commit, canonical and policy hashes, and registration evidence. It is regenerated on demand from current main before writing begins.

## Workflow and operating controls

The [Cloud task prompt](../agents/chatgpt-editorial-cloud.md) requests an authenticated GitHub dispatch when fresh input is absent. Trusted Python runs live source checks, qualifies events and persists the date-bound snapshot through a validated data-only PR. Cloud reads that snapshot from main and writes both captions. An owner-authored same-repository draft PR carries only the JSON proposal. The processing dispatch reads the immutable blob as data, rebuilds the authority, verifies the snapshot and both caption variants, then persists a complete package through the existing protected route. Jarvis sees the exact author, source hashes and current preparation date. Mechanical validation covers factual blocks and constraints. Eddie reviews the interpretation and decides publication.

Duplicate processing reuses an already-valid current package. Input expires after two hours or if canonical data or policy changes. Late execution is recorded. The existing deterministic recovery remains available and is labeled `deterministic_fallback`. The [runbook](../docs/chatgpt-editorial-operations.md) contains commands, activation, timing and fallback procedures.

## Validation and activation

At implementation, 78 local unit/regression tests, intake validation, isolated smoke and historical editorial draft validation passed. The Cloud-specific tests cover qualified input, expired and tampered content, unsafe PR paths, modified fact blocks, duplicate processing, late recovery and Jarvis readiness. Hosted and transport evidence is tracked in the implementation PR.

The proposed initial task is Wednesday 06:30 America/Chicago, conditional on an owner-approved Cloud rehearsal and measured margin across both dispatch and persistence stages. Allow an earlier Wednesday launch if measured queue time requires it. The paused historical Work task has no attached environment. Use the published private Cloud environment and verify the exact task binding. The current task remains inactive pending owner approval and an observed protected production run and Jarvis delivery.

## Integration evidence

- The supervised execution verified the managed runtime's published source configuration and the repository mount. The existing Cloud credential dispatched hosted validation and created a draft submission PR without owner file transfer or a new credential. The trusted reader retrieved the exact immutable JSON and validated both captions against the frozen synthetic input. That test exposed an older Cloud CLI without `gh api --slurp`. The reader now uses a bounded single-page request and checks the head SHA again. The test PR was closed without merging. [Synthetic submission PR #23](https://github.com/ebrasher22-creator/ld-virtual-events-roundup/pull/23)
- Hosted feature validation passed. The downloaded package matched its SHA-256 digest. The Jarvis validator accepted the extracted full and compact captions, proof files, source checks and handoff for the synthetic Chicago date with one event, `chatgpt_primary`, `ready_with_warnings`, and `awaiting_final_human_review`. [Hosted validation and synthetic artifact](https://github.com/ebrasher22-creator/ld-virtual-events-roundup/actions/runs/46358409675)
- The current change is under review. The supervised run verified Cloud transport and the hosted fixture verified qualification through Jarvis validation. A live Wednesday run must still show the two protected production writes and the native Jarvis task's receipt before recurring activation. [Implementation PR #22](https://github.com/ebrasher22-creator/ld-virtual-events-roundup/pull/22)

## Editorial comparison

For the two real events in the isolated RW49 recovery, the fallback opened with “Make time for your own development.” The supervised ChatGPT version opened with “When someone is struggling at work, where do you start?” and connected instructional design decisions with how managers offer support and set expectations. The closing asked which decision readers would like to discuss with a fellow practitioner. This gave the collection a question readers could apply to their own work. Both variants preserved both exact fact blocks and passed the shared caption checker. The ChatGPT full and compact variants were 1,175 and 1,043 characters. The fallback versions were 1,162 and 913. This is a single editorial comparison. No owner preference or reader engagement result was measured.

## Owner decisions remaining

Review PR #22 and authorize a live Wednesday acceptance run. Once protected persistence and Jarvis retrieval are observed, approve an initial start time and a single task activation in the verified Cloud environment. Set the production author variable during that cutover. Keep fallback manual after activation and reassess the start time from observed run durations.

## Integration and scheduled acceptance

Eddie approved a Wednesday 06:30 America/Chicago start and a supervised production acceptance run. PR #22 merged through the protected PR process at `d3350e084522cdd5f53e013518a46ab3f8a5388b` after all required checks passed. The full 78-test suite, intake validation, isolated smoke and historical draft validation were also rerun before merge. [Merged implementation](https://github.com/ebrasher22-creator/ld-virtual-events-roundup/pull/22) · [Required CI](https://github.com/ebrasher22-creator/ld-virtual-events-roundup/actions/runs/46358613951)

The one-time real-data acceptance task `Automation_ce72e1b576a48191b79f73acebb27f3a` is scheduled for Wednesday, December 2, 2026 at 06:30 America/Chicago. Task lookup verified the inherited `ld-virtual-events-roundup` Cloud environment, configuration `1a6d1dcb-8ba0-475a-96d0-44c5648cd7ba~asenvcfg_5584173eb86c8191a9113f9f95c7f9b7`, and the next occurrence. The earlier Work task `Automation_0ddd05e9d46081919611d47eca329199` remains paused without a Cloud environment binding. Jarvis remains enabled at 08:00 Central.

Live Cloud submission, both protected persistence stages, stage timings and native Jarvis receipt are pending the Wednesday run. The 90-minute nominal window is measured against the 08:00 briefing. The existing 07:00 deterministic schedule remains in service during acceptance, so a rehearsal that loses the race to an already-valid fallback cannot pass. Manual fallback remains labeled `deterministic_fallback`.

The current integration received HTTP 403 when listing repository Actions variables. No cutover variable change was attempted before acceptance. A supported credential or authorized repository settings surface may be required after acceptance. Weekly execution may only be enabled after the real run and native Jarvis receipt pass and `CHATGPT_EDITORIAL_PRIMARY=true` can be set and verified.

## December 2 one-time production rehearsal

**Outcome: blocked at editorial input review.** The approved Cloud configuration and repository binding were verified. Current-cycle writing input passed the production checks for date, checksum and canonical source, and its protected persistence completed. The input contains a fact block that cannot be accurately reproduced under the current editorial contract.

| Stage | December 2, 2026 Central time and evidence |
| --- | --- |
| Clean checkout and initial verification | 06:26:59 at `3e38439d9be943eb2fed1883e0135ec72753cd21`. The prior main handoff was stale and the RW50 input packet did not exist. |
| Input dispatch | GitHub recorded creation at 06:27:04. [Run 46881209909](https://github.com/ebrasher22-creator/ld-virtual-events-roundup/actions/runs/46881209909) |
| Live qualification | At 06:28:04 the input captured three candidates for December 6–12, checksum `6a7997e1869bfdbfb1c816a817678b2e73474bcd44dd3b807ed519325d30c1b8`. |
| Protected input persistence | PR #34 opened at 06:28:07. Explicit validation of exact head `cb35387e940e54f1c991c51aee8dde99228a42b9` passed and its required status was recorded at 06:28:32. Merge at 06:28:38 produced `b0f68c9d19c72d1507832bc74b2c9695ed9433ed`. The input run concluded successfully at 06:28:45. [PR #34](https://github.com/ebrasher22-creator/ld-virtual-events-roundup/pull/34) · [Required validation 46881396640](https://github.com/ebrasher22-creator/ld-virtual-events-roundup/actions/runs/46881396640) |
| Retrieval and review | At 06:28:54 the fresh checkout verified the input from immutable main. This was 1 minute 55 seconds after initial checkout, with 1 hour 31 minutes 6 seconds until the 08:00 handoff. That margin applies only to input verification. |
| Captions, final protected persistence, and Jarvis | Editorial drafting was stopped at the factual gate. There was no source PR, process dispatch, final protected merge, or native Jarvis receipt of a ChatGPT package. |

The Seramount event “Is Your Recruiting Process Still Fair?” was labeled “Pricing not listed” while its required description called it free. The canonical evidence excerpt is topical and does not substantiate free admission. The captured registration check contains a page-level free flag, while the governing price-label rule requires explicit canonical primary-source evidence for a free label. The current validator requires each complete fact block verbatim, so quoting it or silently dropping or editing the event would fail the editorial contract. PR #33 separately has a direct-path guard for unconfirmed free claims. It was not merged or activated during this rehearsal.

The existing 07:00 fallback and 08:00 Jarvis schedule remain in place. No fallback was manually invoked, no variable or recurring task was changed, and no LinkedIn publication occurred. This is evidence from the legacy protected editorial rehearsal, not acceptance of the direct handoff.
