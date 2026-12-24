# Review OceanBase SQL

Review the supplied statement without executing it unless the user separately authorizes database access.

## Workflow

1. Read [context and evidence](context-and-evidence.md).
2. Establish version, compatibility mode, schema, constraints, indexes, and expected semantics. Search the [offline catalog](offline-catalog.jsonl) and use its review checklist plus only the domain cards relevant to the supplied SQL.
3. Review in this order:
   - syntax and OceanBase compatibility;
   - correctness, null behavior, duplicates, ordering, precision, collation, and transaction semantics;
   - mutation safety and affected-row scope;
   - likely access-path risks, including implicit casts, non-sargable predicates, missing pruning, unnecessary sorts, and repeated work;
   - maintainability, parameterization, and observability.
4. Verify mode- or version-sensitive findings with [official documentation sources](documentation-sources.md).
5. Rank findings by impact and confidence. Do not present style preferences as correctness failures.

For a change review, use [reviewing project diffs](project-sql.md#review-a-change) to compare base and head, trace callers, and locate each introduced finding on the diff.

## Decide what qualifies as a finding

For each suspected regression, establish all four facts before writing a finding.

1. Cite a changed line and explain what differed at the base revision.
2. Give an input allowed by the stated contract and identify a caller present in the reviewed code.
3. Follow the input through each guard. Stop at the first return or rejection. A mapper branch reachable only by bypassing that guard cannot establish a defect in this path.
4. Show a concrete incorrect result or violated requirement. An unknown capacity threshold or a different interpretation of the return value needs evidence before assigning severity.

Discard candidates that fail these checks. Keep capacity planning out of a defect-only review unless a supported input exceeds an established limit or there is a demonstrated regression. SQL size growing with a collection alone establishes neither. If the user asks only for reachable defects, leave out hypothetical callers and defense-in-depth suggestions entirely. If no candidate survives, state that clearly and name the controlling guard or remaining evidence limit.

## Finding Format

For each actionable finding, include:

- severity: blocker, high, medium, or low;
- confidence: verified, likely, or hypothesis;
- affected SQL fragment;
- consequence in the target context;
- minimal correction;
- validation needed.

Call out unrestricted or unexpectedly broad mutations prominently. Do not execute a proposed correction under a review-only request; follow [safety and execution](safety-and-execution.md).

If no actionable issue is found, say so and list the evidence limits, such as a missing schema, bind distribution, or plan.
