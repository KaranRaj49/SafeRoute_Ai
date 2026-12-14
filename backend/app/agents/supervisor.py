"""Agent 7: LangGraph Supervisor Agent — coordinates specialists, parallelism, and HITL."""

from typing import Any

from langgraph.types import Send

from app.graph.state import SafeRouteState

MAX_SUPERVISOR_RETRIES = 2


class SupervisorAgent:
    """Coordinates conditional routing, parallel fan-out, and final response compilation."""

    @staticmethod
    def route_from_supervisor(state: SafeRouteState) -> str | list[Send]:
        """Decide next specialist node(s) based on workflow_mode and current state."""
        mode = state["workflow_mode"]
        if mode == "hazard_intake":
            if state.get("detected_hazard") is None:
                return "hazard_detection"
            if state.get("verified_locations") is None and not state.get("human_clarification_needed"):
                return "location_verification"
            if state.get("human_clarification_needed"):
                return "human_clarification"
            if state.get("verification_result") is None:
                return "verification"
            return "finalize"

        # mode == "route_assessment"
        if state.get("human_clarification_needed"):
            return "human_clarification"
        if state.get("verified_locations") is None:
            return "location_verification"

        # Parallel fan-out once origin & destination are verified
        has_routes = bool(state.get("osrm_candidates")) or state.get("routing_error") is not None
        has_rag = state.get("rag_guidance") is not None
        if not has_routes and not has_rag:
            return [
                Send("route_planning", state),
                Send("rag_knowledge", state),
            ]
        if not has_routes:
            return "route_planning"
        if not has_rag:
            return "rag_knowledge"

        if state.get("routing_error") is not None and state.get("verification_result") is None:
            return "verification"

        if not state.get("scored_routes") and state.get("routing_error") is None:
            return "risk_assessment"

        if state.get("verification_result") is None:
            return "verification"

        return "finalize"

    @staticmethod
    def compile_final_response(state: SafeRouteState) -> dict[str, Any]:
        """Assemble structured final workflow output from verified specialist outputs."""
        mode = state["workflow_mode"]
        verification = state.get("verification_result") or {}
        if mode == "hazard_intake":
            return {
                "workflow_mode": mode,
                "detected_hazard": state.get("detected_hazard"),
                "verified_locations": state.get("verified_locations"),
                "verification": verification,
                "trace_logs": state.get("trace_logs", []),
            }

        return {
            "workflow_mode": mode,
            "vehicle_profile": state.get("vehicle_profile"),
            "verified_locations": state.get("verified_locations"),
            "overall_status": state.get("overall_status") or "insufficient_information",
            "scored_routes": state.get("scored_routes", []),
            "rag_guidance": state.get("rag_guidance"),
            "verification": verification,
            "trace_logs": state.get("trace_logs", []),
        }

