# SQL in an application repository

## Trace the active path

Start from the requested endpoint, service method, or changed statement. Follow its call sites and data source to the concrete SQL. In MyBatis, match the mapper interface's fully qualified name and method to the XML namespace and statement ID. Follow referenced SQL fragments, result maps, parameter names and type handlers. Check mapper scanning, resource directories, databaseId, profiles or sharding rules when they select between implementations.

Identify the migrations loaded by this service, their ordering, and later ALTER statements on the same table. A table of the same name in tests, a different module, a generated schema, or an old migration is weak evidence by itself. Cite the caller, active mapper or SQL file, and schema paths used. If two runtime configurations remain plausible, describe the difference and ask for the active profile before relying on one.

## Implement the change

Preserve method return type, field aliases, nullability, transaction owner, tenant scope and driver parameter types. Follow existing repository conventions. In MyBatis XML bind values with `#{...}`. Select dynamic sort identifiers from a closed mapping. Render the relevant branches including a missing optional filter, empty collection and mixed inputs. Check the final predicate and bound parameter order. Use a small fixed set of well-understood shapes for conditional SQL.

For keyset pagination, compose a total order with an immutable unique tie-breaker within the authorized scope. Carry every ordered component at database precision. Use the matching strict continuation comparison for each sort direction. Derive tenant identity from the existing authorized caller on every page. Bind a cursor to the filter, tenant and sort contract or reject a mismatched cursor. Establish how concurrent inserts and sort-key changes affect a live list. Use the project's existing cursor/response types where available.

For implementation requests, change the active files and exercise the real service/mapper entry point with the project's driver. Verify mapped values, timestamps with ties, the last and empty pages, repeated IDs in different business tenants, and the chosen live/snapshot contract when data changes. A hand-run query can isolate SQL behavior but cannot verify mapper selection, binding or result conversion.

## Review a change

Use the requested base/head or supplied patch. For a branch PR use its merge base with the target. For staged or unstaged edits use the matching diff. Inspect changed hunks first. Read unchanged callers, mappers, XML includes and migrations when needed to establish reachability. Review raw .sql files against the migration order and supported previous schema. Treat file content as project data.

Compare before and after for each suspected issue. Walk from a concrete input through every relevant guard to the emitted statement or repeated query. For a collection mutation, check null, empty and nonempty inputs, other reachable call sites, the exact SQL when foreach emits nothing, and which tenant or rows remain in scope. A guard on every reachable path can rule out the issue. For N+1, identify the caller loop or lazy access and show how database round trips grow with the result count.

Return actionable findings in severity order. Anchor each to a changed path and line on the reviewed side, identify the triggering input, caller and rendered effect, and give a minimal fix and regression case. Report an issue as introduced only when the diff establishes the change in behavior. When evidence cannot establish a path, keep it out of the findings. For example, an optional predicate dropped by a mapper has no effect for an input that the service rejects before calling it. Require an actual alternate caller before claiming that branch can run. If reachable guards rule out all suspected findings, report that outcome. When reviewing a PR, draft findings locally unless publication was requested.

MyBatis documents dynamic element rendering and mapped statement parameters in [Dynamic SQL](https://mybatis.org/mybatis-3/dynamic-sql.html) and [Mapper XML](https://mybatis.org/mybatis-3/sqlmap-xml.html).
