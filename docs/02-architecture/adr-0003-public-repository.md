# ADR-0003 — Keep ZeeNet public

Accepted by owner on 2026-12-20. Applies to starqom/ZeeNet across all phases.

The owner cancelled the scheduled visibility change in EXEC-02 and the template addendum. The repository stays public. This decision supersedes the visibility clauses in ADR-0001, ADR-0002 and earlier reports. It closes G-15 without authorizing P4, production access or deployment.

Publish reviewed code, refined documentation and synthetic fixtures under the [publication policy](../00-governance/repository-visibility.md). Keep operational data, environment secrets, customer documents, raw sources, private agreements and confidential commercial terms outside Git. Check staged content before publication and review accessible history, access grants and CI permissions. A public clone may persist indefinitely.

The [writer lease and access policy](../00-governance/repository-access-policy.md), independent review and security tests still apply. P0-05 and P0-09 require their own evidence. Historical reports describe their original review dates.
