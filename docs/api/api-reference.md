# Aegis REST API Reference

The Aegis Control API is built on FastAPI 0.139 and provides a RESTful interface for playlist discovery, video ingestion, pipeline compilation management, evidence timeline inspection, operator review resolution, and hybrid semantic search.

* **Base URL**: `http://localhost:8000`
* **OpenAPI Documentation**: `http://localhost:8000/docs`
* **OpenAPI Specification (JSON)**: `http://localhost:8000/openapi.json`

---

## 1. System Endpoints

### 1.1 Health Check
Checks the operational health and connectivity to PostgreSQL and S3/MinIO storage.

* **Endpoint**: `GET /health`
* **Response Code**: `200 OK`

#### Example Request
```bash
curl -X GET "http://localhost:8000/health"
```

#### Example Response
```json
{
  "status": "healthy",
  "version": "1.0.0",
  "database": "connected",
  "storage": "connected"
}
```

---

### 1.2 Service Metadata
Returns service name, operational status, and documentation pointers.

* **Endpoint**: `GET /`
* **Response Code**: `200 OK`

#### Example Request
```bash
curl -X GET "http://localhost:8000/"
```

#### Example Response
```json
{
  "service": "Aegis Knowledge Compiler API",
  "status": "operational",
  "docs_url": "/docs",
  "version": "1.0.0"
}
```

---

## 2. Playlists API

### 2.1 Discover & Import Playlist
Discovers a YouTube playlist or external course, fetches its video list, and registers all videos in the database.

* **Endpoint**: `POST /api/v1/playlists/discover`
* **Request Content-Type**: `application/json`
* **Response Code**: `201 Created`

#### Request Body
| Field | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `url` | string | Yes | The URL of the YouTube playlist or channel. |
| `source_type` | string | No | Source type: `YOUTUBE` (default), `VIMEO`, `LOCAL_VIDEO`. |

#### Example Request
```bash
curl -X POST "http://localhost:8000/api/v1/playlists/discover" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://www.youtube.com/playlist?list=PL1234567890abcdef",
    "source_type": "YOUTUBE"
  }'
```

#### Example Response
```json
{
  "playlist_id": "a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d",
  "source_id": "b2c3d4e5-f6a7-8b9c-0d1e-2f3a4b5c6d7e",
  "video_count": 12,
  "video_ids": [
    "c3d4e5f6-a7b8-9c0d-1e2f-3a4b5c6d7e8f",
    "d4e5f6a7-b89c-0d1e-2f3a-4b5c6d7e8f9a"
  ],
  "raw_metadata_artifact_id": "e5f6a7b8-9c0d-1e2f-3a4b-5c6d7e8f9a0b"
}
```

---

### 2.2 List Playlists
Returns a paginated list of all imported playlists.

* **Endpoint**: `GET /api/v1/playlists`
* **Query Parameters**:
  * `limit` (integer, optional, default: 50, range: 1–200): Page size.
  * `offset` (integer, optional, default: 0): Pagination offset.
* **Response Code**: `200 OK`

#### Example Request
```bash
curl -X GET "http://localhost:8000/api/v1/playlists?limit=10&offset=0"
```

#### Example Response
```json
[
  {
    "id": "a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d",
    "source_id": "b2c3d4e5-f6a7-8b9c-0d1e-2f3a4b5c6d7e",
    "external_playlist_id": "PL1234567890abcdef",
    "url": "https://www.youtube.com/playlist?list=PL1234567890abcdef",
    "title": "Complete Distributed Systems Course",
    "description": "Learn Paxos, Raft, vector clocks, and consensus protocols.",
    "channel_title": "Distributed Systems Lab",
    "created_at": "2026-08-16T18:30:00Z"
  }
]
```

---

### 2.3 Get Playlist Detail
Retrieves comprehensive details of a playlist including all ordered member videos.

* **Endpoint**: `GET /api/v1/playlists/{playlist_id}`
* **Response Code**: `200 OK`

#### Example Request
```bash
curl -X GET "http://localhost:8000/api/v1/playlists/a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d"
```

