# 5× Accelerator checkpoint — December 4, 2026

## Verified and saved
- Gemini historical live inference and subsequent credential/model regression: see docs/gemini-verification-checkpoint.md. Do not reopen absent new failure evidence.
- Prior free-model live acceptance failed on upstream shared pool HTTP 429: https://github.com/ryanperkins7l77-design/the-beast-of-the-earth/actions/runs/47232038665 . No key rotation or rate-limit bypass.
- Candidate branch fix/accelerator-diagnostics-20261204: cee21312a78419a4a3e97684f7b7400ed2f9fdbc prioritizes independent configured free providers before OpenRouter and adds a bounded five-call concurrency smoke mode. 82251ce8c5aefcaf30eb09b7bdf42257c842aa5b adds regression tests; d3821c60030a6471d8bacdfeb3d951e433d5c5fe enables automatic branch regression checks.
- Vercel confirmed preview READY for cee21312a78419a4a3e97684f7b7400ed2f9fdbc: https://the-beast-of-the-earth-gwu9ur5yg-ryanperkins7l77-8810.vercel.app . Build readiness is not live inference or production verification.

## Remaining release gates
- Run five distinct overlapping live calls on eligible free routes without retry or paid fallback.
- Measure sustained 5× speedup on matched live workloads, retaining both serial and existing five-worker baseline thresholds. Five concurrent calls alone cannot prove 5× speedup over an already concurrent baseline.
- Candidate branch diverges from main. Reconcile reviewed changes without overwriting later Gemini fixes; verify authenticated production end-to-end before release. No production promotion performed in this checkpoint.
- Provider quotas and independent free-route availability remain external constraints. No fabricated throughput or offline acceptance.

## Latest verified regression
- Candidate regression run 47311638416: PASSED. Python syntax, browser JavaScript syntax, isolated regression tests and runner verification all succeeded. https://github.com/ryanperkins7l77-design/the-beast-of-the-earth/actions/runs/47311638416
- Regression gate closed for commit d3821c60030a6471d8bacdfeb3d951e433d5c5fe. Live five-worker concurrence, measured 5× speedup and production release remain unverified.
