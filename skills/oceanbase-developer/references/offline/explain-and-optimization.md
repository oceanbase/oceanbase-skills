# Offline Core: EXPLAIN and SQL Optimization

Use this card to structure an investigation when online documentation is unavailable. Do not infer version-specific plan fields, hints, or commands from this card.

## Evidence Bundle

Keep these items together:

- exact SQL and representative bind-value shapes;
- OceanBase version and compatibility mode;
- relevant table definitions, indexes, constraints, row counts, and data distribution;
- statistics state;
- plan output from the exact target;
- bounded runtime measurements captured under comparable conditions.

## Read the Plan Conservatively

For historical latency, separate the audit row from the cache snapshot. If either time window is missing, report the historical access path as unknown. Matching IDs alone only identify a cache candidate. Follow the [slow request procedure](../slow-requests.md) before attributing operators.

Identify the access path, filters, join order and method, estimated cardinality, sorting, aggregation, and partition pruning only when those properties are present in the target plan. Plan labels and fields can change between OceanBase releases.

Treat estimates as estimates. A lower estimated cost does not prove lower latency, resource use, or better concurrency.

Trace evidence in this order:

1. confirm that the plan is for the exact statement and representative bind shape;
2. identify the row-producing access path and predicates actually applied there;
3. compare estimated rows between operators to locate unexpected expansion or filtering;
4. inspect join order and method in the context of cardinality, not by a fixed preference;
5. identify sorting, aggregation, duplicate elimination, repeated execution, and data movement that the query contract may not require;
6. check whether intended partition pruning and index ranges are visible;
7. compare estimates with observed rows or runtime evidence when available.

## Common Evidence Patterns

- **Unexpected scan:** check whether the predicate matches a useful leading index expression, bind and column types align, and the expected result is selective. A scan may still be correct for a large result fraction or small table.
- **Cardinality error:** compare estimated and observed rows, value skew, correlated predicates, and statistics evidence before changing the SQL or schema.
- **Join expansion:** verify relationship cardinality, missing predicates, duplicate-producing joins, and intermediate row counts before adding `DISTINCT`.
- **Sort or aggregation pressure:** verify whether the order/group is required and whether an access path can satisfy it without breaking more important filters.
- **Missing pruning:** compare the written predicate with the actual partition key expression and its type.
- **Hot bind:** test multiple representative values; one fast bind does not characterize a skewed workload.

## Candidate Changes

Prefer the smallest change that addresses observed evidence:

- correct a predicate or data-type mismatch;
- make filtering or pruning possible;
- remove unnecessary repeated work;
- rewrite a query without changing results;
- add or adjust an index with measured workload justification;
- refresh or correct optimizer evidence only through a version-supported workflow.

Do not start by forcing a hint or index. Verify correctness first, then compare baseline and candidate under the same conditions.

Prioritize candidates by confidence, expected benefit, semantic risk, write/storage cost, and rollout reversibility. Change one material factor at a time when practical so the measurement remains attributable.

## Before and After

Use the offline [change validation](change-validation.md) card to compare correctness and performance. Preserve the original plan and measurements, document cache and concurrency assumptions, and include regressions for non-target statement shapes that share the table or index.

## Requires Version-matched Documentation

Verify the exact `EXPLAIN` form, plan operators, optimizer hints, statistics commands, monitoring views, plan-cache behavior, and parallel-execution controls against the target release before recommending or executing them.
