"""LangGraph StateGraph assembly for the VOIDWALKER orchestrator.

Builds the orchestration graph with:
- Task intake, analysis, planning, validation
- Conditional routing (valid/invalid plans, approval gates)
- Send-based parallel subtask dispatch with dependency-aware waves
- Result aggregation and finalization
- Error handling with bounded retries

Uses LangGraph's interrupt mechanism for human approval checkpoints,
which requires a checkpointer (MemorySaver by default).

Graph flow:
    intake → analyze → plan → validate → route_plan (Command routing)
                                          |
           Command with Send              |  Command with string node name
     dispatch subtasks in parallel       |  route to approval/error/aggregate
                                          ↓
                                  execute_subtask / approval_gate / ...
                                          |
                              (loop back to route_plan for next wave)
                                          ↓
                                    aggregate_results → finalize → end
"""

from __future__ import annotations

from typing import Any

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import StateGraph
from langgraph.types import Command, Send

from voidwalker.config import Settings, get_settings
from voidwalker.orchestrator.nodes import (
    aggregate_results_node,
    analyze_node,
    approval_gate_node,
    error_handler_node,
    execute_subtask_node,
    finalize_node,
    intake_node,
    plan_node,
    validate_plan_node,
)
from voidwalker.orchestrator.state import (
    TASK_STATUS_EXECUTING,
    TASK_STATUS_FAILED,
    TASK_STATUS_VALIDATING,
    OrchestratorState,
)


def _get_ready_subtasks(state: OrchestratorState) -> list[dict[str, Any]]:
    """Return subtasks ready for execution (deps met, not yet done)."""
    plan = state.get("execution_plan")
    if not plan:
        return []

    all_subtasks = plan.get("subtasks", [])
    completed_ids = set(state.get("execution_results", {}).keys())

    ready = []
    for subtask in all_subtasks:
        sid = subtask.get("subtask_id", "")
        if sid in completed_ids:
            continue
        deps = subtask.get("depends_on", [])
        if all(dep in completed_ids for dep in deps):
            ready.append(subtask)

    return ready


def _all_subtasks_complete(state: OrchestratorState) -> bool:
    """Check if all planned subtasks have results."""
    plan = state.get("execution_plan")
    if not plan:
        return True
    all_ids = {s.get("subtask_id", "") for s in plan.get("subtasks", [])}
    completed_ids = set(state.get("execution_results", {}).keys())
    return all_ids.issubset(completed_ids)


def _detect_deadlock(state: OrchestratorState) -> bool:
    """Detect if unfinished subtasks have no eligible dependencies."""
    plan = state.get("execution_plan")
    if not plan:
        return False

    all_subtasks = plan.get("subtasks", [])
    completed_ids = set(state.get("execution_results", {}).keys())

    unfinished = [s for s in all_subtasks if s.get("subtask_id", "") not in completed_ids]
    if not unfinished:
        return False

    # Check if any unfinished subtask has all dependencies met
    for subtask in unfinished:
        deps = subtask.get("depends_on", [])
        if all(dep in completed_ids for dep in deps):
            return False  # At least one is ready — not a deadlock

    return True  # Unfinished tasks exist but none can proceed


def _make_execute_subtask_send(subtask: dict[str, Any], state: OrchestratorState) -> Send:
    """Create a Send object for executing a single subtask."""
    return Send(
        "execute_subtask",
        {
            **state,
            "_current_subtask": subtask,
        },
    )


