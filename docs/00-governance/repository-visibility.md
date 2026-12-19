# Repository Visibility and Publication Guardrail

## V5 privacy status update

| Field | Value |
|---|---|
| Repository | `starqom/ZeeNet` (`main`) |
| Current visibility | **Public** across phases |
| Decision | [ADR-0003](../02-architecture/adr-0003-public-repository.md), owner directive 2026-12-20 |
| Scope | Supersedes the visibility deadlines in EXEC-02 and the template addendum. Archived documents remain unchanged. |

The repository access rules for the five-developer team, MFA/personal credentials, `main` reference, writer lease, and view-only outside-shift rule are in the [repository access policy](repository-access-policy.md); P0-05 remains pending (see the [P0-05 report](../07-plan/p0-05-execution-report.md)).

## Publication matrix

| Material | Public repository | Rule |
|---|---|---|
| Refined English requirements, architecture, governance, and analysis | Allowed | Cite archive-relative sources; no raw copies |
| Source hashes, file classifications, rule summaries | Allowed | No hidden values, credentials, or personal data |
| Synthetic data, synthetic fixtures, mock-only screenshots descriptions | Allowed only when reviewed | Raw screenshots go to ignored `.zeenet/local/ui/`; not committed |
| Lockfiles, reviewed config templates, code without secrets in later phases | Allowed only after required gates | Not part of this P0-01 baseline |
| Raw owner decisions, RC11 raw files, meeting notes, private plans | **Forbidden** | Remain in the read-only archive |
| Exact commercial prices, plan rates, gift values, provider cost, margin or profit data | **Forbidden** | Archive-only unless the owner explicitly approves publication |
| Secrets, API keys, provider credentials, tokens, private keys, `.env` files | **Forbidden** | Never commit in any visibility |
| Real customer, recipient, KYC, payment, receipt, invoice, or bank data | **Forbidden** | Synthetic data only until separately authorized |
| Raw provider contracts, invoices, account balances, live logs | **Forbidden** | Archive or secure operational storage only |
| Database dumps, backups, local Docker volumes, raw exports, temporary files | **Forbidden** | Ignored by `.gitignore`; never force-added |
| Unapproved commercial contract reconstructions and live API credentials | **Forbidden** | D6 remains `release-ready=false`; no production permission |

## Publication checklist

1. Inspect the proposed diff and scan the exact files being published against the matrix above. Block publication on findings.
2. Check accessible history, branches and tags for sensitive material. Record coverage and any inaccessible references.
3. Review collaborators, deploy keys, tokens, CI secrets and runner privileges under the [access policy](repository-access-policy.md).
4. Record redacted evidence for P0-05 and P0-09. If exposure is suspected, pause publication and alert the owner. Revoke exposed credentials promptly. Public copies may survive a history rewrite.

## Required handling of sensitive values

- Exact commercial prices and gift values present in the archive are intentionally **not reproduced** in this repository. Documents use rules, formulas, and symbolic references instead.
- Values that are operational/technical rules (for example a tax ratio, recipient cap, OTP limits, polling intervals, or character boundary) may be stated because they govern behavior and are not commercial rate tables.
- When in doubt, leave the value out, cite the source, and record a gap or conflict instead of publishing it.

## Open follow-up

- V5 plan row `P0-05` is reconciled in the refined plan snapshot to the public repository policy; archived `PLAN.json` is unchanged. The [access policy](repository-access-policy.md), shared writer-lease tooling, local deterministic lease verification, and read-only GitHub capability snapshot are recorded in the [P0-05 report](../07-plan/p0-05-execution-report.md); real second-member viewer evidence, unauthorized-push rejection, and five-developer onboarding/MFA remain pending.
