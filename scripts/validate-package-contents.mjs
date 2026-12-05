import { createHash } from "node:crypto";
import { closeSync, existsSync, mkdtempSync, openSync, readFileSync, unlinkSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { spawn, spawnSync } from "node:child_process";


function fail(message) {
  console.error(`package validation failed: ${message}`);
  process.exit(1);
}


const makeArchive = process.argv.includes("--pack");
const jsonOutput = process.argv.includes("--json");
if (process.argv.slice(2).some((arg) => !["--pack", "--json"].includes(arg))) fail("unknown argument");
const rootPackage = JSON.parse(readFileSync("package.json", "utf8"));
const lifecycle = ["prepublish", "prepublishOnly", "prepack", "prepare", "postpack", "publish", "postpublish"];
const presentHooks = lifecycle.filter((name) => Object.hasOwn(rootPackage.scripts || {}, name));
if (presentHooks.length) fail(`release lifecycle scripts are not allowed in this documentation package: ${presentHooks.join(", ")}`);

function validateEvidence() {
  const checked = spawnSync(process.execPath, ["scripts/validate-release-evidence.mjs"], { encoding: "utf8" });
  if (checked.status !== 0) fail(checked.stderr || checked.stdout || "release evidence check failed");
}

function run(command, arguments_) {
  const child = spawn(command, arguments_, {
    cwd: process.cwd(), encoding: "utf8", env: process.env, stdio: "pipe",
  });
  let stdout = "";
  let stderr = "";
  child.stdout.setEncoding("utf8").on("data", (chunk) => { stdout += chunk; });
  child.stderr.setEncoding("utf8").on("data", (chunk) => { stderr += chunk; });
  return new Promise((resolve) => {
    child.on("error", (error) => resolve({ status: 1, stdout, stderr, error }));
    child.on("close", (status) => resolve({ status, stdout, stderr }));
  });
}

async function runNpmPack() {
  const outputPath = join(npmCache, "npm-pack.json");
  const output = openSync(outputPath, "w+");
  const child = spawn(process.platform === "win32" ? "npm.cmd" : process.execPath, [
    npmCli, "pack", ...(makeArchive ? [] : ["--dry-run"]), "--json", "--ignore-scripts",
  ], { cwd: process.cwd(), env: npmEnvironment, stdio: ["ignore", output, "pipe"] });
  let stderr = "";
  child.stderr.setEncoding("utf8").on("data", (chunk) => { stderr += chunk; });
  return new Promise((resolve) => {
    const finish = (status) => {
      closeSync(output);
      const stdout = readFileSync(outputPath, "utf8");
      unlinkSync(outputPath);
      resolve({ status, stdout, stderr });
    };
    child.on("error", () => finish(1));
    child.on("close", finish);
  });
}

const expectedFilename = `${rootPackage.name.replace(/^@/, "").replaceAll("/", "-")}-${rootPackage.version}.tgz`;
const npmCache = mkdtempSync(join(tmpdir(), "oceanbase-skills-npm-"));
const npmEnvironment = { ...process.env, npm_config_cache: npmCache };
const npmCli = process.platform === "win32"
  ? "npm.cmd"
  : join(dirname(process.execPath), "../lib/node_modules/npm/bin/npm-cli.js");
if (makeArchive) {
  validateEvidence();
  if (existsSync(expectedFilename)) fail(`refusing to overwrite existing archive: ${expectedFilename}`);
}
const packed = await runNpmPack();

if (packed.status !== 0) {
  process.stderr.write(packed.stderr || packed.stdout);
  fail(`npm pack exited with status ${packed.status}`);
}

let metadata;
try {
  metadata = JSON.parse(packed.stdout)[0];
} catch (error) {
  process.stderr.write(packed.stdout || packed.stderr || "<no npm output>\n");
  fail(`unable to parse npm pack metadata: ${error.message}`);
}

const paths = metadata.files.map((entry) => entry.path);
const tracked = spawnSync("git", ["ls-tree", "-r", "--name-only", "-z", "HEAD"], { encoding: "utf8", maxBuffer: 16 * 1024 * 1024 });
if (tracked.status !== 0) fail("unable to read committed package inventory");
const committedPaths = new Set(tracked.stdout.split("\0"));
const uncommitted = paths.filter((path) => !committedPaths.has(path));
if (uncommitted.length) fail(`uncommitted paths entered the package: ${uncommitted.slice(0, 20).join(", ")}`);
// This documentation package uses literal files and directory prefixes, not globs.
// Bind completeness as well as membership: an untracked nested .npmignore must
// not silently remove committed reference files from an otherwise valid bundle.
const sourcePackage = spawnSync("git", ["show", "HEAD:package.json"], { encoding: "utf8" });
if (sourcePackage.status !== 0) fail("unable to read committed package manifest");
const includes = JSON.parse(sourcePackage.stdout).files;
if (!Array.isArray(includes) || includes.some((path) => typeof path !== "string"
    || /[!*?\[\]{}\\]/.test(path) || path.startsWith("/") || path.split("/").includes(".."))) {
  fail("package files must use literal relative files or trailing-slash directories");
}
const expectedPaths = [...committedPaths].filter((path) => includes.some((entry) =>
  entry.endsWith("/") ? path.startsWith(entry) : path === entry));
const omitted = expectedPaths.filter((path) => !paths.includes(path));
if (omitted.length) fail(`committed bundle paths omitted from package: ${omitted.slice(0, 20).join(", ")}`);
const denied = paths.filter((path) =>
  /(^|\/)(?:\.agents|\.codefuse|\.idea)(?:\/|$)/.test(path)
  || /(^|\/)skills-lock\.json$/.test(path)
  || /(^|\/)__pycache__(?:\/|$)/.test(path)
  || /(^|\/)[^/]+\.pyc$/.test(path)
  || /(^|\/)\.DS_Store$/.test(path)
  || /^test-results(?:\/|$)/.test(path)
  || /^skills\/oceanbase-deploy\/(?:seekdb|obd-seekdb)(?:\/|$)/.test(path)
);
if (denied.length > 0) {
  fail(`generated/local paths entered the package: ${denied.slice(0, 20).join(", ")}`);
}

const required = [
  "package.json",
  "README.md",
  "AGENTS.md",
  "LICENSE",
  "skills/oceanbase-deploy/SKILL.md",
  "skills/oceanbase-deploy/cluster-management/SKILL.md",
  "skills/oceanbase-deploy/obd-administration/SKILL.md",
  "skills/oceanbase-deploy/obdiag-diagnostics/SKILL.md",
  "skills/oceanbase-deploy/tenant-management/SKILL.md",
  "skills/oceanbase-deploy/testing-and-benchmark/SKILL.md",
  "skills/oceanbase-developer/SKILL.md",
  "skills/oceanbase-developer/sql-writing/SKILL.md",
  "skills/oceanbase-developer/schema-design/SKILL.md",
  "skills/oceanbase-developer/sql-review/SKILL.md",
  "skills/oceanbase-developer/sql-optimization/SKILL.md",
  "skills/oceanbase-developer/references/project-sql.md",
  "skills/oceanbase-developer/references/slow-requests.md",
  "skills/seekdb/SKILL.md",
  "skills/seekdb/build/SKILL.md",
  "skills/seekdb/cli/SKILL.md",
  "skills/seekdb/docs/SKILL.md",
  "skills/seekdb/importing/SKILL.md",
  "skills/seekdb/install/SKILL.md",
  "skills/seekdb/querying/SKILL.md",
];
const missing = required.filter((path) => !paths.includes(path));
if (missing.length > 0) {
  fail(`required bundle paths are missing: ${missing.join(", ")}`);
}

const obdPackage = JSON.parse(readFileSync("skills/oceanbase-deploy/package.json", "utf8"));
const developerPackage = JSON.parse(readFileSync("skills/oceanbase-developer/package.json", "utf8"));
const qoder = JSON.parse(readFileSync(".qoder-plugin/plugin.json", "utf8"));
const claude = JSON.parse(readFileSync(".claude-plugin/marketplace.json", "utf8"));
const developerEntrypoints = [
  "skills/oceanbase-developer/SKILL.md",
  ...["sql-writing", "schema-design", "sql-review", "sql-optimization"].map(
    (child) => `skills/oceanbase-developer/${child}/SKILL.md`,
  ),
];
for (const [label, version] of [
  ["oceanbase-developer package", developerPackage.version],
  ...developerEntrypoints.map((path) => [path, skillMetadataVersion(path)]),
]) {
  if (version !== rootPackage.version) {
    fail(`${label} version ${version ?? "<missing>"} does not match root ${rootPackage.version}`);
  }
}
for (const [label, version] of [
  ["oceanbase-deploy package", obdPackage.version],
  ["Qoder plugin", qoder.version],
  ["Claude marketplace", claude.metadata?.version],
]) {
  if (version !== rootPackage.version) {
    fail(`${label} version ${version ?? "<missing>"} does not match root ${rootPackage.version}`);
  }
}

function skillMetadataVersion(path) {
  const match = readFileSync(path, "utf8").match(/^  version: "?([^"\n]+)"?$/m);
  return match?.[1];
}

const result = { filename: metadata.filename, files: paths.length, unpackedSize: metadata.unpackedSize };
if (makeArchive) {
  if (metadata.filename !== expectedFilename) fail("npm archive filename differs from the reviewed package");
  validateEvidence();
  result.sha256 = createHash("sha256").update(readFileSync(metadata.filename)).digest("hex");
}
console.log(jsonOutput ? JSON.stringify(result) :
  `package validation passed: ${result.filename}, ${result.files} files, ${result.unpackedSize} unpacked bytes${result.sha256 ? `, SHA-256 ${result.sha256}` : ""}`);
