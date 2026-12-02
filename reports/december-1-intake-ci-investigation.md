# December 1 intake CI investigation

Both runs were associated with intake persistence head `1dc992be29e2551d6e22e8a00c6df651cfde32c3` on `automation/intake-46772861837-1`. All times below are UTC.

| Evidence | Time and result |
| --- | --- |
| [PR #32](https://github.com/ebrasher22-creator/ld-virtual-events-roundup/pull/32) | Opened 23:46:27, merged 23:46:51, closed 23:46:52. Merge SHA `3e38439d9be943eb2fed1883e0135ec72753cd21`. |
| [Explicit validation dispatch](https://github.com/ebrasher22-creator/ld-virtual-events-roundup/actions/runs/46772914952) | Created 23:46:29. Job `143090830967` started 23:46:33 and succeeded. Run completed 23:46:46. The required `validate` status was recorded on the exact head at 23:46:47 and links to this run. |
| [PR event run](https://github.com/ebrasher22-creator/ld-virtual-events-roundup/actions/runs/46772919366) | Created 23:46:31 and marked failed 23:46:53. Run jobs and attempt jobs both returned zero. Check suite `126499644979` returned zero check runs. Log download reported no log. Run metadata has no associated PR payload and no reusable workflow. The original event payload was unavailable. |

The failed run has no exposed job-level execution evidence. The same workflow validated the exact commit via dispatch and the required status permitted the regular protected merge. A GitHub-side failure before job creation, possibly related to resolving the PR event as the PR merged and closed, is the leading explanation. Timing alone cannot establish a lifecycle race. The failure conclusion was `failure`, not `cancelled`, and the validation workflow has no concurrency cancellation. The required check succeeded and branch protection permitted the merge. The records do not establish the platform's internal reason or a Python validation defect.

No change is justified from this one event. The observed PR-event failure did not block this intake. A future failure of the exact-commit dispatched validation or required status would still block persistence. If jobless PR-event failures recur and begin delaying legitimate merges, collect the run, check suite, attempt and PR timing records for GitHub support. Preserve the required check and retain genuine failure reporting.
