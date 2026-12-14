"""LangGraph node implementations wrapping each specialist agent with trace logging."""

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from langgraph.types import interrupt

from app.agents.hazard_agent import HazardDetectionAgent
from app.agents.location_agent import LocationVerificationAgent
from app.agents.rag_agent import RagRoadKnowledgeAgent
from app.agents.risk_agent import RiskAssessmentAgent
from app.agents.route_agent import RoutePlanningAgent
from app.agents.supervisor import SupervisorAgent
from app.agents.verification_agent import VerificationAgent
from app.graph.state import AgentTraceEntry, SafeRouteState
from app.schemas.common import VehicleProfile
from app.services.spatial_risk import ActiveHazardRecord


@dataclass
class GraphDependencies:
    """Dependency container injected into LangGraph nodes."""

    hazard_agent: HazardDetectionAgent
    location_agent: LocationVerificationAgent
    rag_agent: RagRoadKnowledgeAgent
    route_agent: RoutePlanningAgent
    risk_agent: RiskAssessmentAgent
    verification_agent: VerificationAgent
    load_active_hazards: Callable[[], list[ActiveHazardRecord]]


def _make_trace(
    state: SafeRouteState,
    *,
    node_name: str,
    execution_group: str | None,
    status: str,
    start_ts: float,
    output_summary: dict[str, Any],
    error_message: str | None = None,
) -> AgentTraceEntry:
    elapsed_ms = max(1, int((time.perf_counter() - start_ts) * 1000))
    step_order = len(state.get("trace_logs", [])) + 1
    return AgentTraceEntry(
        step_order=step_order,
        node_name=node_name,
        execution_group=execution_group,
        status=status,  # type: ignore[typeddict-item]
        duration_ms=elapsed_ms,
        output_summary=output_summary,
        error_message=error_message,
    )


