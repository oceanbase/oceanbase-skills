# Safety and Execution Boundary

## Authorization

Generating, reviewing, or explaining SQL does not authorize its execution. Read-only inspection of a user-supplied database is allowed only when the user has placed that database in scope and provided an approved connection path. DDL, DML, statistics changes, session/global setting changes, and index creation or removal require explicit execution authorization.

Before an authorized mutation, show:

- target tenant/database and affected objects;
- exact SQL or a bounded description when protected input is involved;
- locking, availability, replication, storage, and rollback implications that are known;
- validation and recovery steps.

Never turn `DROP`, `TRUNCATE`, unrestricted `DELETE`/`UPDATE`, constraint removal, partition removal, or index removal into a default repair.

## Credentials and Data

Use an existing protected connection mechanism, environment variable, client configuration, or secret manager. Do not ask the user to paste passwords, tokens, private keys, or credential-bearing URIs into chat. Do not print secrets, full production rows, or sensitive bind values in evidence.

## Query Safety

Start with metadata or bounded read-only statements. Avoid unbounded scans on production merely to collect evidence. Use `EXPLAIN` before runtime execution when it can answer the question, and ask before running expensive diagnostics or representative workloads.

## Change Validation

For SQL or index changes, preserve the baseline and verify correctness before performance. Use representative bind shapes and data distribution. An optimization is complete only when the user-requested correctness and performance acceptance criteria are met, or when the remaining uncertainty is explicitly reported.

