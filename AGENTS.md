# AGENTS.md — OceanBase Skills Repository

This file provides context for AI agents (Claude Code, Cursor, Windsurf, GitHub Copilot, etc.) working inside this repository.

---

## Repository Purpose

`oceanbase-skills` is a monorepo of **AI Agent Skills** for OceanBase products. Each skill is a directory containing a `SKILL.md` (with YAML frontmatter) and optional `references/` for supplemental documentation, following the **Agent Skills Specification**.

Skills are published as a single npm package (`oceanbase-skills`) so they can be installed into any project and loaded by any AI agent.

---

## Repository Structure

```
oceanbase-skills/
├── README.md
├── AGENTS.md             # This file
├── package.json          # npm: oceanbase-skills
├── LICENSE
├── skills/
│   ├── oceanbase-deploy/         # obd-based skill family
│   │   ├── SKILL.md              # Overview & routing
│   │   ├── README.md
│   │   ├── package.json          # npm: oceanbase-deploy (legacy)
│   │   ├── references/           # shared safety and capability gates
│   │   ├── cluster-management/   # Cluster lifecycle
│   │   │   ├── SKILL.md
│   │   │   └── references/
│   │   ├── obd-administration/   # OBD controller administration
│   │   │   ├── SKILL.md
│   │   │   └── references/
│   │   ├── obdiag-diagnostics/   # Diagnostics through obd obdiag
│   │   │   ├── SKILL.md
│   │   │   └── references/
│   │   ├── tenant-management/    # Tenant ops
│   │   │   ├── SKILL.md
│   │   │   └── references/
│   │   └── testing-and-benchmark/ # Benchmarks
│   │       ├── SKILL.md
│   │       └── references/
│   ├── seekdb/                   # SeekDB product skill family (standalone)
│   │   ├── SKILL.md              # Overview & routing
│   │   ├── install/              # Install on Linux/macOS/Windows
│   │   ├── build/                # Build from source
│   │   ├── docs/                 # Documentation lookup
│   │   ├── cli/                  # seekdb-cli operations
│   │   ├── importing/            # CSV/Excel import
│   │   └── querying/             # Query and export
│   └── oceanbase-developer/      # Application-development skill family
│       ├── SKILL.md              # Overview & routing
│       ├── sql-writing/          # OceanBase application SQL generation
│       ├── schema-design/        # Table, partition, and index design
│       ├── sql-review/           # SQL correctness and compatibility review
│       └── sql-optimization/     # Plan-driven SQL optimization
```

### Conventions

- **One skill per directory** under `skills/`.
- **`SKILL.md` is the primary artifact.** It uses YAML frontmatter (`name`, `description`, `compatibility`, `metadata`) and is written for AI agents to read and follow.
- **`references/*.md`** contains supplemental documentation loaded on demand — keeps `SKILL.md` under 500 lines.
- **`README.md`** (where present) explains how end-users install and integrate the skill. It is human-facing.
- **`oceanbase-deploy` is a complete routed bundle.** Packaging and manual-install instructions must retain its root entrypoint, shared references, and child skill directories; do not instruct users to paste only the root `SKILL.md`.
- **The root `package.json` is the published npm package authority.** Keep its release version and SPDX license synchronized with the intended release and root `LICENSE`; the nested legacy package is not a substitute.

---

## Current Skills

| Directory | Skill Name | Domain |
|-----------|------------|--------|
| `skills/oceanbase-deploy` | `oceanbase-deploy` | Overview and routing to specialized skills |
| `skills/oceanbase-deploy/cluster-management` | `cluster-management` | Cluster deploy, multi-node maximum-utilization sizing, start, stop, upgrade, OCP CE, monitoring |
| `skills/oceanbase-deploy/obd-administration` | `obd-administration` | OBD controller installation, update, repositories, tools, Web/API, and runtime |
| `skills/oceanbase-deploy/obdiag-diagnostics` | `obdiag-diagnostics` | Diagnostic collection, checks, analysis, scenes, ASH, and RCA through OBD |
| `skills/oceanbase-deploy/tenant-management` | `tenant-management` | Tenant CRUD, backup, restore |
| `skills/oceanbase-deploy/testing-and-benchmark` | `testing-and-benchmark` | Sysbench, TPC-H, TPC-C, mysqltest |
| `skills/seekdb` | `seekdb` (product) | Standalone SeekDB product: overview and routing |
| `skills/seekdb/install` | `seekdb-install` | Install SeekDB on Linux/macOS/Windows (Homebrew / Docker / yum / apt / MSI / pip) |
| `skills/seekdb/build` | `seekdb-build` | Build SeekDB from source: macOS, Linux, Android cross, Windows, Python wheel |
| `skills/seekdb/docs` | `seekdb-docs` | SeekDB documentation lookup |
| `skills/seekdb/cli` | `seekdb-cli` | SQL, schema, vector, and AI operations through seekdb-cli |
| `skills/seekdb/importing` | `importing-to-seekdb` | CSV/Excel import and vectorization |
| `skills/seekdb/querying` | `querying-from-seekdb` | Collection querying and export |
| `skills/oceanbase-developer` | `oceanbase-developer` | Application SQL, schema, index, review, and optimization routing |
| `skills/oceanbase-developer/sql-writing` | `oceanbase-sql-writing` | Version- and compatibility-mode-aware SQL generation |
| `skills/oceanbase-developer/schema-design` | `oceanbase-schema-design` | Workload-driven table, partition, and index design |
| `skills/oceanbase-developer/sql-review` | `oceanbase-sql-review` | SQL compatibility, correctness, safety, and quality review |
| `skills/oceanbase-developer/sql-optimization` | `oceanbase-sql-optimization` | EXPLAIN- and evidence-driven SQL optimization |

---

## How to Work in This Repository

### Adding a New Skill

1. Create `skills/<bundle-name>/` for a top-level bundle, or add a focused child under its owning bundle.
2. Write `SKILL.md` with YAML frontmatter (`name`, `description`, `compatibility`, `metadata`) and clear instructions.
3. Add `references/` for detailed content that should be loaded on demand.
4. Keep `SKILL.md` under 500 lines — move details to `references/`.

### Editing an Existing Skill

- The source of truth for skill content is the relevant `skills/<bundle-name>/.../SKILL.md`.
- When updating commands, flags, or behaviors, verify against official OceanBase documentation.
- Preserve safety rules — do not weaken or remove confirmation requirements for destructive operations.

### What NOT to Do

- Do not add production application source code. This repository is documentation plus release tooling; only add minimal, reproducible acceptance fixtures when they verify a documented Skill contract.
- Do not remove or soften safety warnings (e.g., confirmation before `destroy`, `redeploy`, `failover`).
- Do not invent undocumented commands or flags.
- Do not commit secrets, credentials, or environment-specific configuration.

---

## Skill Quality Guidelines

A high-quality `SKILL.md` should:

- **Be accurate**: commands must match actual CLI behavior.
- **Be safe**: destructive operations must have explicit safety warnings and require user confirmation.
- **Be agent-friendly**: clear, imperative language an LLM can follow without ambiguity.
- **Include examples**: realistic usage patterns for common and edge-case scenarios.
- **Define terminology**: overlapping or confusing terms (e.g., OCP CE vs. commercial OCP) must be defined clearly.
- **Stay focused**: only cover the domain of that specific skill; cross-skill concerns belong in separate skills.
- **Cross-reference**: link to related skills for adjacent functionality.
