# PayPal authentication checkpoint — 2026-12-04

- Repository secret creation: confirmed by user screenshot; exact name and value not visible.
- IPN activation: previously confirmed by user screenshot.
- Live OAuth workflow: created and executed; commit `c86e2181330f95be86dc55fcb213c33ffbdedf6b`.
- Run: https://github.com/ryanperkins7l77-design/the-beast-of-the-earth/actions/runs/47420166611
- Result: FAILED. Actual log: `Required GitHub secret names are missing.`
- Expected secret names: `PAYPAL_CLIENT_ID` and `PAYPAL_CLIENT_SECRET`. At least one was unavailable under the expected name. Which one is not established.
- No request reached PayPal and no charge was initiated.
- Next action: reconcile existing secret names with workflow and rerun. Do not recreate credentials unnecessarily.
- Automated payment verification and fulfillment remain unverified.

No credential values are stored in this record.


## Latest verified checkpoint — 2026-12-04 14:58:58 CST
- LIVE PAYPAL OAUTH: PASSED. GitHub run 47424019379, job 145359705560, workflow commit b2fab7a612211648dde833b5477e96003467a764.
- Evidence: `PASS: live PayPal OAuth token issued; no charge initiated.`
- Previous failure isolated to unavailable PAYPAL_CLIENT_ID binding; existing PAYPAL_CLIENT_SECRET was available. Public client ID fallback corrected authentication. No secret values recorded here.
- This supersedes earlier authentication failures. Do not repeat credential setup or authentication testing absent a relevant change.
- Payment transaction verification and payment-linked fulfillment remain unverified; OAuth alone does not prove either.
- Evidence: https://github.com/ryanperkins7l77-design/the-beast-of-the-earth/actions/runs/47424019379
