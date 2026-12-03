from __future__ import annotations

import json
import re
import sqlite3
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "skills/oceanbase-developer"
CHILDREN = ("sql-writing", "schema-design", "sql-review", "sql-optimization")


class OceanBaseDeveloperSkillTests(unittest.TestCase):
    def test_bundle_has_unique_named_entrypoints(self) -> None:
        names: set[str] = set()
        for path in [BUNDLE / "SKILL.md", *(BUNDLE / child / "SKILL.md" for child in CHILDREN)]:
            content = path.read_text(encoding="utf-8")
            match = re.search(r"^name:\s*([^\n]+)$", content, re.MULTILINE)
            self.assertIsNotNone(match, path)
            name = match.group(1).strip()
            self.assertNotIn(name, names)
            names.add(name)

    def test_router_references_every_child_and_shared_contract(self) -> None:
        router = (BUNDLE / "SKILL.md").read_text(encoding="utf-8")
        for child in CHILDREN:
            self.assertIn(f"{child}/SKILL.md", router)
        for reference in ("context-and-evidence", "documentation-sources", "safety-and-execution"):
            self.assertIn(f"references/{reference}.md", router)

    def test_mode_version_and_execution_boundaries_are_preserved(self) -> None:
        combined = "\n".join(path.read_text(encoding="utf-8") for path in BUNDLE.rglob("*.md"))
        self.assertIn("MySQL", combined)
        self.assertIn("Oracle", combined)
        self.assertIn("version", combined.lower())
        self.assertIn("Generating, reviewing, or explaining SQL does not authorize its execution", combined)
        self.assertIn("Do not claim improvement from lower estimated cost alone", combined)

    def test_documentation_policy_is_branch_aware_and_safe_for_public_distribution(self) -> None:
        policy = (BUNDLE / "references/documentation-sources.md").read_text(encoding="utf-8")
        self.assertIn("OCEANBASE_DOC_REPOSITORY", policy)
        self.assertIn("https://github.com/oceanbase/oceanbase-doc", policy)
        self.assertIn("V<version>", policy)
        self.assertIn("_pre", policy)
        self.assertIn("commit SHA", policy)
        self.assertIn("Never assume", policy)
        self.assertIn("Do not attempt to bypass an access-denied response", policy)
        self.assertNotIn("code.alipay.com", policy)

    def test_offline_catalog_routes_to_existing_original_cards(self) -> None:
        catalog = BUNDLE / "references/offline-catalog.jsonl"
        entries = [json.loads(line) for line in catalog.read_text(encoding="utf-8").splitlines() if line]
        self.assertGreaterEqual(len(entries), 9)
        self.assertEqual(len({entry["id"] for entry in entries}), len(entries))
        self.assertEqual(
            {entry["id"] for entry in entries},
            {
                "common-sql", "writes-and-transactions", "data-types-and-semantics",
                "schema-and-indexes", "pagination-and-batching", "application-integration",
                "sql-review-checklist", "explain-and-optimization", "change-validation",
            },
        )
        for entry in entries:
            self.assertTrue(entry["keywords"])
            self.assertTrue(entry["requires_online_for"])
            card = BUNDLE / "references" / entry["offline_path"]
            self.assertTrue(card.is_file(), card)
            content = card.read_text(encoding="utf-8")
            self.assertIn("Requires Version-matched Documentation", content)
            self.assertNotIn("code.alipay.com", content)

    def test_public_document_manifest_is_immutable_metadata_only(self) -> None:
        manifest = json.loads(
            (BUNDLE / "references/public-doc-versions.json").read_text(encoding="utf-8")
        )
        self.assertEqual(manifest["repository"], "https://github.com/oceanbase/oceanbase-doc")
        self.assertIn("do not copy", manifest["content_policy"].lower())
        branches: set[str] = set()
        for version in manifest["versions"]:
            self.assertRegex(version["branch"], r"^V\d+\.\d+\.\d+$")
            self.assertRegex(version["commit"], r"^[0-9a-f]{40}$")
            self.assertNotIn(version["branch"], branches)
            branches.add(version["branch"])

    def test_published_optimistic_update_rejects_stale_and_missing_rows(self) -> None:
        card = (BUNDLE / "references/offline/writes-and-transactions.md").read_text()
        update = re.search(r"^UPDATE table_name\b[^;]+;", card, re.MULTILINE).group(0)
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("CREATE TABLE table_name(business_key INTEGER PRIMARY KEY, value_column TEXT, version_column INTEGER NOT NULL)")
        db.executemany("INSERT INTO table_name VALUES (?, ?, ?)", [(1, "open", 3), (2, "open", 3)])
        binds = {"business_key": 1, "expected_version": 3, "new_value": "open"}
        self.assertEqual(db.execute(update, binds).rowcount, 1)
        self.assertEqual(db.execute(update, binds).rowcount, 0)
        binds["business_key"] = 99
        self.assertEqual(db.execute(update, binds).rowcount, 0)
        self.assertEqual(db.execute("SELECT business_key, version_column FROM table_name ORDER BY 1").fetchall(),
                         [(1, 4), (2, 3)])

    def test_distribution_manifests_include_complete_bundle(self) -> None:
        root_package = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
        self.assertIn("skills/oceanbase-developer/SKILL.md", root_package["files"])
        for directory in ("references", *CHILDREN):
            self.assertIn(f"skills/oceanbase-developer/{directory}/", root_package["files"])

        qoder = json.loads((ROOT / ".qoder-plugin/plugin.json").read_text(encoding="utf-8"))
        self.assertIn("./skills/oceanbase-developer", qoder["skills"])

        marketplace = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
        plugin = next(item for item in marketplace["plugins"] if item["name"] == "oceanbase-developer")
        self.assertEqual(plugin["skills"], ["./skills/oceanbase-developer"])

    def test_developer_evidence_and_version_stay_consistent(self) -> None:
        root = json.loads((ROOT / "package.json").read_text(encoding="utf8"))
        developer = json.loads((BUNDLE / "package.json").read_text(encoding="utf8"))
        self.assertEqual(developer["version"], "2.0.4")
        for path in [BUNDLE / "SKILL.md", *(BUNDLE / child / "SKILL.md" for child in CHILDREN)]:
            metadata = re.search(r"^metadata:\n((?:  .+\n)+)", path.read_text(encoding="utf-8"), re.MULTILINE)
            self.assertIsNotNone(metadata, path)
            version = re.search(r'^  version: "?([^"\n]+)"?$', metadata.group(1), re.MULTILINE)
            self.assertIsNotNone(version, path)
            self.assertEqual(version.group(1), root["version"])

    def test_framework_mapping_covers_common_data_access_layers(self) -> None:
        mapping = (BUNDLE / "references/framework-mapping.md").read_text(encoding="utf-8")
        for framework in ("MyBatis", "MyBatis-Plus", "JPA/Hibernate", "Spring JDBC", "GORM", "SQLAlchemy"):
            self.assertIn(framework, mapping)
        for evidence in ("active entry point", "Generated SQL and binds", "Result boundary"):
            self.assertIn(evidence, mapping)

    def test_pagination_and_diagnosis_contracts_are_routed(self) -> None:
        router = (BUNDLE / "SKILL.md").read_text(encoding="utf-8")
        for reference in ("framework-mapping", "pagination-patterns", "verification-loop", "request-triage"):
            self.assertIn(f"references/{reference}.md", router)
        patterns = (BUNDLE / "references/pagination-patterns.md").read_text(encoding="utf-8")
        self.assertIn("created_us < ? OR (created_us = ? AND id > ?)", patterns)
        self.assertIn("Reverse traversal", patterns)
        triage = (BUNDLE / "references/request-triage.md").read_text(encoding="utf-8")
        self.assertIn("connection acquisition dominates", triage)
        self.assertIn("stop before SQL optimization", triage)

    def test_audit_lookup_and_plan_timing_rules_are_explicit(self) -> None:
        lookup = (BUNDLE / "references/mysql-4.4.2-request.sql").read_text(encoding="utf-8")
        self.assertEqual(lookup.count("FROM oceanbase.GV$OB_SQL_AUDIT"), 1)
        sql_id_lookup = (BUNDLE / "references/mysql-4.4.2-sql-id.sql").read_text(encoding="utf-8")
        self.assertIn("AND sql_id = ?", sql_id_lookup)
        diagnosis = (BUNDLE / "references/slow-requests.md").read_text(encoding="utf-8")
        self.assertIn("FIRST_LOAD_TIME and LAST_ACTIVE_TIME", diagnosis)
        self.assertIn("diagnostic account", diagnosis)


if __name__ == "__main__":
    unittest.main()
