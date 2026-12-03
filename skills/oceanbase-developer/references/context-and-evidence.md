# Context and Evidence

## Minimum Context

Resolve the following in descending order of authority:

1. live, read-only database metadata from the exact target tenant;
2. user-supplied version, compatibility mode, DDL, indexes, statistics, and plans;
3. version-matched official OceanBase documentation;
4. an explicitly stated assumption when none of the above is available.

Do not block a simple example when an assumption is sufficient. Put the assumption next to the SQL so it cannot be mistaken for verified target behavior.

## Live Read-only Discovery

Use only statements proved safe for the target version and mode. Common evidence includes:

- server and tenant version information;
- tenant compatibility mode;
- `SHOW CREATE TABLE` or the mode-equivalent metadata view;
- current indexes and constraints;
- `EXPLAIN` output for the exact statement and representative bind shapes;
- optimizer statistics freshness and relevant system/session settings.

Do not invent a discovery query. Verify the exact statement against installed behavior or version-matched official documentation before running it.

## Strength of Claims

Label conclusions consistently:

- **Verified:** directly supported by target metadata, an actual plan, or version-matched official documentation.
- **Likely:** supported by schema and workload evidence but not an actual plan or measurement.
- **Hypothesis:** a plausible explanation that still needs evidence.
- **Unknown:** insufficient evidence; state the next smallest check.

An `EXPLAIN` estimate does not prove runtime latency, concurrency behavior, or resource consumption. A single runtime observation does not prove general improvement.

## Reproducible Evidence

Keep SQL, bind-value shape, schema/index definitions, plan output, data scale, compatibility mode, and version together. Redact business data and credentials. For an optimization comparison, keep the same workload conditions and report both the baseline and candidate measurements.

