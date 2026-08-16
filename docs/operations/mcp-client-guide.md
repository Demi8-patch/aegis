# Aegis Model Context Protocol (MCP) Client Integration Guide

The **Aegis MCP Server** exposes compiled, evidence-grounded knowledge packages to AI agents, coding assistants, and LLM workflows according to the **Model Context Protocol (MCP 2026-07-28)** specification.

The server supports two transport modes:
1. **Standard Input/Output (`stdio`)**: For local agent runners, IDE plugins, and desktop applications (e.g. Claude Desktop, Cursor, Windsurf).
2. **Streamable HTTP (`http`)**: For remote agent frameworks, containerized microservices, and multi-tenant AI systems.

---

## 1. Client Configuration

### 1.1 Claude Desktop

Add Aegis to your `claude_desktop_config.json` (located at `~/.config/Claude/claude_desktop_config.json` on Linux/macOS or `%APPDATA%\Claude\claude_desktop_config.json` on Windows).

#### Stdio Mode (Local Subprocess)
```json
{
  "mcpServers": {
    "aegis-knowledge": {
      "command": "uv",
      "args": [
        "--directory",
        "/path/to/aegis",
        "run",
        "python",
        "-m",
        "aegis_mcp.server"
      ],
      "env": {
        "DATABASE_URL": "postgresql+asyncpg://aegis_user:aegis_password@localhost:5432/aegis_db",
        "OPENAI_API_KEY": "sk-..."
      }
    }
  }
}
```

#### Streamable HTTP Mode
When running the Aegis MCP Docker container on port `8001`:
```json
{
  "mcpServers": {
    "aegis-remote": {
      "url": "http://localhost:8001/mcp"
    }
  }
}
```

---

### 1.2 Cursor IDE

In Cursor, configure your MCP server in Settings $\rightarrow$ Features $\rightarrow$ MCP or create `.cursor/mcp.json` in your project root:

```json
{
  "mcpServers": {
    "aegis": {
      "command": "uv",
      "args": [
        "--directory",
        "/path/to/aegis",
        "run",
        "python",
        "-m",
        "aegis_mcp.server"
      ],
      "env": {
        "DATABASE_URL": "postgresql+asyncpg://aegis_user:aegis_password@localhost:5432/aegis_db",
        "OPENAI_API_KEY": "sk-..."
      }
    }
  }
}
```

---

### 1.3 Windsurf / Cline / Roo Code

Configure the MCP server in your client's extension settings:
* **Server Name**: `aegis-knowledge`
* **Transport Type**: `stdio`
* **Command**: `uv`
* **Args**: `["--directory", "/path/to/aegis", "run", "python", "-m", "aegis_mcp.server"]`

---

### 1.4 Custom Python Agent Client (MCP SDK v2)

```python
import asyncio
from mcp.client.session import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client


async def query_aegis():
    server_params = StdioServerParameters(
        command="uv",
        args=["--directory", "/path/to/aegis", "run", "python", "-m", "aegis_mcp.server"],
        env={
            "DATABASE_URL": "postgresql+asyncpg://aegis_user:aegis_password@localhost:5432/aegis_db",
            "OPENAI_API_KEY": "sk-...",
        },
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            # Search for consensus algorithms
            result = await session.call_tool(
                "search_knowledge",
                arguments={
                    "query": "How does Raft handle split brain during partition?",
                    "limit": 3,
                    "min_confidence": 0.85,
                },
            )
            print("Search Results:", result)


if __name__ == "__main__":
    asyncio.run(query_aegis())
```

---

## 2. Tool Reference (5 Read-Only Tools)

The Aegis MCP server exposes 5 read-only tools designed to enable comprehensive knowledge exploration and fact verification.

```
┌─────────────────────────────────────────────────────────────┐
│                    Aegis MCP 2026-07-28                     │
├─────────────────────────────────────────────────────────────┤
│  1. search_knowledge  ───> Hybrid vector + lexical search    │
│  2. get_knowledge     ───> Fetch item + bound citations     │
│  3. get_evidence      ───> Fetch raw timestamped snippet    │
│  4. search_sources    ───> Query playlists and videos       │
│  5. get_source        ───> Inspect source ingestion status  │
└─────────────────────────────────────────────────────────────┘
```

---

### 2.1 `search_knowledge`
Executes hybrid semantic vector and lexical retrieval over all published knowledge packages with evidence citation resolution.

#### Arguments
| Parameter | Type | Required | Default | Description |
| :--- | :--- | :---: | :---: | :--- |
| `query` | string | Yes | - | Natural language question or search phrase. |
| `item_types` | list[string] | No | `null` | Filter by item types (`CONCEPT`, `PROCEDURE`, `RULE`, `WARNING`, `EXAMPLE`). |
| `min_confidence` | float | No | `0.0` | Minimum confidence score filter ($0.0$ to $1.0$). |
| `limit` | integer | No | `10` | Maximum number of ranked results to return. |

#### Example Tool Call
```json
{
  "name": "search_knowledge",
  "arguments": {
    "query": "How do vector clocks detect concurrent modifications?",
    "item_types": ["CONCEPT", "PROCEDURE"],
    "min_confidence": 0.8,
    "limit": 3
  }
}
```