def route_plan_node(state: OrchestratorState) -> Command:
    """Route after plan validation — decide next step via Command.

    This is the central routing hub. It is re-entered after each
    execution wave completes (execute_subtask → route_plan), enabling
    multi-wave dependency-aware parallel dispatch.

    Returns a LangGraph Command that either:
    - Dispatches parallel subtask execution via Send
    - Routes to approval gate, error handler, planning (retry), or aggregation
    """
    task_status = state.get("task_status", "")

    # Terminal failure — go to error handler
    if task_status == TASK_STATUS_FAILED:
        return Command(goto="error_handler")

    # After successful validation: proceed to approval or dispatch
    if task_status == TASK_STATUS_VALIDATING:
        plan = state.get("execution_plan", {})
        if plan.get("requires_human_approval", False):
            return Command(goto="approval_gate")

        # Dispatch ready subtasks
        ready = _get_ready_subtasks(state)
        if ready:
            return Command(
                goto=[_make_execute_subtask_send(s, state) for s in ready],
                update={"task_status": TASK_STATUS_EXECUTING},
            )

        if _all_subtasks_complete(state):
            return Command(goto="aggregate_results")

        if _detect_deadlock(state):
            return Command(goto="error_handler")

        return Command(goto="error_handler")

    # Re-evaluation loop (after execute_subtask returns):
    # task_status is TASK_STATUS_EXECUTING
    ready = _get_ready_subtasks(state)
    if ready:
        return Command(
            goto=[_make_execute_subtask_send(s, state) for s in ready],
            update={"task_status": TASK_STATUS_EXECUTING},
        )

    if _all_subtasks_complete(state):
        return Command(goto="aggregate_results")

    if _detect_deadlock(state):
        return Command(goto="error_handler")

    return Command(goto="error_handler")


def build_graph(
    settings: Settings | None = None,
    checkpointer=None,
) -> StateGraph:
    """Build the VOIDWALKER orchestrator LangGraph.

    Args:
        settings: VOIDWALKER application settings. If None, loads defaults.
        checkpointer: Optional LangGraph checkpointer for interrupt/resume.
            Defaults to MemorySaver (in-memory, not persistent across
            restarts).

    Returns:
        A compiled LangGraph StateGraph ready for invocation.
    """
    if settings is None:
        settings = get_settings()

    if checkpointer is None:
        checkpointer = MemorySaver()

    builder = StateGraph(OrchestratorState)

    # ── Nodes ──
    builder.add_node("intake", intake_node)
    builder.add_node("analyze", lambda s: analyze_node(s, settings))
    builder.add_node("plan", lambda s: plan_node(s, settings))
    builder.add_node("validate_plan", validate_plan_node)
    builder.add_node("route_plan", route_plan_node)
    builder.add_node("execute_subtask", execute_subtask_node)
    builder.add_node("aggregate_results", aggregate_results_node)
    builder.add_node("error_handler", lambda s: error_handler_node(s))
    builder.add_node("approval_gate", approval_gate_node)
    builder.add_node("finalize", finalize_node)

    # ── Entry point ──
    builder.set_entry_point("intake")

    # ── Linear flow: intake → analyze → plan → validate ──
    builder.add_edge("intake", "analyze")
    builder.add_edge("analyze", "plan")
    builder.add_edge("plan", "validate_plan")

    # ── Conditional: after validation ──
    # route_plan_node returns a Command with goto (Send or string node name)
    builder.add_conditional_edges(
        "validate_plan",
        route_plan_node,
    )

    # ── Execution loop ──
    # execute_subtask loops back to route_plan for the next wave
    builder.add_edge("execute_subtask", "route_plan")

    # ── Approval gate ──
    # After approval_gate interrupts/resumes, route based on approval_status
    builder.add_conditional_edges(
        "approval_gate",
        lambda s: (
            Command(goto="route_plan")
            if s.get("approval_status") == "approved"
            else Command(goto="error_handler")
        ),
    )

    # ── Terminal edges ──
    builder.add_edge("aggregate_results", "finalize")
    builder.add_edge("error_handler", "finalize")
    builder.add_edge("finalize", "__end__")

    # Compile with checkpointer for interrupt/resume support
    graph = builder.compile(checkpointer=checkpointer)
    return graph


def run_workflow(
    task_id: str,
    task_description: str,
    settings: Settings | None = None,
    checkpointer=None,
) -> dict[str, Any]:
    """Run the VOIDWALKER orchestrator workflow for a single task.

    Args:
        task_id: Unique identifier for the task.
        task_description: The user's task description.
        settings: Optional settings instance.
        checkpointer: Optional checkpointer for interrupt/resume.

    Returns:
        The final state after workflow completion (or interruption).
    """
    graph = build_graph(settings=settings, checkpointer=checkpointer)

    initial_state: OrchestratorState = {
        "task_id": task_id,
        "original_task": task_description,
    }

    result = graph.invoke(initial_state)
    return result
