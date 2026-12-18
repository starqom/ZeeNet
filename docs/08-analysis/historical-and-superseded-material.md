# Historical and Superseded Material

## Purpose

This register draws the boundary between current ZeeNet V5 rules and older material that must not guide implementation or count as evidence. It covers 59 archive sources: the Graphify owner addendum (a current gate authority referenced for its privacy boundary) and 58 RC11-era design, control, reconstructed, manifest, and skill-design files.

**Why this matters:** the archive preserves valuable product rules and provenance, but it also contains a superseded Django/DRF/cPanel/Passenger runtime, reconstructed contracts that were never approved, old evidence/checkmarks, and skill designs. Treating those as active would violate V5 gates and could recreate unsafe assumptions. Raw sources remain archive-only and are not copied into this repository.

**Primary source for this disposition:** `owner-decisions/docs_addendum/Graphify_FA.md` (gate/privacy boundary) and the RC11 sources listed in the provenance table below. Authority rules are in [authority and change control](../00-governance/authority-and-change-control.md); conflicts are in the [conflicts register](../00-governance/conflicts-register.md).

## V5 reset and non-evidence rule

- **New generation:** `laravel-docker-vps-01` starts with 118 pending rows and 0 accepted. All RC11 receipts, checkmarks, scores, verification JSON, operation approvals, and test counts are historical only and do not transfer.
- **No active runtime from RC11:** Django/DRF/FastAPI, cPanel, Passenger, FTPS, old cron runners, old host profiles, and old deployment scripts are not part of V5. No connection to any old host is authorized.
- **D6 not satisfied by reconstruction:** the reconstructed 159-operation OpenAPI/catalog, registries, operation index, ERD, and ADRs are not the original contract and are not approved (`release-ready=false`). D6 remains open (G-02).
- **D7 not satisfied by old graphs:** historical link/dependency/context maps and `dependency_graph.json` are not Graphify evidence; Graphify must be installed/run with real GF-01..GF-05 evidence (G-03).
- **Skills and agents not installed:** 17 RC11 skill designs, the skill registry, and old agent guides are historical reference. No agent definitions were installed, and framework-specific skills (Django) are obsolete. V5 roles are re-defined from scratch (G-14).

## Superseded rules and models (must not be revived)

| Topic | Historical/superseded position | Governing V5 position | Conflict |
|---|---|---|---|
| Runtime/deployment | Python/Django/DRF on cPanel/Passenger; Django adapter assumptions; old host operations | Laravel 13.x/PHP >= 8.3, PHP-FPM+Nginx first, PostgreSQL, Redis, Docker Compose on VPS, modular monolith; language-neutral SMS engine | C-01 |
| Repository visibility | Private-first sequence in V5 plan/source text | Public now for refined public-safe material only; **must become private before P4** | C-02 |
| Organizations/roles | Organizations, subusers, shared organization wallet, roles, Secure Act-As | Customer and admin only; independent revocable admin permissions; no collaborator/branch/Act-As; `tenant_id` scope to be defined | C-03 |
| Duplicate recipients | Intentional duplicate occurrences counted separately | Canonical numbers; duplicate recipient in one campaign counted once; deliberate resend needs a new campaign unless owner changes | C-04 |
| Contact profile | Independent entry per notebook; groups mentioned in one plan row | Shared profile across notebooks within the account; no groups unless restored | C-05 |
| Gifts/offers | Single KYC offer once per identity; expiry/tariff sizing | Panel-purchase gift once per same panel; free-plan gift after identity approval; editable values excluded from public docs | C-06 |
| Refund destination | All refunds to cash, including expired gifts | Return to same original source (cash or gift) | C-07 |
| Reservation/debit | Nothing reserved or debited before admin approval | Reserve at registration; release on rejection/cancellable cancel; settle per recipient; atomic approval repricing/debit/outbox | C-08 |
| Charge tax | Tax added on top of requested credit | Panel purchase one-time/tax-free; wallet charge net = `floor(payment * 10 / 11)` rial, difference recorded as tax; legal/accounting open | C-09 |
| Send window | Normal SMS 08:00-21:40 Tehran | Normal SMS 08:00-22:00 Tehran with before/after shifts and warning before registration; patterns 24h; confirm 22:00 edge | C-10 |
| KYC fields/gate | Four registration fields; birth date not initially mandatory; ID card **or** birth certificate | Mandatory name, family, mobile, national ID, birth-certificate number, address, birth date; license/undertaking optional; both documents + admin approval gate finance/sending | C-11 |
| Negative balance | Internal mother account may go negative for OTP fallback | Negative balance forbidden; no internal exception confirmed (default: no) | C-12 |
| Delivery codes | Numeric code defaults (1/4/16 no-refund, one-off exceptions) | Owner categories: delivered-to-handset, delivered-to-operator, not-delivered-to-handset billable; other definitive outcomes refundable; pending/unknown unsettled; numeric mapping unresolved | C-13 |
| Commercial defaults | Varying assumptions on auto-approval/upgrades | Provisional: ordinary auto campaigns always to admin queue; pre-approved patterns may schedule directly; upgrade charges full destination plan price | C-14 |
| Commercial values in public repo | RC11 examples and owner plan/gift values embedded in raw sources | Exact prices, gift values, provider rates/costs/margins, illustrative UI test amounts, secrets, and raw data stay archive-only | C-15 |
| Dark mode | Preserve/test light and dark themes | Upstream theme mechanism preserved; light UI agreed direction; do not claim dark-mode acceptance without owner ruling | C-16 |

