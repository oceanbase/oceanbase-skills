import { createHash } from "node:crypto";
import { lstatSync, readFileSync, readlinkSync, realpathSync } from "node:fs";
import { spawnSync } from "node:child_process";


function fail(message) {
  console.error(`release evidence validation failed: ${message}`);
  process.exit(1);
}


function git(args) {
  const result = spawnSync("git", args, {
    cwd: process.cwd(), encoding: "utf8", maxBuffer: 16 * 1024 * 1024,
  });
  if (result.status !== 0) fail(`git ${args[0]} failed: ${result.stderr || result.error || result.status}`);
  return result.stdout;
}

if (realpathSync(process.cwd()) !== realpathSync(git(["rev-parse", "--show-toplevel"]).trim())) {
  fail("run this command from the repository root");
}
const printDigest = process.argv.includes("--print-digest");
if (process.argv.slice(2).some((arg) => arg !== "--print-digest")) fail("unknown argument");
const rootPackage = JSON.parse(git(["show", "HEAD:package.json"]));
if (!/^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$/.test(rootPackage.version)) {
  fail("package version must be a release version");
}
const evidencePath = `docs/release-evidence/v${rootPackage.version}.md`;
const staged = git(["diff-index", "--cached", "--name-only", "-z", "HEAD", "--"]);
if (staged) fail("the index differs from HEAD; commit the candidate before validation");
const objectFormat = spawnSync("git", ["rev-parse", "--show-object-format"], {
  cwd: process.cwd(), encoding: "utf8",
});
const digestName = objectFormat.status === 0 && ["sha1", "sha256"].includes(objectFormat.stdout.trim())
  ? objectFormat.stdout.trim()
  : "sha1";

function validateWorktree(entry) {
  try {
    const stat = lstatSync(entry.path);
    let bytes;
    if (entry.mode === "120000") {
      if (!stat.isSymbolicLink()) fail(`file type differs from HEAD: ${entry.path}`);
      bytes = readlinkSync(entry.path, { encoding: "buffer" });
    } else {
      if (!stat.isFile()) fail(`file type differs from HEAD: ${entry.path}`);
      if (process.platform !== "win32" && Boolean(stat.mode & 0o100) !== (entry.mode === "100755")) {
        fail(`executable mode differs from HEAD: ${entry.path}`);
      }
      bytes = readFileSync(entry.path);
    }
    const actual = createHash(digestName)
      .update(`blob ${bytes.length}\0`).update(bytes).digest("hex");
    if (actual !== entry.objectId) fail(`working-tree content differs from HEAD: ${entry.path}`);
  } catch (error) {
    fail(`unable to verify ${entry.path}: ${error.message}`);
  }
}

const entries = [];
let evidenceTracked = false;
for (const record of git(["ls-tree", "-r", "-z", "--full-tree", "HEAD"]).split("\0")) {
  if (!record) continue;
  const separator = record.indexOf("\t");
  if (separator < 0) fail("unable to parse Git tree record");
  const [mode, type, objectId] = record.slice(0, separator).split(" ");
  const path = record.slice(separator + 1);
  if (!["100644", "100755", "120000"].includes(mode) || type !== "blob") {
    fail(`unsupported Git tree entry: ${path}`);
  }
  const entry = { mode, objectId, path };
  if (path === evidencePath) evidenceTracked = true;
  // Only digest preparation may edit the excluded evidence record before its follow-up commit.
  if (!(printDigest && path === evidencePath)) validateWorktree(entry);
  if (path !== evidencePath) entries.push(entry);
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

if (printDigest) {
  console.log(actual);
  process.exit(0);
}
if (!evidenceTracked) fail(`${evidencePath} must be committed before validation`);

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
