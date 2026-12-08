# Trace application SQL across data-access frameworks

Use one evidence chain for every framework: active entry point, framework configuration, concrete SQL, bound parameter shapes, executed database call, and result mapping. Do not infer the SQL from an annotation or query-builder fragment alone.

| Framework | First check | Generated SQL and binds | Result boundary |
|---|---|---|---|
| MyBatis | Mapper interface fully qualified name and method; XML namespace and statement ID; `databaseId`, profiles, includes, type handlers | Render dynamic branches with the real parser or run the mapper method; inspect final `BoundSql`, parameter mappings, and JDBC types | `resultMap`, constructor mapping, nested results, discriminators, and service return type |
| MyBatis-Plus | Entity, wrapper, service, mapper method, and injected CRUD method | Resolve wrapper conditions to generated predicates; render the selected injected statement and inspect parameter mappings | Entity conversion, DTO projection, pagination envelope, and fill/tenant interceptors |
| JPA/Hibernate | Repository or service method, entity mapping, active dialect and naming strategy | Inspect the statement template and parameter metadata from the supported framework hooks. Keep actual values out of captured logs and inspect flush-time SQL. | Entity hydration, lazy associations, DTO projection, and transaction flush behavior |
| Spring JDBC | `JdbcTemplate` or `NamedParameterJdbcTemplate` call site and row mapper | Inspect the SQL constant, named-parameter source, and statement creator | `RowMapper`, bean property conversion, and null handling |
| GORM | Model, scope, hook, and transaction owner | Set `ParameterizedQueries: true` before capturing SQL logs. Verify preloads, scopes, and soft-delete clauses. | Struct fields, associations, and error wrapping |
| SQLAlchemy | Model, query or session method, dialect URL, and event hooks | Use `hide_parameters=True` and capture only approved statement templates and bind metadata. Keep `echo="debug"` off because it logs result rows. | ORM identity map, eager or lazy loading, scalar/entity results, and session state |

For review, trace changed code to one concrete runtime path. For implementation, exercise the real entry point and assert mapped application results, not only parsed SQL text. Framework-generated SQL still follows the version and mode evidence rules in [context and evidence](context-and-evidence.md).

Capture only approved parameterized templates, bind types and bind counts. Driver settings that hide bound values do not remove literals already in the statement, values emitted by custom hooks or results. Apply the same allowlist to custom log events and exception output before capture. Use synthetic inputs to verify that sensitive markers never reach the log. See [GORM logger options](https://gorm.io/docs/logger.html) and [SQLAlchemy engine options](https://docs.sqlalchemy.org/en/20/core/engines.html#sqlalchemy.create_engine.params.hide_parameters).
