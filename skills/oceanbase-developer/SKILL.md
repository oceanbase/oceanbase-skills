---
name: oceanbase-developer
description: Write OceanBase SQL in an application repository, review SQL changes in a PR, design schemas and indexes, and diagnose slow application requests. Use when building an application on OceanBase, writing or checking SQL, designing tables or indexes, interpreting EXPLAIN output, or improving query performance. Do not use for cluster deployment or OBD operations.
metadata:
  author: oceanbase
  version: "2.0.4"
---

# OceanBase Application Development

Use this entry point for application-facing database work after, or independently of, deployment. Route deployment and operational work to `oceanbase-deploy`; do not run OBD commands from this skill.

This release targets OceanBase CE 4.4.2.1 in MySQL mode for live application validation. Treat other versions and Oracle mode as unverified unless independent evidence is available.

## Establish the Target Context

Before producing nontrivial SQL or a compatibility claim, determine:

1. OceanBase version or version family;
2. tenant compatibility mode: MySQL or Oracle;
3. relevant table definitions, indexes, constraints, and representative data shape;
4. whether the user wants an explanation, generated SQL, a review, or execution against a live database.

Use read-only inspection when the user has already authorized access to a database. Otherwise ask only for the missing context that materially changes the answer. If version or mode remains unknown, state the assumption beside the output. Never silently combine MySQL-mode and Oracle-mode syntax.

Read [context and evidence](references/context-and-evidence.md) before making a syntax, compatibility, index-use, or performance claim. Search the bundled [offline catalog](references/offline-catalog.jsonl) first; load only the card or small set of cards matching the request. The offline set covers query construction, writes and transactions, data semantics, schemas and indexes, pagination and batching, application integration, SQL review, plan-led optimization, and change validation. Read [documentation sources](references/documentation-sources.md) when the catalog marks a topic as requiring exact-version evidence or the offline card is insufficient. Read [safety and execution](references/safety-and-execution.md) before any live database query or mutation. For project changes, use [project SQL tracing](references/project-sql.md), [framework mapping](references/framework-mapping.md), [pagination patterns](references/pagination-patterns.md), and the [verification loop](references/verification-loop.md). For latency work, use [request triage](references/request-triage.md) before entering SQL Audit.

## Route the Request

| Skill | Use when |
|---|---|
| [sql-writing](references/sql-writing.md) | Trace project SQL and MyBatis Mapper calls, or generate or adapt OceanBase DDL, DML, queries, transactions, expressions, functions, pagination, or application SQL. |
| [schema-design](references/schema-design.md) | Design or review tables, keys, constraints, partitions, and indexes for an application workload. |
| [sql-review](references/sql-review.md) | Review a diff and its reachable call paths, or check SQL for syntax, compatibility, correctness, unsafe mutations, maintainability, and likely performance risks. |
| [sql-optimization](references/sql-optimization.md) | Correlate a slow application request with tenant SQL Audit and cached plans, or analyze EXPLAIN or runtime evidence, diagnose access paths, and propose measurable query or index improvements. |

When a request spans multiple areas, use this order unless the user specifies another: understand the workload, design or inspect the schema, write or review the SQL, then optimize with an actual plan.

## Review only reachable changes

Before assigning severity, trace one concrete input from an existing caller through the changed code to a harmful effect. Exclude paths blocked by caller guards, hypothetical future callers and unstated business requirements. When asked for introduced, reachable defects only, omit speculative hardening advice. A clean review is a valid result.

## Roll out schema changes

For a new required field, read the [rolling deployment procedure](references/offline/change-validation.md#enforce-a-new-non-null-field-during-a-rolling-deployment). A late insert or update can leave NULLs **behind** a committed checkpoint. Stop incompatible writes, drain outstanding transactions, repair and verify the entire key range under that guarantee, then enforce the constraint. A tail-only scan must block rollout.

## Check performance claims

Separate the proposed design from observations. Without a representative plan or measurement, mark capacity, index choice, scan volume and speed **unknown**. Daily growth supports a row-count projection only. LIMIT bounds the result size. Neither establishes rows scanned, sustainable throughput or storage headroom. Report measured regressions without guessing their cause.

## Output Contract

Respect requested artifact counts and formats. If the user asks for one code block, keep verification steps in prose and provide just that block. For substantive work, return:

- **Target:** OceanBase version and compatibility mode, including explicit assumptions.
- **Result:** SQL, design, review findings, or optimization proposal.
- **Reasoning:** the workload or evidence supporting the result.
- **Compatibility evidence:** version-matched official documentation or inspected database metadata; mark anything not yet verified.
- **Verification:** safe commands or checks the user can run, including before/after measurements for performance work.
- **Execution boundary:** whether the output was only generated, read-only evidence was inspected, or an authorized mutation was executed.

Before sending a review, remove any finding whose own explanation says the trigger cannot reach the SQL. For request diagnosis, report the audit facts and plan attribution separately. If either the request interval or the cache lifetime is missing, write **historical access path unconfirmed**. Keep every scan or index name from the cache in a separate candidate section. Never state that the request used that operator or skipped an index based on matching identifiers alone.

Do not claim that SQL is supported merely because it works in upstream MySQL or Oracle. Do not claim a query is faster without comparable before-and-after evidence.
