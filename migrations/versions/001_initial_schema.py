"""Initial schema for Aegis (all 16 tables).

Revision ID: 001
Revises:
Create Date: 2026-08-17 00:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "001"
down_revision: str | None = None
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    # Enable vector extension on PostgreSQL
    conn = op.get_bind()
    if conn.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # 1. sources
    op.create_table(
        "sources",
        sa.Column("id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("source_type", sa.String(50), nullable=False),
        sa.Column("external_id", sa.String(255), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=True),
        sa.Column("source_metadata", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("source_type", "external_id", name="uq_sources_type_external_id"),
    )
    op.create_index("ix_sources_external_id", "sources", ["external_id"])

    # 2. playlists
    op.create_table(
        "playlists",
        sa.Column("id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("source_id", sa.Uuid(), nullable=False),
        sa.Column("external_playlist_id", sa.String(255), nullable=False, unique=True),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("channel_id", sa.String(255), nullable=True),
        sa.Column("channel_title", sa.Text(), nullable=True),
        sa.Column("playlist_metadata", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["source_id"], ["sources.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_playlists_external_id", "playlists", ["external_playlist_id"])
    op.create_index("ix_playlists_source_id", "playlists", ["source_id"])

    # 3. videos
    op.create_table(
        "videos",
        sa.Column("id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("source_id", sa.Uuid(), nullable=False),
        sa.Column("external_video_id", sa.String(255), nullable=False, unique=True),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("source_status", sa.String(50), nullable=False),
        sa.Column("title", sa.Text(), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_seconds", sa.Integer(), nullable=True),
        sa.Column("language", sa.String(50), nullable=True),
        sa.Column("source_metadata", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["source_id"], ["sources.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_videos_external_video_id", "videos", ["external_video_id"])
    op.create_index("ix_videos_source_id", "videos", ["source_id"])

    # 4. playlist_memberships
    op.create_table(
        "playlist_memberships",
        sa.Column("id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("playlist_id", sa.Uuid(), nullable=False),
        sa.Column("video_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False, default=0),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["playlist_id"], ["playlists.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["video_id"], ["videos.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("playlist_id", "video_id", name="uq_playlist_video_membership"),
    )
    op.create_index("ix_playlist_memberships_playlist_id", "playlist_memberships", ["playlist_id"])
    op.create_index("ix_playlist_memberships_video_id", "playlist_memberships", ["video_id"])

    # 5. processing_runs
    op.create_table(
        "processing_runs",
        sa.Column("id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("video_id", sa.Uuid(), nullable=False),
        sa.Column("source_fingerprint", sa.String(64), nullable=False),
        sa.Column("pipeline_version", sa.String(50), nullable=False),
        sa.Column("schema_version", sa.String(50), nullable=False),
        sa.Column("status", sa.String(50), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_code", sa.String(100), nullable=True),
        sa.Column("error_detail", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["video_id"], ["videos.id"], ondelete="CASCADE"),
        sa.UniqueConstraint(
            "video_id",
            "source_fingerprint",
            "pipeline_version",
            "schema_version",
            name="uq_processing_runs_identity",
        ),
    )
    op.create_index("ix_processing_runs_video_id", "processing_runs", ["video_id"])
    op.create_index("ix_processing_runs_status", "processing_runs", ["status"])

    # 6. stage_runs
    op.create_table(
        "stage_runs",
        sa.Column("id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("processing_run_id", sa.Uuid(), nullable=False),
        sa.Column("stage_name", sa.String(50), nullable=False),
        sa.Column("stage_version", sa.String(50), nullable=False),
        sa.Column("status", sa.String(50), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False, default=0),
        sa.Column("worker_id", sa.String(255), nullable=True),
        sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("heartbeat_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("input_artifact_ids", sa.JSON(), nullable=False),
        sa.Column("output_artifact_ids", sa.JSON(), nullable=False),
        sa.Column("error_code", sa.String(100), nullable=True),
        sa.Column("error_detail", sa.JSON(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["processing_run_id"], ["processing_runs.id"], ondelete="CASCADE"),
        sa.UniqueConstraint(
            "processing_run_id",
            "stage_name",
            "stage_version",
            name="uq_stage_runs_stage_identity",
        ),
    )
    op.create_index("ix_stage_runs_processing_run_id", "stage_runs", ["processing_run_id"])
    op.create_index("ix_stage_runs_status", "stage_runs", ["status"])
    op.create_index("ix_stage_runs_lease_expires_at", "stage_runs", ["lease_expires_at"])

    # 7. artifacts
    op.create_table(
        "artifacts",
        sa.Column("id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("artifact_type", sa.String(50), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("storage_uri", sa.Text(), nullable=False),
        sa.Column("mime_type", sa.String(100), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("schema_version", sa.String(50), nullable=False),
        sa.Column("producer_stage", sa.String(50), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "artifact_type",
            "content_hash",
            "schema_version",
            name="uq_artifacts_type_hash_schema",
        ),
    )
    op.create_index("ix_artifacts_content_hash", "artifacts", ["content_hash"])
    op.create_index("ix_artifacts_artifact_type", "artifacts", ["artifact_type"])

    # 8. evidence
    op.create_table(
        "evidence",
        sa.Column("id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("video_id", sa.Uuid(), nullable=False),
        sa.Column("artifact_id", sa.Uuid(), nullable=False),
        sa.Column("evidence_type", sa.String(50), nullable=False),
        sa.Column("start_seconds", sa.Numeric(10, 3), nullable=True),
        sa.Column("end_seconds", sa.Numeric(10, 3), nullable=True),
        sa.Column("content", sa.Text(), nullable=True),
        sa.Column("confidence", sa.Numeric(5, 4), nullable=True),
        sa.Column("metadata", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["video_id"], ["videos.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["artifact_id"], ["artifacts.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_evidence_video_id", "evidence", ["video_id"])
    op.create_index("ix_evidence_artifact_id", "evidence", ["artifact_id"])
    op.create_index("ix_evidence_type", "evidence", ["evidence_type"])

    # 9. knowledge_packages
    op.create_table(
        "knowledge_packages",
        sa.Column("id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("video_id", sa.Uuid(), nullable=False),
        sa.Column("processing_run_id", sa.Uuid(), nullable=False),
        sa.Column("package_version", sa.Integer(), nullable=False, default=1),
        sa.Column("status", sa.String(50), nullable=False),
        sa.Column("source_fingerprint", sa.String(64), nullable=False),
        sa.Column("pipeline_version", sa.String(50), nullable=False),
        sa.Column("schema_version", sa.String(50), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("confidence", sa.Numeric(5, 4), nullable=True),
        sa.Column("validation_status", sa.String(50), nullable=False),
        sa.Column("summary", sa.JSON(), nullable=False),
        sa.Column("classification", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["video_id"], ["videos.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["processing_run_id"], ["processing_runs.id"], ondelete="CASCADE"),
        sa.UniqueConstraint(
            "video_id",
            "pipeline_version",
            "schema_version",
            "source_fingerprint",
            name="uq_knowledge_packages_identity",
        ),
    )
    op.create_index("ix_knowledge_packages_status", "knowledge_packages", ["status"])
    op.create_index("ix_knowledge_packages_video_id", "knowledge_packages", ["video_id"])

    # 10. knowledge_items
    op.create_table(
        "knowledge_items",
        sa.Column("id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("package_id", sa.Uuid(), nullable=False),
        sa.Column("item_type", sa.String(50), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("content", sa.JSON(), nullable=False),
        sa.Column("confidence", sa.Numeric(5, 4), nullable=True),
        sa.Column("validation_status", sa.String(50), nullable=False),
        sa.Column("evidence_ids", sa.JSON(), nullable=False),
        sa.Column("evidence_support", sa.String(50), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["package_id"], ["knowledge_packages.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_knowledge_items_package_id", "knowledge_items", ["package_id"])
    op.create_index("ix_knowledge_items_type", "knowledge_items", ["item_type"])

    # 11. knowledge_relationships
    op.create_table(
        "knowledge_relationships",
        sa.Column("id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("package_id", sa.Uuid(), nullable=False),
        sa.Column("source_item_id", sa.Uuid(), nullable=False),
        sa.Column("target_item_id", sa.Uuid(), nullable=False),
        sa.Column("relationship_type", sa.String(50), nullable=False),
        sa.Column("confidence", sa.Numeric(5, 4), nullable=True),
        sa.Column("metadata", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["package_id"], ["knowledge_packages.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_item_id"], ["knowledge_items.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["target_item_id"], ["knowledge_items.id"], ondelete="CASCADE"),
        sa.UniqueConstraint(
            "package_id",
            "source_item_id",
            "target_item_id",
            "relationship_type",
            name="uq_knowledge_relationships_quad",
        ),
    )
    op.create_index(
        "ix_knowledge_relationships_package_id", "knowledge_relationships", ["package_id"]
    )
    op.create_index(
        "ix_knowledge_relationships_source_item", "knowledge_relationships", ["source_item_id"]
    )
    op.create_index(
        "ix_knowledge_relationships_target_item", "knowledge_relationships", ["target_item_id"]
    )

    # 12. embeddings
    op.create_table(
        "embeddings",
        sa.Column("id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("knowledge_item_id", sa.Uuid(), nullable=False),
        sa.Column("embedding_model", sa.String(100), nullable=False),
        sa.Column("embedding_version", sa.String(50), nullable=False),
        sa.Column("embedding", sa.Text(), nullable=True),
        sa.Column("search_text", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["knowledge_item_id"], ["knowledge_items.id"], ondelete="CASCADE"),
        sa.UniqueConstraint(
            "knowledge_item_id",
            "embedding_model",
            "embedding_version",
            name="uq_embeddings_item_model_version",
        ),
    )
    op.create_index("ix_embeddings_knowledge_item_id", "embeddings", ["knowledge_item_id"])

    # 13. idempotency_records
    op.create_table(
        "idempotency_records",
        sa.Column("id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("operation_key", sa.String(64), nullable=False, unique=True),
        sa.Column("stage_name", sa.String(50), nullable=False),
        sa.Column("stage_version", sa.String(50), nullable=False),
        sa.Column("source_fingerprint", sa.String(64), nullable=False),
        sa.Column("config_hash", sa.String(64), nullable=False),
        sa.Column("provider", sa.String(100), nullable=False),
        sa.Column("model", sa.String(100), nullable=False),
        sa.Column("schema_version", sa.String(50), nullable=False),
        sa.Column("status", sa.String(50), nullable=False),
        sa.Column("worker_id", sa.String(255), nullable=True),
        sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("heartbeat_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("result_artifact_id", sa.Uuid(), nullable=True),
        sa.Column("result_metadata", sa.JSON(), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False, default=1),
        sa.Column("error_code", sa.String(100), nullable=True),
        sa.Column("error_detail", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["result_artifact_id"], ["artifacts.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_idempotency_records_op_key", "idempotency_records", ["operation_key"])
    op.create_index("ix_idempotency_records_status", "idempotency_records", ["status"])
    op.create_index(
        "ix_idempotency_records_lease_expires_at", "idempotency_records", ["lease_expires_at"]
    )

    # 14. review_tasks
    op.create_table(
        "review_tasks",
        sa.Column("id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("entity_type", sa.String(50), nullable=False),
        sa.Column("entity_id", sa.Uuid(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(50), nullable=False),
        sa.Column("reviewer_id", sa.String(255), nullable=True),
        sa.Column("resolution_notes", sa.Text(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_review_tasks_status", "review_tasks", ["status"])
    op.create_index("ix_review_tasks_entity", "review_tasks", ["entity_type", "entity_id"])

    # 15. pipeline_versions
    op.create_table(
        "pipeline_versions",
        sa.Column("id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("pipeline_version", sa.String(50), nullable=False),
        sa.Column("schema_version", sa.String(50), nullable=False),
        sa.Column("config_hash", sa.String(64), nullable=False),
        sa.Column("configuration", sa.JSON(), nullable=False),
        sa.Column("ranking_weights", sa.JSON(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, default=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "pipeline_version",
            "schema_version",
            "config_hash",
            name="uq_pipeline_versions_identity",
        ),
    )
    op.create_index("ix_pipeline_versions_active", "pipeline_versions", ["is_active"])

    # 16. audit_events
    op.create_table(
        "audit_events",
        sa.Column("id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("event_type", sa.String(50), nullable=False),
        sa.Column("entity_type", sa.String(50), nullable=False),
        sa.Column("entity_id", sa.Uuid(), nullable=False),
        sa.Column("actor", sa.String(100), nullable=False, default="system"),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audit_events_event_type", "audit_events", ["event_type"])
    op.create_index("ix_audit_events_entity", "audit_events", ["entity_type", "entity_id"])
    op.create_index("ix_audit_events_created_at", "audit_events", ["created_at"])


def downgrade() -> None:
    op.drop_table("audit_events")
    op.drop_table("pipeline_versions")
    op.drop_table("review_tasks")
    op.drop_table("idempotency_records")
    op.drop_table("embeddings")
    op.drop_table("knowledge_relationships")
    op.drop_table("knowledge_items")
    op.drop_table("knowledge_packages")
    op.drop_table("evidence")
    op.drop_table("artifacts")
    op.drop_table("stage_runs")
    op.drop_table("processing_runs")
    op.drop_table("playlist_memberships")
    op.drop_table("videos")
    op.drop_table("playlists")
    op.drop_table("sources")
