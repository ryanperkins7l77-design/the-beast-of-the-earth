# Perkins cooperative engine checkpoint — 2026-12-05

## Saved implementation
- 92d478c5dc04e0c9c3fb2267d04a18eda3ecb323: seven slots, 63 logical Beast instances, 315 logical worker positions, six ChatGPT coordinator designations and one Dot designation. Local concurrency capped at five.
- e0e47f9118d90a7f664eeaaf8dfa05aeafa2af20: topology regression workflow; completed successfully.
- 2a38388b809b957c3a9f8741ab151d67ca030b35: cooperative dispatcher and transactional shared text.
- b66174c516d9aa6dca665f764a356a21fb65d8a1 and d338a3713fab191f7aaf5d5e865d61319abf00d8: cooperative regression tests; completed successfully.
- f0a96a796815a1d7073561db195cfd82b730375b, 62b14fafb837ace13b274af2ea3681dcd096e331, 669fbd912df3e0ad4b8b7d601915ce3a5e8ff908: 13 provider adapters and task-aware routing, gated on configured credentials and zero-cost eligibility.
- e45e705b22fb01d96ceeb892478d1c85b2ff4a33: permission-scoped project text editing and persistent provider performance metrics.
- 4516f8244af2e33f17e962955b69c71b866f77ed and fae423e25a8346c5c326303792d4092e238efac7: project integration tests and expanded CI. Run 47550125596 was in progress at last inspection; no pass claimed.

## Open release gates
- Verify latest CI result and fix any failures.
- Connect actual authorized project files to shared text storage; current implementation uses a local SQLite store, not arbitrary filesystem or cloud synchronization.
- Verify provider credentials, model compatibility, zero-cost eligibility and live concurrency. Do not bypass rate limits or infer API entitlement from consumer subscriptions.
- Add supported Dot execution integration if available; not implemented.
- Improve global scheduling and provider failure recovery; do not automatically replay uncertain calls.
- Implement and test Perkins voice-only biometric enforcement, encrypted enrollment and anti-replay/anti-clone checks. No biometric authentication currently exists. Do not store the spoken keyword in this repository.
- Production integration and release remain pending; main is unchanged by these commits.
- Scheduled slots remain paused per user direction. No claim of 70 deployed AI systems or measured 5× speedup.

Standing intent: all authorized compatible providers and aggregators available automatically, independent scoped edits, shared project context, adaptive routing and zero added cost; retain seven-slot architecture and do not change existing project assignments without authorization.
