# P1 Graphify Evaluation Report — GF-01 through GF-04 Local Evidence

## Status

**GF-01, GF-02, GF-03, and GF-04 PASS locally on 2026-12-19 and were included in independent review PASS on 2026-12-20; GF-05 is BLOCKED; D7 is not complete.** The owner approved the exact `graphifyy` candidate and local-only offline installation/execution for GF-01..GF-04 on 2026-12-19. GF-05 still requires a second member with no prior conversation plus the real 17-skill / `H01`-`H06` comparison; no benchmark data is invented or recorded. `.zeenet/reports/Graphify.json` is intentionally absent, and `P1-02`, `P1-03`, and `P1-04` remain `pending` with `receipt: null`.

| Field | Value |
|---|---|
| Plan rows | `P1-02`, `P1-03`, `P1-04` (`zn-analyst`) |
| Scope | Local-only Graphify evaluation on reviewed repository files and synthetic fixtures; no product code, external model, provider, VPS, or customer data |
| Owner approval date | 2026-12-19 |
| Approved distribution | `graphifyy` `0.9.118`, `Apache-2.0`, upstream commit `5ce8fceff41d1b636f872b6206b917ec2af7ac54`, wheel SHA-256 `f572453c275e82dcc052f6cf7fa79c0a5a14eaefab08ac9112e31edf7b9d75aa`, lock SHA-256 `4dd7753ff213ccc380df64181b2b92f3127c3af60cc2f7ac7734e43cf7a7ad13` |
| Approved execution scope | Offline hash-checked local install and GF-01..GF-04 real CLI execution only; GF-05 awaits the second member |
| Evidence tooling | `tools/p1_graph_evidence.py`, `tools/graph_check.py`, `tools/zn_checklist.py` |
| Local artifacts | `.zeenet/local/graphify/graph.json`, `run.json`, `evidence/GF-01.json`..`GF-04.json`, `evidence_summary.json` (all Git-ignored) |
| Public report | This report; no raw local artifact or private path is committed |

## Provenance and isolated installation

- The owner approved the exact distribution version, license, upstream commit, and wheel hash above on 2026-12-19, together with local-only offline installation/execution for GF-01..GF-04. The approved commit was verified read-only against `Graphify-Labs/graphify` tag `v0.9.118`; the upstream commit is unsigned and no tag/commit signature claim is made.
- The distribution was installed offline from the approved local wheelhouse outside Git, with the lock and hash checks into the isolated ignored environment `.zeenet/local/graphify/venv`. The local wheel copy matches the approved SHA-256. `pip show graphifyy` reports `Name: graphifyy`, `Version: 0.9.118`, and `License-Expression: Apache-2.0`; installed license files `LICENSE`, `LICENSE-MIT`, and `NOTICE` are present. The isolated environment Python prefix differs from its base prefix.
- The installed executable used for all real runs is `.zeenet/local/graphify/venv/Scripts/graphify.exe` with SHA-256 `6387184a08bc7298d89619d695e889f6a22cecf2406e2a0339fd68b94abe0f26`. Real `graphify --help` output is captured locally.
- `tools/graph_check.py --fingerprint` records the material text-input fingerprint over `infra/`, `release/`, and `tools/` normalized to LF; evidence, handoff material, and local graph outputs are outside that scope.

## Real local evidence

The harness invokes the installed CLI directly (no mock or static substitute), strips secret/API environment variables from child processes, prepends an audit hook that allows loopback only and blocks external socket/connect/DNS events, and keeps all raw inputs, outputs, caches, and logs under the Git-ignored `.zeenet/local/graphify/` directory. Each check and its raw command stdout/stderr are recorded locally with hashes.

