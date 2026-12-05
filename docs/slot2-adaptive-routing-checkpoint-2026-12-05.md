# Slot 2 adaptive routing checkpoint — 2026-12-05

Source revision: 5dadb773d8b467b8569fe933c84344d6f960f6fb. Readback blob: 83220d99d493c86ca40329da64069dda5aab15b2.
Fast path selects up to two eligible models by measured routing score, observes latency/success, and permits one fallback only on HTTP 404 or 503. No quota retry, no paid fallback. Existing local benchmark retained (16.520594x); previous live observation 1.735684x is not certification.
Verification: committed source read back successfully; push workflow query returned no runs. Runtime fallback and equivalent-workload live benchmark remain pending. Next: execute consolidated acceptance using authorized zero-price provider credentials and available quota. No production promotion or schedule change.
