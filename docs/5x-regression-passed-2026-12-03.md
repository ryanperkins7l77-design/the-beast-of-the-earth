# 5× Accelerator — regression PASSED checkpoint

Verified 2026-12-03 at 17:12 CST (23:12 UTC).
Status: **PASS — 26/26, zero failures; runner self-test passed.**

- Tested commit: `65740adaf67d3e978f69bf3b9016eee02b61305f`
- Branch: `fix/accelerator-chat-route-parity`
- Workflow: [Successful regression run 47225106381](https://github.com/ryanperkins7l77-design/the-beast-of-the-earth/actions/runs/47225106381)
- Job: 144677236259
- Runtime: 1.794 seconds

| Suite | Passed |
|---|---:|
| Accelerator | 7/7 |
| Adaptive data flow | 3/3 |
| Queue | 2/2 |
| Free AI Pool | 4/4 |
| Local chat | 3/3 |
| PWA | 7/7 |

Free AI Pool: test_bound, test_only_free_text, test_parallel_pool and test_reject_paid all passed. Isolated mocked catalog and router state between tests; free-only price and privacy checks retained. Local chat now accepts free_fast and validates prompts. PWA attachment regression permits only the existing deliberate device-unpair confirmation, not attachment popups.

Synthetic independent wait workload: serial 0.402s, parallel 0.081s, 4.96x. This is not a production-wide benchmark.

## Resume rule

Treat this exact tested revision as a completed regression checkpoint, not an open blocker. Do not rerun or re-request the completed test merely to reconstruct status. Revalidate affected tests when relevant code, dependencies, configuration or release environment changes, or new evidence indicates a regression. Preserve this record and link it in future status reports.

## Outstanding release gates

The corrected branch has not been promoted to production. Verify the intended deployment and run the applicable live acceptance checks before release; do not claim full production completion from this regression result. The earlier live accelerator diagnostic passed on a separate protected recovery deployment; direct Gemini billing-tier eligibility and production browser POST were not established by this CI run.
