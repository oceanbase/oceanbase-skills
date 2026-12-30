import { createHash } from "node:crypto";
import { existsSync, readFileSync } from "node:fs";
import { spawnSync } from "node:child_process";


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

const expectedFilename = `${rootPackage.name.replace(/^@/, "").replaceAll("/", "-")}-${rootPackage.version}.tgz`;
if (makeArchive) {
  validateEvidence();
  if (existsSync(expectedFilename)) fail(`refusing to overwrite existing archive: ${expectedFilename}`);
}
const packed = spawnSync(
  process.platform === "win32" ? "npm.cmd" : "npm",
  ["pack", ...(makeArchive ? [] : ["--dry-run"]), "--json", "--ignore-scripts"],
  { cwd: process.cwd(), encoding: "utf8" },
);

if (packed.status !== 0) {
  process.stderr.write(packed.stderr || packed.stdout);
  fail(`npm pack exited with status ${packed.status}`);
}

let metadata;
try {
  metadata = JSON.parse(packed.stdout)[0];
} catch (error) {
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
  "skills/oceanseek/SKILL.md",
  "skills/oceanseek/package.json",
  "skills/oceanseek/README.md",
  "skills/oceanseek/LICENSE",
  "skills/oceanseek/agents/openai.yaml",
  "skills/oceanseek/assets/deployment-record.yaml",
  "skills/oceanseek/references/compose.md",
  "skills/oceanseek/scripts/helm-release.py",
  "skills/oceanseek/scripts/single_lab/memory.py",
  "skills/oceanseek/scripts/single_lab/files.lock",
  "skills/oceanseek/scripts/single_lab/images.lock",
  "skills/oceanseek/scripts/single_lab/oceanseek-1.0.3.tgz",
  "skills/oceanseek/scripts/single_lab/LICENSE-ob-operator.txt",
  "skills/oceanseek/scripts/single_lab/THIRD-PARTY-NOTICES.md",
  "skills/oceanbase-deploy/SKILL.md",
  "skills/oceanbase-deploy/package.json",
  "skills/oceanbase-deploy/cluster-management/SKILL.md",
  "skills/oceanbase-deploy/obd-administration/SKILL.md",
  "skills/oceanbase-deploy/obdiag-diagnostics/SKILL.md",
  "skills/oceanbase-deploy/tenant-management/SKILL.md",
  "skills/oceanbase-deploy/testing-and-benchmark/SKILL.md",
  "skills/seekdb/SKILL.md",
  "skills/seekdb/package.json",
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

// Product workspaces release independently of the distribution and its plugins.
for (const name of ["oceanbase-deploy", "seekdb", "oceanseek"]) {
  const product = JSON.parse(readFileSync(`skills/${name}/package.json`, "utf8"));
  if (product.name !== name || typeof product.version !== "string" || !product.version.trim()) {
    fail(`invalid product name or version in skills/${name}/package.json`);
  }
}

const qoder = JSON.parse(readFileSync(".qoder-plugin/plugin.json", "utf8"));
const claude = JSON.parse(readFileSync(".claude-plugin/marketplace.json", "utf8"));
for (const [label, version] of [
  ["Qoder plugin", qoder.version],
  ["Claude marketplace", claude.metadata?.version],
]) {
  if (version !== rootPackage.version) {
    fail(`${label} version ${version ?? "<missing>"} does not match root ${rootPackage.version}`);
  }
}

const result = { filename: metadata.filename, files: paths.length, unpackedSize: metadata.unpackedSize };
if (makeArchive) {
  if (metadata.filename !== expectedFilename) fail("npm archive filename differs from the reviewed package");
  validateEvidence();
  result.sha256 = createHash("sha256").update(readFileSync(metadata.filename)).digest("hex");
}
console.log(jsonOutput ? JSON.stringify(result) :
  `package validation passed: ${result.filename}, ${result.files} files, ${result.unpackedSize} unpacked bytes${result.sha256 ? `, SHA-256 ${result.sha256}` : ""}`);
