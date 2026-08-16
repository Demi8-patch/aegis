# MCP Tools Reference (Model Context Protocol 2026-07-28)

Aegis implements 5 read-only MCP tools over `stdio` and Streamable HTTP. All tools are served from `apps/mcp/src/aegis_mcp/server.py`.

---

## 1. `search_knowledge`

Performs hybrid semantic vector search + PostgreSQL lexical full-text search across published knowledge items with confidence and item type filtering.

### Signature & Parameters
```python
async def search_knowledge(
    query: str,
    item_types: list[str] | None = None,
    min_confidence: float = 0.0,
    limit: int = 10,
) -> dict[str, Any]
```

### Parameter Details
- `query` (str, required): Natural language search query.
- `item_types` (list[str], optional): Filter by knowledge item types: `["CONCEPT", "PROCEDURE", "RULE", "FACT"]`.
- `min_confidence` (float, optional, default: `0.0`): Minimum confidence threshold (range `0.0` to `1.0`).
- `limit` (int, optional, default: `10`): Max results to return.

### Response Schema
```json
{
  "query": "LangGraph state management",
  "total": 1,
  "results": [
    {
      "knowledge_id": "7fa8b9c0-1234-5678-9abc-def012345678",
      "item_type": "PROCEDURE",
      "title": "Configuring PostgreSQL Checkpointing in LangGraph",
      "content": "To persist state across worker restarts...",
      "confidence": 0.95,
      "score": 0.88,
      "evidence": [
        {
          "evidence_id": "9ea1b2c3-4567-89ab-cdef-0123456789ab",
          "video_id": "5fa6b7c8-9012-3456-789a-bcdef0123456",
          "start_seconds": 124.5,
          "end_seconds": 185.0,
          "snippet": "...we configure the PostgresSaver checkpointer using the async connection pool..."
        }
      ]
    }
  ]
}
```

---

## 2. `get_knowledge`

Retrieves complete knowledge item details by its UUID, including all bound evidence citations and knowledge graph relationships.

### Signature & Parameters
```python
async def get_knowledge(knowledge_id: str) -> dict[str, Any]
```

### Response Schema
```json
{
  "knowledge_id": "7fa8b9c0-1234-5678-9abc-def012345678",
  "found": true,
  "package_id": "1ab2c3d4-e5f6-7890-abcd-ef1234567890",
  "video_id": "5fa6b7c8-9012-3456-789a-bcdef0123456",
  "item_type": "PROCEDURE",
  "title": "Configuring PostgreSQL Checkpointing in LangGraph",
  "content": "To persist state across worker restarts...",
  "confidence": 0.95,
  "evidence_support": "SUPPORTED",
  "evidence": [
    {
      "evidence_id": "9ea1b2c3-4567-89ab-cdef-0123456789ab",
      "video_id": "5fa6b7c8-9012-3456-789a-bcdef0123456",
      "evidence_type": "TRANSCRIPT",
      "start_seconds": 124.5,
      "end_seconds": 185.0,
      "content": "Raw transcript text...",
      "confidence": 0.98
    }
  ],
  "relationships": [
    {
      "relationship_id": "2bc3d4e5-f6a7-8901-bcde-f0123456789a",
      "source_item_id": "7fa8b9c0-1234-5678-9abc-def012345678",
      "target_item_id": "3cd4e5f6-a7b8-9012-cdef-0123456789ab",
      "relationship_type": "PREREQUISITE_FOR",
      "confidence": 0.92,
      "metadata": {}
    }
  ],
  "package_version": 1,
  "published_at": "2026-08-17T00:00:00Z"
}
```

---

## 3. `get_evidence`

Fetches raw transcript segments, exact video timestamps, and video metadata by `evidence_id`.

### Signature & Parameters
```python
async def get_evidence(evidence_id: str) -> dict[str, Any]
```

### Response Schema
```json
{
  "evidence_id": "9ea1b2c3-4567-89ab-cdef-0123456789ab",
  "found": true,
  "video_id": "5fa6b7c8-9012-3456-789a-bcdef0123456",
  "video_url": "https://www.youtube.com/watch?v=example123",
  "video_title": "LangGraph Deep Dive Tutorial",
  "evidence_type": "TRANSCRIPT",
  "start_seconds": 124.5,
  "end_seconds": 185.0,
  "content": "Transcript audio snippet text...",
  "confidence": 0.98,
  "created_at": "2026-08-17T00:00:00Z"
}
```

---

## 4. `search_sources`

Searches imported video playlists and individual video sources by query text, title, or channel.

### Signature & Parameters
```python
async def search_sources(query: str, limit: int = 10) -> dict[str, Any]
```

---

## 5. `get_source`

Retrieves source details, ingestion status, duration, and list of published package versions for a video, playlist, or root source record.

### Signature & Parameters
```python
async def get_source(source_id: str) -> dict[str, Any]
```
