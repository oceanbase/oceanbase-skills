# OceanBase Skills

A collection of **AI Agent Skills** for OceanBase products — designed for use with Claude Code, Cursor, Windsurf, and any other agent that supports the **Agent Skills Specification**.

Each skill is a self-contained directory with a `SKILL.md` file (plus optional `references/`) that gives AI agents the domain knowledge needed to help you develop on and operate OceanBase products correctly and safely.

---

## Available Skills

### oceanbase-deploy — OceanBase Deployment & Operations (via obd)

| Skill | Description |
|-------|-------------|
| [`oceanbase-deploy`](./skills/oceanbase-deploy/) | Overview & routing — start here if unsure which skill to use |
| [`cluster-management`](./skills/oceanbase-deploy/cluster-management/) | Cluster lifecycle: deploy, multi-node maximum-utilization sizing, start, stop, upgrade, component changes, OCP CE takeover, monitoring |
| [`obd-administration`](./skills/oceanbase-deploy/obd-administration/) | OBD installation, update, repositories, credentials, tools, Web/API, runtime, and telemetry |
| [`obdiag-diagnostics`](./skills/oceanbase-deploy/obdiag-diagnostics/) | Bounded diagnostic collection, checks, analysis, scenes, ASH, and RCA through `obd obdiag` |
| [`tenant-management`](./skills/oceanbase-deploy/tenant-management/) | Tenant CRUD, backup, restore, workload optimization |
| [`testing-and-benchmark`](./skills/oceanbase-deploy/testing-and-benchmark/) | Sysbench, TPC-H, TPC-C, mysqltest benchmarks |

### seekdb — SeekDB Full Lifecycle Skills (install / build / docs / CLI / import / query)

| Skill | Description |
|-------|-------------|
| [`seekdb`](./skills/seekdb/) | Overview & routing for standalone SeekDB |
| [`seekdb/install`](./skills/seekdb/install/) | Install/deploy SeekDB via Homebrew, Docker, yum, apt, pip, Windows MSI |
| [`seekdb/build`](./skills/seekdb/build/) | Build SeekDB from source for macOS, Linux, Android, Windows, Python wheel |
| [`seekdb/docs`](./skills/seekdb/docs/) | Documentation search — SQL syntax, vector/hybrid search, SDK, integration, deployment; ~1000 doc catalog entries |
| [`seekdb/cli`](./skills/seekdb/cli/) | `seekdb-cli` — SQL / schema / table data profiling / vector collections / AI models, all JSON output, AI-Agent friendly |
| [`seekdb/importing`](./skills/seekdb/importing/) | Import CSV/Excel data into SeekDB, with per-column vectorization |
| [`seekdb/querying`](./skills/seekdb/querying/) | Query/export — scalar filters, hybrid search (full-text + semantic), export results to CSV/Excel |

### oceanbase-developer — Application SQL, Schema, and Optimization

The v2.0.4 acceptance target is OceanBase CE 4.4.2.1 in MySQL mode. Other versions and Oracle mode require separate validation. See the [user acceptance plan](./tests/developer/USER_ACCEPTANCE.md) for scope and reproducible checks.

| Skill | Description |
|-------|-------------|
| [`oceanbase-developer`](./skills/oceanbase-developer/) | Overview and routing for application-development work on OceanBase |
| [`sql-writing`](./skills/oceanbase-developer/references/sql-writing.md) | Write application SQL against the active project schema and MyBatis mappings |
| [`schema-design`](./skills/oceanbase-developer/references/schema-design.md) | Design tables, partitions, keys, and indexes from workload evidence |
| [`sql-review`](./skills/oceanbase-developer/references/sql-review.md) | Review SQL changes in a diff, including caller guards and dynamic branches |
| [`sql-optimization`](./skills/oceanbase-developer/references/sql-optimization.md) | Trace slow requests using tenant audit records and cached plans |

The developer bundle is offline-first: it includes original core cards for common SQL, schema/index decisions, and plan analysis. Version-specific syntax is resolved from an immutable public documentation revision; an authorized private documentation source can be used internally without becoming a dependency for external users.

> More skills are on the way. Planned areas include OceanBase kernel tuning, migration, and more.

