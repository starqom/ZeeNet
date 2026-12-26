# SMS Engine Contract

## Purpose and status

This document defines the replaceable boundary between the Laravel business application and the SMS engine. P2 implemented the first local transport (durable PostgreSQL outbox/inbox/scheduler lease with Redis ID-only wakeups) and the [local v1 result schema](result-v1.schema.json) with an independent fixture consumer. Provider adapters, live calls, billing/campaign consumers, and a separate non-PHP engine remain future work. The contract is language-neutral: the initial V5 implementation uses PHP components/workers, but the durable protocol allows a Rust engine to replace the processor later without changing the API, ledger, or UI.

**Primary sources:** `v5-kit/REBUILD_FA.md`, `rc11-final/03_ZeeNet_SMS_Engine_and_Monitoring_Core_FA.md`.

Local P2-04 code exists under `App\Modules\SmsEngine` (`Outbox`, `Inbox`, `SchedulerLease`, `RedisWakeup`, `SmsResultV1`, worker/scheduler commands, migrations 000005–000008) and is covered by `tests/Feature/OutboxQueueTest.php`. Laravel Horizon and `ext-pcntl` are **not installed** (documented prerequisite gap in [P2-04 review](../07-plan/p2-04-outbox-review.md)); `/api/v1/admin/queue` reports `horizon=false`. No live campaign SMS-engine provider adapter is enabled; the P2-03 owner OTP dispatch path under `Providers\QmSms` is separate from future campaign engine provider adapters and attempt records. Under the owner-authorized 2026-12-26 OTP directive, that owner-only OTP path may send real login/registration/recovery codes after the owner saves encrypted provider settings: `pattern` mode uses `sms/pattern-send` with the configured variable (default `verification-code`), and `text` mode uses `sms/send` with an owner template containing `{code}`. Automated tests and CI must use `Http::fake()` and synthetic fixtures; real sends occur only when owner-configured settings exist, and the token is never returned, logged, or documented. Campaign SMS-engine live calls and real sends remain gated by D6, authorization, and evidence.

## Ownership boundary

| Owner | Owns | Does not own |
|---|---|---|
| Laravel business | Users, permissions, tariffs, reservations/debits/refunds, campaign revisions, recipient snapshots, commercial state, acceptance responses after commit, admin configuration and audit | Provider wire calls, provider rate-limit leases, DLR reconciliation internals |
| SMS engine | Provider adapters and capability discovery, per-account/per-line rate limits, leases/fencing, attempt persistence/execution, sending, DLR polling and inbound retrieval, retry/reconciliation, engine health (P2-03 OTP dispatch attempts belong to the separate `Providers` module) | Ledger, customer balance, campaign approval/pricing, final financial settlement |
| PostgreSQL | Authoritative durable store: business state, ledger/reservations, outbox/inbox, unique IDs, attempts/events, audit | — |
| Redis | Cache/rate-limiter support and ID-only wakeup hints (`outbox:wakeup` event UUIDs); Horizon/supervisor is not installed (G-19) | Never sole source of accepted work, financial truth, or engine correctness |

Rules:

- Laravel commits campaign acceptance/reservation/outbox before returning success. The engine never decides price, credit, customer entitlement, or refund eligibility.
- The engine owns provider adapters and provider interaction. Laravel does not call provider APIs directly for sending/polling; provider credentials are never exposed to customers and only accessible to the runtime components that require them under approved secret handling.
- The future Rust engine must be able to consume/produce the durable protocol and provider-adapter contract **without PHP** and **without direct ledger access**. It receives allowed work and emits results/events; Laravel/finance applies commercial effects.
- Laravel Queue/Horizon serialization is an internal PHP detail and must not be the cross-service contract.

## Versioned durable protocol

P2 chose a restricted PostgreSQL outbox/inbox/scheduler-lease schema with explicit `SmsEngine` ownership and strict language-neutral JSON (`sms.result.v1`); Redis carries event IDs only as wakeup hints. The [independent fixture check](../../tools/check_contracts.py) validates the JSON contract without PHP, and `SmsEngine` exposes Contracts ports bound in `AppServiceProvider` for adapters.

