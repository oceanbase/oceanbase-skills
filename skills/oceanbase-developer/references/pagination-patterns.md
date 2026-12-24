# Reusable keyset pagination patterns

These patterns are SQL-shaped, not copy-paste DDL or a dialect claim. Verify comparison, row-limiting, NULL-order, and read-consistency syntax for the target OceanBase version and mode before execution.

## Same-direction composite key

For `created_us DESC, id DESC`, continue with:

```sql
WHERE account_id = ? AND state = ?
  AND (created_us < ? OR (created_us = ? AND id < ?))
```

Keep every comparison direction aligned with its sort direction. Bind in this order: authorized account, requested state, cursor timestamp, the same timestamp again, then cursor ID. Consider an index on `(account_id, state, created_us, id)` and verify its use with the actual plan. Keep the parentheses around the complete continuation predicate. The mixed-direction example below uses the same bind order.

## Mixed-direction composite key

For `created_us DESC, id ASC`, continue with:

```sql
WHERE account_id = ? AND state = ?
  AND (created_us < ? OR (created_us = ? AND id > ?))
```

Expand each tie manually. Do not apply a fixed tuple direction after reversing only one component. Encode direction in the cursor and reject a cursor built for another order.

## Nullable sort key

Decide the user-visible NULL order and verify it for the target mode. Make the unique tie-breaker non-null so the total order stays deterministic. If the sort key can be NULL, express continuation with explicit `IS NULL` and `IS NOT NULL` branches, or a verified equivalent expression, instead of assuming NULL comparisons behave like a value.

## Cursor binding

Sign the cursor or wrap it with authenticated, versioned metadata. Include the sort contract, sort values, and unique tie-breaker. On decode, bind values, enforce the original tenant and filter, and reject an unknown contract. A client-supplied page number or unsigned decoded value is not authorization.

## Reverse traversal

Build the previous-page cursor from the first row on the current page. For display order `created_us DESC, id DESC` and non-null keys, keep the same account and state predicates and apply `(created_us > ? OR (created_us = ? AND id > ?))`. Query in `created_us ASC, id ASC`, apply the page limit in that order, then reverse the returned rows for display. For mixed directions, invert each comparison and sort direction. With nullable keys, also invert the explicit NULL placement and use NULL-aware predicates. Verify a round trip across at least three pages with tied keys.

## Concurrency

State whether concurrent inserts, deletes, and sort-key updates are visible. A live feed can return newly inserted rows that sort after the cursor. Rows that sort ahead of the cursor can appear on a fresh first page. A stable report needs an explicit snapshot or as-of contract bound to its cursor. Test a concurrent insert between pages on every supported traversal direction.
