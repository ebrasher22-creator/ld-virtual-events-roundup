# Engineering rules — approved P1–P8 production policy
Preserve historical raw intake, evidence, provenance, approvals and review decisions. Use Python 3.11+ standard library; no paid AI calls or new services. Develop on feature branches; run the full unittest suite, validator and isolated smoke before integration. Production is main. Owner authorized promotion and automated data persistence after successful tests. Never merge diagnostic/synthetic PRs or publish to LinkedIn.

Qualification is deterministic and automatic; there is no separate per-event human approval. Current live primary-source checks must establish required facts; discovery evidence alone cannot confirm an inaccessible page. Exclude unresolved material conflicts and incomplete checks, and report them. Preserve the explicit CCL deferral in config/qualification.yml. Never infer free admission.

Intake workflows execute trusted main code only; PR content is read as data. Only owner-authorized same-repository intake PRs with matching source identity and append-only paths are processed. Never execute submission code or interpolate submission text into shell commands. Keep token permissions narrow and do not expose credentials.

Follow the [production operations guide](docs/production-operations.md) and these current contracts. All times are America/Chicago.

- Tuesday at 07:00, ChatGPT runs [discovery](agents/chatgpt-discovery.md). Antigravity runs [independent Tuesday discovery](agents/antigravity-discovery.md) subject to its local scheduler and runtime. Protected GitHub intake validates, consolidates and persists canonical records.
- Wednesday at 06:30, ChatGPT follows the [direct article authoring and recovery brief](agents/direct-wednesday-editorial.md) and writes a validated dated handoff. At 08:00, Jarvis follows the [direct delivery brief](agents/direct-wednesday-jarvis.md) to retrieve and deliver copy-ready article content without editing.
- The supervised [Moda banner workflow](docs/moda-banner.md) reads the same verified editorial package independently of Jarvis delivery.
- Only Eddie’s final LinkedIn review and manual publication are recurring human checkpoints.

Older caption-era guides are historical and cannot override these contracts. Do not use the retired `weeks/current-handoff.json` pointer for readiness or invoke the retired Wednesday 07:00 GitHub editorial schedule. The deterministic caption generator remains available solely for explicitly authorized legacy recovery. Never claim an unobserved schedule, delivery, workflow result or primary-source check succeeded.