#### Example Response
```json
{
  "id": "a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d",
  "source_id": "b2c3d4e5-f6a7-8b9c-0d1e-2f3a4b5c6d7e",
  "external_playlist_id": "PL1234567890abcdef",
  "url": "https://www.youtube.com/playlist?list=PL1234567890abcdef",
  "title": "Complete Distributed Systems Course",
  "description": "Learn Paxos, Raft, vector clocks, and consensus protocols.",
  "channel_title": "Distributed Systems Lab",
  "video_count": 2,
  "created_at": "2026-08-16T18:30:00Z",
  "videos": [
    {
      "position": 0,
      "video_id": "c3d4e5f6-a7b8-9c0d-1e2f-3a4b5c6d7e8f",
      "external_video_id": "dQw4w9WgXcQ",
      "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
      "title": "Lesson 1: Introduction to Consensus",
      "duration_seconds": 1845,
      "status": "DISCOVERED"
    },
    {
      "position": 1,
      "video_id": "d4e5f6a7-b89c-0d1e-2f3a-4b5c6d7e8f9a",
      "external_video_id": "eQx5z8WhYbR",
      "url": "https://www.youtube.com/watch?v=eQx5z8WhYbR",
      "title": "Lesson 2: The Raft Protocol Explained",
      "duration_seconds": 2420,
      "status": "PROCESSED"
    }
  ]
}
```

---

## 3. Videos API

### 3.1 List Videos
Returns a list of videos with optional filtering by playlist or status.

* **Endpoint**: `GET /api/v1/videos`
* **Query Parameters**:
  * `playlist_id` (UUID, optional): Filter by playlist ID.
  * `status_filter` (string, optional): Filter by status (`DISCOVERED`, `ACQUIRED`, `PROCESSED`, `FAILED`, `UNAVAILABLE`).
  * `limit` (integer, optional, default: 50): Number of records.
  * `offset` (integer, optional, default: 0): Pagination offset.
* **Response Code**: `200 OK`

#### Example Request
```bash
curl -X GET "http://localhost:8000/api/v1/videos?status_filter=PROCESSED&limit=20"
```

#### Example Response
```json
[
  {
    "id": "c3d4e5f6-a7b8-9c0d-1e2f-3a4b5c6d7e8f",
    "source_id": "b2c3d4e5-f6a7-8b9c-0d1e-2f3a4b5c6d7e",
    "external_video_id": "dQw4w9WgXcQ",
    "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    "title": "Lesson 1: Introduction to Consensus",
    "duration_seconds": 1845,
    "status": "PROCESSED",
    "published_at": "2026-08-16T18:45:00Z",
    "created_at": "2026-08-16T18:30:00Z"
  }
]
```

---

### 3.2 Get Video Detail
Retrieves video metadata, processing run history, and published knowledge package versions.

* **Endpoint**: `GET /api/v1/videos/{video_id}`
* **Response Code**: `200 OK`

#### Example Request
```bash
curl -X GET "http://localhost:8000/api/v1/videos/c3d4e5f6-a7b8-9c0d-1e2f-3a4b5c6d7e8f"
```

#### Example Response
```json
{
  "id": "c3d4e5f6-a7b8-9c0d-1e2f-3a4b5c6d7e8f",
  "source_id": "b2c3d4e5-f6a7-8b9c-0d1e-2f3a4b5c6d7e",
  "external_video_id": "dQw4w9WgXcQ",
  "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
  "title": "Lesson 1: Introduction to Consensus",
  "duration_seconds": 1845,
  "language": "en",
  "status": "PROCESSED",
  "source_metadata": { "resolution": "1080p", "fps": 30 },
  "published_at": "2026-08-16T18:45:00Z",
  "created_at": "2026-08-16T18:30:00Z",
  "processing_runs": [
    {
      "run_id": "f7a8b9c0-d1e2-3f4a-5b6c-7d8e9f0a1b2c",
      "pipeline_version": "1.0.0",
      "status": "COMPLETED",
      "started_at": "2026-08-16T18:35:00Z",
      "completed_at": "2026-08-16T18:44:50Z",
      "error_code": null
    }
  ],
  "packages": [
    {
      "package_id": "1a2b3c4d-5e6f-7a8b-9c0d-1e2f3a4b5c6d",
      "version": "1.0.0",
      "status": "PUBLISHED",
      "validation_status": "VALID",
      "confidence": 0.94,
      "published_at": "2026-08-16T18:45:00Z"
    }
  ]
}
```

