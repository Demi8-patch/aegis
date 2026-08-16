# Aegis Antigravity Customizations Bundle

This directory contains the shareable Antigravity skill, plugin, rules, and configuration for **Aegis**.

---

## What Is Included

```text
.agents/
├── skills/
│   └── aegis/
│       ├── SKILL.md                          # Primary instruction file with YAML frontmatter
│       ├── references/
│       │   ├── pipeline-stages.md            # 10-stage execution pipeline specification
│       │   ├── mcp-tools.md                  # 5 read-only MCP tools API & response schemas
│       │   ├── database-and-storage.md       # PostgreSQL schema, pgvector HNSW, S3 storage
│       │   └── commands-and-workflows.md     # Ingestion, lease reconciliation, runbooks
│       └── scripts/
│           ├── run_pipeline.sh               # Pipeline execution helper script
│           └── healthcheck.sh                # Stack healthcheck helper script
├── plugins/
│   └── aegis/
│       ├── plugin.json                       # Plugin manifest
│       ├── mcp_config.json                   # MCP Server registration config
│       ├── rules/
│       │   └── AGENTS.md                     # Bundled workspace architectural rules
│       └── skills/                           # Bundled skills
├── skills.json                               # Explicit skills registration for VCS sharing
└── plugins.json                              # Explicit plugins registration for VCS sharing
```

---

## How to Share & Use

### Option 1: Automatic Workspace Discovery (Recommended for Git Collaborators)
When team members clone this repository, Antigravity automatically discovers `.agents/` and reads:
- `.agents/skills.json` $\rightarrow$ activates the `aegis` skill.
- `.agents/plugins.json` $\rightarrow$ activates the `aegis` plugin and MCP server config.
- `AGENTS.md` $\rightarrow$ enforces architectural rules and domain boundaries.

No manual installation is needed for developers working directly inside this repository.

### Option 2: Global Installation Across All Projects
To use the Aegis skill and MCP tools in other projects or globally on your machine:

```bash
./infra/scripts/install_antigravity_customizations.sh --global
```

### Option 3: Export & Distribute as an Archive
To create a standalone portable `.tar.gz` bundle for air-gapped systems or distribution:

```bash
./infra/scripts/package_antigravity_bundle.sh
```

Output is saved to `dist/aegis-antigravity-customizations.tar.gz`.

### Option 4: Install Into Another Repository
To install the Aegis skill and plugin into an external workspace:

```bash
./infra/scripts/install_antigravity_customizations.sh --workspace /path/to/target/project
```
