---
name: oceanbase-sql-writing
description: Implement project SQL in migrations, repositories and MyBatis mappers, or generate, translate, or explain application SQL for OceanBase in MySQL or Oracle compatibility mode. Use for DDL, DML, queries, joins, transactions, functions, pagination, upserts, and adapting application SQL to OceanBase. Do not use for deployment or unverified cross-mode syntax claims.
metadata:
  author: oceanbase
  version: "0.2.0"
---

# Write OceanBase SQL

Generate application SQL that is explicit about its target OceanBase version and tenant compatibility mode.

## Workflow

1. Read [context and evidence](../references/context-and-evidence.md).
2. Identify the application intent, inputs, expected result shape, version, and compatibility mode.
3. Inspect or request only the relevant table definitions, keys, indexes, and constraints.
4. Search the shared [offline catalog](../references/offline-catalog.jsonl). Load the matching cards for query construction, writes, data types, pagination, or application integration instead of loading the whole offline set. Consult [official documentation sources](../references/documentation-sources.md) for anything mode-sensitive, version-sensitive, OceanBase-specific, or marked as requiring online verification.
5. Produce parameterized SQL where application input is involved. Keep identifiers separate from values; bind variables cannot substitute for identifiers.
6. Explain assumptions, transaction scope, expected cardinality, and any required index or constraint.
7. Provide a small verification case. Do not execute unless separately authorized under [safety and execution](../references/safety-and-execution.md).

For repository changes, use [project SQL and call paths](../references/project-sql.md) to locate the active schema and Mapper, preserve the application contract and exercise its normal entry point.

## Generation Rules

- Never silently mix MySQL-mode and Oracle-mode syntax, functions, quoting, pagination, date arithmetic, or upsert behavior.
- Prefer clear, maintainable SQL over dialect tricks. Avoid `SELECT *` in application-facing queries unless the user explicitly needs every column.
- Name columns in `INSERT`, and make null, default, collation, time-zone, and precision assumptions explicit when they affect correctness.
- Preserve transactional correctness. If multiple statements must be atomic, state the transaction boundary and failure behavior.
- Do not interpolate untrusted values. Use the target driver or framework's bind syntax in code examples.
- When translating SQL, separate syntax translation from semantic equivalence. Flag source behavior that lacks proved OceanBase equivalence.

## Output

Return the target context, the SQL, bind definitions or example parameter shapes, concise reasoning, official evidence for non-obvious syntax, and safe verification steps. Label unverified syntax rather than guessing.

