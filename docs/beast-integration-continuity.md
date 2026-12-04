# Beast integration continuity contract
Accepted user direction: 2026-12-03. Applies to Beast modules, aggregators, five-node accelerator, provider dropdowns, ChatGPT and Dot wherever authorized interfaces exist.

## Required behavior
- Use one canonical project/file registry, versioned records and immutable content hashes; do not repeatedly request files already present.
- Every authorized transfer request initiates delivery without a separate repeat instruction; persist delivery status and receipt, verify integrity, resume incomplete transfers without duplication.
- Publish project updates and execution results to an authenticated shared workspace/event channel. Consumers maintain independent checkpoints, use stable project and artifact IDs, and reconcile missed events on reconnect.
- Every Beast dropdown uses the same eligible provider registry and the same explicitly selected project context, rather than separate Gemini-only storage or copied prompt state.
- ChatGPT and Dot may read/write shared authorized project records using supported connectors or authenticated bridge APIs; do not assume access to their private conversation state or change their native UI.
- External AI receives only task-relevant, authorized data; no automatic exposure of credentials, private messages, or unrelated files. Enforce access control, zero-cost eligibility, provider quotas and cooldowns. Never turn a transfer request into a paid operation.
- Existing credentials, backups, project artifacts and verified checkpoints must be preserved. Never request repeated setup unless evidence identifies a specific missing permission or configuration.
- Distinguish saved, delivered, acknowledged, and deployed. Do not mark complete until live end-to-end evidence exists.

## Implementation status
Existing browser vault and recipient-scoped inbox: source present; browser polling is foreground-only. Stable inbox receipt IDs and selectable AI file context committed. Shared five-model registry and All AI pool wiring committed. Server-side durable shared project registry, cross-node event delivery, ChatGPT/Dot bridge availability, cross-device reconciliation and production verification remain open. No implication that these are live.