def build_nodes(deps: GraphDependencies) -> dict[str, Callable[[SafeRouteState], dict[str, Any]]]:
    """Create all LangGraph node callables bound to GraphDependencies."""

    def supervisor_node(state: SafeRouteState) -> dict[str, Any]:
        start_ts = time.perf_counter()
        decision = SupervisorAgent.route_from_supervisor(state)
        next_names = (
            [s.node for s in decision] if isinstance(decision, list) else [decision]
        )
        return {
            "next_actions": next_names,
            "completed_nodes": ["supervisor"],
            "trace_logs": [
                _make_trace(
                    state,
                    node_name="supervisor",
                    execution_group=None,
                    status="completed",
                    start_ts=start_ts,
                    output_summary={"next_actions": next_names},
                )
            ],
        }

    def hazard_detection_node(state: SafeRouteState) -> dict[str, Any]:
        start_ts = time.perf_counter()
        raw_text = state.get("raw_report_text") or ""
        extracted = deps.hazard_agent.run(raw_text)
        data = extracted.model_dump(mode="json")
        for key, value in (state.get("hazard_overrides") or {}).items():
            if value is not None and key in data:
                data[key] = value
        return {
            "detected_hazard": data,
            "completed_nodes": ["hazard_detection"],
            "trace_logs": [
                _make_trace(
                    state,
                    node_name="hazard_detection",
                    execution_group=None,
                    status="completed",
                    start_ts=start_ts,
                    output_summary={
                        "hazard_type": data["hazard_type"],
                        "severity": data["severity"],
                        "missing_fields": data["missing_fields"],
                    },
                )
            ],
        }

    def location_verification_node(state: SafeRouteState) -> dict[str, Any]:
        start_ts = time.perf_counter()
        detected = state.get("detected_hazard") or {}
        loc_res = deps.location_agent.run(
            workflow_mode=state["workflow_mode"],
            hazard_location_text=(
                state.get("hazard_location_text")
                or detected.get("location_text_extracted")
                or state.get("raw_report_text")
            ),
            origin_text=state.get("origin_input"),
            destination_text=state.get("destination_input"),
            explicit_coordinates=state.get("explicit_coordinates"),
            clarification_response=state.get("human_clarification_response"),
        )

        if loc_res.ambiguous:
            ambiguities = [a.model_dump(mode="json") for a in loc_res.ambiguities]
            return {
                "verified_locations": None,
                "location_ambiguities": ambiguities,
                "human_clarification_needed": True,
                "completed_nodes": ["location_verification"],
                "trace_logs": [
                    _make_trace(
                        state,
                        node_name="location_verification",
                        execution_group=None,
                        status="interrupted",
                        start_ts=start_ts,
                        output_summary={"ambiguous": True, "count": len(ambiguities)},
                    )
                ],
            }

        resolved: dict[str, Any] = {
            k: v.model_dump(mode="json") for k, v in loc_res.resolved_locations.items()
        }
        if loc_res.out_of_bounds_warning:
            resolved["_out_of_bounds_warning"] = True
        return {
            "verified_locations": resolved,
            "location_ambiguities": [],
            "human_clarification_needed": False,
            "completed_nodes": ["location_verification"],
            "trace_logs": [
                _make_trace(
                    state,
                    node_name="location_verification",
                    execution_group=None,
                    status="completed",
                    start_ts=start_ts,
                    output_summary={"resolved_keys": list(loc_res.resolved_locations.keys())},
                )
            ],
        }

    def human_clarification_node(state: SafeRouteState) -> dict[str, Any]:
        start_ts = time.perf_counter()
        ambiguities = state.get("location_ambiguities", [])
        first = ambiguities[0] if ambiguities else {}
        payload = {
            "type": "location_disambiguation",
            "field": first.get("field", "hazard"),
            "prompt": first.get("reason", "Please confirm the location coordinates."),
            "candidates": first.get("candidates", []),
        }
        human_reply = interrupt(payload)
        return {
            "human_clarification_response": human_reply,
            "human_clarification_needed": False,
            "verified_locations": None,
            "completed_nodes": ["human_clarification"],
            "trace_logs": [
                _make_trace(
                    state,
                    node_name="human_clarification",
                    execution_group=None,
                    status="completed",
                    start_ts=start_ts,
                    output_summary={"clarified_field": payload["field"]},
                )
            ],
        }

    def route_planning_node(state: SafeRouteState) -> dict[str, Any]:
        start_ts = time.perf_counter()
        locs = state.get("verified_locations") or {}
        origin = locs.get("origin")
        dest = locs.get("destination")
        if not origin or not dest:
            return {
                "osrm_candidates": [],
                "routing_error": "Verified origin and destination coordinates are required.",
                "completed_nodes": ["route_planning"],
                "agent_errors": [{"node": "route_planning", "error": "Missing coordinates"}],
                "trace_logs": [
                    _make_trace(
                        state,
                        node_name="route_planning",
                        execution_group="parallel_route_and_rag",
                        status="failed",
                        start_ts=start_ts,
                        output_summary={},
                        error_message="Missing coordinates",
                    )
                ],
            }

        res = deps.route_agent.run(
            origin_lat=float(origin["lat"]),
            origin_lng=float(origin["lng"]),
            dest_lat=float(dest["lat"]),
            dest_lng=float(dest["lng"]),
        )
        status_str = "failed" if res.routing_error else "completed"
        errors = (
            [{"node": "route_planning", "error": res.routing_error}] if res.routing_error else []
        )
        return {
            "osrm_candidates": res.candidates,
            "snap_warnings": res.snap_warnings,
            "routing_error": res.routing_error,
            "completed_nodes": ["route_planning"],
            "agent_errors": errors,
            "trace_logs": [
                _make_trace(
                    state,
                    node_name="route_planning",
                    execution_group="parallel_route_and_rag",
                    status=status_str,
                    start_ts=start_ts,
                    output_summary={"candidate_count": len(res.candidates)},
                    error_message=res.routing_error,
                )
            ],
        }

    def rag_knowledge_node(state: SafeRouteState) -> dict[str, Any]:
        start_ts = time.perf_counter()
        detected = state.get("detected_hazard") or {}
        try:
            res = deps.rag_agent.run(
                vehicle_profile=VehicleProfile(state["vehicle_profile"]),
                hazard_type=detected.get("hazard_type"),
                route_context=f"{state.get('origin_input') or ''} {state.get('destination_input') or ''}".strip(),
            )
            data = res.model_dump(mode="json")
            return {
                "rag_guidance": data,
                "completed_nodes": ["rag_knowledge"],
                "trace_logs": [
                    _make_trace(
                        state,
                        node_name="rag_knowledge",
                        execution_group="parallel_route_and_rag",
                        status="completed",
                        start_ts=start_ts,
                        output_summary={
                            "rag_sufficient": data["rag_sufficient"],
                            "citation_count": len(data["citations"]),
                        },
                    )
                ],
            }
        except Exception as exc:  # noqa: BLE001 - isolate specialist node failure for supervisor
            err_msg = f"RAG retrieval error: {type(exc).__name__}"
            return {
                "rag_guidance": {
                    "rag_sufficient": False,
                    "guidance_summary": "Requested guidance could not be verified.",
                    "safety_recommendations": [],
                    "citations": [],
                    "queries_executed": [],
                },
                "completed_nodes": ["rag_knowledge"],
                "agent_errors": [{"node": "rag_knowledge", "error": err_msg}],
                "trace_logs": [
                    _make_trace(
                        state,
                        node_name="rag_knowledge",
                        execution_group="parallel_route_and_rag",
                        status="failed",
                        start_ts=start_ts,
                        output_summary={"rag_sufficient": False},
                        error_message=err_msg,
                    )
                ],
            }

    def risk_assessment_node(state: SafeRouteState) -> dict[str, Any]:
        start_ts = time.perf_counter()
        hazards = deps.load_active_hazards()
        res = deps.risk_agent.run(
            osrm_candidates=state.get("osrm_candidates", []),
            active_hazards=hazards,
            vehicle_profile=VehicleProfile(state["vehicle_profile"]),
        )
        return {
            "scored_routes": res.scored_routes,
            "overall_status": res.overall_status.value,
            "completed_nodes": ["risk_assessment"],
            "trace_logs": [
                _make_trace(
                    state,
                    node_name="risk_assessment",
                    execution_group=None,
                    status="completed",
                    start_ts=start_ts,
                    output_summary={
                        "overall_status": res.overall_status.value,
                        "scored_count": len(res.scored_routes),
                    },
                )
            ],
        }

    def verification_node(state: SafeRouteState) -> dict[str, Any]:
        start_ts = time.perf_counter()
        locs = state.get("verified_locations") or {}
        oob = bool(locs.get("_out_of_bounds_warning", False))
        scored = [dict(r) for r in state.get("scored_routes", [])]

        if state["workflow_mode"] == "hazard_intake":
            ver = deps.verification_agent.verify_hazard_intake(
                detected_hazard=state.get("detected_hazard"),
                verified_locations=locs,
                out_of_bounds_warning=oob,
            )
        else:
            ver = deps.verification_agent.verify_route_assessment(
                verified_locations=locs,
                scored_routes=scored,
                rag_guidance=state.get("rag_guidance"),
                routing_error=state.get("routing_error"),
                snap_warnings=state.get("snap_warnings", []),
                out_of_bounds_warning=oob,
            )

        ver_dict = ver.model_dump(mode="json")
        return {
            "scored_routes": scored,
            "verification_result": ver_dict,
            "completed_nodes": ["verification"],
            "trace_logs": [
                _make_trace(
                    state,
                    node_name="verification",
                    execution_group=None,
                    status="completed",
                    start_ts=start_ts,
                    output_summary={
                        "verdict": ver_dict["verdict"],
                        "completeness": ver_dict["data_completeness_score"],
                        "claims_caught": ver_dict["prohibited_claims_caught"],
                    },
                )
            ],
        }

    def finalize_node(state: SafeRouteState) -> dict[str, Any]:
        start_ts = time.perf_counter()
        final_resp = SupervisorAgent.compile_final_response(state)
        return {
            "final_response": final_resp,
            "completed_nodes": ["finalize"],
            "trace_logs": [
                _make_trace(
                    state,
                    node_name="finalize",
                    execution_group=None,
                    status="completed",
                    start_ts=start_ts,
                    output_summary={"workflow_mode": state["workflow_mode"]},
                )
            ],
        }

    return {
        "supervisor": supervisor_node,
        "hazard_detection": hazard_detection_node,
        "location_verification": location_verification_node,
        "human_clarification": human_clarification_node,
        "route_planning": route_planning_node,
        "rag_knowledge": rag_knowledge_node,
        "risk_assessment": risk_assessment_node,
        "verification": verification_node,
        "finalize": finalize_node,
    }
