# Production operations

Production branch: main. Historical branches are retained; diagnostic PRs must not merge. Preserve intake/gemini as the immutable legacy Antigravity stream. New source labels and directories are chatgpt and antigravity.

## Local validation and historical evidence

From the repository root on a feature branch, use Python 3.11 or later and run the same checks as the validation workflow:

```sh
python3 -m unittest discover -s tests -v
python3 scripts/validate.py
python3 scripts/smoke.py
python3 scripts/validate_editorial_drafts.py
```

The smoke test processes synthetic fixtures in a temporary directory and writes synthetic evidence under `tests/smoke-output/`. Keep those fixtures and outputs out of production intake. For real discovery submissions, follow the [ChatGPT discovery brief](../agents/chatgpt-discovery.md) or [Antigravity discovery brief](../agents/antigravity-discovery.md).

Historical pilot artifacts and Work drafts under `reports/history/` and the other report directories are evidence of past work. They do not establish current weekly readiness or authorize publication. See the [production-readiness implementation report](../reports/production-readiness-implementation.md) for earlier implementation evidence.

## Current Tuesday/Wednesday Production Checklist

All times are America/Chicago. Verify the observed outcome of each step separately from its saved schedule.

1. **Tuesday discovery.** ChatGPT runs at 07:00 using its [discovery brief](../agents/chatgpt-discovery.md). Antigravity runs independently under its [discovery brief](../agents/antigravity-discovery.md) and [local scheduler requirements](antigravity-task-setup.md). Each agent submits structured findings with `scripts/submit_intake.py`. Confirm actual matching submissions and record their PRs. If an agent finds zero events, report that factual result. The intake validator rejects empty arrays, so a zero-result report cannot satisfy the accepted-submission preflight. Never fabricate a record to pass it.
2. **Tuesday intake.** GitHub runs intake every 15 minutes, subject to trigger delays. Check processing reports and canonical provenance on protected main for both agents’ accepted, persisted submissions. Check for pending intake issues. A schedule or closed PR alone does not establish persistence.
3. **Wednesday article at 06:30.** Follow the [direct article authoring brief](../agents/direct-wednesday-editorial.md). Verify the approved Cloud environment, repository mount, origin, Python and GitHub access, then fetch and check current protected main. Run direct editorial preparation, which checks accepted intake for both agents and rechecks authoritative event evidence. Assemble the complete LinkedIn article with all qualified events under the 125,000-character technical ceiling, then validate and publish it through the dated `editorial-handoff/YYYY-MM-DD` ref. Use the direct brief’s reporting and retry procedure for blockers. The 3,000-character feed-caption limit belongs to the retired workflow.
4. **Wednesday Jarvis delivery at 08:00.** Follow the [direct Jarvis brief](../agents/direct-wednesday-jarvis.md). Verify the current dated handoff using the direct reader with `--article-copy-dir`. Deliver complete article content and the HTML/TXT outputs when supported. Keep package validation details separate from publication text. Report missing, stale or invalid handoffs precisely without substituting a prior package. The December 9 scheduled handoff demonstrated captions. Full unattended copy-ready article delivery still awaits evidence.
5. **Manual publication.** Eddie reviews and approves the article and publishes it manually on LinkedIn.
6. **Independent Moda banner.** Use the [Moda guide](moda-banner.md) to read the verified article package and derive banner metadata regardless of Jarvis delivery status. Use the supervised process while native scheduled access and real PNG/manifest storage and readback remain unverified.

The Wednesday 07:00 GitHub editorial schedule was retired in PR #37. Use the dated handoff for readiness. The old `weeks/current-handoff.json` pointer and retained manual caption dispatch belong to the former workflow.

## Automated intake

Process discovery intake runs on main every 15 minutes and on workflow_dispatch. It reads only owner-authored same-repository intake/chatgpt-* or intake/antigravity-* PRs targeting main, permits added matching intake JSON paths only, validates before ingestion, quarantines invalid bytes with SHA-256/error reports, preserves raw bytes/provenance, consolidates duplicates and assigns future weeks. It never checks out or executes PR code. Production rejects reserved/synthetic sources. Successful persistence precedes PR notification/closure; original PR branches are retained. Historical review decisions are not used as qualification gates or rewritten by normal processing.

## Legacy Wednesday generation and manual recovery

**Retired production path.** Retained for historical reference and separately authorized caption recovery. For current recovery, follow the [direct article authoring brief](../agents/direct-wednesday-editorial.md).

Before the cutover, GitHub scheduled Wednesday LinkedIn preparation at 07:00 America/Chicago. The retained caption workflow supports supervised `workflow_dispatch`. A fully validated same-date package prevents duplicate generation. A run that starts at or after 07:00 on Wednesday can prepare the same cycle, and the workflow records whether preparation missed 08:00. Both writing workflows share a concurrency group. It checks current primary pages, excludes unresolved/canceled/conflicting/deferred records, selects up to 12 qualified events chronologically, preserves remaining canonical records, shortens descriptions without removing them and respects 3000 characters (2800 working target). Pricing is never inferred. Zero eligible events produces an explicit not-ready report, never fictional filler. A validated package is committed atomically through a protected PR and verified against main before the review ZIP is uploaded. A separate diagnostics artifact records the outcome on every run. See [the incident and recovery procedure](wednesday-editorial-incident.md).

