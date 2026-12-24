# Diagnose one slow application request

## Start from the application

Accept an endpoint, a bounded time window with timezone, and sanitized timing or trace data. Identify the operation, tenant, database version/mode, connection acquisition, database calls and application work. Respect units and overlapping spans. Account for repeated calls, retries and work outside the database. If most elapsed time was spent acquiring a connection, report that observation and request pool saturation/hold-time evidence before proposing SQL changes.

An application request ID, full-link tracing ID, database TRACE_ID and SQL_ID identify different things. Follow a recorded correlation, which may map one request to several calls. A SQL_ID identifies a statement shape shared by executions. A timestamp is a search boundary and can match concurrent executions.

## Find the matching execution

Work from a redacted export or an authorized read in the business tenant. Check the actual field names for the target. In the documented 4.4.2 MySQL mode workflow, look in oceanbase.GV$OB_SQL_AUDIT for the narrow time window and, when available, database TRACE_ID and SQL_ID. Fetch a bounded result with only the tenant, request time, trace, SQL ID, observer address/port, plan ID, elapsed/execute time, waits and rows/RPC counts needed for the question. Prefer placeholders or consistently anonymized identifiers in shared evidence. Preserve equality across exports. Collect neither raw SQL text nor bind values by default.

Distinguish the client execution from internal, retried or distributed subrequests using the fields available on that release. Keep plausible candidates when the evidence matches several rows. State what would disambiguate them. If audit history expired or the account cannot read it, use the measured application spans and ask the DBA for the missing fields from that tenant/window. A missing row does not establish that no query ran.

The [bounded MySQL-mode trace lookups](mysql-4.4.2-request.sql) use JDBC positional binds. If only the SQL ID is known, use the [bounded SQL-ID lookup](mysql-4.4.2-sql-id.sql) and report every plausible candidate within the window. Reaching the row cap means the search may be incomplete.

Use an authorized diagnostic account for audit and plan views. A dedicated application account is sufficient to reproduce a request, but does not imply access to tenant-wide diagnostic tables. Keep diagnostic access separate from ordinary application traffic and identify the role used in the report.

## Link to the observed plan

Keep the identity of the audit row distinct from the lifetime of a cached operator tree. Even an exact trace, server and plan ID match leaves historical operator attribution open if a timestamp is missing. In that case say “cached candidate” and ask for time evidence. Calling the operator confirmed and then adding a caveat about missing times is contradictory.

Take tenant, observer address and port, SQL_ID and PLAN_ID from the selected audit row. Check that exact combination against GV$OB_PLAN_CACHE_PLAN_STAT. Compare the request interval against FIRST_LOAD_TIME and LAST_ACTIVE_TIME after converting timestamps to a common timezone and microsecond precision. A cold request can generate its plan after the request begins. Use IS_HIT_PLAN to distinguish observed hits and misses. Treat incompatible times, missing timestamps, and unresolved matches as unconfirmed. Temporal compatibility supports the identity match. Inspect the matching operators in GV$OB_PLAN_CACHE_PLAN_EXPLAIN on the same tenant and server using the columns supported on that version. A plan ID from a different node or an arbitrary latest plan for the SQL ID can describe another execution. Cache eviction or server restart can remove the matching plan. When unavailable, preserve the historical timings and mark the plan missing. Label a fresh EXPLAIN as a current estimate and report its own schema, session and bind context.

Compare database elapsed time, waits, execution, row counts and RPCs with the application spans. Timings can overlap and counts alone cannot prove network delay or a missing index. Name the evidence that supports the bottleneck, what is still unknown, the smallest next check and any candidate rewrite. Reuse the [comparison procedure](offline/change-validation.md). Test common and skewed inputs with equivalent results. If an index is selected but repeated latency measurements show no gain, report the observed measurements and defer rollout.

Version references for the 4.4.2 example are [SQL Audit fields and tenant scope](https://www.oceanbase.com/docs/common-oceanbase-database-cn-1000000005284886) and [locating cached plans](https://en.oceanbase.com/docs/common-oceanbase-database-10000000003450675). Use the [documentation source selection](documentation-sources.md) for another target.
