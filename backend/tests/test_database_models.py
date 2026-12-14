"""Tests for SQLAlchemy ORM models, relationships, and Alembic migrations."""

import uuid
from pathlib import Path

from alembic.config import Config
from sqlalchemy import inspect
from sqlalchemy.orm import Session

from alembic import command
from app.models import (
    AgentRun,
    AgentStepLog,
    HazardReport,
    HazardVerificationEvent,
    KnowledgeChunk,
    KnowledgeDocument,
    RouteAssessmentReport,
    RouteAssessmentRequest,
    RouteCandidate,
)


def test_alembic_upgrade_creates_all_tables(tmp_path: Path, monkeypatch) -> None:
    """Running Alembic upgrade head creates all 9 schema tables cleanly."""
    db_file = tmp_path / "alembic_test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{db_file.as_posix()}")

    from app.core.config import get_settings

    get_settings.cache_clear()
    try:
        alembic_cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
        alembic_cfg.set_main_option(
            "script_location", str(Path(__file__).resolve().parents[1] / "alembic")
        )
        command.upgrade(alembic_cfg, "head")

        from app.database.session import build_engine

        engine = build_engine(f"sqlite+pysqlite:///{db_file.as_posix()}")
        table_names = set(inspect(engine).get_table_names())
        engine.dispose()

        expected = {
            "agent_runs",
            "agent_step_logs",
            "hazard_reports",
            "hazard_verification_events",
            "knowledge_documents",
            "knowledge_chunks",
            "route_assessment_requests",
            "route_candidates",
            "route_assessment_reports",
        }
        assert expected.issubset(table_names)
    finally:
        get_settings.cache_clear()


def test_hazard_and_verification_audit_models(db_session: Session) -> None:
    """HazardReport persists simulated flags and cascades verification audit events."""
    hazard = HazardReport(
        title="Shahrah-e-Faisal Waterlogging",
        description="Standing water near Nursery Flyover.",
        hazard_type="flooding",
        severity="high",
        verification_status="unverified",
        lifecycle_status="active",
        latitude=24.8648,
        longitude=67.0604,
        geom="POINT(67.0604 24.8648)",
        area_name="Shahrah-e-Faisal",
        reporter_type="system_seed",
        is_simulated=True,
        confidence_score=0.92,
        missing_fields_json=[],
    )
    db_session.add(hazard)
    db_session.flush()

    event = HazardVerificationEvent(
        hazard_id=hazard.id,
        previous_status="unverified",
        new_status="verified",
        actor="ops_lead",
        rationale="Confirmed via municipal feed.",
    )
    db_session.add(event)
    db_session.commit()
    db_session.refresh(hazard)

    assert hazard.is_simulated is True
    assert len(hazard.verification_events) == 1
    assert hazard.verification_events[0].actor == "ops_lead"


def test_knowledge_and_route_and_agent_models(db_session: Session) -> None:
    """Knowledge, RouteAssessment, and AgentRun models persist and link properly."""
    run = AgentRun(
        thread_id=f"rt_{uuid.uuid4().hex[:8]}",
        workflow_mode="route_assessment",
        status="completed",
        input_payload_json={"origin": "Saddar", "destination": "JPMC"},
    )
    db_session.add(run)
    db_session.flush()

    step = AgentStepLog(
        agent_run_id=run.id,
        step_order=1,
        node_name="supervisor",
        status="completed",
        duration_ms=42,
        input_summary_json={},
        output_summary_json={"next": "location_verification"},
    )
    db_session.add(step)

    doc = KnowledgeDocument(
        title="Karachi Flood Driving SOP",
        filename="flood_sop.pdf",
        file_path="/app/data/uploads/doc1.pdf",
        sha256_hash="a" * 64,
        category="flood_safety_guidelines",
        page_count=5,
        chunk_count=1,
        ingestion_status="indexed",
    )
    db_session.add(doc)
    db_session.flush()

    chunk = KnowledgeChunk(
        document_id=doc.id,
        chroma_id="doc1_p1_c0",
        page_number=1,
        chunk_index=0,
        token_estimate=120,
        content_preview="Do not drive through standing water deeper than wheel hub.",
    )
    db_session.add(chunk)

    req = RouteAssessmentRequest(
        agent_run_id=run.id,
        origin_text="Empress Market",
        origin_lat=24.8622,
        origin_lng=67.0282,
        destination_text="JPMC",
        destination_lat=24.8524,
        destination_lng=67.0439,
        vehicle_profile="ambulance",
        status="completed",
    )
    db_session.add(req)
    db_session.flush()

    candidate = RouteCandidate(
        assessment_request_id=req.id,
        route_index=0,
        rank_order=1,
        distance_meters=3420.5,
        duration_seconds=410.0,
        composite_cost=410.0,
        geometry_geojson={"type": "LineString", "coordinates": [[67.0282, 24.8622], [67.0439, 24.8524]]},
        geom="LINESTRING(67.0282 24.8622, 67.0439 24.8524)",
        risk_score=0.0,
        risk_level="low",
        assessment_status="no_reported_hazards_found",
        matched_hazards_json=[],
        explanation_summary="No reported hazards found in available data.",
    )
    db_session.add(candidate)
    db_session.flush()

    report = RouteAssessmentReport(
        assessment_request_id=req.id,
        recommended_route_id=candidate.id,
        overall_status="no_reported_hazards_found",
        executive_summary="No reported hazards found in available data.",
        safety_recommendations_json=[],
        rag_citations_json=[],
        verification_verdict="approved_with_caveats",
        verification_warnings_json=["Live traffic is not monitored."],
        data_completeness_score=1.0,
    )
    db_session.add(report)
    db_session.commit()

    db_session.refresh(req)
    assert len(req.candidates) == 1
    assert req.report is not None
    assert req.report.recommended_route_id == candidate.id
    assert len(run.steps) == 1
    assert len(doc.chunks) == 1