Additional historical elements with no active authority:

- RC11 runtime module names, Django-specific engineering rules, and old cPanel/Passenger capacity statements (the early Passenger section survives only for generic resource-math/testing constraints stated in [capacity and performance](../06-operations/capacity-and-performance.md)).
- Old release/checklists, old 159-operation status tables, 110 historical ADRs, and reconstructed acceptance scenarios.
- Old UI template/reference drafts in `UI_Design_RC11.json` and `Version_Design_RC11.json`; the active UI authority is the owner template addendum and current UI standards.
- Old alpha/beta roadmap labels, RC5-era recovered manifest, and old reconciliation counts; none define V5 phase status.
- Raw commercial/rate examples inside RC11 `01`, `02`, `03`, `05`, `07` and the decoded/illustrative amounts; they are not reproduced in public docs.
- Raw provider numeric status tables/defaults; V5 must use an approved provider catalog/contract.

## Provenance table (59 sources)

All rows are archive-only. `Classification` matches [`source-register.json`](../00-governance/source-register.json).

| ID | Archive path | Classification | Historical/current treatment |
|---|---|---|---|
| SRC-006 | `owner-decisions/docs_addendum/Graphify_FA.md` | `current-owner-decision` | Current owner addendum for the D7 Graphify gate (authority for gate/privacy requirements). Not historical; listed here because its privacy boundary governs how historical inputs may be used. |
| SRC-010 | `rc11-final/01_ZeeNet_Infrastructure_and_VibeCoding_FA.md` | `rc11-requirement-mixed` | Historical RC11 control/reference material; provenance only, not an active requirement, contract, or acceptance evidence. |
| SRC-011 | `rc11-final/02_ZeeNet_Modules_and_Product_FA.md` | `rc11-requirement-mixed` | Historical RC11 control/reference material; provenance only, not an active requirement, contract, or acceptance evidence. |
| SRC-012 | `rc11-final/03_ZeeNet_SMS_Engine_and_Monitoring_Core_FA.md` | `rc11-requirement-mixed` | Historical RC11 control/reference material; provenance only, not an active requirement, contract, or acceptance evidence. |
| SRC-013 | `rc11-final/04_ZeeNet_Domain1_Accounts_Organizations_Contacts_Recipients_FA.md` | `rc11-requirement-mixed` | Historical RC11 control/reference material; provenance only, not an active requirement, contract, or acceptance evidence. |
| SRC-014 | `rc11-final/05_ZeeNet_Domain2_Providers_Lines_Tariffs_Pricing_FA.md` | `rc11-requirement-mixed` | Historical RC11 control/reference material; provenance only, not an active requirement, contract, or acceptance evidence. |
| SRC-015 | `rc11-final/06_ZeeNet_Domain3_Campaigns_and_Approvals_FA.md` | `rc11-requirement-mixed` | Historical RC11 control/reference material; provenance only, not an active requirement, contract, or acceptance evidence. |
| SRC-016 | `rc11-final/07_ZeeNet_Domain4_Wallet_Refunds_Payments_FA.md` | `rc11-requirement-mixed` | Historical RC11 control/reference material; provenance only, not an active requirement, contract, or acceptance evidence. |
| SRC-017 | `rc11-final/08_ZeeNet_Domain5_Integration_Operations_Product_FA.md` | `rc11-requirement-mixed` | Historical RC11 control/reference material; provenance only, not an active requirement, contract, or acceptance evidence. |
| SRC-018 | `rc11-final/ADR_Trace_RC10.json` | `rc11-reconstructed-draft` | Reconstructed draft: not original, not approved, `release-ready=false`. Use only as domain vocabulary/provenance; D6 remains unresolved. |
| SRC-019 | `rc11-final/Architecture_FA.md` | `rc11-design-reference` | Superseded runtime/execution/entry material (Django/cPanel and old workflow). Historical context and provenance only; do not follow as active instructions. |
| SRC-020 | `rc11-final/Audit_Register_FA.md` | `rc11-design-reference` | Historical audit findings/status; not an active defect backlog. Any still-relevant generic control is restated in current docs with a different authority. |
| SRC-021 | `rc11-final/Available_Catalog_RC11.json` | `rc11-reconstructed-draft` | Reconstructed draft: not original, not approved, `release-ready=false`. Use only as domain vocabulary/provenance; D6 remains unresolved. |
| SRC-022 | `rc11-final/Available_Link_Graph_RC11.json` | `rc11-design-reference` | Historical link/dependency snapshot, explicitly not Graphify and not current. D7 Graphify evidence is still missing (G-03). |
| SRC-023 | `rc11-final/CHANGELOG_FA.md` | `rc11-design-reference` | Historical RC11 control/reference material; provenance only, not an active requirement, contract, or acceptance evidence. |
| SRC-024 | `rc11-final/Change_Diff_FA.md` | `rc11-design-reference` | Historical RC11 control/reference material; provenance only, not an active requirement, contract, or acceptance evidence. |
| SRC-025 | `rc11-final/Data_Model_ERD_FA.md` | `rc11-design-reference` | Design-stage logical data model; never implemented as V5 schema. Use only as historical vocabulary; final module/table schema belongs to P2. |
| SRC-026 | `rc11-final/Delivery_Verification_RC11.json` | `rc11-design-reference` | RC11 documentation verification/audit/reconciliation record; historical evidence only and reset under V5. Not release or acceptance evidence. |
| SRC-027 | `rc11-final/Double_Audit_Evidence_RC11.json` | `rc11-design-reference` | RC11 documentation verification/audit/reconciliation record; historical evidence only and reset under V5. Not release or acceptance evidence. |
| SRC-028 | `rc11-final/Execution_Roadmap_FA.md` | `rc11-design-reference` | Superseded runtime/execution/entry material (Django/cPanel and old workflow). Historical context and provenance only; do not follow as active instructions. |
| SRC-029 | `rc11-final/Global_UI_Standards_FA.md` | `rc11-requirement-mixed` | Retained UI standards UI-F01..UI-F08 (owner-approved design-era clauses), active only where not superseded by current owner decisions; raw illustrative test amounts excluded. |
| SRC-030 | `rc11-final/Handoff_FA.md` | `rc11-design-reference` | Superseded runtime/execution/entry material (Django/cPanel and old workflow). Historical context and provenance only; do not follow as active instructions. |
| SRC-031 | `rc11-final/INDEX_FA.md` | `rc11-design-reference` | Superseded runtime/execution/entry material (Django/cPanel and old workflow). Historical context and provenance only; do not follow as active instructions. |
| SRC-032 | `rc11-final/OpenAPI_Design_RC8.json` | `rc11-reconstructed-draft` | Reconstructed draft: not original, not approved, `release-ready=false`. Use only as domain vocabulary/provenance; D6 remains unresolved. |
| SRC-033 | `rc11-final/Operation_Review_RC10.json` | `rc11-reconstructed-draft` | Reconstructed draft: not original, not approved, `release-ready=false`. Use only as domain vocabulary/provenance; D6 remains unresolved. |
| SRC-034 | `rc11-final/PROJECT_STATE.md` | `rc11-design-reference` | Superseded runtime/execution/entry material (Django/cPanel and old workflow). Historical context and provenance only; do not follow as active instructions. |
| SRC-035 | `rc11-final/Quality_Gates_FA.md` | `rc11-design-reference` | Historical RC11 control/reference material; provenance only, not an active requirement, contract, or acceptance evidence. |
| SRC-036 | `rc11-final/README.md` | `rc11-design-reference` | Superseded runtime/execution/entry material (Django/cPanel and old workflow). Historical context and provenance only; do not follow as active instructions. |
| SRC-037 | `rc11-final/Reconciliation_Evidence_RC11.json` | `rc11-design-reference` | RC11 documentation verification/audit/reconciliation record; historical evidence only and reset under V5. Not release or acceptance evidence. |
| SRC-038 | `rc11-final/Recovery_Design_RC11.json` | `rc11-reconstructed-draft` | Reconstructed draft: not original, not approved, `release-ready=false`. Use only as domain vocabulary/provenance; D6 remains unresolved. |
| SRC-039 | `rc11-final/Registry_Design_RC11.json` | `rc11-reconstructed-draft` | Reconstructed draft: not original, not approved, `release-ready=false`. Use only as domain vocabulary/provenance; D6 remains unresolved. |
| SRC-040 | `rc11-final/SHA256SUMS.txt` | `archive-manifest` | Archive integrity manifest: 58 listed entries, 57 present files match, listed `AGENTS.md` is absent (G-01). Provenance only; no requirement or acceptance authority. |
| SRC-041 | `rc11-final/START_HERE_FA.md` | `rc11-design-reference` | Superseded runtime/execution/entry material (Django/cPanel and old workflow). Historical context and provenance only; do not follow as active instructions. |
| SRC-042 | `rc11-final/Skill_Registry_FA.md` | `rc11-skill-design` | Historical skill design: never installed or validated for V5; framework-specific skills are superseded. Reference only; G-14 requires fresh V5 roles/skills. |
| SRC-043 | `rc11-final/UI_Design_RC11.json` | `rc11-reconstructed-draft` | Reconstructed draft: not original, not approved, `release-ready=false`. Use only as domain vocabulary/provenance; D6 remains unresolved. |
| SRC-044 | `rc11-final/Verification_FA.md` | `rc11-design-reference` | RC11 documentation verification/audit/reconciliation record; historical evidence only and reset under V5. Not release or acceptance evidence. |
| SRC-045 | `rc11-final/Version_Design_RC11.json` | `rc11-reconstructed-draft` | Reconstructed draft: not original, not approved, `release-ready=false`. Use only as domain vocabulary/provenance; D6 remains unresolved. |
| SRC-046 | `rc11-final/ZeeNet_Analysis_Agents_FA.md` | `rc11-design-reference` | Historical RC11 control/reference material; provenance only, not an active requirement, contract, or acceptance evidence. |
| SRC-047 | `rc11-final/context-index.md` | `rc11-design-reference` | Historical RC11 control/reference material; provenance only, not an active requirement, contract, or acceptance evidence. |
| SRC-048 | `rc11-final/dependency_graph.json` | `rc11-design-reference` | Historical link/dependency snapshot, explicitly not Graphify and not current. D7 Graphify evidence is still missing (G-03). |
| SRC-049 | `rc11-final/operation-index.json` | `rc11-reconstructed-draft` | Reconstructed draft: not original, not approved, `release-ready=false`. Use only as domain vocabulary/provenance; D6 remains unresolved. |
| SRC-050 | `rc11-final/source_manifest.json` | `rc11-design-reference` | Historical RC11 control/reference material; provenance only, not an active requirement, contract, or acceptance evidence. |
| SRC-051 | `rc11-final/skills-design/backup-release-android-delivery/SKILL.md` | `rc11-skill-design` | Historical skill design: never installed or validated for V5; framework-specific skills are superseded. Reference only; G-14 requires fresh V5 roles/skills. |
| SRC-052 | `rc11-final/skills-design/capacitor-app-development/SKILL.md` | `rc11-skill-design` | Historical skill design: never installed or validated for V5; framework-specific skills are superseded. Reference only; G-14 requires fresh V5 roles/skills. |
| SRC-053 | `rc11-final/skills-design/dashboard-design/SKILL.md` | `rc11-skill-design` | Historical skill design: never installed or validated for V5; framework-specific skills are superseded. Reference only; G-14 requires fresh V5 roles/skills. |
| SRC-054 | `rc11-final/skills-design/django-expert/SKILL.md` | `rc11-skill-design` | Historical skill design: never installed or validated for V5; framework-specific skills are superseded. Reference only; G-14 requires fresh V5 roles/skills. |
| SRC-055 | `rc11-final/skills-design/django-safe-migration/SKILL.md` | `rc11-skill-design` | Historical skill design: never installed or validated for V5; framework-specific skills are superseded. Reference only; G-14 requires fresh V5 roles/skills. |
| SRC-056 | `rc11-final/skills-design/fa-rtl-jalali/SKILL.md` | `rc11-skill-design` | Historical skill design: never installed or validated for V5; framework-specific skills are superseded. Reference only; G-14 requires fresh V5 roles/skills. |
| SRC-057 | `rc11-final/skills-design/financial-ledger-refunds/SKILL.md` | `rc11-skill-design` | Historical skill design: never installed or validated for V5; framework-specific skills are superseded. Reference only; G-14 requires fresh V5 roles/skills. |
| SRC-058 | `rc11-final/skills-design/mobile-first-shadcn/SKILL.md` | `rc11-skill-design` | Historical skill design: never installed or validated for V5; framework-specific skills are superseded. Reference only; G-14 requires fresh V5 roles/skills. |
| SRC-059 | `rc11-final/skills-design/mobile-scroll-table/SKILL.md` | `rc11-skill-design` | Historical skill design: never installed or validated for V5; framework-specific skills are superseded. Reference only; G-14 requires fresh V5 roles/skills. |
| SRC-060 | `rc11-final/skills-design/postgres-best-practices/SKILL.md` | `rc11-skill-design` | Historical skill design: never installed or validated for V5; framework-specific skills are superseded. Reference only; G-14 requires fresh V5 roles/skills. |
| SRC-061 | `rc11-final/skills-design/react-best-practices/SKILL.md` | `rc11-skill-design` | Historical skill design: never installed or validated for V5; framework-specific skills are superseded. Reference only; G-14 requires fresh V5 roles/skills. |
| SRC-062 | `rc11-final/skills-design/safe-queue-retry/SKILL.md` | `rc11-skill-design` | Historical skill design: never installed or validated for V5; framework-specific skills are superseded. Reference only; G-14 requires fresh V5 roles/skills. |
| SRC-063 | `rc11-final/skills-design/sms-lines-and-inbox-acl/SKILL.md` | `rc11-skill-design` | Historical skill design: never installed or validated for V5; framework-specific skills are superseded. Reference only; G-14 requires fresh V5 roles/skills. |
| SRC-064 | `rc11-final/skills-design/sms-monitoring-core/SKILL.md` | `rc11-skill-design` | Historical skill design: never installed or validated for V5; framework-specific skills are superseded. Reference only; G-14 requires fresh V5 roles/skills. |
| SRC-065 | `rc11-final/skills-design/sms-pricing-and-legislative-fee/SKILL.md` | `rc11-skill-design` | Historical skill design: never installed or validated for V5; framework-specific skills are superseded. Reference only; G-14 requires fresh V5 roles/skills. |
| SRC-066 | `rc11-final/skills-design/sms-provider-adapters/SKILL.md` | `rc11-skill-design` | Historical skill design: never installed or validated for V5; framework-specific skills are superseded. Reference only; G-14 requires fresh V5 roles/skills. |
| SRC-067 | `rc11-final/skills-design/ui-ux-pro-max/SKILL.md` | `rc11-skill-design` | Historical skill design: never installed or validated for V5; framework-specific skills are superseded. Reference only; G-14 requires fresh V5 roles/skills. |

## Handling rules for historical material

1. **Never cite as acceptance evidence.** Historical reports/tests/JSON/screenshots may be referenced for lineage only, not as proof a V5 row passed.
2. **Never revive superseded rules.** Where an RC11 document states one of the positions above, the current owner/V5 rule controls and the conflict ID explains why.
3. **Mine domain vocabulary, not contracts.** Historical catalogs/registries/ERDs may suggest domain concepts for P2 analysis, but endpoints/tables require D6/D7 and approval; no proposed names are final.
4. **Do not copy raw text or values.** Keep raw files archive-only. Refined docs cite archive-relative paths and express rules without commercial values, secrets, personal data, or raw examples.
5. **Do not execute legacy instructions.** Old agent guides, skill files, deployment methods, and entry-point docs must not be followed or installed; V5 roles/tools are built and validated separately.
6. **Graphify privacy boundary still applies.** Any sanitized input for future analysis excludes raw historical private data, credentials, customer data, logs, and backups (GF-03).

