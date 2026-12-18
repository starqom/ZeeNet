# Repository Visibility and Publication Guardrail

## V5 privacy status update

| Field | Value |
|---|---|
| Repository | `starqom/ZeeNet` (`main`) |
| Previous V5 working privacy state | `private` |
| Current V5 working privacy state | **`public`** |
| Decision date | 2026-12-18 |
| Decision basis | Explicit owner confirmation recorded for this documentation baseline |
| Guardrail | The repository **must become private before P4** under `EXEC-02` and `09_Template_First_FA.md` |
| Scope of change | V5 working status and refined docs only; archive files remain untouched and archive-only |

This updates the V5 working privacy status from **private** to **public** without relaxing the private-before-P4 requirement. The V5 archive source text that describes a private-first sequence remains a historical planning statement; the newer owner confirmation controls current visibility, subject to the guardrail below.

**Primary sources:** `owner-decisions/DECISIONS.md` (owner decision register), `owner-decisions/EXEC-02.md`, `owner-decisions/docs_addendum/09_Template_First_FA.md`, and `v5-kit/REBUILD_FA.md` (V5 rebuild contract).

The repository access rules for the five-developer team, MFA/personal credentials, `main` reference, writer lease, and view-only outside-shift rule are in the [repository access policy](repository-access-policy.md); P0-05 remains pending (see the [P0-05 report](../07-plan/p0-05-execution-report.md)).

## Why this is consistent, not a cancellation of the guardrail

- `owner-decisions/EXEC-02.md` states that the owner makes the repository private before P4.
- `owner-decisions/docs_addendum/09_Template_First_FA.md` describes the destination repository as public only through the end of P3, separate from the upstream template repository.
- The owner's current confirmation allows a public repository now for **refined, public-safe material only**.
- Therefore the only active publication window is **P0 through P3, refined/synthetic material only**. Before P4 the repository must be private, and it must remain private for later phases unless the owner explicitly decides otherwise.

## Publication matrix

| Material | While public (P0-P3) | Rule |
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

## Private-before-P4 checklist

Before any P4 work or P4-dependent preparation:

1. The owner explicitly confirms the visibility change and records the effective date.
2. GitHub repository visibility is changed to **private** and confirmed by an authorized maintainer.
3. Collaborator access, deploy keys, tokens, CI secrets, and runner permissions are reviewed at least privilege under the [repository access policy](repository-access-policy.md) (temporary writer-only grants, personal MFA/credentials, no shared accounts).
4. The full history and open branches/tags are checked for accidental sensitive material; making a repository private does not retract already cloned or cached public history.
5. A fresh public-safety scan is run on the would-be P4 branch before it is pushed or deployed.
6. The P0-05 access/lease task and P4 gate evidence reflect the private state.

Until that transition is evidenced, the repository remains public and only public-safe material may be merged.

## Required handling of sensitive values

- Exact commercial prices and gift values present in the archive are intentionally **not reproduced** in this repository. Documents use rules, formulas, and symbolic references instead.
- Values that are operational/technical rules (for example a tax ratio, recipient cap, OTP limits, polling intervals, or character boundary) may be stated because they govern behavior and are not commercial rate tables.
- When in doubt, leave the value out, cite the source, and record a gap or conflict instead of publishing it.

## Open follow-up

- V5 plan row `P0-05` is reconciled in the refined plan snapshot to the public-now/private-before-P4 sequence; archived `PLAN.json` is unchanged. The [access policy](repository-access-policy.md), shared writer-lease tooling, local deterministic lease verification, and read-only GitHub capability snapshot are recorded in the [P0-05 report](../07-plan/p0-05-execution-report.md); real second-member viewer evidence, unauthorized-push rejection, and five-developer onboarding/MFA remain pending.
- The private transition itself is not yet executed or evidenced; this document records the guardrail, not completion.