### Event envelope and payload

Every durable command/event covers, at minimum:

- `id` — globally unique event/message ID;
- `schema_version` — explicit versioned schema identifier/version;
- `type` — event type (proposed examples: `sms.command.v1`, `sms.result.v1`, `sms.dlr.v1`; final names are not yet an approved commercial API);
- `account_id` — sole account scope under ADR-0004, superseding the legacy tenant_id label;
- `correlation_id` — traceable business correlation;
- `created_at` — UTC timestamp;
- allowlisted minimal payload: recipient/occurrence ID, idempotency key, campaign/revision reference as needed, attempt ID, fencing/lease token where required, provider-neutral command fields, and normalized result fields.

No secrets, credentials, raw KYC data, unrelated contact fields, or excess customer data are allowed in events. Payload validation is strict and versioned. Amounts, if ever needed, are exact integer/decimal strings; timestamps are UTC; phone/message content is included only where necessary for the send task and handled as confidential.

### Claim, lease, renew, complete

1. Work becomes visible only after the Laravel business transaction commits (outbox relay or equivalent).
2. Engine claims work with a **lease** and **monotonic fencing/ownership token**; claims respect group ordering, provider/account/line rate limits, and lane allocation.
3. Leases are short, validated against DB server time, and renewable while the owner is alive. Only the current valid owner/fencing token may append a result or change attempt state.
4. **Attempt before call:** persist a unique attempt ID/state before invoking the provider. The attempt record distinguishes "not yet called" from "call started"; after call start, a timeout/lost response is `UNKNOWN`.
5. A DB lock/transaction is never held open during provider network I/O. Completion/event append is short and idempotent; duplicate completion/events are harmless.
6. Lease expiry is **not** proof a provider call did not happen and is **not** permission to resend. Expired/abandoned work goes to reconciliation/ownership handoff, not blind replay.

### Ordering and idempotency

- Events and results are idempotent by event/attempt/result identity. Repeated webhooks, duplicate DLRs, re-delivered queue messages, and out-of-order events are deduped/ordered on ingest without duplicate side effects.
- Every recipient event has a stable identity; a delivery result points to the same occurrence and attempt history and never creates a new send.
- Provider idempotency keys are used only where the provider contract actually guarantees them. Without such a guarantee, exactly-once external delivery is not assumed; ambiguous outcomes are reconciled/quarantined.

## Queue lanes and scheduling

- **Urgent lane:** OTP, customer API/inquiry, and financial operations have a guaranteed capacity share and must not wait behind scheduled bulk work or a one-minute cron. They still obey permissions, limits, and idempotency.
- **Deadline/scheduled lane:** approved scheduled campaigns and time-sensitive work.
- **Bounded lane:** reports, archives, imports, low-priority exports; bounded so it cannot starve sending or finance.
- Normal campaign work is ordered by approved registration/approval order and recipient snapshot order. Readiness checks only eligibility; do not start the next batch in the same group while an ordering conflict is unresolved. Sequential start must be proven. `SKIP LOCKED` alone does not guarantee order.
- Pause/resume/cancel affect only unsubmitted work. Already claimed/in-flight attempts are not recalled; their outcomes are recorded. Emergency stop halts new sends but does not stop inquiry, DLR, or lawful settlement.
- The send window (normal 08:00-22:00 Tehran, patterns 24h) and any configured preflight/dispatch lead are enforced for the actual provider start/submission; exact lead-time semantics are open (G-11).

## Provider adapters and capabilities

- Every provider requires a **coded, tested adapter**; configuring a URL/JSON template is not an adapter. The initial provider input is QomSMS REST V3, but the legacy Django adapter cannot be copied as proof for V5.
- Adapter interface capabilities (proposal, final contract in P2):
  - capability discovery (single/bulk/pattern/poll/inbound/balance/health) with per-account/line limits;
  - send/batch submission where supported, returning provider references;
  - status/DLR inquiry/poll and inbound message retrieval;
  - normalized delivery status with raw provider code preserved;
  - non-sending health/connectivity/balance check;
  - webhook verification/callback parsing where the provider supports it.
