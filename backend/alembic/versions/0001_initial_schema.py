"""Initial SafeRoute AI schema (8 core tables + PostGIS extension).

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-11
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op
from app.database.types import JSONBType, SpatialGeography

revision: str = "0001_initial_schema"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    is_postgres = bind.dialect.name == "postgresql"

    if is_postgres:
        op.execute("CREATE EXTENSION IF NOT EXISTS postgis")

    op.create_table(
        "agent_runs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("thread_id", sa.String(length=120), nullable=False),
        sa.Column("workflow_mode", sa.String(length=30), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("input_payload_json", JSONBType, nullable=False),
        sa.Column("final_state_summary_json", JSONBType, nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_agent_runs_thread_id", "agent_runs", ["thread_id"], unique=True)
    op.create_index("ix_agent_runs_status", "agent_runs", ["status"])

    op.create_table(
        "agent_step_logs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "agent_run_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("agent_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("step_order", sa.Integer(), nullable=False),
        sa.Column("node_name", sa.String(length=60), nullable=False),
        sa.Column("execution_group", sa.String(length=40), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("input_summary_json", JSONBType, nullable=False),
        sa.Column("output_summary_json", JSONBType, nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_agent_step_logs_agent_run_id", "agent_step_logs", ["agent_run_id"])

    op.create_table(
        "hazard_reports",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("hazard_type", sa.String(length=40), nullable=False),
        sa.Column("severity", sa.String(length=20), nullable=False),
        sa.Column("verification_status", sa.String(length=30), nullable=False),
        sa.Column("lifecycle_status", sa.String(length=20), nullable=False),
        sa.Column("latitude", sa.Double(), nullable=False),
        sa.Column("longitude", sa.Double(), nullable=False),
        sa.Column("geom", SpatialGeography(geometry_type="POINT", srid=4326), nullable=False),
        sa.Column("address_text", sa.String(length=300), nullable=True),
        sa.Column("area_name", sa.String(length=120), nullable=True),
        sa.Column("affected_lanes", sa.String(length=80), nullable=True),
        sa.Column("passability", sa.String(length=40), nullable=True),
        sa.Column("reporter_type", sa.String(length=30), nullable=False),
        sa.Column("is_simulated", sa.Boolean(), nullable=False),
        sa.Column("confidence_score", sa.Double(), nullable=False),
        sa.Column("missing_fields_json", JSONBType, nullable=False),
        sa.Column(
            "agent_run_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("agent_runs.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("reported_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verified_by", sa.String(length=100), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_hazard_reports_hazard_type", "hazard_reports", ["hazard_type"])
    op.create_index("ix_hazard_reports_severity", "hazard_reports", ["severity"])
    op.create_index(
        "ix_hazard_reports_verification_status", "hazard_reports", ["verification_status"]
    )
    op.create_index("ix_hazard_reports_lifecycle_status", "hazard_reports", ["lifecycle_status"])
    op.create_index("ix_hazard_reports_area_name", "hazard_reports", ["area_name"])
    op.create_index("ix_hazard_reports_is_simulated", "hazard_reports", ["is_simulated"])
    op.create_index(
        "ix_hazard_reports_status_composite",
        "hazard_reports",
        ["lifecycle_status", "verification_status", "severity"],
    )
    if is_postgres:
        op.execute("CREATE INDEX ix_hazard_reports_geom ON hazard_reports USING GIST (geom)")

    op.create_table(
        "hazard_verification_events",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "hazard_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("hazard_reports.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("previous_status", sa.String(length=30), nullable=False),
        sa.Column("new_status", sa.String(length=30), nullable=False),
        sa.Column("actor", sa.String(length=100), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_hazard_verification_events_hazard_id",
        "hazard_verification_events",
        ["hazard_id"],
    )

    op.create_table(
        "knowledge_documents",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("file_path", sa.String(length=500), nullable=False),
        sa.Column("sha256_hash", sa.String(length=64), nullable=False, unique=True),
        sa.Column("category", sa.String(length=60), nullable=False),
        sa.Column("page_count", sa.Integer(), nullable=False),
        sa.Column("chunk_count", sa.Integer(), nullable=False),
        sa.Column("ingestion_status", sa.String(length=30), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("is_simulated_sample", sa.Boolean(), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_knowledge_documents_category", "knowledge_documents", ["category"])

    op.create_table(
        "knowledge_chunks",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "document_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("knowledge_documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("chroma_id", sa.String(length=120), nullable=False, unique=True),
        sa.Column("page_number", sa.Integer(), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("token_estimate", sa.Integer(), nullable=False),
        sa.Column("content_preview", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_knowledge_chunks_document_id", "knowledge_chunks", ["document_id"])

    op.create_table(
        "route_assessment_requests",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "agent_run_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("agent_runs.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("origin_text", sa.String(length=300), nullable=False),
        sa.Column("origin_lat", sa.Double(), nullable=True),
        sa.Column("origin_lng", sa.Double(), nullable=True),
        sa.Column("destination_text", sa.String(length=300), nullable=False),
        sa.Column("destination_lat", sa.Double(), nullable=True),
        sa.Column("destination_lng", sa.Double(), nullable=True),
        sa.Column("vehicle_profile", sa.String(length=30), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("interrupt_payload_json", JSONBType, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_route_assessment_requests_status", "route_assessment_requests", ["status"]
    )

    op.create_table(
        "route_candidates",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "assessment_request_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("route_assessment_requests.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("route_index", sa.Integer(), nullable=False),
        sa.Column("rank_order", sa.Integer(), nullable=False),
        sa.Column("distance_meters", sa.Double(), nullable=False),
        sa.Column("duration_seconds", sa.Double(), nullable=False),
        sa.Column("composite_cost", sa.Double(), nullable=False),
        sa.Column("geometry_geojson", JSONBType, nullable=False),
        sa.Column("geom", SpatialGeography(geometry_type="LINESTRING", srid=4326), nullable=False),
        sa.Column("risk_score", sa.Double(), nullable=False),
        sa.Column("risk_level", sa.String(length=20), nullable=False),
        sa.Column("assessment_status", sa.String(length=40), nullable=False),
        sa.Column("matched_hazards_json", JSONBType, nullable=False),
        sa.Column("explanation_summary", sa.Text(), nullable=False),
    )
    op.create_index(
        "ix_route_candidates_assessment_request_id",
        "route_candidates",
        ["assessment_request_id"],
    )
    if is_postgres:
        op.execute("CREATE INDEX ix_route_candidates_geom ON route_candidates USING GIST (geom)")

    op.create_table(
        "route_assessment_reports",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "assessment_request_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("route_assessment_requests.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "recommended_route_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("route_candidates.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("overall_status", sa.String(length=40), nullable=False),
        sa.Column("executive_summary", sa.Text(), nullable=False),
        sa.Column("safety_recommendations_json", JSONBType, nullable=False),
        sa.Column("rag_citations_json", JSONBType, nullable=False),
        sa.Column("verification_verdict", sa.String(length=30), nullable=False),
        sa.Column("verification_warnings_json", JSONBType, nullable=False),
        sa.Column("data_completeness_score", sa.Double(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("route_assessment_reports")
    op.drop_table("route_candidates")
    op.drop_table("route_assessment_requests")
    op.drop_table("knowledge_chunks")
    op.drop_table("knowledge_documents")
    op.drop_table("hazard_verification_events")
    op.drop_table("hazard_reports")
    op.drop_table("agent_step_logs")
    op.drop_table("agent_runs")

