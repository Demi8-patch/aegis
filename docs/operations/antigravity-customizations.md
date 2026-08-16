# Antigravity Customizations & Team Sharing Guide

Aegis is packaged with first-class **Antigravity Skills**, **Plugins**, and **MCP Server configurations** to provide automated, AI-assisted workflows for compiling video playlists, inspecting knowledge items, and debugging pipeline stages.

---

## 1. Customization Architecture

Aegis implements the standard Antigravity progressive disclosure customization pattern:

* **Skill (`skills/aegis/SKILL.md`)**: Contains instructions, workflow steps, parameters, and references for the agent. Injected into context on-demand when the agent or user invokes Aegis compilation or MCP queries.
* **Plugin (`plugins/aegis/plugin.json`)**: Bundles the skill, `AGENTS.md` rules, and `mcp_config.json` into a single shareable package.
* **Declarations (`skills.json`, `plugins.json`)**: Explicit declarations at `.agents/` root that enable Antigravity to discover and activate customizations upon cloning the repository.

---

## 2. Sharing Workflows

### Team Version Control (Git)
Commit the `.agents/` directory to Git. When any teammate clones the repository, Antigravity discovers `.agents/plugins.json` and `.agents/skills.json` automatically.

### Global Installation
Install the Aegis skill and plugin into the user's global Antigravity configuration (`~/.gemini/antigravity-cli/skills/` and `~/.gemini/config/plugins/`):

```bash
./infra/scripts/install_antigravity_customizations.sh --global
```

### Standalone Bundle Distribution
Package all customizations into an archive for releases or air-gapped environments:

```bash
./infra/scripts/package_antigravity_bundle.sh
```

---

## 3. Registered MCP Tools

When the Aegis plugin or MCP configuration is active, Antigravity has access to the following 5 read-only tools:

1. `search_knowledge`: Hybrid semantic and full-text search across published items.
2. `get_knowledge`: Detailed item retrieval with citations and graph relationships.
3. `get_evidence`: Transcript snippet, timestamp seconds, and confidence score.
4. `search_sources`: Search imported playlists and videos.
5. `get_source`: Ingestion metadata and published package versions.
