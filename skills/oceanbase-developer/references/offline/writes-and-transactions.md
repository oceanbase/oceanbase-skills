# Offline Core: Writes and Transactions

Use this card to design ordinary application writes while offline. Verify mode-specific conflict handling, locking, isolation, and transaction commands against the exact OceanBase release before producing executable syntax.

## Conservative Statement Shapes

```sql
INSERT INTO table_name (business_key, value_column, created_at)
VALUES (:business_key, :value_column, :created_at);

UPDATE table_name
SET value_column = :new_value,
    version_column = version_column + 1
WHERE business_key = :business_key
  AND version_column = :expected_version;

DELETE FROM table_name
WHERE business_key = :business_key;
```

Named placeholders are schematic. Adapt them to the target driver. Name inserted columns, bind all values, and verify the affected-row count.

## Transaction Boundary

Define the invariant before choosing the boundary:

- which reads and writes must succeed or fail together;
- who owns commit and rollback: application service, framework, or stored program;
- how long locks or conflicting work may be held;
- what response is safe when commit outcome is unknown;
- whether retries can repeat external side effects.

Keep transactions as short as correctness allows. Do not hold a database transaction open while waiting for user input, remote HTTP calls, queues, or long computations.

## Concurrency and Idempotency

- Prefer a database-enforced primary or unique key for business uniqueness.
- For read-modify-write flows, compare the expected version and advance it atomically in the same `UPDATE`, as above. Use a unique business key and a non-null integer version initialized on insert; every writer participating in this protocol must advance the version, including writes that leave the business value unchanged. Size the version type for its expected lifetime and handle exhaustion rather than wrapping or resetting it.
- Require exactly one affected row for success. Zero rows means a stale version or a missing record: re-read and reconcile the business operation before a bounded retry. Do not remove the version predicate or silently replace the expected version to force success. More than one affected row violates the key assumption and must fail the operation.
- Give retryable operations a stable idempotency key or a uniqueness rule. “Retry the whole transaction” is unsafe when the transaction also triggers non-database side effects.
- Treat timeouts and lost connections as an unknown-outcome case until the application can prove whether commit occurred.
- Separate duplicate-request handling from the database's mode-specific duplicate-key syntax.

Scope downstream deduplication keys to the same business identity. An account-local order ID alone can collide across accounts. For a lost commit reply use the [application reconciliation procedure](application-integration.md). Treat a unique-key conflict as a result to reconcile, and verify the driver's error or affected-row behavior.

## Batches

- Use bounded batches sized from measured latency, lock duration, payload size, and log pressure.
- Preserve deterministic input identity so a failed batch can be retried or reconciled.
- Validate per-row or per-batch affected counts; do not assume partial failure behavior.
- Commit at a boundary that preserves the business invariant. Smaller commits improve recoverability but may expose partial progress.

## Mutation Safety

Before an `UPDATE` or `DELETE`, review the exact predicate, expected rows, key coverage, transaction scope, and recovery path. For a production change, first run an authorized bounded read using the same predicate or an equivalent key list. Never add a broad mutation merely because the user asked to “fix all rows.”

## Requires Version-matched Documentation

Verify upsert, merge, replace, duplicate handling, row-locking clauses, isolation levels, savepoints, distributed transaction behavior, affected-row semantics, and driver error classification against the exact version and compatibility mode.
