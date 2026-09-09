# Release Process

The root `package.json` is the release-version and npm-package authority. Nested packages are legacy/workspace artifacts and must not replace or independently define the repository release.

## Prepare the candidate

1. Start from a clean checkout of the intended GitLab candidate and fetch both GitLab and public GitHub remotes.
2. Verify the root package, `skills/oceanbase-deploy/package.json`, Qoder manifest, and Claude marketplace metadata carry the same release version.
3. Update the matching file under `docs/release-evidence/` with only sanitized, reproducible results. Do not publish target IP addresses, credentials, protected transcripts, or unredacted configuration.
4. Run:

   ```bash
   npm run check:release
   node scripts/validate-release-evidence.mjs
   git diff --check
   ```

   The evidence validator selects `docs/release-evidence/v<package-version>.md` and compares its recorded release-input manifest digest with the current tracked Git index. Refresh the evidence only after the implementation and release inputs are final; any later tracked change invalidates that binding.

5. Inspect the dry-run package inventory. It must contain the complete `oceanbase-deploy` and `seekdb` bundles and must not contain `.agents`, `.codefuse`, `skills-lock.json`, test results, or a legacy nested SeekDB copy.

## Merge and synchronize

1. Merge the reviewed candidate into GitLab `master` only after required checks pass.
2. Synchronize that exact GitLab `master` commit to the public `oceanbase/oceanbase-skills` repository through its reviewed pull-request/merge process. Do not reconstruct or cherry-pick only part of the Skill bundle.
3. From a fresh directory, install all three public forms and inspect their versions and directory isolation:

   ```bash
   npx skills add oceanbase/oceanbase-skills --skill oceanbase-deploy
   npx skills add oceanbase/oceanbase-skills --skill seekdb
   npx skills add oceanbase/oceanbase-skills
   ```

4. Create and publish the GitHub release tag `v<package-version>` only on the accepted public commit. The release workflow rejects a tag that does not match `package.json`, reruns `npm run check:release`, and publishes only the root `oceanbase-skills` npm package.

## Verify distribution

skills.sh reads the public GitHub repository; it does not require a separate manual package release. After the public default branch is updated, verify the repository page and each Skill page show content from the accepted commit, then repeat the public installation commands. Treat stale content as an indexing issue and preserve the public commit URL and observed page state when reporting it.

An npm or GitHub release is not proof that skills.sh has refreshed. Likewise, a refreshed skills.sh page is not proof that the npm package was published. Record each channel independently.
