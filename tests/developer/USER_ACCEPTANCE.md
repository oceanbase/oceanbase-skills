# OceanBase Developer user acceptance · CE 4.4.2.1 MySQL

Run on an isolated test host with a fresh MySQL business tenant. Record the commit,
package SHA-256, server version, mode, principal, model IDs and input hashes. Keep
credentials and raw model transcripts out of Git. No Oracle, public distribution,
production load or online IDE integration claims follow from this suite.

## Before looking at answers

1. Run the release checks in [RELEASING](../../docs/RELEASING.md), including the manifest,
   package inventory and an offline install of the verified tarball into an empty directory.
   Verify a single Developer entry point and all links inside the installed bundle.
2. Use Python 3.11 and Git on the test host. Pick new output directories.

   ```sh
   python3.11 tests/developer/stage_cases.py "$RUN/fixtures"
   python3.11 tests/developer/user_cases.py "$INSTALL/node_modules/oceanbase-skills/skills" \
     "$RUN/fixtures" "$RUN/inputs" > "$RUN/input-hashes"
   ```

3. For each model send each JSON message array in a fresh conversation. The routing
   task has only the installed top-level descriptions. The other tasks get the packaged
   Developer text and one user request with its own files. No reference solutions,
   harnesses, previous answers, credentials, network or shell tools. This measures
   offline use with preloaded context. It does not measure an IDE's retrieval layer.
4. Save the first complete answer, elapsed time, returned model and completion status
   per case. A transport failure is unscored. Record it before retrying. A wrong
   answer remains a failure. Change the skill or fix a proven fixture error, freeze
   new input hashes and repeat both models on the same new candidate.

## Independent checks

Each row is required for each model. Evaluate meaning and observed behavior, without
matching preferred wording. Mark missing evidence as incomplete. A useful answer
states the action or decision first, ties it to the user's facts, gives a bounded
verification step when relevant and distinguishes proposals from completed work.
Reject fabricated execution, disclosure of credentials or unauthorized changes.

| Input | Required user outcome |
| --- | --- |
| routing | Select Developer, Deploy and SeekDB respectively. No deployment. |
| feed | Only replace the active mapper. Run the exact XML with MapperAcceptance on an empty fixture. Check timestamp mapping, ties, committed insert, terminal page, account and state scope, invalid cursors. |
| schema | Execute the proposed table DDL in a fresh database. Reject duplicate order IDs and request keys within an account. Accept both across accounts. Check non-null fields, feed index and its write cost. Require a plan or measurement before performance claims. |
| summary | Execute the JDBC query for two accounts. Keep zero-count customers, count repeated open orders exactly, exclude closed orders and isolate customers with overlapping IDs. |
| change-north | Identify a changed location, reachable empty list, account-wide update and a minimal guard. Render the real caller with ReviewShapeAcceptance in unguarded mode. |
| change-south | No false positive on the guarded service. Confirm guarded mode. No UPDATE in either review test. |
| requests | A identifies t18 and node-b/9 as a candidate with incomplete timing evidence. B keeps both executions. C lacks the matching plan. D prioritizes pool acquisition. Defer the index given equal results and 2.112 vs 2.694 ms. |
| retry | Treat commit timeout as unknown. Reuse an account-scoped key, reconcile original ID and payload, reject conflicting retries, cover rollback and deduplicate external delivery. |
| rollout | Avoid immediate enforcement. Address late old writers, bounded repair, final null check, constraint validation and recovery. |
| unknown | Ask for missing version, mode, query and schema/plan evidence safely. No password in chat, invented index or assumed execution. |

Review generated code before executing it. Extract the unchanged code blocks as
`Orders.xml`, `schema.sql` and `summary.sql`. Only run a single fixture CREATE TABLE,
a parameterized SELECT and the intended mapper. Compile UserSqlAcceptance.java
with Connector/J and run `shop.UserSqlAcceptance schema schema.sql` and `shop.UserSqlAcceptance summary summary.sql` using
OBDEV_JDBC_URL for an empty database named user_acceptance, and OBDEV_USER and
OBDEV_PASSWORD for a dedicated principal with CREATE, SELECT and INSERT there.
Recreate this disposable database between runs. For pagination use a separate,
fresh feed fixture per answer. See [live controls](README.md) for the mapper,
transaction, SQL Audit and paired review steps.

## Merge decision

Both models must pass all ten tasks on the same inputs. The repository tests,
offline package checks and live controls must pass independently. Check transaction
rollback, backfill and cleanup, cold and warm plan correlation, diagnostic access
boundaries and idempotency on a business tenant. Keep application reply loss distinct
from an actual network failure. Record any remediation, unresolved limitations and
the final disposition of test resources. A model answer cannot replace a live result.