---

### 3.3 Get Video Timeline
Retrieves the complete chronological evidence timeline (transcripts with millisecond timestamps) for a video.

* **Endpoint**: `GET /api/v1/videos/{video_id}/timeline`
* **Response Code**: `200 OK`

#### Example Request
```bash
curl -X GET "http://localhost:8000/api/v1/videos/c3d4e5f6-a7b8-9c0d-1e2f-3a4b5c6d7e8f/timeline"
```

#### Example Response
```json
[
  {
    "id": "2b3c4d5e-6f7a-8b9c-0d1e-2f3a4b5c6d7e",
    "evidence_type": "TRANSCRIPT_CHUNK",
    "start_seconds": 12.5,
    "end_seconds": 24.8,
    "content": "In this lecture, we will explore the fundamental problem of distributed consensus and Byzantine fault tolerance.",
    "confidence": 0.98,
    "metadata": { "speaker": "Instructor" }
  },
  {
    "id": "3c4d5e6f-7a8b-9c0d-1e2f-3a4b5c6d7e8f",
    "evidence_type": "TRANSCRIPT_CHUNK",
    "start_seconds": 25.0,
    "end_seconds": 42.1,
    "content": "The FLP impossibility theorem proves that in an asynchronous network, no deterministic consensus protocol can guarantee liveness.",
    "confidence": 0.95,
    "metadata": { "speaker": "Instructor" }
  }
]
```

---

## 4. Processing Runs API

### 4.1 Trigger Compilation Run
Triggers or resumes an end-to-end knowledge compilation pipeline execution for a video.

* **Endpoint**: `POST /api/v1/runs`
* **Request Content-Type**: `application/json`
* **Response Code**: `202 Accepted`

#### Request Body
| Field | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `video_id` | UUID | Yes | Target video identifier. |
| `pipeline_version` | string | No | Pipeline version (default: `"1.0.0"`). |
| `schema_version` | string | No | Schema version (default: `"1.0.0"`). |

#### Example Request
```bash
curl -X POST "http://localhost:8000/api/v1/runs" \
  -H "Content-Type: application/json" \
  -d '{
    "video_id": "c3d4e5f6-a7b8-9c0d-1e2f-3a4b5c6d7e8f",
    "pipeline_version": "1.0.0",
    "schema_version": "1.0.0"
  }'
```

#### Example Response
```json
{
  "video_id": "c3d4e5f6-a7b8-9c0d-1e2f-3a4b5c6d7e8f",
  "processing_run_id": "f7a8b9c0-d1e2-3f4a-5b6c-7d8e9f0a1b2c",
  "status": "COMPLETED",
  "package_id": "1a2b3c4d-5e6f-7a8b-9c0d-1e2f3a4b5c6d",
  "is_published": true,
  "error": null
}
```

---

### 4.2 List Runs
Lists processing runs with optional filtering by video ID or run status.

* **Endpoint**: `GET /api/v1/runs`
* **Query Parameters**:
  * `video_id` (UUID, optional): Filter by video ID.
  * `status_filter` (string, optional): Filter by status (`PENDING`, `RUNNING`, `COMPLETED`, `FAILED`).
  * `limit` (integer, optional, default: 50): Result limit.
  * `offset` (integer, optional, default: 0): Offset.
* **Response Code**: `200 OK`

---

### 4.3 Get Run Detail
Retrieves run metadata along with all nested stage execution logs and attempt counts.

* **Endpoint**: `GET /api/v1/runs/{run_id}`
* **Response Code**: `200 OK`