The [Cloud editorial operations guide](chatgpt-editorial-operations.md) records the earlier rollout and describes the labeled manual fallback. Eddie’s final review and manual publication remain mandatory.

## Source checks

Qualification is deliberately conservative: current official organizer event pages, event-specific structured metadata and credible organizer-linked registration routes can collectively establish title, full date and year, exact local time, timezone, organizer, virtual format and a registration destination. Missing essential facts exclude the event. An inaccessible registration form alone need not disqualify an otherwise verified event. Material schedule conflicts remain blocking, and uncertain pricing is advisory. The checker does not bypass CAPTCHA or authentication or infer cancellation from an HTTP failure. It rejects nonpublic HTTP destinations and redirects. Checks expire after 36 hours, reject future timestamps, bind to exact schema facts and retain page hashes, matched-fact results and bounded pricing observations for audit. No failed request is represented as a successful check.

## Permissions and recovery

Trusted automation needs contents:write; both persistence workflows additionally need pull-requests:write to create/merge their validated data-only PRs, actions:write to dispatch validation, and statuses:write to record successful exact-commit evidence in the protected PR check rollup. Intake processing also reports/closes the source submissions. The repository Actions PR-creation setting must allow those PRs; no automated reviews are submitted. Validation PR jobs remain read-only. main rules require a PR and validate checks and block force pushes/deletion. GitHub rejected an Actions bypass, so trusted generated data is persisted through data-only PRs with explicitly dispatched validation; no bypass is used. Restrict workflow edits to reviewed feature branches. Raw intake, quarantined bytes and processing reports support replay/recovery; do not erase history. Owner approvals/reviews are retained as historical records.

## Qualification and recovery

**VERIFIED** means current primary-source pages establish the event's identity, organizer, dated start time and timezone, virtual availability, and a credible registration destination. The existing relevance and freshness checks apply. An official, event-specific page can provide the exact registration link even when the form returns 403, 429, a timeout, or unreadable content. The report records the form outcome as an advisory and does not attest that registration works.

**NEEDS REVIEW** means required evidence or a credible registration destination is still missing. The checker makes up to three additional requests by default, with a hard cap of five, to organizer-controlled event listings, calendars or source links. It combines consistent facts only on pages attributable to the same event. A 404 or 410 requires a working, event-specific alternative linked by an official source. Otherwise the original destination stays unresolved. Unresolved candidates are reported and excluded from that cycle automatically.

**REJECTED** means an established disqualifier such as cancellation, a material verified schedule contradiction, a past date, nonvirtual format or irrelevance. Canonical conflicts that the checks cannot reconcile remain blocking. HTTP failures alone never establish cancellation. Every fetch retains the public-destination and redirect checks.

Input and editorial reports distinguish discovered, initially verified, needing review, recovered, rejected, still unresolved, editorially eligible and selected. They include reason codes, the source used for each verified essential fact, and registration-access advisories. The historical caption path could omit verified events for capacity. The current article path includes all eligible events and fails explicitly if assembly exceeds its technical ceiling. An unconfirmed price stays advisory and the original source record remains intact. The validated handoff preserves the exact published registration destination.

When organizer event information and registration use different URLs, the checker examines the organizer page first. It can read an explicit full date, an event-specific Schema.org timestamp, a labeled HTML start time, or a named entry in the organizer's embedded calendar. Common named timezones and clock ranges are compared as actual instants using the event date. A yearless display needs separate dated official evidence. When the display and structured timestamp contradict each other, the candidate remains unresolved. Event listings with neighboring articles are scoped to the named event or its top-level event heading.

Qualification configuration can nominate official pages for bounded live review when a stored source moves or lacks details. A nomination is evidence to check, not an override. The checker must still verify event identity, essential schedule facts, and a credible registration route. Canonical and discovery records remain unchanged. The [RW50 verification audit](../reports/rw50-event-verification-audit.md) records the observed recoveries and remaining source conflicts.

## Trusted organizers and article handoff

Discovery starts with the official calendars named in `config/qualification.yml` and continues across other relevant sources. The registry supplies official publisher identity only on a matching event page. Eligibility still requires current event identity, schedule and timezone, virtual availability, relevance and a credible registration destination. An organizer's link can establish the route when the form blocks automated access. A missing or contradictory schedule remains blocking. Preserve original intake and provenance.

The direct Wednesday CLI prepares input format 4 and assembles handoff format 2. It includes every eligible event and reports exclusions separately. Its reader checks source lineage, cycle, package and input fingerprints and exact article rendering. Historical direct handoff format 1 and the explicitly invoked caption recovery workflow retain their existing contracts. See the [editorial standard](../agents/production-editorial-standards.md) for authoring and the [Jarvis brief](../agents/direct-wednesday-jarvis.md) for delivery.

PRs #36 and #38 record the verification and editorial work that preceded the article integration. Native task instructions and full-article display require separate runtime verification. Manual LinkedIn publication remains Eddie’s responsibility.
