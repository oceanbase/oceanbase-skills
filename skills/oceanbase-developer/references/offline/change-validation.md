# Offline Core: Change Validation

Use this card to validate generated or optimized SQL, schema changes, indexes, and application integration before rollout. It defines evidence and comparison principles, not product-specific deployment commands.

## Correctness Baseline

Before performance work, preserve a trusted baseline:

- representative inputs, including null, empty, duplicate, boundary, and skewed values;
- expected rows, ordering, precision, and affected-row counts;
- relevant schema, constraints, compatibility mode, and version;
- transaction and concurrency expectations.

Compare result sets using business keys and value semantics, not presentation order unless order is part of the contract.

## Performance Comparison

Keep baseline and candidate conditions comparable:

- same SQL intent and representative bind distribution;
- same data snapshot or documented data difference;
- same concurrency, warm/cold-cache assumption, timeout, and measurement window;
- plan output, latency distribution, rows examined/returned when available, resource use, and error rate;
- enough repetitions to distinguish signal from one-off noise.

A lower estimated cost, one faster run, or an index appearing in a plan is not sufficient acceptance evidence.

## Schema and Index Rollout

Record:

1. affected tables, queries, writers, and constraints;
2. expected storage and write amplification;
3. locking and availability questions requiring exact-version verification;
4. preflight checks and success criteria;
5. canary or staged rollout boundary;
6. rollback or forward-fix strategy;
7. post-change plan and service-level observations.

Do not remove an old index immediately after adding a replacement. First prove query coverage and constraint equivalence across the relevant workload.

## Regression Matrix

At minimum test:

- common and worst-case bind shapes;
- small, empty, and high-cardinality result paths;
- concurrent writers/readers when behavior can change under contention;
- retry and timeout paths;
- both old and new application versions during rolling deployment when applicable;
- supported OceanBase versions and compatibility modes claimed by the change.

## Acceptance Record

Return a compact record containing target identity, change identity, verified semantics, baseline and candidate measurements, remaining risks, approval boundary, and rollback trigger.

## Requires Version-matched Documentation

Verify online DDL guarantees, lock behavior, optimizer/statistics commands, plan-management features, monitoring views, replication implications, and rollback limitations for the exact release and mode.

## Enforce a new non-null field during a rolling deployment

1. Verify the exact ALTER against the target version, mode and existing column definition. Preserve its type, defaults and other attributes in the recovery plan.
2. Inventory every writer, including older instances, imports and background jobs. Test omitted values and explicit NULL independently. A default alone may cover only omitted values.
3. Backfill in committed, resumable batches. In a disposable fixture, let an old writer insert a lower key or reset an earlier row to NULL after its batch commits. Show that a scan starting after the checkpoint misses it.
4. Upgrade or fence every incompatible writer and drain in-flight transactions. A controlled pause must cover verification and enforcement. Do not reopen traffic to an incompatible writer.
5. Restart validation at the **beginning** of the keyspace. Repair NULLs in bounded idempotent batches **both behind and ahead of the last checkpoint**. Check the entire table for remaining NULLs under the write guarantee. A zero count above the checkpoint alone is insufficient.
6. Enforce the constraint only after the full check passes. Verify the resulting schema and old/new call paths. If DDL times out, inspect its actual state before retrying. Restore compatible writes before resuming traffic. Rehearse how to restore nullability before rolling back to writers that require it.
