# Local module boundaries (P2-02)

The composition root in AppServiceProvider binds AccountDirectory to PostgreSQL. Other ports describe future dependencies and have no bindings, routes or commercial effects. The original four diagnostics have been extended by [panel authentication and owner settings](../07-plan/p2-access-review.md). See [OpenAPI](openapi.json) for implemented routes.

## Dependency tree and ownership

| Module | Allowed dependencies via Contracts | Exclusive writes |
| --- | --- | --- |
| Accounts | none | accounts, principals, grants, support sessions, verification |
| Contacts | Accounts | profiles, notebooks, memberships, custom fields |
| Finance | Accounts | wallet ledger, reservations, gift expiry, prices |
| Providers | Accounts | line assignments, provider configuration, OTP dispatch attempts |
| Campaigns | Accounts, Contacts, Finance, Providers | revisions, snapshots, approval, acceptance outbox |
| SmsEngine | none | claims, attempts, provider receipts, result outbox |

Within app/Modules, references to another module must go through its Contracts namespace on an allowed edge. HTTP and console adapters resolve public ports. Composition bindings are centralized. Never bypass ownership via SQL, dynamic container keys or shared models. The AST test checks static module references and known table names in literal strings. Register new tables in the test when adding migrations. Dynamic queries and lookups need separate review. A positive account existence check alone never authorizes an operation.

Existing accounts and infrastructure readiness migrations stay in database/migrations. Add uniquely timestamped migrations under app/Modules/<Owner>/Migrations, automatically registered by the service provider. Expand before switching readers, backfill in bounded idempotent batches, then contract only after rollback compatibility expires. Scope unique keys and foreign references by account where applicable.

## Transaction boundaries

Use restricted PostgreSQL outbox and inbox tables for durable JSON exchange. Redis wakeups carry IDs only. Transport implementation and grants belong to P2-04. No engine access to business tables.

1. In one transaction recheck the acting principal and account, lock the revision, check ownership and grants, reserve through Finance, persist the immutable acceptance and enqueue once. Return success only after commit. Roll back together on failure.
2. Claim with a lease and monotonic fence. Persist an attempt before any external call, outside the acceptance transaction. Only the unexpired owner may atomically complete and enqueue a result. UNKNOWN requires reconciliation and forbids automatic resend.
3. Deduplicate the event ID and occurrence effect key within account scope. Validate correlation, account, attempt and fence against durable state. Commit inbox, projection and any authorized effects together before acknowledgement. Acceptance by a provider does not imply delivery.

The first internal [result event](../04-sms-engine/result-v1.schema.json) uses account_id as the sole tenant identifier under ADR-0004. Reject ambiguous legacy mappings. Unsupported versions or fields require quarantine. Preserve old consumers during version transitions. No live command is enabled.

## Reproduction

Run `bash infra/panel.sh test test` for PHP tests. Run `python -B tools/check_contracts.py --oas-schema .zeenet/local/oas31.json` with Python jsonschema and a local copy of the [OpenAPI 3.1 schema](https://spec.openapis.org/oas/3.1/schema/2022-10-07). The independent Python consumer accepts a synthetic fixture, rejects malformed variants and checks schema references offline.
