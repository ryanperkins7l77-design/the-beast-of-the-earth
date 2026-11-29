# Beast of the Earth — deployment readiness

Status: not deployed. This repository was empty when checked on 2026-11-29. This document is a coordination artifact, not implementation.

## Required release gates

1. Recover and commit the latest architecture, Worker source, binding contract, migration scripts and tests. Never commit credentials, production data or account-specific secrets to this public repository.
2. Confirm existing Cloudflare Worker identity, custom domain routes, D1 database identity and AI binding names via authorized account access. Do not create replacement production resources or change DNS.
3. Export existing D1 data securely outside GitHub and record current Worker deployment version for rollback. Inspect schema read-only before planning additive migrations; no DROP or destructive reset.
4. Run syntax checks, unit tests, authenticated API tests, D1 migration tests on local synthetic data, and mock AI integration tests. Test missing bindings, unauthorized access, idempotency, quota exhaustion and failure recovery.
5. Build with pinned dependencies and perform Wrangler dry-run with verified configuration. No production deployment until all gates pass and authorized Cloudflare access is established.
6. Verify free-tier limits and configure bounded execution; stop work rather than incur unapproved costs.
7. After authorized deployment, verify existing domain, health endpoint, authenticated dashboard, read-only D1 probe and bounded AI smoke test. Record deployment ID and results; rollback on failure.

## Current blockers
- Worker implementation and tests not yet available in repository at inspection.
- Existing Cloudflare deployment, bindings, database backup and deployment authorization not verified.
- GitHub access alone does not grant Cloudflare deployment access.

No live resources changed by this document.