| Check | Real execution and verified outcome | Result |
|---|---|---|
| `GF-01` | Approved version/license/commit/wheel check, isolated venv check, real `pip show` and `--help`; synthetic two-file `ledger.py`/`refund.py` fixture extracted by the real CLI to a graph with 12 nodes and 18 edges, then queried, explained, and path-traversed by the real CLI. `run.json` ties version, revision, scope fingerprint, exact CLI hash, exact graph hash, and truthful `real`/`smoke`/`query`/`privacy` booleans. | **PASS** |
| `GF-02` | Fixed-revision current-state task `P1-DASHBOARD-STATE-IMPACT` over the local graph built from the repository fingerprint. Real CLI `query`, `explain`, and `path` runs locate dashboard progress/active-step/blocker symbols and code sections. Local evidence records the full revision/timestamp, graph hash, input file hashes, graph node IDs `tools_zn_ops_generate_dashboard`, `tools_zn_ops_render_dashboard`, `tools_zn_ops_cmd_dashboard`, `tools_zn_ops_load_plan`, and `tools_zn_ops_parse_blockers`, referenced code sections in `tools/zn_ops.py`, two relevant archive skill references (`dashboard-design`, `fa-rtl-jalali`; historical references only, not installed), and explicit impact on data, local CLI/API surface, UI output, and read-only ACL scope. | **PASS** |
| `GF-03` | Repository safety scan passes with zero findings; the material inputs have no sensitive findings; a synthetic dirty probe is rejected by the scanner and removed, while a clean control is accepted. Generated graph/cache/log/evidence artifacts are clean and Git-ignored. The network-guard audit hook is loaded for every Graphify CLI invocation and its child Python processes, records parent sensitive environment keys as excluded from the child environment, and records zero blocked/allowed external socket or DNS events because no external transfer was attempted. | **PASS** |
| `GF-04` | Synthetic four-file fixture built at version 1; `service.py` is then changed from `legacy_store.commit_entry` to `audit_store.write_audit`. The stale-graph gate rejects the unchanged v1 graph after the input change, and real CLI queries on the stale graph still return the old path. A real CLI refresh builds v2; the fresh gate passes, the new `handle() -> process() -> write_audit()` path matches, and the old path to `commit_entry()` is removed. Relation diff records 3 removed edges, 3 added edges, and 13 unchanged edges; `explain` reflects the changed direct call; the pre-merge control rejects before refresh and passes only after refresh and re-query. | **PASS** |

## D7 and GF-05 blocker

- **GF-05 is `BLOCKED`.** The owner contract requires an independent second member with no prior conversation to compare the 17 design skills and six exercises `H01`-`H06` on the same model and tokenizer with and without the graph, recording correctness, indexing/query cost, and per-run usage separately. That member has not joined, so no `H01`-`H06` benchmark, token counts, correctness comparison, cold handoff, or 17-skill result exists.
- The harness records `gf05.status = "BLOCKED"` and `report_created = false` in local `evidence_summary.json`; it never creates placeholder benchmark data.
- `.zeenet/reports/Graphify.json` is absent because the contract permits creating it only after real GF-01..GF-05 tests pass. Consequently no `facts.graph_sha256` receipt exists for `P1-02`..`P1-04`, and those rows remain pending in [`plan-status.json`](plan-status.json) without receipts.
- **Formal D7 remains a hard gate for formal closure/production** (including `P1-05` and later implementation). At this evaluation GF-01..GF-04 local evidence prepared the gate but did not satisfy GF-05 or authorize product code; the owner's later 2026-12-20 local-comparison/token exception allowed bounded local implementation/acceptance of P1-05..P1-13 without granting formal D7 or GF-05 (G-03).

## Verification commands

```text
py -3 -X utf8 -B tools/p1_graph_evidence.py run
py -3 -X utf8 -B tools/graph_check.py --fingerprint
py -3 -X utf8 -B tools/graph_check.py
```

At this stage `tools/graph_check.py` is expected to exit nonzero and report the missing `.zeenet/reports/Graphify.json` as the blocker after confirming all present local structure, hashes, and fingerprint. The checker cannot prove attribution, raw-content integrity, or benchmark correctness by itself; an independent reviewer must inspect the raw local artifacts, real CLI output, privacy controls, and report claims.

## Independent review and non-claims

An independent read-only reviewer with no authorship role and no prior conversation context reviewed candidate revision `e2178c88169d8ec98b98588920dfbcaa6240e5be` on 2026-12-20 and returned **PASS** on the local GF-01..GF-04 evidence with no blocking defects. The reviewer confirmed the installed version/provenance hashes, real local CLI evidence, hash linkage, stale-graph rejection/refresh control, sensitive-environment stripping and loopback-only guard, clean scan, and the sole missing-report blocker in `tools/graph_check.py`. The review record is kept with the `P1-01` acceptance record in [the P1-01 capacity report](p1-01-capacity-report.md) and [`plan-status.json`](plan-status.json); it does not accept `P1-02`..`P1-04`.

Non-blocking observation recorded with the review: GF-04 `check-fresh` provenance verifies synthetic-fixture graph freshness as local control evidence only; it is not `.zeenet/reports/Graphify.json`, GF-05, D7 completion, or a receipt for `P1-02`..`P1-04`.

This report claims only local GF-01..GF-04 execution with synthetic fixtures and reviewed local files under the owner-approved distribution. It does not claim a completed D7 gate, GF-05 or `H01`-`H06` results, 17-skill benchmark evidence, `.zeenet/reports/Graphify.json`, product code, external transfer, external model use, live provider access, VPS/second-device evidence, or plan-row acceptance for `P1-02`..`P1-04`.