#### Example Response
```json
{
  "id": "f7a8b9c0-d1e2-3f4a-5b6c-7d8e9f0a1b2c",
  "video_id": "c3d4e5f6-a7b8-9c0d-1e2f-3a4b5c6d7e8f",
  "source_fingerprint": "sha256:abc123def456...",
  "pipeline_version": "1.0.0",
  "schema_version": "1.0.0",
  "status": "COMPLETED",
  "started_at": "2026-08-16T18:35:00Z",
  "completed_at": "2026-08-16T18:44:50Z",
  "error_code": null,
  "error_detail": null,
  "created_at": "2026-08-16T18:35:00Z",
  "stage_runs": [
    {
      "id": "4d5e6f7a-8b9c-0d1e-2f3a-4b5c6d7e8f9a",
      "stage_name": "ACQUIRE",
      "stage_version": "1.0.0",
      "status": "COMPLETED",
      "attempt_count": 1,
      "worker_id": "worker-1",
      "started_at": "2026-08-16T18:35:02Z",
      "completed_at": "2026-08-16T18:35:20Z",
      "error_code": null
    },
    {
      "id": "5e6f7a8b-9c0d-1e2f-3a4b-5c6d7e8f9a0b",
      "stage_name": "VALIDATE",
      "stage_version": "1.0.0",
      "status": "COMPLETED",
      "attempt_count": 1,
      "worker_id": "worker-1",
      "started_at": "2026-08-16T18:43:10Z",
      "completed_at": "2026-08-16T18:43:40Z",
      "error_code": null
    }
  ]
}
```

---

### 4.4 Retry Run
Retries a failed or stalled processing run.

* **Endpoint**: `POST /api/v1/runs/{run_id}/retry`
* **Response Code**: `202 Accepted`

---

## 5. Knowledge & Retrieval API

### 5.1 Hybrid Knowledge Search
Performs hybrid semantic and lexical search over published knowledge items with evidence citation binding.

* **Endpoint**: `POST /api/v1/knowledge/search`
* **Request Content-Type**: `application/json`
* **Response Code**: `200 OK`

#### Request Body
| Field | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `query` | string | Yes | Natural language search query. |
| `limit` | integer | No | Maximum results to return (default: 10, max: 100). |
| `min_confidence` | float | No | Minimum confidence threshold $[0.0, 1.0]$ (default: 0.0). |
| `item_types` | array[string] | No | Filter by item types (`CONCEPT`, `PROCEDURE`, `RULE`, `WARNING`). |
| `package_ids` | array[UUID] | No | Filter by specific package IDs. |

#### Example Request
```bash
curl -X POST "http://localhost:8000/api/v1/knowledge/search" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "How does Raft elect a new leader during network partition?",
    "limit": 5,
    "min_confidence": 0.8
  }'
```

#### Example Response
```json
{
  "query": "How does Raft elect a new leader during network partition?",
  "total": 3,
  "results": [
    {
      "knowledge_id": "6f7a8b9c-0d1e-2f3a-4b5c-6d7e8f9a0b1c",
      "item_type": "PROCEDURE",
      "title": "Raft Leader Election and Heartbeat Timeout Procedure",
      "content": {
        "summary": "Followers increment current term, transition to Candidate, vote for themselves, and broadcast RequestVote RPCs.",
        "steps": [
          "1. Wait for election timer timeout without receiving AppendEntries heartbeat.",
          "2. Increment term number and transition state to Candidate.",
          "3. Send RequestVote RPCs to all peers and await majority quorum."
        ]
      },
      "confidence": 0.96,
      "score": 0.9124,
      "evidence": [
        {
          "evidence_id": "7a8b9c0d-1e2f-3a4b-5c6d-7e8f9a0b1c2d",
          "video_id": "d4e5f6a7-b89c-0d1e-2f3a-4b5c6d7e8f9a",
          "start_seconds": 340.0,
          "end_seconds": 395.5,
          "snippet": "When a follower's election timer expires, it increments its term, votes for itself, and sends RequestVote messages to all other nodes in the cluster."
        }
      ]
    }
  ]
}
```

---

### 5.2 List Knowledge Packages
Lists versioned knowledge packages with summary statistics.

* **Endpoint**: `GET /api/v1/knowledge/packages`
* **Query Parameters**:
  * `video_id` (UUID, optional): Filter by video ID.
  * `status_filter` (string, optional): Filter by status (`DRAFT`, `PUBLISHED`, `ARCHIVED`).
  * `limit` (integer, optional, default: 50): Number of records.
  * `offset` (integer, optional, default: 0): Offset.
