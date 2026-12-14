# ChatGPT editorial operations

> **Historical procedure, not the current production runbook.** This document records the former caption-based Cloud and GitHub Actions workflow. Follow the [production operations guide](production-operations.md) and the [direct Wednesday article brief](../agents/direct-wednesday-editorial.md) for current authoring and recovery.

GitHub owns the canonical records, live primary-page checks, qualification, review validation and protected persistence. Cloud writes both versions using the existing five-field submission JSON. Jarvis validates the resulting GitHub package at 08:00 America/Chicago. Eddie reviews and posts manually.

## Production setup

Use the existing private published `ld-virtual-events-roundup` Cloud environment and existing GitHub connection. The former Work editorial automation was observed paused with no attached environment. The live discovery and Jarvis automations were observed on the private Cloud environment. Leave discovery and Jarvis schedules intact.

1. After branch review and owner approval, merge the implementation. Keep the existing deterministic schedule while testing. In the approved environment, run [the complete prompt](../agents/chatgpt-editorial-cloud.md) as a supervised Wednesday execution at or after 06:00 Chicago, with enough time before the existing 07:00 fallback. Verify Actions dispatch, protected both-stage persistence, and the existing Jarvis receipt. Record run IDs, exact main commit, authorship and elapsed times.
2. After owner approval of recurring activation, reuse the paused task only if the task UI can attach and verify the private published environment. Otherwise keep it paused and create one Cloud editorial task in the verified environment using the complete prompt. Select Wednesday 06:30 America/Chicago as the initial target **only if measured rehearsals show enough margin before 08:00**. Verify saved environment, model, weekday, timezone, state and next occurrence.
3. At primary cutover set repository Actions variable `CHATGPT_EDITORIAL_PRIMARY=true`. The existing 07:00 GitHub schedule becomes a readiness check. It can report a pending package while Cloud is still working. With the variable unset, 07:00 continues the existing deterministic behavior. Leave the manual fallback dispatch available throughout.

Tuesday checks can precede Wednesday within the source policy’s 36-hour window, but Tuesday intake can change and its output lacks the same-day editorial marker. This implementation runs live checks on demand when Cloud starts, via explicit GitHub dispatch. That removes dependency on the 07:00 cron for input. Both protected persistence stages, source checks, agent writing, and queue time must fit the 90-minute budget. If measured runs cannot fit, seek owner approval for 06:00 or a separate Tuesday evening drafting rehearsal with Wednesday requalification and checksum review. A Tuesday draft does not qualify as Wednesday’s package. Scheduling and notification are best effort.

## Dispatch and monitor

```sh
gh api -X POST repos/ebrasher22-creator/ld-virtual-events-roundup/actions/workflows/weekly-publishing.yml/dispatches \
  -f ref=main -F return_run_details=true -f 'inputs[mode]=input'
gh api -X POST repos/ebrasher22-creator/ld-virtual-events-roundup/actions/workflows/weekly-publishing.yml/dispatches \
  -f ref=main -F return_run_details=true -f 'inputs[mode]=process' -f 'inputs[submission_pr]=123'
```

Use the returned run ID with `gh run watch <id> --exit-status`. If GitHub returns no ID, correlate a new workflow run by dispatch time, actor, branch and diagnostics before proceeding. If ambiguous, report the blocker. Cloud needs existing GitHub push, PR creation, Actions dispatch and workflow-read capabilities. Output and packet retrieval use ordinary repository reads, so signed artifact-download access is unnecessary for production.

The input dispatch checks the primary sources and writes a separate qualified snapshot on main through a validated data-only PR. It does not update the current Jarvis pointer. The snapshot binds source commit, canonical and registration-check hashes, authoritative event blocks and underlying evidence to the exact preparation date. It expires after two hours or whenever canonical data changes. The processing dispatch accepts one owner-authored, same-repository draft PR with an added JSON and reads only the immutable head blob. It recomputes the qualified input, checks the captions, archives the exact proposal and its provenance, and uses the existing protected persistence path. Never merge the source draft PR. Keep the source branch for audit. Close the source PR after confirming the trusted persistence if housekeeping requires it.

## Recovery and final review

If input expired or canonical data changed, dispatch fresh input and revise both captions against the current blocks. Retry processing against the same draft if the packet is still valid. All production writers serialize through the existing concurrency group. An already-valid current package wins and is never overwritten by a retry. If the writer is unavailable or final validation fails, Eddie can explicitly dispatch `mode=fallback` on the same Wednesday beginning at 07:00. It is identified as `deterministic_fallback` in the report and handoff.

Jarvis fetches one immutable current main commit, runs `python scripts/jarvis_handoff.py`, and provides both drafts, period, count, author, readiness and warnings with pinned links. If validation fails, report the blocker and leave earlier packages in history. After 08:00, a new validated package is a late recovery. Report that in the run result and use the existing supported manual Jarvis run or direct owner review for receipt. No recurring task, GitHub rule, or production variable should be changed without owner approval.
