import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { spawnSync } from "node:child_process";


function fail(message) {
  console.error(`release evidence validation failed: ${message}`);
  process.exit(1);
}


const rootPackage = JSON.parse(readFileSync("package.json", "utf8"));
const evidencePath = `docs/release-evidence/v${rootPackage.version}.md`;
const listed = spawnSync(
  "git",
  ["ls-files", "--stage", "-z"],
  { cwd: process.cwd(), encoding: "utf8", maxBuffer: 16 * 1024 * 1024 },
);
if (listed.status !== 0) {
  process.stderr.write(listed.stderr || listed.stdout);
  fail(`git ls-files exited with status ${listed.status}`);
}

const entries = [];
for (const record of listed.stdout.split("\0")) {
  if (!record) continue;
  const separator = record.indexOf("\t");
  if (separator < 0) fail(`unable to parse Git index record ${JSON.stringify(record)}`);
  const [mode, objectId, stage] = record.slice(0, separator).split(" ");
  const path = record.slice(separator + 1);
  if (!mode || !/^[0-9a-f]{40,64}$/.test(objectId || "") || stage !== "0") {
    fail(`unsupported or conflicted Git index record for ${path}`);
  }
  if (path !== evidencePath) entries.push({ mode, objectId, path });
}
entries.sort((left, right) => Buffer.compare(
  Buffer.from(left.path, "utf8"),
  Buffer.from(right.path, "utf8"),
));

const digest = createHash("sha256");
for (const entry of entries) {
  digest.update(entry.mode);
  digest.update("\0");
  digest.update(entry.objectId);
  digest.update("\0");
  digest.update(entry.path);
  digest.update("\0");
}
const actual = digest.digest("hex");

if (process.argv.includes("--print-digest")) {
  console.log(actual);
  process.exit(0);
}

let evidence;
try {
  evidence = readFileSync(evidencePath, "utf8");
} catch (error) {
  fail(`unable to read ${evidencePath}: ${error.message}`);
}
const matches = [...evidence.matchAll(/^- Release-input manifest SHA-256: `([0-9a-f]{64})`$/gm)];
if (matches.length !== 1) {
  fail(`${evidencePath} must contain exactly one release-input manifest SHA-256`);
}
if (matches[0][1] !== actual) {
  fail(`${evidencePath} records ${matches[0][1]}, but the current tracked release inputs are ${actual}`);
}

console.log(`release evidence validation passed: ${evidencePath}, ${entries.length} tracked inputs, ${actual}`);
