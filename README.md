# ZeeNet V5 - Public Documentation Baseline

This repository is the public working repository for the ZeeNet V5 rebuild. This baseline contains **refined, public-safe documentation, the minimal P0-04 Docker Compose infrastructure baseline, and the independent P0-05 access-policy/writer-lease tooling**. It does not contain Laravel/product application code, agent definitions, raw private source documents, commercial rate values, secrets, or customer data.

## Current status at a glance

| Item | Status |
|---|---|
| P0-01 evidence baseline commit | `main` at `91b0b0d611809fd5fcb605e2150984a799510610` |
| Active V5 plan generation | `laravel-docker-vps-01` (`zeenet-plan-v5`) |
| Active phase | `P0` |
| Plan rows | `118` total, `4` accepted, `114` pending |
| P0-01 | **Accepted** — independent review PASS recorded 2026-12-18 after fixes; receipt in `plan-status.json` |
| P0-02 | **Accepted** — [ADR-0001](docs/02-architecture/adr-0001-v5-platform-architecture.md) independent review PASS recorded 2026-12-18; receipt in `plan-status.json` |
| P0-03 | **Accepted** — development environment validation independent review PASS recorded 2026-12-18 after fixes; receipt in `plan-status.json`, report in [P0-03 execution report](docs/07-plan/p0-03-execution-report.md) |
| P0-04 | **Accepted** — minimal Docker Compose infrastructure baseline independent review PASS recorded 2026-12-18 after fixes (two rounds); receipt in `plan-status.json`, report in [P0-04 execution report](docs/07-plan/p0-04-execution-report.md) |
| P0-05 | **Pending** — [repository access policy](docs/00-governance/repository-access-policy.md), shared [writer-lease workflow](docs/06-operations/writer-lease-workflow.md) and `tools/` lease CLI/wrapper, local deterministic lease verification PASS, and read-only GitHub capability snapshot in the [P0-05 execution report](docs/07-plan/p0-05-execution-report.md); real second-member viewer test, unauthorized-push rejection, onboarding/MFA, and server-side protection remain blocked (no receipt) |
| Repository visibility | **Public** now (owner decision); **must become private before P4** under `EXEC-02` |
| Target architecture | Laravel 13.x / PHP >= 8.3, PHP-FPM + Nginx first, PostgreSQL, Redis, Docker Compose on a VPS, modular monolith ([ADR-0001](docs/02-architecture/adr-0001-v5-platform-architecture.md)) |
| SMS engine | Replaceable, language-neutral contract; Rust is a later option, not part of the current phase |
| Implemented in this baseline | Documentation, source classification, conflict/gap analysis, `.gitignore`, ADR-0001, P0-03 environment validation, and the P0-04 minimal Docker Compose infrastructure baseline (`infra/`: Nginx, PHP-FPM, PostgreSQL, Redis profiles, private network, limits, health checks, persistent-volume definitions); P0-05 independent access/writer-lease deliverables (pending acceptance: canonical access policy, shared writer-lease workflow, standard-library `tools/` lease CLI/wrapper, local fixture verification, read-only GitHub probe); no Laravel/product code |

## Start here

1. [Documentation map and proposed structure](docs/README.md)
2. [Authority and change control](docs/00-governance/authority-and-change-control.md)
3. [Repository visibility and publication guardrail](docs/00-governance/repository-visibility.md)
4. [Conflicts register](docs/00-governance/conflicts-register.md)
5. [Missing items and gaps](docs/00-governance/gaps-and-missing-items.md)
6. [V5 platform architecture ADR](docs/02-architecture/adr-0001-v5-platform-architecture.md)
7. [V5 rebuild plan status](docs/07-plan/v5-rebuild-plan.md)
8. [P0-01 execution report](docs/07-plan/p0-01-execution-report.md)
9. [P0-03 execution report](docs/07-plan/p0-03-execution-report.md)
10. [P0-04 execution report](docs/07-plan/p0-04-execution-report.md)
11. [P0-05 execution report](docs/07-plan/p0-05-execution-report.md) with the [repository access policy](docs/00-governance/repository-access-policy.md) and [writer-lease workflow](docs/06-operations/writer-lease-workflow.md)

## What is in this baseline

- Refined English documentation for business, financial, security, UI, capacity, and SMS-engine requirements.
- A classified register of all 67 reviewed source files (58 RC11 Final, 6 owner-decision, 3 V5 kit) with SHA-256 provenance.
- Explicit reconciliation of newer owner decisions against older RC11 details and V5 planning text.
- A V5 privacy status update: the working status is now **public**, with a hard guardrail to make the repository **private before P4** and to keep sensitive material out while it is public.
- A Laravel/Docker/public-repository `.gitignore`.
- Accepted P0-01 documentation baseline, accepted P0-02 platform architecture ADR, accepted P0-03 environment validation evidence, and the accepted P0-04 minimal Docker Compose infrastructure baseline (`infra/compose.yaml`, profiles, lifecycle scripts, and verification).
- Independent P0-05 governance/tooling deliverables: [repository access policy](docs/00-governance/repository-access-policy.md), shared [writer-lease workflow](docs/06-operations/writer-lease-workflow.md), standard-library `tools/zn_lease.py` + `tools/zn_lease.sh`, deterministic local verification `tools/verify_p0_05.*`, and read-only `tools/probe_github_access.py`; P0-05 remains pending until real second-member viewer and unauthorized-push rejection evidence exists.

## Publication guardrail

- Raw private sources remain in the read-only archive only; they are not copied into this repository.
- Exact commercial prices, gift values, provider cost/margin data, credentials, secrets, raw KYC/payment/customer data, raw screenshots, backups, and local volumes must never be committed while the repository is public.
- The repository must become private before P4. Public visibility now does not relax that requirement.
- Only refined, public-safe material belongs here. See [repository visibility and publication guardrail](docs/00-governance/repository-visibility.md).

## Evidence and non-claims

P0-01, P0-02, P0-03, and P0-04 are **accepted** after independent review with recorded receipts in `docs/07-plan/plan-status.json`; P0-01, P0-03, and P0-04 required review rounds after fixes, and P0-02 passed round 1 with no defects. **P0-05 remains pending** with `receipt: null`: its access policy, shared writer-lease workflow/tooling, deterministic local fixture verification, and read-only GitHub capability snapshot are recorded in the [P0-05 execution report](docs/07-plan/p0-05-execution-report.md), but real second-member viewer and unauthorized-push rejection evidence, onboarding/MFA, and server-side protection are blocked. The remaining 114 plan rows are pending; this baseline does not authorize P0-06+, product code, or P1 work. P0-04 covers only the minimal Compose infrastructure baseline under `infra/`, with local stack containers stopped and named verification volumes retained outside Git. No acceptance checkmarks are recorded without evidence and independent review. See [delivery gates and evidence](docs/06-operations/delivery-gates-and-evidence.md), the [P0-03 execution report](docs/07-plan/p0-03-execution-report.md), the [P0-04 execution report](docs/07-plan/p0-04-execution-report.md), and the [P0-05 execution report](docs/07-plan/p0-05-execution-report.md).

## Source basis

The source archive was read-only during this work and is referenced by archive-relative path in the [source register](docs/00-governance/source-register.md) and [machine-readable register](docs/00-governance/source-register.json). This repository contains refined summaries, not copies of the raw sources.
