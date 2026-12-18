# ZeeNet V5 - Public Documentation Baseline

This repository is the public working repository for the ZeeNet V5 rebuild. This baseline contains **refined, public-safe documentation only**. It does not contain application code, infrastructure services, agent definitions, raw private source documents, commercial rate values, secrets, or customer data.

## Current status at a glance

| Item | Status |
|---|---|
| Baseline branch / commit | `main` at `91b0b0d611809fd5fcb605e2150984a799610610` |
| Active V5 plan generation | `laravel-docker-vps-01` (`zeenet-plan-v5`) |
| Active phase | `P0` |
| Plan rows | `118` total, `0` accepted, all `pending` |
| P0-01 | **Pending** - independent review and acceptance have not happened |
| Repository visibility | **Public** now (owner decision); **must become private before P4** under `EXEC-02` |
| Target architecture | Laravel 13.x / PHP >= 8.3, PHP-FPM + Nginx first, PostgreSQL, Redis, Docker Compose on a VPS, modular monolith |
| SMS engine | Replaceable, language-neutral contract; Rust is a later option, not part of the current phase |
| Implemented in this baseline | Documentation, source classification, conflict/gap analysis, `.gitignore` |

## Start here

1. [Documentation map and proposed structure](docs/README.md)
2. [Authority and change control](docs/00-governance/authority-and-change-control.md)
3. [Repository visibility and publication guardrail](docs/00-governance/repository-visibility.md)
4. [Conflicts register](docs/00-governance/conflicts-register.md)
5. [Missing items and gaps](docs/00-governance/gaps-and-missing-items.md)
6. [V5 rebuild plan status](docs/07-plan/v5-rebuild-plan.md)
7. [P0-01 execution report](docs/07-plan/p0-01-execution-report.md)

## What is in this baseline

- Refined English documentation for business, financial, security, UI, capacity, and SMS-engine requirements.
- A classified register of all 67 reviewed source files (58 RC11 Final, 6 owner-decision, 3 V5 kit) with SHA-256 provenance.
- Explicit reconciliation of newer owner decisions against older RC11 details and V5 planning text.
- A V5 privacy status update: the working status is now **public**, with a hard guardrail to make the repository **private before P4** and to keep sensitive material out while it is public.
- A Laravel/Docker/public-repository `.gitignore`.

## Publication guardrail

- Raw private sources remain in the read-only archive only; they are not copied into this repository.
- Exact commercial prices, gift values, provider cost/margin data, credentials, secrets, raw KYC/payment/customer data, raw screenshots, backups, and local volumes must never be committed while the repository is public.
- The repository must become private before P4. Public visibility now does not relax that requirement.
- Only refined, public-safe material belongs here. See [repository visibility and publication guardrail](docs/00-governance/repository-visibility.md).

## Evidence and non-claims

This baseline is **P0-01 draft evidence only**. It does not accept P0-01, does not change any plan row status, and does not authorize P1 work. No acceptance checkmarks may be recorded without independent evidence and supervisor approval. See [delivery gates and evidence](docs/06-operations/delivery-gates-and-evidence.md).

## Source basis

The source archive was read-only during this work and is referenced by archive-relative path in the [source register](docs/00-governance/source-register.md) and [machine-readable register](docs/00-governance/source-register.json). This repository contains refined summaries, not copies of the raw sources.