* **Response Code**: `200 OK`

---

### 5.3 Get Knowledge Package Detail
Retrieves complete package structure including all embedded knowledge items and semantic relationship graphs.

* **Endpoint**: `GET /api/v1/knowledge/packages/{package_id}`
* **Response Code**: `200 OK`

---

### 5.4 Get Knowledge Item Detail
Fetches an individual knowledge item with fully resolved evidence records and relationships.

* **Endpoint**: `GET /api/v1/knowledge/items/{item_id}`
* **Response Code**: `200 OK`

---

## 6. Evidence API

### 6.1 Get Evidence Detail
Retrieves raw transcript snippet, start/end seconds, video association, and confidence score.

* **Endpoint**: `GET /api/v1/evidence/{evidence_id}`
* **Response Code**: `200 OK`

#### Example Response
```json
{
  "id": "7a8b9c0d-1e2f-3a4b-5c6d-7e8f9a0b1c2d",
  "video_id": "d4e5f6a7-b89c-0d1e-2f3a-4b5c6d7e8f9a",
  "video_url": "https://www.youtube.com/watch?v=eQx5z8WhYbR",
  "video_title": "Lesson 2: The Raft Protocol Explained",
  "artifact_id": "8b9c0d1e-2f3a-4b5c-6d7e-8f9a0b1c2d3e",
  "evidence_type": "TRANSCRIPT_CHUNK",
  "start_seconds": 340.0,
  "end_seconds": 395.5,
  "content": "When a follower's election timer expires, it increments its term, votes for itself, and sends RequestVote messages to all other nodes.",
  "confidence": 0.98,
  "metadata": {},
  "created_at": "2026-08-16T18:38:00Z"
}
```

---

### 6.2 List Evidence for Video
Lists all extracted evidence snippets for a video ordered chronologically.

* **Endpoint**: `GET /api/v1/evidence/video/{video_id}`
* **Response Code**: `200 OK`

---

## 7. Operator Review Tasks API

### 7.1 List Review Tasks
Lists operator review queue items with optional status filtering.

* **Endpoint**: `GET /api/v1/reviews`
* **Query Parameters**:
  * `status_filter` (string, optional): Filter by status (`PENDING`, `APPROVED`, `REJECTED`, `RESOLVED`).
  * `limit` (integer, optional, default: 50): Limit.
  * `offset` (integer, optional, default: 0): Offset.
* **Response Code**: `200 OK`

---

### 7.2 Get Review Task Detail
Retrieves a specific operator review task with diagnostic details.

* **Endpoint**: `GET /api/v1/reviews/{task_id}`
* **Response Code**: `200 OK`

---

### 7.3 Resolve Review Task
Approves or rejects a flagged knowledge item with operator notes.

* **Endpoint**: `POST /api/v1/reviews/{task_id}/resolve`
* **Request Content-Type**: `application/json`
* **Response Code**: `200 OK`

#### Request Body
| Field | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `decision` | string | Yes | Decision: `APPROVED`, `REJECTED`, or `RESOLVED`. |
| `reviewer_id` | string | Yes | Operator identifier. |
| `resolution_notes` | string | No | Optional explanation of review decision. |

#### Example Request
```bash
curl -X POST "http://localhost:8000/api/v1/reviews/8b9c0d1e-2f3a-4b5c-6d7e-8f9a0b1c2d3e/resolve" \
  -H "Content-Type: application/json" \
  -d '{
    "decision": "APPROVED",
    "reviewer_id": "operator-alice",
    "resolution_notes": "Verified against lecture slide at 14:20; claim is fully factual."
  }'
```

#### Example Response
```json
{
  "id": "8b9c0d1e-2f3a-4b5c-6d7e-8f9a0b1c2d3e",
  "status": "APPROVED",
  "reviewer_id": "operator-alice",
  "resolution_notes": "Verified against lecture slide at 14:20; claim is fully factual.",
  "resolved_at": "2026-08-16T19:00:00Z"
}
```
