# Run the smallest database verification loop

Use a bounded verification loop after changing project SQL. It proves the application contract rather than creating a permanent integration suite. Run it in an isolated database or disposable test host with a dedicated principal holding only the privileges the case needs.

1. Define the active entry point and expected result contract: inputs, rows, order, precision, affected-row count, and error behavior.
2. Install only the relevant fixture schema and migrations, including later statements that alter the target table.
3. Render or execute through the real repository, mapper, or ORM entry point with the target driver and dialect settings. Inspect generated SQL and bind shapes when the framework exposes them.
4. Exercise common, empty, duplicate, boundary, and concurrent inputs for the changed operation. Include a failed transaction and, for pagination, a concurrent insert between pages.
5. Assert application-level results, not merely a successful query. Keep expected rows, ordering, mapping, and state assertions together.
6. Record target version and mode, fixture identity, tested entry point, evidence, and remaining unverified conditions. Remove run-owned data unless the fixture is intentionally retained for further acceptance.

Apply the offline [change-validation principles](offline/change-validation.md) to baseline and candidate comparisons. Keep local development machines to source edits and artifact creation; execute tests on an authorized isolated database host.
