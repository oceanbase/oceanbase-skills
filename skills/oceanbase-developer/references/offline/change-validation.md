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

Check the exact version, mode, table and requested ALTER against the documented DDL support matrix. Inventory every writer, including older instances, imports and background jobs. Establish write compatibility for omitted values and explicit NULL before enforcing the constraint. A default alone may cover only omitted values. Backfill in committed, resumable batches with a stable key. Exercise an old writer inserting or updating a row behind an already committed checkpoint. An empty final scan alone leaves a race with the next write. Confirm all writers enforce the invariant or use a verified database-side guard or controlled write pause; then recheck, apply the constraint and verify old/new call paths. With outstanding incompatible writers, stop before the constraint change and report what must change for rollout to continue.
