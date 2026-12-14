"""LangGraph StateGraph builder, checkpointer wiring, and execution helpers."""

from typing import Any, cast

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command

from app.agents.supervisor import SupervisorAgent
from app.graph.nodes import GraphDependencies, build_nodes
from app.graph.state import SafeRouteState


def build_saferoute_graph(
    deps: GraphDependencies,
    checkpointer: BaseCheckpointSaver | None = None,
) -> CompiledStateGraph:
    """Compile the SafeRoute AI Supervisor StateGraph with checkpointing."""
    nodes = build_nodes(deps)
    builder = StateGraph(SafeRouteState)

    for name, fn in nodes.items():
        builder.add_node(name, cast(Any, fn))

    builder.add_edge(START, "supervisor")

    builder.add_conditional_edges(
        "supervisor",
        SupervisorAgent.route_from_supervisor,
        [
            "hazard_detection",
            "location_verification",
            "human_clarification",
            "route_planning",
            "rag_knowledge",
            "risk_assessment",
            "verification",
            "finalize",
        ],
    )

    builder.add_edge("hazard_detection", "supervisor")
    builder.add_edge("location_verification", "supervisor")
    builder.add_edge("human_clarification", "location_verification")
    builder.add_edge("route_planning", "supervisor")
    builder.add_edge("rag_knowledge", "supervisor")
    builder.add_edge("risk_assessment", "supervisor")
    builder.add_edge("verification", "supervisor")
    builder.add_edge("finalize", END)

    saver = checkpointer if checkpointer is not None else InMemorySaver()
    return builder.compile(checkpointer=saver)


def initial_state(
    *,
    thread_id: str,
    agent_run_id: str,
    workflow_mode: str,
    vehicle_profile: str = "passenger_car",
    raw_report_text: str | None = None,
    hazard_location_text: str | None = None,
    hazard_overrides: dict[str, Any] | None = None,
    origin_input: str | None = None,
    destination_input: str | None = None,
    explicit_coordinates: dict[str, Any] | None = None,
) -> SafeRouteState:
    """Build a clean initial SafeRouteState dict."""
    return SafeRouteState(
        thread_id=thread_id,
        agent_run_id=agent_run_id,
        workflow_mode=workflow_mode,  # type: ignore[typeddict-item]
        vehicle_profile=vehicle_profile,  # type: ignore[typeddict-item]
        raw_report_text=raw_report_text,
        hazard_location_text=hazard_location_text,
        hazard_overrides=hazard_overrides,
        origin_input=origin_input,
        destination_input=destination_input,
        explicit_coordinates=explicit_coordinates,
        detected_hazard=None,
        verified_locations=None,
        location_ambiguities=[],
        rag_guidance=None,
        osrm_candidates=[],
        snap_warnings=[],
        routing_error=None,
        scored_routes=[],
        overall_status=None,
        verification_result=None,
        next_actions=[],
        retry_count=0,
        completed_nodes=[],
        agent_errors=[],
        trace_logs=[],
        human_clarification_needed=False,
        human_clarification_response=None,
        final_response=None,
    )


def invoke_or_resume_graph(
    graph: CompiledStateGraph,
    *,
    thread_id: str,
    state_input: SafeRouteState | None = None,
    resume_payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Execute or resume a compiled LangGraph workflow, returning status + payload."""
    config: RunnableConfig = {"configurable": {"thread_id": thread_id}}
    if resume_payload is not None:
        result = graph.invoke(Command(resume=resume_payload), config=config)
    else:
        assert state_input is not None, "state_input is required for initial graph invocation"
        result = graph.invoke(state_input, config=config)

    snapshot = graph.get_state(config)
    if snapshot.interrupts:
        intr = snapshot.interrupts[0]
        return {
            "status": "waiting_human",
            "thread_id": thread_id,
            "interrupt": intr.value,
            "state": result,
        }

    return {
        "status": "completed",
        "thread_id": thread_id,
        "interrupt": None,
        "state": result,
    }

