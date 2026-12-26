# Local module boundaries (P2-02/P2-04/P3)

The composition root in `AppServiceProvider` binds `AccountDirectory` to PostgreSQL and the `SmsEngine` outbox/inbox/lease services to PostgreSQL/Redis. Since P3 it also binds the cross-module contracts `IdentityDirectory` → `DatabaseIdentityDirectory`, `MobileNumber` → `MobileNumbers`, `RecipientSource` → `ContactBook`, `GiftEntitlements` → `DatabaseGiftEntitlements`, `WalletBalance` → `DatabaseWalletBalance`, `WalletLedger` → `DatabaseWalletLedger` and `AdminDirectory` → `DatabaseAdminDirectory` (the deterministic lowest-id admin principal used only for owner fallback when `otp_settings` has no stored owner). Other ports describe future dependencies and have no bindings, routes or commercial effects. The original four diagnostics have been extended by [panel authentication and owner settings](../07-plan/p2-access-review.md), the [P2-04 durable outbox transport](../07-plan/p2-04-outbox-review.md) and the [P3 operation matrix](../07-plan/p3-01-operation-matrix.md). See [OpenAPI](openapi.json) for implemented routes.

## Dependency tree and ownership

| Module | Allowed dependencies via Contracts | Exclusive writes |
| --- | --- | --- |
| Accounts | none | accounts, principals, grants, support sessions, panel audit, verification, OTP challenges/deliveries, admin permissions, identity profiles/documents |
| Contacts | Accounts | notebooks, notebook fields, contacts, memberships, contact imports/rows |
| Finance | Accounts | wallet ledger, gift entitlements, reservations, gift expiry, prices |
| Providers | Accounts | line assignments, provider configuration, OTP settings/dispatch attempts |
| Campaigns | Accounts, Contacts, Finance, Providers | recipient snapshots and snapshot items, revisions, approval, acceptance outbox |
| SmsEngine | none | restricted tables `outbox_messages`, `outbox_inbox`, `outbox_leases`; queues, claims, fences, attempts, provider receipts, result outbox |

Within `app/Modules`, references to another module must go through its Contracts namespace on an allowed edge. HTTP and console adapters resolve public ports. Composition bindings are centralized. Never bypass ownership via SQL, dynamic container keys or shared models. The AST test checks static module references and known table names in literal strings. Register new tables in the test when adding migrations (`outbox_messages`, `outbox_inbox`, `outbox_leases` are registered as SmsEngine-owned; P3 tables are registered under Accounts, Contacts, Finance, Campaigns and Providers). Admin permission keys (`AdminPermissions::KNOWN`) and front-end route-only literals are the only allowed non-table string exceptions. Dynamic queries and lookups need separate review. A positive account existence check alone never authorizes an operation.

P3 keeps the policy boundaries explicit: Accounts owns all identity state (national ID and birth certificate encrypted, national ID HMAC unique even for disabled accounts, raw bank card never returned); Contacts owns shared customer profiles and per-notebook memberships; Campaigns owns frozen recipient snapshots and reads contacts only through `RecipientSource`; Finance owns gifts and the wallet and reads account status only through `AccountDirectory`, serializing balance changes on the account row. No module stores OTP, password, national ID, bank card or document bytes in audit rows or logs.

Existing accounts and infrastructure readiness migrations stay in `database/migrations`. Add uniquely timestamped migrations under `app/Modules/<Owner>/Migrations`, automatically registered by the service provider. Expand before switching readers, backfill in bounded idempotent batches, then contract only after rollback compatibility expires. Scope unique keys and foreign references by account where applicable.

## Transaction boundaries

Use restricted PostgreSQL outbox and inbox tables for durable JSON exchange. Redis wakeups carry IDs only (`outbox:wakeup` event UUID list); PostgreSQL is authoritative on Redis outage. Engine access to business tables remains forbidden. The concrete P2-04 implementation is documented in [P2-04 outbox review](../07-plan/p2-04-outbox-review.md).

1. In one transaction recheck the acting principal and account, lock the revision, check ownership and grants, reserve through Finance, persist the immutable acceptance and enqueue once. Return success only after commit. Roll back together on failure. `Outbox::enqueue` uses `jsonb` payloads with unique `(account_id, unique_key)`; no raw PHP serialization is stored.
2. Claim with a lease and monotonic fence (`Outbox::claim` under `pg_advisory_xact_lock` capacity + `FOR UPDATE SKIP LOCKED`). Persist an attempt before any external call, outside the acceptance transaction. Only the unexpired owner may atomically complete (`ack`) and release; `fail` retries with bounded backoff or terminates with sanitized error. `UNKNOWN` is terminal `reconciling` and forbids automatic resend. `OutboxSchedule` recovers expired leases under a single fenced scheduler lease; workers and scheduler are separate `outbox`-profile Compose services.
3. Deduplicate the event ID and occurrence effect key within account scope. Validate schema, account, event ID, topic and fence against the durable outbox row before any duplicate return; validate correlation/occurrence/attempt against durable engine state where those records exist. Commit inbox, projection and any authorized effects together before acknowledgement (`Inbox::apply`). Acceptance by a provider does not imply delivery.
4. A mismatched `(account_id, unique_key)` payload is rejected rather than treated as a duplicate. Unsupported versions/fields/mismatched state move the message to terminal `quarantined` (error `INVALID_RESULT`), never retried or auto-resent. Lease/fence/retry/backoff/reap decisions use PostgreSQL `clock_timestamp()` through `DatabaseClock`; adapters use `SmsEngine\Contracts` ports bound in `AppServiceProvider`.

The first internal [result event](../04-sms-engine/result-v1.schema.json) uses `account_id` as the sole tenant identifier under ADR-0004. Reject ambiguous legacy mappings. Preserve old consumers during version transitions. No live command is enabled.

`GET /api/v1/admin/queue` exposes admin-only pressure counts without payloads or private data. Horizon is **not installed** (`composer.lock` does not install `laravel/horizon`; its only occurrence is the `laravel/framework` conflict constraint, no `ext-pcntl` in the pinned PHP runtime, no `config/horizon.php`); the native PostgreSQL outbox is the recorded P2-04 route with a documented Horizon prerequisite gap and rollback path.

## Reproduction

Run `bash infra/panel.sh test start` then `python -B .zeenet/local/opencode/check.py backend` (or `bash infra/panel.sh test test` for PHPUnit only). Run `python -B tools/check_contracts.py --oas-schema .zeenet/local/oas31.json` with Python jsonschema and a local copy of the [OpenAPI 3.1 schema](https://spec.openapis.org/oas/3.1/schema/2022-10-07). The independent Python consumer accepts a synthetic fixture, rejects malformed variants and checks schema references offline.
