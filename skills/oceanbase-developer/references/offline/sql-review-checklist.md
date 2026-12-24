# Offline Core: SQL Review Checklist

Use this card for a repeatable review when the exact OceanBase documentation is temporarily unavailable. Mark compatibility findings as provisional until checked against the target release and mode.

## 1. Target and Intent

- Is OceanBase version and MySQL/Oracle compatibility mode known?
- Is the expected result shape or write effect stated?
- Are DDL, indexes, constraints, representative bind shapes, and data scale available?
- Is the request review-only, read-only inspection, or authorized execution?

## 2. Correctness

- Do joins preserve the intended row grain, including missing and duplicate relationships?
- Are null, empty value, comparison, collation, time-zone, precision, and rounding semantics intentional?
- Is ordering deterministic wherever callers rely on it?
- Are aggregation, grouping, and duplicate elimination semantically justified?
- Do subqueries return the expected cardinality?
- Do writes preserve constraints and verify affected-row counts?
- Is the transaction boundary aligned with the business invariant?

## 3. Safety and Security

- Are values bound rather than concatenated?
- Are dynamic identifiers allowlisted?
- Are `UPDATE` and `DELETE` predicates bounded and reviewable?
- Could a missing bind, empty list, or optional filter broaden the operation?
- Are secrets and sensitive values excluded from SQL, comments, logs, and evidence?
- Does the proposed rollout include validation and recovery?

## 4. Compatibility

- Does every function, expression, data type, quote style, pagination form, conflict-handling clause, and hint match the target mode?
- Is any behavior assumed only because upstream MySQL or Oracle supports it?
- Are reserved words, identifier case, implicit conversions, and driver bind types checked?
- Are OceanBase-specific limitations backed by version-matched evidence?

## 5. Likely Performance Risks

- Are filtered/joined columns wrapped in avoidable functions or cross-type conversions?
- Can the candidate index serve equality, range, join, ordering, or grouping requirements in the actual column order?
- Is a full scan expected and acceptable for this data scale?
- Does the query request unnecessary rows, columns, large objects, sorts, or duplicate elimination?
- Does pagination remain bounded at deep positions?
- Can partition pruning occur from the written predicate?
- Are correlated or repeated computations justified?

These are risk indicators, not proof. Require an actual plan and measurement for definitive performance findings.

## 6. Maintainability and Operability

- Are names and aliases meaningful and columns qualified where needed?
- Can an operator identify the statement shape without exposing data?
- Are timeout, retry, and unknown-commit outcomes handled?
- Are assumptions, accepted tradeoffs, and verification steps recorded?

## Finding Format

For a diff review, exclude inputs stopped by existing caller guards. Require a concrete caller, introduced change and demonstrated impact before assigning severity. Report severity, confidence, affected fragment, consequence, minimal correction, and required validation. Separate blockers from optional readability suggestions.

## Requires Version-matched Documentation

Verify mode-specific syntax, functions, reserved words, error behavior, DDL locking/online behavior, and optimizer claims using the exact-version source workflow.
