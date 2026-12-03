---
name: oceanbase-developer
description: Route application-development work for OceanBase SQL, schema and index design, SQL review, and execution-plan optimization. Use when building an application on OceanBase, writing or checking SQL, designing tables or indexes, interpreting EXPLAIN output, or improving query performance. Do not use for cluster deployment or OBD operations.
metadata:
  author: oceanbase
  version: "0.1.0"
---

# OceanBase Application Development

Use this entry point for application-facing database work after, or independently of, deployment. Route deployment and operational work to `oceanbase-deploy`; do not run OBD commands from this skill.

## Establish the Target Context

Before producing nontrivial SQL or a compatibility claim, determine:

1. OceanBase version or version family;
2. tenant compatibility mode: MySQL or Oracle;
3. relevant table definitions, indexes, constraints, and representative data shape;
4. whether the user wants an explanation, generated SQL, a review, or execution against a live database.

Use read-only inspection when the user has already authorized access to a database. Otherwise ask only for the missing context that materially changes the answer. If version or mode remains unknown, state the assumption beside the output. Never silently combine MySQL-mode and Oracle-mode syntax.

Read [context and evidence](references/context-and-evidence.md) before making a syntax, compatibility, index-use, or performance claim. Search the bundled [offline catalog](references/offline-catalog.jsonl) first; load only the card or small set of cards matching the request. The offline set covers query construction, writes and transactions, data semantics, schemas and indexes, pagination and batching, application integration, SQL review, plan-led optimization, and change validation. Read [documentation sources](references/documentation-sources.md) when the catalog marks a topic as requiring exact-version evidence or the offline card is insufficient. Read [safety and execution](references/safety-and-execution.md) before any live database query or mutation.

## Route the Request

| Skill | Use when |
|---|---|
| [sql-writing](sql-writing/SKILL.md) | Generate or adapt OceanBase DDL, DML, queries, transactions, expressions, functions, pagination, or application SQL. |
| [schema-design](schema-design/SKILL.md) | Design or review tables, keys, constraints, partitions, and indexes for an application workload. |
| [sql-review](sql-review/SKILL.md) | Check SQL for syntax, compatibility, correctness, unsafe mutations, maintainability, and likely performance risks. |
| [sql-optimization](sql-optimization/SKILL.md) | Analyze EXPLAIN or runtime evidence, diagnose access paths, and propose measurable query or index improvements. |

When a request spans multiple areas, use this order unless the user specifies another: understand the workload, design or inspect the schema, write or review the SQL, then optimize with an actual plan.

## Output Contract

For substantive work, return:

- **Target:** OceanBase version and compatibility mode, including explicit assumptions.
- **Result:** SQL, design, review findings, or optimization proposal.
- **Reasoning:** the workload or evidence supporting the result.
- **Compatibility evidence:** version-matched official documentation or inspected database metadata; mark anything not yet verified.
- **Verification:** safe commands or checks the user can run, including before/after measurements for performance work.
- **Execution boundary:** whether the output was only generated, read-only evidence was inspected, or an authorized mutation was executed.

Do not claim that SQL is supported merely because it works in upstream MySQL or Oracle. Do not claim a query is faster without comparable before-and-after evidence.

