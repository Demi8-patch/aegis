# Aegis Control API Specification

## Endpoints

### System
- `GET /health` - Healthcheck verifying database and storage connectivity.
- `GET /` - Service metadata and version information.
- `GET /docs` - Interactive OpenAPI Swagger documentation.
- `GET /openapi.json` - Raw OpenAPI 3.1 JSON schema.

### Sources & Playlists (Phase 2)
- `POST /api/v1/sources/discover` - Discover playlist and enqueue video ingestion.
- `GET /api/v1/sources/{id}` - Get source details.
- `GET /api/v1/playlists/{id}` - Get playlist and ordered videos.
- `GET /api/v1/videos/{id}` - Get video status and metadata.

### Processing & Review (Phase 3 & 6)
- `POST /api/v1/processing/runs` - Trigger or resume compilation run.
- `GET /api/v1/processing/runs/{id}` - Get processing run status and stage progression.
- `GET /api/v1/review/tasks` - List pending operator review tasks.
- `POST /api/v1/review/tasks/{id}/resolve` - Approve or reject knowledge items.

### MCP (Phase 5)
- Streamable HTTP endpoint: `http://localhost:8001/mcp`
- Read-only tools: `search_knowledge`, `get_knowledge`, `get_evidence`, `search_sources`, `get_source`.
