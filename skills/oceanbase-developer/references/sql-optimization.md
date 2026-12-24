# Optimize OceanBase SQL

Treat optimization as an evidence-driven comparison. A rewritten query or proposed index is a candidate until correctness and performance are measured.

For request latency, a trace, SQL ID, or audit export, start with [request triage](request-triage.md), then [slow request diagnosis](slow-requests.md). Use the workflow below once the expensive database work has been identified.

## Evidence Order

1. exact SQL and representative bind-value shapes;
2. OceanBase version and compatibility mode;
3. table DDL, indexes, constraints, row counts, data distribution, and statistics state;
4. actual `EXPLAIN` output from the target context;
5. bounded runtime metrics captured under comparable conditions.

If an actual plan is unavailable, provide hypotheses and the next plan command; do not assert the chosen access path.

## Report historical plan evidence

Use these fields for each trace or export, including when the IDs match exactly.

| Field | What belongs here |
| --- | --- |
| Execution facts | Only values recorded for the identified request, such as elapsed time, server and plan ID. |
| Historical access path | Default to **unconfirmed**. Require a unique execution and a matching plan on that server with compatible request and plan timestamps before attributing operators. |
| Cache candidate | Describe what the cache entry shows separately. If the time check is unavailable, keep scan types and index use out of execution facts and headings. |
| Cause and next check | Explain what further measurement would distinguish the possible causes. An operator by itself cannot establish the bottleneck. |

Example with missing times: “Audit records the plan ID. The matching cache entry currently shows a range scan. The request's historical access path is unconfirmed. Obtain request time and duration, first load and last activity on the same server.”

## Workflow

1. Read [context and evidence](context-and-evidence.md), the offline [EXPLAIN and optimization card](offline/explain-and-optimization.md), and [safety and execution](safety-and-execution.md).
2. Confirm semantic correctness and the result contract before changing the query.
3. Interpret access paths, join order and methods, estimated cardinality, filters, sorts, aggregation, partition pruning, and index use only to the extent exposed and documented by the target version.
4. Form the smallest candidate change: query rewrite, predicate/type correction, index adjustment, statistics action, or schema change.
5. Explain tradeoffs for reads, writes, storage, concurrency, and operational rollout.
6. Verify plan terminology or hints through [official documentation sources](documentation-sources.md); never invent a hint or plan field.
7. Compare baseline and candidate with the same correctness checks, bind shapes, data, cache assumptions, concurrency, and measurement method.

## Guardrails

- Do not recommend an index from SQL text alone when schema and workload evidence can be obtained.
- Do not force an index or hint as the first response to a bad plan.
- Do not run an expensive production query merely to measure it without explicit authorization.
- Do not claim improvement from lower estimated cost alone.
- Distinguish optimizer estimates, observed runtime metrics, and speculation.

For a measured comparison, distinguish the observed change from its cause. A latency increase with an index does not by itself implicate table lookups, cache misses, sorting or a particular operator. Label such explanations as hypotheses and name the measurement that could distinguish them.

## Output

Return the bottleneck evidence, candidate changes in priority order, compatibility evidence, risks, exact verification plan, and before/after results when available. State what remains unproved.
