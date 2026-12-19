# Capacity and Performance

## Purpose, status, and non-claims

This document is the canonical capacity, load-testing, queue admission, recovery, and cost-measurement framework for ZeeNet V5. It is a target/test design, not a performance or capacity claim. No load test, VPS measurement, or cost result has been produced.

**Primary sources:** `owner-decisions/docs_addendum/Capacity_FA.md`, `v5-kit/REBUILD_FA.md`, `rc11-final/01_ZeeNet_Infrastructure_and_VibeCoding_FA.md` (generic engineering/quality inputs; Django/Passenger runtime is historical).

**Key limits:**

- `2,000,000` input requests/second is a distributed **design-lab target** from `Capacity_FA.md` until the real load mix and an independent test confirm it. It is not a promise for a single VPS, a production SLO, or an SMS sending rate.
- One campaign with `30,000` recipients is one API request plus up to `30,000` potential delivery tasks. HTTP request rate, SMS/s, and DLR/s are separate metrics and must be reported separately.
- No fabricated numbers or capacity promises. Any figure in a report must be reproducible in an environment with identical hardware, dataset, workload, version, and duration.
- Synthetic data only until separate written authorization. No live provider sends/payment or real customer data in capacity tests.
- VPS/host-dependent tests (LB-A01..A06 at real topology) are deferred to pre-official-release until a real host is available (G-04); they do not block local development or `P0-LDG-01`, and no simulation result may be presented as host evidence.

## Legacy shared-host section: retained constraints only

The early Passenger/shared-host section of `Capacity_FA.md` is **legacy** and superseded by the V5 Docker/VPS target (C-01). Only these constraints survive:

- Process-count math: allocatable memory after reserve divided by p95 RSS, rounded down, is an input to sizing, not a capacity guarantee.
- Total web/worker/admin/backup database connections must stay below the real account cap with an emergency reserve. Check actual host permissions/limits; never publish a database port or assume unlimited connections.
- Heavy load tests on shared hosting are forbidden. A small synthetic test requires host permission. Do not run shared-host capacity tests.
- Do not infer commercial capacity from the number of logged-in users, health-endpoint speed, or a single synthetic flow.

## V5 resource and quality budgets

Derive CPU, RAM, I/O, network, and disk budgets from the real host. Before running heavy tests, record the topology, resource limits, versions, dataset, and workload; do not change them mid-comparison.

- Bound container/worker counts, database connections, request size, timeouts, connection pools, retries with jitter, batch sizes, and export/report job sizes.
- Use cursor pagination for large lists and bounded batches for bulk work. No unbounded query/export/notification fan-out.
- Create PostgreSQL indexes from real queries, `EXPLAIN`, and query counts. Partition only after measured growth. Avoid N+1 queries and long-held locks. Never hold a DB transaction/lock open during network I/O.
- Cache entries have TTL, size/eviction policy, and scope-aware keys. Durable queue/work survives cache failure. Use separate or isolated Redis profiles/instances for cache and queue so eviction cannot delete queued jobs.
- Scale stateless app/worker processes first; then separate data services; add read replicas or partitions only after observing a real bottleneck. Delayed reports may read replicas only with visible lag; money/accepted-work decisions use authoritative PostgreSQL.
- k6/load-generator tooling and metrics run in a separate profile or environment, not as mandatory overhead on small dev/VPS targets. Minimal multi-stage images; bounded log rotation/retention; no PII in logs.
- Baseline every phase path (idle and load) and report: CPU-seconds per 1,000 successful operations, peak RSS MB, I/O bytes per operation, DB growth/transactions, p95/p99, queue lag, RPS, SMS/s, DLR/s, error rate, and cost. Compare only under identical conditions.

## Production capacity path (staged)

Apply these rules in order; each stage waits on an observed bottleneck from the previous stage.

### 1. Ingress boundary

- Validate TLS, request size/format, authentication, and ACL at the boundary before distributing to ready instances.
- The collective admission budget across all instances must never exceed the measured cap. Public rate limiting returns `429`; saturation occurring before money reservation/debit returns `503` with `Retry-After` where possible.
- The recovery threshold is below the stress-onset threshold. Readiness reflects real dependencies with bounded retry; do not route to saturated/unready instances.
- Public static assets are served/cached at the edge. Authentication and wallet checks run on the synchronous path where required for correctness.

### 2. Service layer

- First make the processor independent; then separate DB/web roles; then add stateless replicas with load balancing and connection draining.
- Sessions/files must tolerate instance replacement; no sticky in-memory state is required for correctness.
- Under partial failure, respond only on paths whose correctness and permission are provable. Degrade or reject safely rather than guessing.
- Every service exposes bounded health/readiness and protected metrics without leaking secrets/PII.

### 3. Durable data and transactions

- For each sensitive request, use an idempotency key bound to account/scope, operation, and canonical input hash. Same key + same input returns the committed result; same key + different input is rejected.
- Persist the idempotency record, business result, ledger/reservation effect, and outbox entry in one short PostgreSQL transaction. Return acceptance only after commit. No transaction/lock is open during an external network call.
- Delayed reports may read a replica, but lag must be visible to the reader/operator. Financial/accepted-work paths use the authoritative database.
- If sharding is ever proven necessary, keep a billing account and its related financial records in the same shard; stop old writes and reconcile balances before moving data.

### 4. Queue and delivery admission

- **Urgent lane:** OTP, API/inquiry, and financial operations must not wait for a one-minute cron or bulk backlog; reserve a guaranteed capacity share.
- **Deadline lane:** scheduled/time-sensitive work.
- **Bounded lane:** reports, archives, imports, low-priority exports. Bound it so it cannot starve urgent or deadline work.
- Normal queue follows approved registration/approval order and recipient snapshot order. Readiness/eligibility is not proof of sequential start. Do not start the next batch in the same group while an ordering conflict is unresolved; prove sequential start. `SKIP LOCKED` alone does not guarantee order.
- Queue leases/rate limits are per provider/account/line as contracted; no auto failover. Accepted work is never silently dropped under saturation/backpressure.

