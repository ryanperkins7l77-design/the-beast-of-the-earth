# 5× Accelerator — verified recovery checkpoint

Verified on December 3, 2026.

- Exact code: 82d44479fc41736852c6855552c0670f980bcf3a
- Recovery branch: checkpoint/5x-live-verified-2026-12-03 (verified identical to commit)
- Vercel preview: dpl_F56eJTuephvWbCf3r8HxCWgHshuv
- URL: https://the-beast-of-the-earth-pweynd91m-ryanperkins7l77-8810.vercel.app/
- CI: https://github.com/ryanperkins7l77-design/the-beast-of-the-earth/actions/runs/47199345367 (success)
- Live acceptance diagnostic: successful free inference (baidu/ernie-5.5-flash-preview:free), 12 eligible catalog models, five-slot admission gate passed.
- Chat page, PWA manifest and messaging relay connectivity checks returned HTTP 200. Full messaging round trip and browser POST were not tested by these checks.
- Prior synthetic benchmarks: 4.96x independent execution; 9.80x catalog retrieval; 10 requests coalesced to one. Not real-world end-to-end performance claims.

## Preserve and recover
Do not move the recovery branch or overwrite the verified deployment. Make future changes on a separate working branch. Run the existing regression suite, live inference check, five-slot gate check, messaging and PWA checks before release. If a regression occurs, compare against the exact checkpoint and restore reviewed components or redeploy its source in the appropriate environment. No automatic production promotion is authorized by this record.

Keep zero-price provider ceilings and data_collection=deny. The fast route permits provider-native failover within the free router. Do not bypass provider cooldowns, expand billing, expose credentials, or remove authentication. Gemini billing tier remains unverified; no live Gemini inference is established. The verified deployment is a protected preview, not a production promotion. The database gate is external state and must be checked during recovery; the Git checkpoint does not back up database contents or secrets. Provider availability can change; this checkpoint is not a guarantee of future uptime.
