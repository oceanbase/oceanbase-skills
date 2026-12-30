# Release Process

The root `package.json` is the release-version and npm-package authority. Each product workspace under `skills/` has its own version. Bump a product version only when releasing changes to that product. For OceanSeek, keep `skills/oceanseek/package.json` and the version in `SKILL.md` in sync. The Skills CLI installs the product directory from GitHub. Include its Apache-2.0 LICENSE, the pinned Chart and upstream notices in that directory. Publish only the root npm package.

## Prepare the candidate

1. Start from a clean checkout of the intended GitLab candidate and fetch both GitLab and public GitHub remotes.
2. Verify the root package, Qoder manifest, and Claude marketplace metadata carry the same release version.
3. Commit the final implementation and release inputs first. Run `node scripts/validate-release-evidence.mjs --print-digest`, then record that digest and only sanitized, reproducible results in the matching file under `docs/release-evidence/`. Commit the evidence-only follow-up before validation. Do not publish target IP addresses, credentials, protected transcripts, or unredacted configuration.
4. Run:

   ```bash
   npm run check:release
   node scripts/validate-release-evidence.mjs
   git diff --check
   ```

   The evidence validator selects `docs/release-evidence/v<package-version>.md` from committed package metadata and hashes the fixed `HEAD` tree. It requires the index to match `HEAD` and directly verifies tracked file bytes, types, and POSIX executable modes, even for `assume-unchanged` or `skip-worktree` entries. Normal validation also requires committed, unchanged evidence. Only `--print-digest` permits editing the current evidence record in the working tree while preparing its follow-up commit; it does not validate evidence or permit other dirty inputs. Use a checkout without CRLF or smudge transformations for release checks. Windows checks file bytes/types while Git supplies the committed executable mode.

5. Inspect the dry-run package inventory. Every packaged path must exist in `HEAD`, including paths ignored by Git. Every committed file selected by the root `files` list must also appear in the archive: nested ignore files cannot silently omit references. This repository supports literal file names and trailing-slash directory prefixes in that list, not glob patterns. It must contain the complete `oceanbase-deploy`, `seekdb`, and `oceanseek` bundles and must not contain `.agents`, `.codefuse`, `skills-lock.json`, test results, or a legacy nested SeekDB copy. This documentation package must not define pack/publish lifecycle scripts; some npm versions still execute `prepare` with `--ignore-scripts`.

## Merge and synchronize

1. Merge the reviewed candidate into GitLab `master` only after required checks pass.
2. Synchronize that exact GitLab `master` commit to the public `oceanbase/oceanbase-skills` repository through its reviewed pull-request/merge process. Do not reconstruct or cherry-pick only part of the Skill bundle.
3. From a fresh directory, install each skill and the complete set and inspect their versions and directory isolation:

   ```bash
   npx skills add oceanbase/oceanbase-skills --skill oceanbase-deploy
   npx skills add oceanbase/oceanbase-skills --skill seekdb
   npx skills add oceanbase/oceanbase-skills --skill oceanseek
   npx skills add oceanbase/oceanbase-skills
   ```

4. Create and publish the GitHub release tag `v<package-version>` only on the accepted public commit. After the source checks and `npm run check:release`, the workflow runs `node scripts/validate-package-contents.mjs --pack --json` to revalidate evidence, create one archive without lifecycle scripts, validate its inventory, recheck the source, and record its SHA-256. The publish step verifies that hash and publishes that same `.tgz` with `--ignore-scripts`; it never repacks the working directory. Local release preparation must use the same archive-producing command from a clean committed checkout. Only publish the resulting verified archive.

## Verify distribution

skills.sh reads the public GitHub repository; it does not require a separate manual package release. After the public default branch is updated, verify the repository page and each Skill page show content from the accepted commit, then repeat the public installation commands. Treat stale content as an indexing issue and preserve the public commit URL and observed page state when reporting it.

An npm or GitHub release is not proof that skills.sh has refreshed. Likewise, a refreshed skills.sh page is not proof that the npm package was published. Record each channel independently.