#### Example Output
```json
{
  "query": "How do vector clocks detect concurrent modifications?",
  "total": 1,
  "results": [
    {
      "knowledge_id": "9a8b7c6d-5e4f-3a2b-1c0d-9e8f7a6b5c4d",
      "item_type": "CONCEPT",
      "title": "Vector Clocks and Causality Detection",
      "content": {
        "summary": "Vector clocks track causality across distributed nodes. Event A happened before B if every component in A's vector clock is <= B's vector clock and at least one component is strictly <.",
        "properties": ["Detects concurrent conflicting writes", "Requires N-sized vector where N is number of nodes"]
      },
      "confidence": 0.96,
      "score": 0.9241,
      "evidence": [
        {
          "evidence_id": "8a7b6c5d-4e3f-2a1b-0c9d-8e7f6a5b4c3d",
          "video_id": "7a6b5c4d-3e2f-1a0b-9c8d-7e6f5a4b3c2d",
          "start_seconds": 620.0,
          "end_seconds": 685.2,
          "snippet": "Two events are concurrent if neither vector clock dominates the other. When a merge occurs, vector clocks allow systems like DynamoDB to detect that a conflict must be reconciled."
        }
      ]
    }
  ]
}
```

---

### 2.2 `get_knowledge`
Fetches a single structured knowledge item by its UUID, including all bound evidence citations, semantic relationships, and package version metadata.

#### Arguments
| Parameter | Type | Required | Description |
| :--- | :--- | :---: | :--- |
| `knowledge_id` | string | Yes | UUID of the target knowledge item. |

#### Example Tool Call
```json
{
  "name": "get_knowledge",
  "arguments": {
    "knowledge_id": "9a8b7c6d-5e4f-3a2b-1c0d-9e8f7a6b5c4d"
  }
}
```

#### Example Output
```json
{
  "knowledge_id": "9a8b7c6d-5e4f-3a2b-1c0d-9e8f7a6b5c4d",
  "found": true,
  "package_id": "6a5b4c3d-2e1f-0a9b-8c7d-6e5f4a3b2c1d",
  "video_id": "7a6b5c4d-3e2f-1a0b-9c8d-7e6f5a4b3c2d",
  "item_type": "CONCEPT",
  "title": "Vector Clocks and Causality Detection",
  "content": {
    "summary": "Vector clocks track causality across distributed nodes."
  },
  "confidence": 0.96,
  "evidence_support": "SUPPORTED",
  "evidence": [
    {
      "evidence_id": "8a7b6c5d-4e3f-2a1b-0c9d-8e7f6a5b4c3d",
      "video_id": "7a6b5c4d-3e2f-1a0b-9c8d-7e6f5a4b3c2d",
      "evidence_type": "TRANSCRIPT_CHUNK",
      "start_seconds": 620.0,
      "end_seconds": 685.2,
      "content": "Two events are concurrent if neither vector clock dominates the other...",
      "confidence": 0.98
    }
  ],
  "relationships": [
    {
      "relationship_id": "5a4b3c2d-1e0f-9a8b-7c6d-5e4f3a2b1c0d",
      "source_item_id": "9a8b7c6d-5e4f-3a2b-1c0d-9e8f7a6b5c4d",
      "target_item_id": "4a3b2c1d-0e9f-8a7b-6c5d-4e3f2a1b0c9d",
      "relationship_type": "REQUIRES",
      "confidence": 0.95,
      "metadata": {}
    }
  ],
  "package_version": "1.0.0",
  "published_at": "2026-08-16T18:45:00Z"
}
```

---

### 2.3 `get_evidence`
Retrieves the raw source transcript segment or visual snippet, start/end timestamps, associated video metadata, and extraction confidence.

#### Arguments
| Parameter | Type | Required | Description |
| :--- | :--- | :---: | :--- |
| `evidence_id` | string | Yes | UUID of the evidence record. |

#### Example Tool Call
```json
{
  "name": "get_evidence",
  "arguments": {
    "evidence_id": "8a7b6c5d-4e3f-2a1b-0c9d-8e7f6a5b4c3d"
  }
}
```

---

### 2.4 `search_sources`
Searches imported sources, playlists, and videos by title, URL, channel, or video identifier.

#### Arguments
| Parameter | Type | Required | Default | Description |
| :--- | :--- | :---: | :---: | :--- |
| `query` | string | Yes | - | Search term. |
| `limit` | integer | No | `10` | Maximum results to return. |

#### Example Tool Call
```json
{
  "name": "search_sources",
  "arguments": {
    "query": "Distributed Systems",
    "limit": 5
  }
}
```

---

### 2.5 `get_source`
Fetches detailed metadata, video duration, and published knowledge packages for a given video, playlist, or source root UUID.

#### Arguments
| Parameter | Type | Required | Description |
| :--- | :--- | :---: | :--- |
| `source_id` | string | Yes | UUID of the source, playlist, or video. |

#### Example Tool Call
```json
{
  "name": "get_source",
  "arguments": {
    "source_id": "7a6b5c4d-3e2f-1a0b-9c8d-7e6f5a4b3c2d"
  }
}
```

---

## 3. Recommended Agent System Prompt

When configuring an AI agent with the Aegis MCP server, include the following instructions in your agent's system prompt:

```text
You have access to Aegis, an authoritative knowledge compiler that stores verified instructional knowledge extracted from instructional media courses.

Guidelines for using Aegis:
1. When answering technical questions or generating code, always use `search_knowledge` to retrieve verified concepts, procedures, and rules.
2. In your responses, cite the source evidence and timestamps (e.g. "[Lesson 2 at 10:20 - 11:25]") so the user can verify the grounding.
3. If an explanation requires prerequisites or related concepts, use `get_knowledge` to inspect relationships.
4. Do NOT invent facts or hallucinate steps not supported by the retrieved evidence citations.
```