---

## Quick Start

### Install via skills.sh (recommended)

```bash
# Install the oceanbase-deploy bundle (includes every child skill and reference)
npx skills add oceanbase/oceanbase-skills --skill oceanbase-deploy

# Install the seekdb standalone skill (install / build from source)
npx skills add oceanbase/oceanbase-skills --skill seekdb

# Install the OceanBase application-development skill
npx skills add oceanbase/oceanbase-skills --skill oceanbase-developer

# Or install all skills from this repo
npx skills add oceanbase/oceanbase-skills
```

### Manual install — clone and copy

Clone the repository, then copy the skill directories into your agent's skills
folder. A plain clone follows the default branch. For a repeatable installation,
set `SKILLS_COMMIT` to the full SHA of the reviewed public commit and verify the checkout before copying.

```bash
git clone https://github.com/oceanbase/oceanbase-skills.git
cd oceanbase-skills
: "${SKILLS_COMMIT:?Set SKILLS_COMMIT to the reviewed public commit SHA}"
git checkout --detach "$SKILLS_COMMIT" && test "$(git rev-parse HEAD)" = "$SKILLS_COMMIT" || exit 1

# oceanbase-deploy (copy the complete routed bundle)
mkdir -p .claude/skills
cp -R skills/oceanbase-deploy .claude/skills/

# SeekDB standalone skill bundle (install + build + docs + cli + importing + querying)
cp -R skills/seekdb .claude/skills/

# OceanBase application-development bundle (SQL + schema + review + optimization)
cp -R skills/oceanbase-developer .claude/skills/
```

Cursor and Windsurf use the same layout under `.cursor/skills/` and
`.windsurf/skills/` respectively.

Install `oceanbase-developer` as one directory containing its root entry point and four workflow references. Keep the root entry point, shared references and child directories together when installing `oceanbase-deploy`. If a required file is missing, provide only non-executable orientation.

### Browse the skills on GitHub

Inspect or clone the complete skill bundle in the repository:

```
https://github.com/oceanbase/oceanbase-skills/tree/master/skills/oceanbase-deploy
```

---

## Agent Integration

### Claude Code / Cursor / Windsurf (via skills.sh)

```bash
npx skills add oceanbase/oceanbase-skills --skill oceanbase-deploy
```

`npx skills add` automatically detects your IDE (Claude Code, Cursor, Windsurf, etc.) and installs to the right directory.

### Claude Code (manual)

