# Design OceanBase Schemas and Indexes

Design from workload and data lifecycle evidence, not from isolated column lists.

## Required Inputs

Collect the target OceanBase version and compatibility mode, entity and consistency requirements, expected row counts and growth, main read/write statements, filter/join/order/group patterns, hot keys, retention needs, and availability constraints. If these are unavailable, produce a clearly labeled draft and list the decisions that remain open.

## Workflow

1. Read [context and evidence](context-and-evidence.md).
2. Read the offline [schema and index card](offline/schema-and-indexes.md), then model keys, constraints, nullability, defaults, precision, character semantics, and time behavior for correctness first.
3. Map the dominant access paths to candidate primary, unique, composite, covering, local, or global indexes.
4. Consider partitioning only when supported by data scale, pruning keys, lifecycle operations, or distribution needs. Partitioning is not a universal performance fix.
5. Check write amplification, storage, maintenance, uniqueness semantics, hotspot risk, and online-change impact.
6. Verify every OceanBase-specific or version-sensitive choice through [official documentation sources](documentation-sources.md).
7. Return DDL as a proposal. Execute only under [safety and execution](safety-and-execution.md).

For reviewing an existing branch or patch, start from [reviewing project diffs](project-sql.md#review-a-change).

## Index Rules

- Order composite-index columns from actual equality, range, join, ordering, grouping, and selectivity evidence; do not use a single fixed recipe.
- Treat a covering index as a workload-specific tradeoff, not a default.
- Identify redundant and prefix-overlapping indexes, but do not remove one without workload and constraint evidence.
- Do not claim an index will be selected without checking the final schema, statistics, predicates, bind shapes, and plan.
- Make partition-key and unique-key interactions explicit and version/mode verified.

## Check sizing assumptions

Keep arithmetic projections separate from capacity decisions. Compute expected rows over a stated retention period, then list missing evidence such as row and index sizes, tenant resources, skew, peak concurrency and measured write cost. Avoid saying a single table will handle the projected volume. Give a load test and a decision criterion. A top-N query can visit more than N rows even with a matching index.

## Output

Include assumptions, proposed DDL, each key/index purpose, expected read and write effects, unresolved risks, migration considerations, and verification queries or plan checks.
