# Offline Core: Application Integration

Use this card for database-access design that does not depend on an exact driver release. Verify every connection property, failover option, error code, and session setting against the selected OceanBase-compatible driver and server version.

## Query Interface

- Use prepared or parameterized statements for values. Validate identifiers against an allowlist because bind variables do not replace table, column, direction, or keyword tokens.
- Centralize SQL text or generated-query logic so review and observability can identify a stable statement shape.
- Map result columns explicitly and tolerate only intended schema evolution.
- Bound list sizes, request result counts, and payload sizes at the service boundary.

## Connections and Pools

- Bound pool size from service concurrency, database capacity, and measured wait time; “one connection per request” is not a sizing rule.
- Define connect, acquire, statement, transaction, and overall request timeouts separately where the driver supports them.
- Validate a connection before reuse according to the driver's supported mechanism.
- Reset or avoid leaked session state when pooled connections return to the pool.
- Close results, statements, and connections in every success and failure path.

## Transactions

Choose one transaction owner. Avoid mixing framework-managed and manual commit logic. Propagate cancellation and rollback on every exceptional path, while treating an interrupted commit as an unknown outcome until reconciled.

## Retries

Retry only errors explicitly classified as transient for the exact driver/server combination. Use bounded attempts, backoff, jitter, and an overall deadline. Retry the whole transaction rather than an arbitrary suffix only when the operation is idempotent and external side effects are coordinated.

Never classify an error as retryable from its English message alone. Record the structured error identity without logging credentials or sensitive bind values.

## Observability

Capture a stable statement fingerprint or operation name, duration, rows returned/affected, retry count, pool wait, timeout category, and trace correlation. Keep raw SQL and binds out of logs unless a redaction policy explicitly permits them.

Measure percentile latency and error rate by statement shape. A healthy average can hide a hot bind value or overloaded pool.

## Requires Version-matched Documentation

Verify supported drivers and versions, URL/DSN properties, TLS, authentication, failover and load-balancing options, server error codes, session variables, cancellation behavior, and affected-row semantics against official documentation.

## Reconcile a lost commit acknowledgement

For an order-creation method, persist a caller-stable operation key and a unique constraint in the same transaction as the order. Persist or compare the canonical request identity so a reused key with a different payload yields a conflict. If the connection closes during commit, discard the connection and reconcile through an authoritative read using the same key. A missing row from one read can race the original commit or reflect read lag. A bounded retry must carry the original key and still rely on the unique constraint. Resolve duplicate-key results by reading the existing operation and checking its payload. Return the original order identity on a match. Coordinate external effects separately, for example through a transactional outbox and an idempotent consumer. Exercise a committed request whose reply is lost and a request that rolled back before retry. Both should converge on one durable order.
