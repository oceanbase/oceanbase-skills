from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tarfile
import tempfile
import textwrap
import unittest
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1]
EVIDENCE = "docs/release-evidence/v2.0.3.md"


class ReleaseEvidenceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.scratch = tempfile.TemporaryDirectory(prefix="release-evidence-test-")
        self.root = Path(self.scratch.name)
        self.env = {
            "PATH": os.environ["PATH"], "LANG": "C", "LC_ALL": "C",
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
            "npm_config_userconfig": os.devnull, "npm_config_offline": "true",
            "npm_config_cache": str(self.root / ".npm-cache"),
        }
        files = [
            "package.json", "README.md", "LICENSE", "AGENTS.md",
            ".qoder-plugin/plugin.json", ".claude-plugin/marketplace.json",
            "scripts/validate-release-evidence.mjs", "scripts/validate-package-contents.mjs",
            "skills/oceanbase-deploy/package.json", "skills/seekdb/package.json",
            "skills/oceanbase-deploy/SKILL.md", "skills/seekdb/SKILL.md",
        ]
        files += [f"skills/oceanbase-deploy/{name}/SKILL.md" for name in (
            "cluster-management", "tenant-management", "obd-administration",
            "obdiag-diagnostics", "testing-and-benchmark",
        )]
        files += [f"skills/seekdb/{name}/SKILL.md" for name in (
            "build", "cli", "docs", "install", "importing", "querying",
        )]
        for name in files:
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(SOURCE / name, target)
        (self.root / ".gitignore").write_text(".npm-cache/\n*.tgz\n", encoding="utf-8")
        (self.root / EVIDENCE).parent.mkdir(parents=True)
        (self.root / EVIDENCE).write_text("# Evidence\n", encoding="utf-8")
        self.run_cmd("git", "init", "-q")
        self.run_cmd("git", "config", "user.name", "Release Test")
        self.run_cmd("git", "config", "user.email", "release@example.invalid")
        self.commit()
        digest = self.validator("--print-digest").stdout.strip()
        (self.root / EVIDENCE).write_text(
            f"# Evidence\n- Release-input manifest SHA-256: `{digest}`\n", encoding="utf-8",
        )
        self.commit()

    def tearDown(self) -> None:
        self.scratch.cleanup()

    def run_cmd(self, *args: str, success: bool = True) -> subprocess.CompletedProcess:
        result = subprocess.run(args, cwd=self.root, env=self.env, capture_output=True, text=True)
        if success:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def commit(self) -> None:
        self.run_cmd("git", "add", ".")
        self.run_cmd("git", "commit", "-qm", "fixture")

    def validator(self, *args: str, success: bool = True) -> subprocess.CompletedProcess:
        return self.run_cmd("node", "scripts/validate-release-evidence.mjs", *args, success=success)

    def package(self, *args: str, success: bool = True) -> subprocess.CompletedProcess:
        return self.run_cmd("node", "scripts/validate-package-contents.mjs", *args, success=success)

    def mutate_skill(self) -> None:
        with (self.root / "skills/oceanbase-deploy/SKILL.md").open("a", encoding="utf-8") as file:
            file.write("\nUNREVIEWED_CONTENT_PROBE\n")

    def test_clean_candidate_and_verified_archive(self) -> None:
        self.validator()
        self.package()
        artifact = json.loads(self.package("--pack", "--json").stdout)
        archive = self.root / artifact["filename"]
        self.assertEqual(hashlib.sha256(archive.read_bytes()).hexdigest(), artifact["sha256"])
        with tarfile.open(archive) as packed:
            actual = packed.extractfile("package/skills/oceanbase-deploy/SKILL.md").read()
        self.assertEqual(actual, (self.root / "skills/oceanbase-deploy/SKILL.md").read_bytes())

    def test_unstaged_content_is_rejected_before_pack(self) -> None:
        self.mutate_skill()
        self.assertNotEqual(self.validator(success=False).returncode, 0)
        self.assertNotEqual(self.package("--pack", success=False).returncode, 0)
        self.assertFalse(list(self.root.glob("*.tgz")))

    def test_index_flags_cannot_hide_changed_content(self) -> None:
        for flag in ("--assume-unchanged", "--skip-worktree"):
            with self.subTest(flag=flag):
                self.run_cmd("git", "update-index", flag, "skills/oceanbase-deploy/SKILL.md")
                self.mutate_skill()
                self.run_cmd("git", "diff", "--quiet")
                self.assertNotEqual(self.validator(success=False).returncode, 0)
                self.run_cmd("git", "update-index", flag.replace("--", "--no-", 1), "skills/oceanbase-deploy/SKILL.md")
                shutil.copyfile(SOURCE / "skills/oceanbase-deploy/SKILL.md", self.root / "skills/oceanbase-deploy/SKILL.md")

    def test_staged_change_and_rename_are_rejected(self) -> None:
        self.mutate_skill()
        self.run_cmd("git", "add", "skills/oceanbase-deploy/SKILL.md")
        self.assertNotEqual(self.validator(success=False).returncode, 0)
        self.run_cmd("git", "mv", "README.md", "RENAMED.md")
        self.assertNotEqual(self.validator(success=False).returncode, 0)

    def test_missing_file_and_type_change_are_rejected(self) -> None:
        target = self.root / "skills/oceanbase-deploy/SKILL.md"
        target.unlink()
        self.assertNotEqual(self.validator(success=False).returncode, 0)
        target.symlink_to(self.root / "README.md")
        self.assertNotEqual(self.validator(success=False).returncode, 0)

    @unittest.skipIf(os.name == "nt", "Windows does not expose POSIX executable modes")
    def test_executable_mode_change_is_rejected(self) -> None:
        target = self.root / "skills/oceanbase-deploy/SKILL.md"
        target.chmod(0o755)
        self.assertNotEqual(self.validator(success=False).returncode, 0)

    def test_evidence_preparation_is_not_release_validation(self) -> None:
        original = self.validator("--print-digest").stdout
        with (self.root / EVIDENCE).open("a", encoding="utf-8") as file:
            file.write("\nAdditional verified result.\n")
        self.assertEqual(self.validator("--print-digest").stdout, original)
        self.assertNotEqual(self.validator(success=False).returncode, 0)
        self.commit()
        self.validator()

    def test_committed_content_requires_new_evidence(self) -> None:
        self.mutate_skill()
        self.commit()
        self.assertNotEqual(self.validator(success=False).returncode, 0)

    def test_future_version_requires_matching_evidence(self) -> None:
        path = self.root / "package.json"
        package = json.loads(path.read_text())
        package["version"] = "2.0.4"
        path.write_text(json.dumps(package), encoding="utf-8")
        self.commit()
        self.assertNotEqual(self.validator(success=False).returncode, 0)
        self.validator("--print-digest")

    def test_untracked_packaged_content_is_rejected(self) -> None:
        path = self.root / "skills/oceanbase-deploy/cluster-management/private-note.md"
        path.write_text("UNTRACKED_PACKAGED_PROBE\n", encoding="utf-8")
        self.validator()
        self.assertNotEqual(self.package(success=False).returncode, 0)

    def test_unrelated_untracked_file_is_allowed(self) -> None:
        (self.root / "scripts/local-only.sh").write_text("# local helper\n", encoding="utf-8")
        self.validator()
        self.package()

    def test_lifecycle_is_rejected_before_npm_executes_it(self) -> None:
        path = self.root / "package.json"
        package = json.loads(path.read_text())
        package["scripts"]["prepare"] = "node -e \"require('fs').writeFileSync('HOOK_EXECUTED', 'bad')\""
        path.write_text(json.dumps(package), encoding="utf-8")
        result = self.package(success=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("lifecycle", result.stderr)
        self.assertFalse((self.root / "HOOK_EXECUTED").exists())

    @unittest.skipIf(os.name == "nt", "GitHub publication runs on Linux")
    def test_publish_step_uses_verified_archive_and_rejects_tampering(self) -> None:
        artifact = json.loads(self.package("--pack", "--json").stdout)
        (self.root / "verified-package.json").write_text(json.dumps(artifact), encoding="utf-8")
        fake_bin = self.root / "fake-bin"
        fake_bin.mkdir()
        npm = fake_bin / "npm"
        npm.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > published-arguments\n', encoding="utf-8")
        npm.chmod(0o755)
        workflow = (SOURCE / ".github/workflows/publish.yml").read_text()
        script = textwrap.dedent(workflow.split("node --input-type=module - <<'NODE'\n", 1)[1].split("\n          NODE", 1)[0])
        env = {**self.env, "RUNNER_TEMP": str(self.root), "PATH": f"{fake_bin}:{self.env['PATH']}"}
        def publish():
            return subprocess.run(["node", "--input-type=module", "-"], input=script,
                                  cwd=self.root, env=env, capture_output=True, text=True)
        result = publish()
        self.assertEqual(result.returncode, 0, result.stderr)
        args = (self.root / "published-arguments").read_text().splitlines()
        self.assertEqual(args[:2], ["publish", f"./{artifact['filename']}"])
        self.assertIn("--ignore-scripts", args)
        (self.root / "published-arguments").unlink()
        with (self.root / artifact["filename"]).open("ab") as file:
            file.write(b"changed")
        result = publish()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("archive changed", result.stderr)
        self.assertFalse((self.root / "published-arguments").exists())


if __name__ == "__main__":
    unittest.main()
