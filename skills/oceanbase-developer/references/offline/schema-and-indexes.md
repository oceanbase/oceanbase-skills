# Offline Core: Schema and Index Decisions

Use this card for an initial design when exact-version documentation is unavailable. Keep the output as a proposal until OceanBase-specific syntax and behavior are verified.

## Correctness First

- Define the table grain in one sentence: what makes one row distinct and how that identity behaves over time.
- Choose primary and unique keys from business identity and update behavior, not merely current row counts.
- Specify nullability, defaults, precision, scale, character semantics, and time-zone expectations.
- Keep foreign-key or application-enforced relationship assumptions explicit.
- Estimate row size, row growth, retention, write rate, and dominant access paths before selecting indexes or partitions.

## Key Decisions

- Prefer a stable, narrow primary key when it matches identity and access needs. If a generated surrogate is used, preserve business uniqueness with a separate constraint where required.
- Model tenant or account isolation explicitly. Every access path that must stay within a tenant should make that key visible in schema and query review.
- Avoid mutable natural values in relationships unless the update and cascade strategy is deliberate.
- A foreign key, unique constraint, and ordinary index serve different correctness purposes. Do not treat one as a substitute for another without target-version evidence.

## Query-driven Index Design

For each candidate index, record:

1. the exact queries it serves;
2. equality, range, join, ordering, and grouping columns;
3. expected selectivity and representative bind shapes;
4. whether avoiding lookup work justifies additional included key columns;
5. write, storage, maintenance, and rollout cost;
6. the plan evidence required before accepting it.

Column order must follow the actual workload. There is no universal rule that selectivity alone determines composite-index order.

Build a small workload matrix before proposing indexes:

| Statement shape | Equality keys | Range keys | Join keys | Order/group keys | Rows returned | Write frequency |
|---|---|---|---|---|---|---|
| One representative operation per row | Record actual columns | Record actual columns | Record actual columns | Record actual columns | Estimate or measure | Estimate or measure |

Use the matrix to justify each index. Then check:

- whether a leading prefix already exists;
- whether the index also enforces uniqueness;
- whether wide or large columns make it unnecessarily expensive;
- whether an added covering suffix saves enough lookup work to justify write and storage cost;
- whether skewed values or hot keys invalidate average selectivity assumptions;
- whether every application query includes the intended tenant, partition, or lifecycle key.

Do not remove an apparently redundant index until constraint semantics and observed workload coverage are proved equivalent.

## Partitioning Boundary

Use partitioning only when data scale, pruning, lifecycle management, or distribution requirements justify it. Verify partition syntax, supported key types, uniqueness interactions, and local/global index behavior against the exact OceanBase version and compatibility mode.

Record the proposed partition key, expected partition count and growth, pruning predicates, hot-key distribution, retention operation, and cross-partition query cost. A partition key that is absent from dominant predicates may increase work rather than reduce it.

## Change Planning

For an existing table, include data-quality prechecks, concurrent writer compatibility, application rollout order, backfill approach, index build/storage impact, validation criteria, and rollback or forward-fix strategy. DDL text alone is not a migration plan.

## Requires Version-matched Documentation

Always consult exact-version documentation before producing executable DDL for partitioning, local or global indexes, functional or generated-column indexes, full-text/vector/spatial indexes, online DDL behavior, or mode-specific data types and constraints.