- Per-account limits: batch size, concurrency, request rate, and capacity are configurable only within tested bounds. Retry policy is explicit; **blind retry after an ambiguous result is forbidden**. Provider timeout/retry settings never override attempt/UNKNOWN rules.
- Endpoints use approved HTTPS allowlists and SSRF protection; separate sandbox/live configurations where available. Settings/connection tests are mandatory before activation; a test message costs money and requires explicit admin request and authorization.
- Provider status codes are mapped through the approved catalog/contract. Unknown/unmapped codes are preserved raw and routed to manual review/quarantine. Do not hard-code legacy numeric code defaults (C-13, G-06).
- Provider failure pauses the affected route/account capability. A non-sending probe may check recovery. **No automatic provider/account failover** (including another account at the same provider). Explicit re-route must occur before send and pass duplicate-risk checks.

## Delivery results and DLR/inbound handling

- The engine emits normalized result/DLR/inbound events; Laravel/delivery processing validates them, updates status/publication state under policy, and applies any allowed financial settlement/refund through the ledger.
- Repeated, out-of-order, malformed, late, or contradictory DLRs are recorded/analyzed without regressing valid status or creating duplicate financial effects. Unknown/pending is not treated as definitive failure or automatic refund.
- Internal polling schedule retained from RC11: first check 10 minutes after actual provider acceptance, every 15 minutes for non-final statuses up to 24 hours, every 6 hours from 24-48 hours, then automatic polling stops with manual/admin handling. A final recipient status stops automatic polling for that recipient; late incoming events are still recorded. This is distinct from customer publication windows (15m/5h/24h) and financial settlement timing.
- Inbound message ownership follows the line's assignment period and receive ACL. Ambiguous late messages go to admin review, not an arbitrary customer inbox; duplicates are not re-created.
- A report/DLR never sends an SMS or triggers a second debit. Valid late evidence is processed under the original campaign policy/pricing snapshot.

## Failure and recovery semantics

- Provider failure, auth/credit errors, rate limits, timeouts, connection resets, worker crash, Redis loss, DB recovery, and instance exit must each have defined behavior and tests.
- After DB recovery: stop egress, invalidate prior processor generations/leases, reconcile attempts/outbox/DLR/ledger, and quarantine unknown items before resuming sends.
- Backpressure is explicit and bounded: saturation before financial reservation/debit returns controlled service-unavailable with retry guidance where possible; public rate limits return too-many-requests. Accepted work is never silently dropped.
- Health/readiness reports real dependencies (DB, queue/processor, provider connectivity where relevant) with bounded retry, separate from billing/inquiry paths. Emergency stop and route pause are independent of inquiry/DLR/settlement.

## Future Rust migration contract

Rust is **not** part of the current delivery. When authorized later:

- One active engine per shard/partition; fencing invalidates the prior generation.
- Drain or quarantine `UNKNOWN` and in-flight attempts before cutover; no ownership overlap.
- Shadow mode processes events without real sends; canary requires explicit authorization; rollback to the prior engine must be compatible.
- PHP and Rust must never send for the same message simultaneously.
- Contract tests include a non-PHP fixture consumer proving the durable protocol does not depend on PHP serialization or direct ledger access; P6/P10 fault tests compare state/financial effects across implementations.

## Acceptance and open items

- **Formal D7 Graphify/GF-05** remains required for formal closure/production; the owner's 2026-12-20 local-comparison amendment permitted bounded local implementation (including the local P2-04 engine) without granting D7. **D6** must resolve provider contract/catalog, transport, numeric mapping, and capabilities. Host/VPS evidence is needed for real staging/fault tests.
- Contract test evidence is required for: non-PHP fixture consumption, duplicate/reordered events, lease expiry/fencing, crash before/after call start, no blind retry, no auto failover, lane capacity/ordering, unknown quarantine, and future-engine migration controls (P2/P6/P10; LB-A01..A06).
- Open: provider HTTP/SMPP contract, actual rate/concurrency/timeout/idempotency semantics, inbound method, mapping codes, transport choice, tenant semantics, lane quotas, exact sequence/lead rules, and privacy/retention of raw provider payloads (G-02, G-06, G-08, G-11, G-13).