### 5. Failure and recovery

- Leases are short, validated using the DB server clock, with a monotonic ownership/fencing number and valid renewal. Only the current valid owner may change result state.
- Persist the attempt before the external provider call. An ambiguous timeout after call start is `UNKNOWN`; reconcile/inquire before retry. Lease expiry is **not** permission to resend.
- Provider failure pauses the route. Probe without sending to assess recovery. Automatic provider failover is forbidden.
- After DB recovery: first stop egress, invalidate prior processor generations, reconcile records/outbox/ledger, and quarantine unknown items before resuming sends.

## Test assumptions and planning math

These are planning calculations from `Capacity_FA.md`, not measured results:

- At `2,000,000` input req/s with average 1,000 bytes/decimal unit per request input: ~`2 GB/s` = `16 Gbit/s` = ~`7.2 TB/hour`, excluding responses and protocol overhead.
- At 50 ms mean HTTP residency: ~`100,000` concurrent requests.
- At 90% reads/10% writes with 80% cache hit: origin load ≈ `360,000` reads/s + `200,000` writes/s. Initial sample/capacity count is derived with `Q_capacity = ceil(origin_rate / (Q × U))`, then tested with one-zone loss and data limits. Replace assumptions with measured values before drawing conclusions.
- Profiling stages: synthetic 200, 1,000, 10,000, 30,000 recipients and 100,000 occurrences (metrics/planning only; campaign cap remains 30,000 deduped recipients; any occurrence test must respect C-04 or be treated as a capacity fixture, not campaign behavior). Inspect query plans, account-aware indexes/order, cursor pagination, N+1, table growth, autovacuum, lock waits, write volume, and replica lag.
- Distributed generator calibration must compare scheduled vs actually sent per 1-second interval so generator error is not reported as system capacity.
- Initial graded steps: 1%, 10%, 25%, 50%, 75%, 100% of the target, each with 5 minutes stabilization + 30 minutes steady state. Continue only if capacity, cost, deadline, and stop conditions are confirmed.
- Test scenarios include simulated dependencies, burst load, single-node/zone failure, queue drain, and recovery. Each run records version/revision, topology, load mix, data-size distribution, duration, resource/cost prices, and reconciliation of unique pending/succeeded/failed jobs.

## Stop conditions and safety

Stop the run immediately on the first:

- duplicate financial effect;
- cross-account/tenant data leak;
- lost accepted work or ambiguous duplicate send;
- resource limit/latency/error threshold rejection established before the run;
- budget/cost overrun;
- any rejected hard limit or correctness invariant.

Record the cause, affected scope, evidence, and corrective version before resuming. Stop conditions are not waived by averages, retries, or a lower score.

## Evidence requirements LB-A01..LB-A06

Each load/reliability experiment produces a reproducible report in the same environment and records version ID, topology, load mix, data-size distribution, duration, resource price inputs, and reconciliation of unique pending/succeeded/failed jobs:

| ID | Required experiment and evidence |
|---|---|
| LB-A01 | Simultaneous synthetic load from 30,000 recipients across OTP/API/poll/refund/export paths: report input/accepted/completed/rejected/error rates, p95/p99 per path, CPU, RSS, I/O, DB connections, lock waits |
| LB-A02 | Cron overlap + crashes before/after a simulated provider call: zero duplicate financial effects, zero ambiguous resend; prove attempt/UNKNOWN handling |
| LB-A03 | Saturation, low-priority reduction, and recovery: preserve IDs of all accepted work and order, report per-queue share, oldest job age, recovery time |
| LB-A04 | Line revocation + emergency stop under load: stop unsent work, record in-flight status, preserve lawful inquiry/settlement and history |
| LB-A05 | Multiple processors + instance exit: prove shared capacity cap, safe ownership handoff/fencing, no automatic provider change |
| LB-A06 | Concurrent connection cap with backup running: preserve emergency reserve, controlled exit, independent recovery, reconcile results |

Success requires a reproducible report in the same environment, not a single screenshot or unverified chart. Host unavailable → record as deferred to pre-official-release (G-04), not passed; it does not block local development or `P0-LDG-01`.

## Cost model and reporting

- **Cost per period** = sum of actual-rate costs for load samples/generators, load balancers, databases, read replicas, storage/backups, data transfer, monitoring, and any other hosting/ops components used during the period.
- **Cost per million successful operations** = period cost × `1,000,000` / completed successful operations in the group; no unit cost is reported when completed operations = 0.
- Report reject rate, admission cost, and cost per recipient separately so rejected/aborted work is not hidden in an average.
- Costs are derived from actual provider/hosting prices at test time; public docs do not publish archive-only commercial rates. Keep exact price inputs in secured config/evidence, and publish only public-safe aggregate results if approved.

## Open items

- G-04: VPS/host-dependent LB-A01..A06, P0-12..P0-16, and P10-05..P10-07 are deferred to pre-official-release until a real host is available; they are not local `P0-LDG-01` blockers.
- G-02/G-06: provider throughput/limits/idempotency/callback behavior and D6 contracts.
- G-11: SLO/SLA, alert thresholds, approved RPO/RTO (5 min data / 2 h technical is only a proposal), resource limits, and test pass thresholds.
- G-13: backup/restore and fault-injection evidence.
- C-04: align occurrence-based load-test fixtures with dedupe-once campaign behavior or label them capacity-only.
