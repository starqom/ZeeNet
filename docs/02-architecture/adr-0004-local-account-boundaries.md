# ADR-0004 — Local account and support boundaries

Owner decisions recorded 2026-12-20. Applies to P2/P3 contracts. This does not approve commercial launch, payments, provider calls or processing real identity data.

## Account and administrative access

One customer account owns its wallet, contacts and assigned resources. Use account_id as the isolation key. Map legacy tenant_id to the same account only where ownership is proven. Reject ambiguous mappings. Historical line ownership and a current receive grant are both required for inbox access. No organizations, subusers or shared wallets.

The administrator's **Open customer panel** button requires a distinct support grant on the target. Keep the authenticated administrator as actor. Use a short-lived, revocable server-side context with target, reason, start and end, a persistent support banner and explicit exit. Never issue a customer's credentials or session. Require the intersection of current admin grants, target scope and allowed customer operations on each request. Deny sensitive access by default. Record actor, target, action, time and outcome without private payloads. Test direct ID changes, permission revocation, expiry, exit, cache isolation and cross-account tab switching.

## Identity

Allow at most three failed attempts per OTP. Consume or invalidate atomically, rate-limit across reissues and never log codes. Keep mobile verification separate from approval. Require a bank card number in the identity profile in addition to the existing mandatory fields. This does not require an image of the bank card. Mask on read, protect storage, exclude raw numbers from logs and audit trails. Use synthetic data locally. Real retention, deletion and banking verification policy remains open.

## Contacts

One profile per account and canonical Iranian mobile (+989 followed by nine digits). Share core profile fields across notebooks. Store custom definitions per notebook and custom values on membership to avoid copying the core profile. Removing membership never deletes the shared profile. A shared edit must appear in both notebooks without leaking custom values between them.

Accept XLSX, CSV and TXT with content validation, column mapping and preview. Initial limits are 10 MiB and 100,000 data rows, subject to capacity tests. Never evaluate formulas. Preserve leading zeros, reject non-Iranian numbers and report invalid, repeated and conflicting rows. Default to keeping existing values. Offer fill-empty and explicitly confirmed replacement. Provide a sample and a safe downloadable error report. Deduplicate across manual, file and notebook sources before freezing the immutable recipient snapshot.

## Wallet boundary

Credit and wallet balance denote one spendable amount. Preserve grant provenance internally so only unused gift amounts expire seven days after issuance. Never expire ordinary deposits. Record a free-plan entitlement once after identity approval and one entitlement per distinct panel after confirmed purchase. Test retries, concurrent confirmations, disable/restore and expiry boundaries. Funding, consumption ordering and refunds remain for the P5 contract. No financial engine or private commercial values in P3.
