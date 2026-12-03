---
name: oceanbase-sql-review
description: Review OceanBase application SQL for compatibility, correctness, safety, maintainability, and likely performance risks. Use for pre-merge SQL review, migration review, unsafe UPDATE or DELETE checks, implicit conversions, function compatibility, and query-quality findings.
metadata:
  author: oceanbase
  version: "0.1.0"
---

# Review OceanBase SQL

Review the supplied statement without executing it unless the user separately authorizes database access.

## Workflow

1. Read [context and evidence](../references/context-and-evidence.md).
2. Establish version, compatibility mode, schema, constraints, indexes, and expected semantics. Search the [offline catalog](../references/offline-catalog.jsonl) and use its review checklist plus only the domain cards relevant to the supplied SQL.
3. Review in this order:
   - syntax and OceanBase compatibility;
   - correctness, null behavior, duplicates, ordering, precision, collation, and transaction semantics;
   - mutation safety and affected-row scope;
   - likely access-path risks, including implicit casts, non-sargable predicates, missing pruning, unnecessary sorts, and repeated work;
   - maintainability, parameterization, and observability.
4. Verify mode- or version-sensitive findings with [official documentation sources](../references/documentation-sources.md).
5. Rank findings by impact and confidence. Do not present style preferences as correctness failures.

## Finding Format

For each actionable finding, include:

- severity: blocker, high, medium, or low;
- confidence: verified, likely, or hypothesis;
- affected SQL fragment;
- consequence in the target context;
- minimal correction;
- validation needed.

Call out unrestricted or unexpectedly broad mutations prominently. Do not execute a proposed correction under a review-only request; follow [safety and execution](../references/safety-and-execution.md).

If no actionable issue is found, say so and list the evidence limits, such as a missing schema, bind distribution, or plan.

