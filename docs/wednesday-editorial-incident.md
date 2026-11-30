# November 25 editorial incident and recovery

On November 24, ChatGPT submitted three records. Scheduled intake accepted all three and merged them to main at 11:00 a.m. America/Chicago, leaving 8 RW49 candidates out of 16 canonical candidates. [Submission](https://github.com/ebrasher22-creator/ld-virtual-events-roundup/pull/19) · [Processing and persistence](https://github.com/ebrasher22-creator/ld-virtual-events-roundup/pull/20)

The Wednesday cron targeted 07:00 America/Chicago (13:00 UTC). GitHub recorded run creation at 22:10:30 UTC, job start at 22:10:33 UTC, and script execution at 22:10:37 UTC. The job waited about three seconds after the recorded run was created. The cause of the delay between the intended slot and run creation is unknown. At 16:10 Chicago time the old script was outside its 07:00–10:59 window, so its skip branch returned zero. The workflow uploaded an existing handoff whose actual Chicago generation date was November 18, despite its November 24 `as_of` and correct RW49 target. [Run, job timing and archived ZIP](https://github.com/ebrasher22-creator/ld-virtual-events-roundup/actions/runs/45710929170)

## Operator recovery

1. At 08:00, Jarvis reads one immutable main commit and reports **NOT READY — ACTION REQUIRED** if the current validated packet is missing or stale. The 07:00 and 08:00 schedules are unchanged. The repository validates both captions, the report and the handoff together.
2. If GitHub has missed the deadline, open **Actions → Wednesday LinkedIn preparation → Run workflow**, select **main**, and dispatch. Recovery uses the actual Chicago date, Wednesday at or after 07:00, and runs live checks. Both production writing workflows use the same concurrency group. A valid existing package is reused.
3. Read the summary and `wednesday-editorial-diagnostics`. Only **generated** with successful persistence and final verification uploads `wednesday-linkedin-review`. **already_current** points to the validated package on main and produces no duplicate ZIP. **skipped_outside_window**, **not_ready**, and **failed** are non-green outcomes with diagnostics. A failed persistence PR is retained for diagnosis and must not be manually merged as current after its cycle expires.
4. Once a late package is ready, share the review link with Eddie or use the existing Jarvis task's supported manual run if available. The diagnostics record a missed deadline. A manual briefing after 08:00 is a late delivery. GitHub does not guarantee dispatch timing, and no automatic late notification to Jarvis is assumed. If the deadline is operationally strict, the existing 08:00 Jarvis readiness check plus operator dispatch and confirmed delivery is the smallest supported fallback. A strictly timed publication-preparation trigger would require owner approval and a separately verified scheduler.

GitHub commits publish the source snapshots, captions, report, and authoritative pointer together through the existing validated data-only PR. A failed generation or validation leaves main unchanged. Recovery keeps the previous packet available for audit. Eddie alone approves and publishes on LinkedIn.

## Retrospective review

A past cycle can be inspected in a disposable checkout using `python scripts/prepare_wednesday.py --as-of 2026-11-25` followed by `python scripts/validate_post.py --as-of 2026-11-25`. This sets the editorial reference date and preserves the real clock in `generated_at`. Keep the resulting review copy isolated from main and label it as retrospective. A historical `as_of` cannot satisfy the production freshness gate.
