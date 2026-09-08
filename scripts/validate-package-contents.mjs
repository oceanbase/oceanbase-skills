import { readFileSync } from "node:fs";
import { spawnSync } from "node:child_process";


function fail(message) {
  console.error(`package validation failed: ${message}`);
  process.exit(1);
}


const packed = spawnSync(
  process.platform === "win32" ? "npm.cmd" : "npm",
  ["pack", "--dry-run", "--json", "--ignore-scripts"],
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
  "skills/oceanbase-deploy/SKILL.md",
  "skills/oceanbase-deploy/cluster-management/SKILL.md",
  "skills/oceanbase-deploy/obd-administration/SKILL.md",
  "skills/oceanbase-deploy/obdiag-diagnostics/SKILL.md",
  "skills/oceanbase-deploy/tenant-management/SKILL.md",
  "skills/oceanbase-deploy/testing-and-benchmark/SKILL.md",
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

const rootPackage = JSON.parse(readFileSync("package.json", "utf8"));
const obdPackage = JSON.parse(readFileSync("skills/oceanbase-deploy/package.json", "utf8"));
const qoder = JSON.parse(readFileSync(".qoder-plugin/plugin.json", "utf8"));
const claude = JSON.parse(readFileSync(".claude-plugin/marketplace.json", "utf8"));
for (const [label, version] of [
  ["oceanbase-deploy package", obdPackage.version],
  ["Qoder plugin", qoder.version],
  ["Claude marketplace", claude.metadata?.version],
]) {
  if (version !== rootPackage.version) {
    fail(`${label} version ${version ?? "<missing>"} does not match root ${rootPackage.version}`);
  }
}

console.log(
  `package validation passed: ${metadata.filename}, ${paths.length} files, ${metadata.unpackedSize} unpacked bytes`,
);
