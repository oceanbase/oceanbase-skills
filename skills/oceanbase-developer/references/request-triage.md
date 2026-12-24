# Triage an application request before changing SQL

Start from the slow operation's own measurements. Do not infer a SQL problem from total request latency or a SQL ID alone. If the caller lacks reliable timing, ask first for a bounded trace or endpoint timing record for the affected request and time window.

## Triage order

1. Compare the application request total with its database spans and non-database work. Confirm units and whether spans overlap. Separate repeated calls and application-side work before assigning database time.
2. If connection acquisition dominates, inspect pool active/idle counts, waiters, acquisition timeout, held-connection time, and transaction or statement timeouts. Resolve pool sizing, long-held connections, or a downstream dependency before proposing SQL changes.
3. If the database span is mostly wait time before execution, gather lock, queue, concurrency, and tenant resource evidence for that session and time window. Name the wait category from supported system views. Do not translate a generic timeout message into an index conclusion.
4. If network or remote-call time dominates, separate network round trips and RPC counts from server execution time. Confirm the actual call pattern and required semantics before batching calls.
5. If database execution time remains material, enter SQL Audit matching with [slow-request diagnosis](slow-requests.md), then correlate the cached plan before interpreting operators.
6. If no database time is material, stop before SQL optimization and report the non-database bottleneck with the evidence and missing measurements.

## Minimal evidence to request

Ask for a redacted export with request ID, endpoint, tenant, timezone-qualified time window, total duration, connection-acquisition duration, database-call durations, retry and row counts, and trace or SQL IDs when present. For a database-side review, request the same tenant plus the SQL Audit and plan-cache fields described in [slow-request diagnosis](slow-requests.md).

Avoid raw bind values, credentials, SQL text, and customer identifiers unless a documented redaction policy permits them. Preserve pseudonymous IDs consistently across exports so separate files can still be correlated.
