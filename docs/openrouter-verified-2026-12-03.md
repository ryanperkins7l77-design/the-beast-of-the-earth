# OpenRouter verification — December 3, 2026
- PASS authentication: https://github.com/ryanperkins7l77-design/the-beast-of-the-earth/actions/runs/47231324184
- PASS main runner: https://github.com/ryanperkins7l77-design/the-beast-of-the-earth/actions/runs/47231728808
- PASS live free inference via durable queue: https://github.com/ryanperkins7l77-design/the-beast-of-the-earth/actions/runs/47231767320 (one live model plus four local health jobs).
- Vercel production build READY for commit ba910704df3ec4a4508d677d90e6da40be0e30bf. Build readiness does not establish hosted inference.
- Full accelerator branch regression gate PASS: https://github.com/ryanperkins7l77-design/the-beast-of-the-earth/actions/runs/47226904927
- Full live five-model speed acceptance FAIL: https://github.com/ryanperkins7l77-design/the-beast-of-the-earth/actions/runs/47226904943. Rerun after credential setup reached inference but failed serial inference. Diagnostics added on fix/inbox-bulk-retrieval at 6a65a54d1325ca4ec56a39fb9c2946f4b0f1f056 without reducing threshold.
- Remaining: diagnose free model failures, prove actual speedup, reconcile diverged branch with main, verify hosted authenticated end-to-end flow and separate cooperative nodes.
- No additional API key setup required unless a fresh credential failure appears.

## Diagnostic result — 5:57 PM CST
- Regression rerun PASS: https://github.com/ryanperkins7l77-design/the-beast-of-the-earth/actions/runs/47232038687
- Live acceptance rerun FAIL: https://github.com/ryanperkins7l77-design/the-beast-of-the-earth/actions/runs/47232038665
- First free model passed. Second returned HTTP 429 (upstream_provider_shared_pool); subsequent models were unavailable after the connection guard applied its cooldown. The speed measurement never ran. Do not rotate credentials or bypass the cooldown; no paid fallback authorized. Full five-model throughput remains unverified.
