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
