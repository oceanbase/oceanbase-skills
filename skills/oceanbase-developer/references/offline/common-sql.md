# Offline Core: Query Construction

Use this card when network documentation is unavailable and the request stays within the conservative SQL subset below. It is original guidance, not a copy of the OceanBase manuals.

## Scope and Shape

Start from the result contract: one row or many, required columns, duplicate behavior, deterministic order, and empty-result behavior. The following shape is intentionally conservative across MySQL and Oracle compatibility modes, subject to the target schema and data types:

```sql
SELECT column_a, column_b
FROM table_name
WHERE key_column = :key_value;

SELECT p.parent_id, p.display_name, c.status
FROM parent_table p
JOIN child_table c ON c.tenant_key = p.tenant_key AND c.parent_id = p.parent_id
WHERE p.tenant_key = :tenant_key
  AND c.status = :status
ORDER BY p.parent_id, c.child_id;
```

The join assumes parent identifiers are unique within each tenant. Use the full relationship key in the join and derive the tenant bind from the authorized application scope.

The `:name` tokens are schematic bind placeholders. Adapt them to the application's driver; do not assume that a specific placeholder style is valid for both compatibility modes or every client library.

## Safe Offline Decisions

- Name application-facing columns instead of using `SELECT *`.
- Bind values instead of concatenating user input.
- Make ordering explicit when result order affects application behavior.
- Review null, collation, time-zone, numeric precision, and duplicate-row behavior against the actual schema.
- Qualify columns in multi-table queries and join on declared or well-understood relationships.
- Use `IS NULL` and `IS NOT NULL` for null tests. Do not assume that ordinary comparison treats null as a value.
- Choose `JOIN` when columns from matching rows are required; choose `EXISTS` when the requirement is only “at least one related row exists.” Verify both semantics and plan before rewriting one as the other.
- Aggregate only after defining the intended grouping grain. Every selected non-aggregate expression must be compatible with that grain and the target mode.
- Treat `DISTINCT` as a result-semantic choice, not a routine fix for an incorrect join.
- Avoid applying a function or cross-type conversion to a filtered column unless the business rule requires it; it can change semantics and access-path choices.

## Predicate Review

For every predicate, identify:

1. the column type and nullability;
2. the bind type supplied by the driver;
3. whether equality, range, prefix, or membership semantics are intended;
4. expected selectivity for representative bind shapes;
5. whether the predicate preserves a usable index or partition key expression.

An empty collection must be handled by application logic or a verified SQL form; do not emit an invalid or semantically surprising `IN` list. For optional filters, prefer constructing a small set of parameterized statement shapes over a single catch-all predicate whose selectivity changes radically.

## Aggregation and Ordering

- State whether duplicate input rows are meaningful before selecting `COUNT(*)`, `COUNT(column)`, or a distinct aggregate.
- Separate filtering before aggregation (`WHERE`) from filtering groups (`HAVING`).
- Add a unique tie-breaker to user-visible ordering when pagination or repeatability matters.
- Do not depend on physical row order, index order, or a nested query's order unless the final query contract and target syntax guarantee it.

## Requires Version-matched Documentation

Do not answer from this card alone when the request depends on:

- common-table expressions, recursive queries, window functions, or set-operator edge cases;
- pagination syntax or locking clauses;
- JSON, vector, spatial, full-text, AI, or procedural SQL;
- generated columns, advanced constraints, sequences, or identity behavior;
- optimizer hints or OceanBase-specific functions;
- mode-specific quoting, date arithmetic, implicit conversion, or error behavior.

For those topics, use the exact-version documentation workflow in [documentation sources](../documentation-sources.md). If it is unavailable, return a clearly labeled draft and the smallest verification step.
