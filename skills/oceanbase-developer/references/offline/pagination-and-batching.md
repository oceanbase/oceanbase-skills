# Offline Core: Pagination and Batching

Use this card to select a pagination or background-processing design while offline. Exact row-limiting syntax differs by compatibility mode and release; verify it before returning executable SQL.

## Stable Result Order

Pagination requires a deterministic total order. Add a unique tie-breaker after the user-visible sort keys. For example, a feed ordered by event time also needs a unique event identifier when multiple rows can share the same time.

Without a stable total order, rows can be repeated or skipped even when the SQL syntax is valid.

## Offset versus Keyset

Offset pagination can be appropriate for small, shallow, user-selected pages. Its cost and consistency can degrade for deep pages because earlier rows still influence the result.

Keyset pagination continues after the last ordered key from the previous page. It usually fits sequential navigation and large data sets better, but it requires:

- an order whose values can be carried in a continuation token;
- a lexicographically correct continuation predicate;
- explicit ascending/descending and null behavior;
- an index and partition strategy that supports the chosen order;
- a policy for rows inserted, deleted, or updated between requests.

Treat a continuation token as opaque application state. Bind its values; never paste decoded values into SQL text.

## Bounded Backfills and Jobs

For maintenance or migration work:

1. choose an immutable or monotonic resume key where possible;
2. read a bounded ordered key range;
3. update only that range;
4. record the committed high-water mark separately from the attempted one;
5. make a repeated batch safe or detectable;
6. stop on abnormal affected counts, latency, or error rate.

Avoid “process everything not yet marked” without a deterministic claim/resume model; concurrent workers can overlap or starve rows.

A committed checkpoint records progress. Later writes can still change earlier keys. Before tightening a constraint, follow the [rolling deployment checks](change-validation.md#enforce-a-new-non-null-field-during-a-rolling-deployment) over the full key range after incompatible writes stop.

## Consistency Contract

State whether pagination is a live view, a stable snapshot, or best-effort navigation. A live view naturally reflects concurrent changes; a stable snapshot may require product-specific transaction or read semantics. Do not promise snapshot behavior from pagination syntax alone.

## Requires Version-matched Documentation

Verify row-limiting syntax, tuple or compound comparisons, null ordering, snapshot/read semantics, locking clauses, parallel DML, and online-backfill constraints for the exact OceanBase version and mode.
