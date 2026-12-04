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

## Live-provider readiness diagnostic — 2026-12-04 10:01 UTC
- Commit 06e8e1abd90f141aab7e093de59064b108369e25 adds read-only preflight on relevant workflow changes. Run 47311971453 PASSED; no generation attempted. https://github.com/ryanperkins7l77-design/the-beast-of-the-earth/actions/runs/47311971453
- Actual configuration: OpenRouter credential ready, five catalog-eligible models, zero independently configured routes in cohort. Gemini credential present but GEMINI_MODEL, BEAST_GEMINI_ENABLED and GEMINI_FREE_ONLY_VERIFIED variables absent; all nine additional direct providers missing credential/model/free-only configuration (Cloudflare also lacks account ID). This is benchmark configuration, not a new Gemini authentication failure.
- Regression tests for read-only preflight PASSED: https://github.com/ryanperkins7l77-design/the-beast-of-the-earth/actions/runs/47311996935
- Commit ed461beca7ed1528409c5513ba9ff0d21a95bd0a supplies previously verified default Gemini model; preserves explicit enablement and free-only eligibility gates. Latest recheck queued at time of checkpoint: https://github.com/ryanperkins7l77-design/the-beast-of-the-earth/actions/runs/47312086222 . No secret replacement or unsupported billing attestation performed.
- Remaining: authorized independent free-provider configuration, live five-call acceptance, sustained benchmark, reviewed production release. GitHub connector does not expose repository-variable writes or manual workflow dispatch; do not claim those actions were completed.

## Performance and production approval attempt — 2026-12-04 10:04 UTC
- Model-default regression PASSED: https://github.com/ryanperkins7l77-design/the-beast-of-the-earth/actions/runs/47312086234 . Preflight confirmed Gemini model default resolved; BEAST_GEMINI_ENABLED and GEMINI_FREE_ONLY_VERIFIED still missing.
- Authorized bounded actual live concurrency run 47312338623 FAILED: https://github.com/ryanperkins7l77-design/the-beast-of-the-earth/actions/runs/47312338623 . Flint passed; ERNIE and both Gemma models received HTTP 429 upstream_provider_shared_pool; Liquid received HTTP 404. One of five correct live responses. No retry or paid fallback; full benchmark not run. One-time push trigger removed by 7645acd534cc9fe0c98795d466a4b1d7ee9a8218.
- Current production deployment dpl_2CTKMLUjDxrCxPVkwiSr9s2zkuUy on main feb27d1976f76a4d5374ce13dde8ce035c22e181 reported READY; authenticated GET returned HTTP 307 to existing protected preview, not a verified accelerator production runtime. No promotion performed.
- Performance and accelerator production approval withheld. Independent eligible free capacity and actual measured performance are required. Do not repeat rate-limited runs without material change or bypass free-only eligibility safeguards.