Use the clone-and-copy steps in [Manual install](#manual-install--clone-and-copy) above. Copy the complete `skills/oceanbase-deploy/` directory into `.claude/skills/`; do not place only its root `SKILL.md`.

### Qoder

The repository includes `.qoder-plugin/plugin.json` for the Qoder plugin loader. It points Qoder at the complete `skills/oceanbase-developer`, `skills/oceanbase-deploy`, and `skills/seekdb` directories; there is no separate standalone CLI installation command. Install or enable the plugin from the Qoder IDE, then verify that the complete routed bundle directories were loaded.

### Other Agents

Use an integration that preserves and resolves the complete `oceanbase-deploy/` directory tree. A platform that accepts only one pasted rules file cannot safely execute this routed bundle; the root file alone is suitable only for non-executable orientation.

---

## Example Prompts

After loading the skills, ask your agent for concrete tasks. Below are examples grouped by skill.

### Cluster Management

```text
Deploy a local OceanBase community edition — just get it running quickly
```

```text
Use config.yaml to deploy an OceanBase community edition cluster named test-cluster
```

```text
Help me deploy OCP
```

```text
Start test-cluster directly and check its status after startup
```

```text
How do I add Prometheus and Grafana monitoring to ob-test
```

### Tenant Management

```text
Create a tenant named mysql on test-cluster
```

```text
Configure the backup path for the mysql tenant on test-cluster and run a backup
```

### SeekDB (standalone install / build)

```text
Install SeekDB on my Mac
```

```text
Deploy a SeekDB instance with Docker
```

```text
Build the Linux rpm package of SeekDB from source
```

### SeekDB (docs / cli / import / query)

```text
What does the hybrid search SQL syntax look like in seekdb?
```

```text
Use seekdb-cli to list all tables and run the column profile for the orders table
```

```text
Import this Excel file into seekdb and vectorize the Description column
```

```text
Search "deployment best practices" in the my_docs collection and export the top 20 results to results.xlsx
```

### Testing & Benchmark

```text
Run a sysbench test against the mysql tenant on test-cluster
```

```text
Give me the full TPC-H command and parameters
```

### Application Development

```text
Write a MySQL-mode OceanBase query for cursor-based pagination over the orders table
```

```text
Design the tables and indexes for this order-search API, and explain each index tradeoff
```

```text
Review this SQL for OceanBase 4.x MySQL mode. Do not execute it.
```

```text
Analyze this EXPLAIN plan and propose the smallest measurable optimization
```

### Tips

- Want the agent to execute directly? Say **"go ahead and run it"**.
- Want a plan first? Say **"don't run anything yet, just give me the commands and steps"**.
- For destructive operations, say **"I confirm high-risk operations are allowed"** or **"don't run destructive commands yet"**.

---

## Repository Structure

```
oceanbase-skills/
├── .claude-plugin/
│   └── marketplace.json               # skills.sh discovery manifest
├── README.md
├── AGENTS.md
├── package.json
├── LICENSE
└── skills/
    ├── oceanbase-deploy/              # OceanBase obd deployment & ops
    │   ├── SKILL.md                   # Overview & routing
    │   ├── README.md
    │   ├── package.json
    │   ├── references/                # Shared safety, capability, and evidence gates
    │   ├── cluster-management/        # Cluster lifecycle
    │   │   ├── SKILL.md
    │   │   └── references/
    │   ├── obd-administration/         # OBD controller administration
    │   │   ├── SKILL.md
    │   │   └── references/
    │   ├── obdiag-diagnostics/         # Diagnostics through obd obdiag
    │   │   ├── SKILL.md
    │   │   └── references/
    │   ├── tenant-management/         # Tenant ops
    │   │   ├── SKILL.md
    │   │   └── references/
    │   └── testing-and-benchmark/     # Benchmarks
    │       ├── SKILL.md
    │       └── references/
    ├── seekdb/                        # Standalone SeekDB — full lifecycle
    │   ├── SKILL.md                   # Overview & routing (6 sub-skills)
    │   ├── package.json
    │   ├── install/                   # Install via Homebrew/Docker/yum/apt/pip/MSI
    │   ├── build/                     # Build from source (macOS/Linux/Android/Windows)
    │   ├── docs/                      # Documentation catalog (~1000 entries)
    │   ├── cli/                       # seekdb-cli usage guide
    │   ├── importing/                 # CSV/Excel import + vectorization
    │   └── querying/                  # Scalar + hybrid search, CSV/Excel export
    └── oceanbase-developer/           # Application SQL, schema, and optimization
        ├── SKILL.md                   # Overview & routing
        ├── package.json
        └── references/                # Four workflows and shared guidance
```

Each skill follows the **Agent Skills Specification**:

| File | Purpose |
|------|---------|
| `SKILL.md` | Main skill content with YAML frontmatter — consumed by AI agents |
| `references/*.md` | Supplemental documentation, loaded on demand to save context |

---

## Release Quality

- [v2.0.4 release-candidate evidence](./docs/release-evidence/v2.0.4.md)
- [Maintainer release process](./docs/RELEASING.md)

The evidence document lists both tested and explicitly unverified scenarios. Do not infer whole-product runtime coverage from a package version or a Skill description.

---

## Contributing

Contributions are welcome. To add a new skill:

1. Create `skills/<your-skill-name>/`.
2. Write `SKILL.md` with YAML frontmatter (`name`, `description`, `compatibility`, `metadata`) and clear, agent-friendly instructions.
3. Add `references/` for detailed supplemental content (loaded on demand, not always in context).
4. Keep `SKILL.md` under 500 lines; move details to `references/`.
5. Test your skill by loading it into Claude Code and running representative prompts.

Please keep skill content factual, concise, and safe — especially for destructive or irreversible operations.

---

## License

[Apache License 2.0](./LICENSE)
