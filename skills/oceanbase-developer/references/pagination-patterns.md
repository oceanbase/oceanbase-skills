# Reusable keyset pagination patterns

These patterns are SQL-shaped, not copy-paste DDL or a dialect claim. Verify comparison, row-limiting, NULL-order, and read-consistency syntax for the target OceanBase version and mode before execution.

## Same-direction composite key

For `created_us DESC, id DESC`, continue with:

```sql
WHERE created_us < ? OR (created_us = ? AND id < ?)
```

Keep every comparison direction aligned with its sort direction. Carry both values in the cursor and bind both in predicate order. An index supporting `(created_us, id)` can serve the common scope filter plus this order, subject to the actual plan.

## Mixed-direction composite key

For `created_us DESC, id ASC`, continue with:

```sql
WHERE created_us < ? OR (created_us = ? AND id > ?)
```

Expand each tie manually. Do not apply a fixed tuple direction after reversing only one component. Encode direction in the cursor and reject a cursor built for another order.

## Nullable sort key

Decide the user-visible NULL order and verify it for the target mode. Make the unique tie-breaker non-null so the total order stays deterministic. If the sort key can be NULL, express continuation with explicit `IS NULL` and `IS NOT NULL` branches, or a verified equivalent expression, instead of assuming NULL comparisons behave like a value.

## Cursor binding

Sign the cursor or wrap it with authenticated, versioned metadata. Include the sort contract, sort values, and unique tie-breaker. On decode, bind values, enforce the original tenant and filter, and reject an unknown contract. A client-supplied page number or unsigned decoded value is not authorization.

## Reverse traversal

For a bounded backward page, derive an inclusive window from the next cursor using the opposite strict comparison, then re-sort the fetched page for display. Reverse traversal needs its own contract, cursor, and tests. Arbitrary page N is an offset problem, not a cursor problem.

## Concurrency

State whether concurrent inserts, deletes, and sort-key updates are visible. A live feed may show a newly inserted row before the cursor when it belongs to the forward result. A stable report needs an explicit snapshot or as-of contract bound to its cursor. Test a concurrent insert between pages on every supported traversal direction.
