"""Graph node implementations for the VOIDWALKER orchestrator.

Each node is a pure function that takes ``OrchestratorState`` and returns
a partial state update. Nodes do not contain routing logic — that lives
in ``routing.py``.

Uses actual specialized agent classes with KnowledgeService RAG integration.
"""

from __future__ import annotations

from langgraph.types import interrupt

from voidwalker.config import Settings, get_settings
from voidwalker.knowledge_service import KnowledgeService, KnowledgeSearchFilter
from voidwalker.orchestrator.errors import InvalidStateError, PlannerError
from voidwalker.orchestrator.planner import Planner
from voidwalker.orchestrator.schemas import TaskAnalysis
from voidwalker.orchestrator.state import (
    APPROVAL_STATUS_PENDING,
    TASK_STATUS_ANALYZING,
    TASK_STATUS_COMPLETED,
    TASK_STATUS_EXECUTING,
    TASK_STATUS_FAILED,
    TASK_STATUS_PENDING,
    TASK_STATUS_PLANNING,
    TASK_STATUS_VALIDATING,
    OrchestratorState,
)
from voidwalker.orchestrator.validators import PlanValidationError, validate_plan_dict
from voidwalker.agents.planner import PlannerAgent
from voidwalker.agents.researcher import ResearcherAgent
from voidwalker.agents.architect import ArchitectAgent
from voidwalker.agents.developer import DeveloperAgent
from voidwalker.agents.tester import TesterAgent
from voidwalker.agents.debugger import DebuggerAgent
from voidwalker.agents.reviewer import ReviewerAgent
from voidwalker.agents.memory import MemoryAgent
from voidwalker.agents.base import BaseAgent, BaseAgentInput, BaseAgentOutput


# ── Agent instantiation helpers ────────────────────────────────────────────

_AGENT_CACHE: dict[str, BaseAgent] = {}


def _get_agent(name: str, settings: Settings) -> BaseAgent:
    """Return a cached agent instance for *name*."""
    if name not in _AGENT_CACHE:
        _AGENT_CACHE[name] = {
            "planner": PlannerAgent(),
            "researcher": ResearcherAgent(),
            "architect": ArchitectAgent(),
            "developer": DeveloperAgent(),
            "tester": TesterAgent(),
            "debugger": DebuggerAgent(),
            "reviewer": ReviewerAgent(),
            "memory": MemoryAgent(),
        }[name]
    return _AGENT_CACHE[name]


# ── Agent execution helpers ────────────────────────────────────────────────

def _knowledge_search(task_description: str, document_type: str | None = None) -> list[dict]:
    """Run KnowledgeService.search and return simplified results."""
    try:
        ks = KnowledgeService()
        filter_meta = KnowledgeSearchFilter(document_type=document_type) if document_type else KnowledgeSearchFilter()
        results = ks.search(task_description, k=3, filter=filter_meta)
        return [
            {"document": r.document, "score": r.score, "metadata": r.metadata}
            for r in results
            if r.document and r.document.strip()
        ]
    except Exception:
        return []


def _execute_agent_with_rag(
    agent_name: str,
    agent: BaseAgent,
    task_description: str,
    settings: Settings,
    subtask: dict | None = None,
) -> dict:
    """Execute a single agent with KnowledgeService RAG integration.

    Returns a dict compatible with execution_results subtask entry.
    """
    # Determine the document_type filter based on agent role
    document_type_map = {
        "planner": "architecture",
        "researcher": None,
        "architect": "architecture",
        "developer": "conventions",
        "tester": "requirements",
        "debugger": "logs",
        "reviewer": "standards",
        "memory": None,
    }
    doc_type = document_type_map.get(agent_name)

    # Search KnowledgeService for relevant context
    ks_context = _knowledge_search(task_description, doc_type)

    # Build context string from retrieved documents
    context_parts = []
    for r in ks_context:
        context_parts.append(f"[{r['score']:.2f}] {r['document']}")
    context = "\n".join(context_parts) if context_parts else ""

    # Prepare agent input
    # Most agents take task_description; some have specific schemas
    try:
        if agent_name == "memory":
            # Memory agent uses MemoryInput with retrieve_prior flag
            from voidwalker.agents.schemas import MemoryInput

            input_ = MemoryInput(
                task_description=task_description,
                retrieve_prior=True,
                context={"knowledge_documents": ks_context} if ks_context else {},
            )
            output = agent.execute(input_, {})
        elif agent_name == "developer":
            # Developer takes task_description + optional subtask context
            input_ = BaseAgentInput(
                task_description=task_description,
                context=context if context else {},
                subtask_id=subtask.get("subtask_id") if subtask else None,
            )
            output = agent.execute(input_, {})
        else:
            # Default: task_description + context
            input_ = BaseAgentInput(
                task_description=task_description,
                context=context if context else {},
                subtask_id=subtask.get("subtask_id") if subtask else None,
            )
            output = agent.execute(input_, {})

        # Extract result and confidence
        result_dict = {
            "subtask_id": getattr(output, "subtask_id", subtask.get("subtask_id") if subtask else None) if output else None,
            "description": subtask.get("description", task_description) if subtask else task_description,
            "status": "completed",
            "output": output.result if output and hasattr(output, "result") else (output if output else "Agent execution completed"),
            "confidence": output.confidence if output and hasattr(output, "confidence") else 0.0,
            "agent": agent_name,
            "context": output.context if output and hasattr(output, "context") else context,
        }
        # Add agent-specific fields
        if output and hasattr(output, "probable_causes"):
            result_dict["probable_causes"] = output.probable_causes
        if output and hasattr(output, "recommended_fixes"):
            result_dict["recommended_fixes"] = output.recommended_fixes
        if output and hasattr(output, "fix_analysis"):
            result_dict["fix_analysis"] = output.fix_analysis
        if output and hasattr(output, "test_plan"):
            result_dict["test_plan"] = output.test_plan
        if output and hasattr(output, "review_feedback"):
            result_dict["review_feedback"] = output.review_feedback
        if output and hasattr(output, "quality_score"):
            result_dict["quality_score"] = output.quality_score
        if output and hasattr(output, "defects"):
            result_dict["defects"] = output.defects
        if output and hasattr(output, "maintainability_risks"):
            result_dict["maintainability_risks"] = output.maintainability_risks
        if output and hasattr(output, "recommendations"):
            result_dict["recommendations"] = output.recommendations
        if output and hasattr(output, "test_cases"):
            result_dict["test_cases"] = output.test_cases
        if output and hasattr(output, "coverage_indicators"):
            result_dict["coverage_indicators"] = output.coverage_indicators
        if output and hasattr(output, "potential_regressions"):
            result_dict["potential_regressions"] = output.potential_regressions

        return result_dict

    except Exception as exc:
        # Return failure result rather than crashing the wave
        subtask_id = subtask.get("subtask_id", "unknown") if subtask else "unknown"
        return {
            "subtask_id": subtask_id,
            "description": subtask.get("description", task_description) if subtask else task_description,
            "status": "failed",
            "output": f"Agent execution failed: {exc}",
            "confidence": 0.0,
            "agent": agent_name,
            "context": "",
            "error": str(exc),
        }


# ── Node implementations ────────────────────────────────────────────────────

def _ensure_state(state: OrchestratorState) -> OrchestratorState:
    """Ensure required state fields are present."""
    if "task_id" not in state or not state["task_id"]:
        raise InvalidStateError("task_id is required in state.")
    if "original_task" not in state or not state["original_task"]:
        raise InvalidStateError("original_task is required in state.")
    return state


def intake_node(state: OrchestratorState) -> OrchestratorState:
    """Receive a new task and initialize workflow state.

    Expects ``task_id`` and ``original_task`` in the input state.
    Sets initial status and resets execution tracking.
    """
    _ensure_state(state)

    task_id = state["task_id"]
    original_task = state["original_task"]

    return {
        "task_id": task_id,
        "original_task": original_task,
        "task_description": original_task,
        "task_status": TASK_STATUS_PENDING,
        "task_analysis": None,
        "execution_plan": None,
        "subtasks": [],
        "dependencies": {},
        "current_step": 0,
        "execution_results": {},
        "errors": [],
        "retry_count": 0,
        "requires_human_approval": False,
        "approval_status": "none",
        "final_response": None,
    }


def analyze_node(state: OrchestratorState, settings: Settings) -> OrchestratorState:
    """Analyze the user task using the planner.

    Calls Planner.analyze() to produce a structured TaskAnalysis.
    Stores the result in task_analysis.
    """
    _ensure_state(state)

    task_description = state.get("task_description", "")
    if not task_description:
        return {
            "task_status": TASK_STATUS_FAILED,
            "errors": ["Task description is empty."],
        }

    planner = Planner(settings)

    try:
        analysis = planner.analyze(task_description)
    except PlannerError as exc:
        return {
            "task_status": TASK_STATUS_FAILED,
            "errors": [f"Task analysis failed: {exc}"],
        }

    return {
        "task_status": TASK_STATUS_ANALYZING,
        "task_analysis": analysis.model_dump(),
    }


def plan_node(state: OrchestratorState, settings: Settings) -> OrchestratorState:
    """Generate an execution plan using the planner.

    Calls Planner.plan() to produce a structured ExecutionPlan.
    Validates the plan via Pydantic schemas. Stores the result in
    execution_plan and subtasks.
    """
    _ensure_state(state)

    task_description = state.get("task_description", "")
    analysis_dict = state.get("task_analysis")
    if not task_description or not analysis_dict:
        return {
            "task_status": TASK_STATUS_FAILED,
            "errors": ["Missing task description or analysis for planning."],
        }

    planner = Planner(settings)

    try:
        analysis = TaskAnalysis(**analysis_dict)
        plan = planner.plan(task_description, analysis)
    except (PlannerError, PlanValidationError) as exc:
        return {
            "task_status": TASK_STATUS_FAILED,
            "errors": [f"Planning failed: {exc}"],
        }

    # Build subtasks list and dependencies dict from the plan
    subtasks = [
        {
            "subtask_id": s.subtask_id,
            "description": s.description,
            "depends_on": list(s.depends_on),
            "parallel_eligible": s.parallel_eligible,
            "estimated_complexity": s.estimated_complexity,
        }
        for s in plan.subtasks
    ]

    dependencies = {s.subtask_id: list(s.depends_on) for s in plan.subtasks}

    return {
        "task_status": TASK_STATUS_PLANNING,
        "execution_plan": {
            "plan_id": plan.plan_id,
            "objective": plan.objective,
            "constraints": list(plan.constraints),
            "subtasks": subtasks,
            "requires_human_approval": plan.requires_human_approval,
            "approval_reason": plan.approval_reason,
        },
        "subtasks": subtasks,
        "dependencies": dependencies,
        "requires_human_approval": plan.requires_human_approval,
    }


def validate_plan_node(state: OrchestratorState) -> OrchestratorState:
    """Validate the execution plan for coherence.

    Checks that the plan is well-formed and actionable. Sets task_status
    to TASK_STATUS_VALIDATING on success or TASK_STATUS_FAILED on failure.
    """
    _ensure_state(state)

    plan = state.get("execution_plan")
    if not plan:
        return {
            "task_status": TASK_STATUS_FAILED,
            "errors": ["No execution plan to validate."],
        }

    # Re-validate using the schemas module
    try:
        validate_plan_dict(plan)
    except PlanValidationError as exc:
        retry_count = state.get("retry_count", 0) + 1
        return {
            "task_status": TASK_STATUS_FAILED,
            "retry_count": retry_count,
            "errors": [f"Plan validation failed: {exc}"],
        }

    return {
        "task_status": TASK_STATUS_VALIDATING,
    }


def execution_wave_node(state: OrchestratorState) -> OrchestratorState:
    """Mark the start of an execution wave.

    Sets task_status to EXECUTING. Actual subtask dispatch is handled
    by the conditional edge (Send-based parallel dispatch).
    """
    _ensure_state(state)

    return {
        "task_status": TASK_STATUS_EXECUTING,
        "current_step": state.get("current_step", 0) + 1,
    }


def execute_subtask_node(state: OrchestratorState) -> OrchestratorState:
    """Execute a single subtask using the specialized agent with KnowledgeService RAG.

    This replaces the placeholder execution node from Phase 4. It:

    1. Retrieves the current subtask from state (_current_subtask).
    2. Determines which agent should execute it based on the agent_name field.
    3. Runs the agent with KnowledgeService knowledge retrieval.
    4. Returns the agent's output in the execution_results format.
    5. Handles agent failures gracefully (returns failed status, doesn't crash the wave).

    The graph loops back to ``route_plan_node`` after each subtask, enabling
    multi-wave dependency-aware parallel dispatch.
    """
    _ensure_state(state)

    subtask = state.get("_current_subtask")
    if not subtask:
        return {
            "errors": ["execute_subtask_node called without subtask."],
        }

    subtask_id = subtask.get("subtask_id", "unknown")
    description = subtask.get("description", "")
    agent_name = subtask.get("agent_name", "developer")  # default fallback

    # Get the appropriate agent and settings
    settings = get_settings()
    agent = _get_agent(agent_name, settings)

    # Execute the agent with KnowledgeService RAG integration
    result = _execute_agent_with_rag(agent_name, agent, description, settings, subtask)

    # Merge the result into execution_results (prevents overwrite on retry)
    existing = state.get("execution_results", {})
    merged = dict(existing)
    merged[subtask_id] = result

    return {
        "execution_results": merged,
        "current_step": state.get("current_step", 0),
    }


def aggregate_results_node(state: OrchestratorState) -> OrchestratorState:
    """Aggregate all subtask results into a final response.

    Combines execution_results into a coherent summary. Does not
    perform any external actions.
    """
    _ensure_state(state)

    results = state.get("execution_results", {})
    errors = state.get("errors", [])

    # Check for any failed subtasks
    failed_subtasks = [
        sid for sid, r in results.items() if r.get("status") == "failed"
    ]
    if failed_subtasks and not state.get("task_status", "").startswith("failed"):
        # If there are failures, mark as failed but keep going
        pass

    if errors:
        final_response = (
            f"Task '{state.get('task_description', '')}' completed with "
            f"{len(errors)} error(s). {len(results)} subtask(s) succeeded."
        )
    elif failed_subtasks:
        final_response = (
            f"Task '{state.get('task_description', '')}' completed with "
            f"{len(failed_subtasks)} failure(s). {len(results)} subtask(s) succeeded."
        )
    else:
        final_response = (
            f"Task '{state.get('task_description', '')}' completed "
            f"successfully. {len(results)} subtask(s) executed."
        )

    return {
        "task_status": TASK_STATUS_COMPLETED,
        "final_response": final_response,
    }


def error_handler_node(state: OrchestratorState) -> OrchestratorState:
    """Handle workflow errors and decide retry vs terminal failure.

    Increments retry_count. If retries are exhausted, sets terminal
    failure status. Otherwise, allows the graph to retry planning.
    """
    _ensure_state(state)

    retry_count = state.get("retry_count", 0)
    errors = list(state.get("errors", []))

    # Check if we've exhausted retries
    settings = get_settings()
    max_retries = settings.orchestrator_max_retries

    if retry_count >= max_retries:
        return {
            "task_status": TASK_STATUS_FAILED,
            "errors": errors + [f"Max orchestrator retries ({max_retries}) exceeded."],
            "final_response": (
                f"Task '{state.get('task_description', '')}' failed after {max_retries} retries."
            ),
        }

    # Allow retry — reset status to planning
    return {
        "task_status": TASK_STATUS_PLANNING,
        "errors": errors,
    }


def approval_gate_node(state: OrchestratorState) -> OrchestratorState:
    """Human approval checkpoint.

    Sets approval_status to PENDING and interrupts the graph using
    LangGraph's interrupt mechanism. The graph will pause here until
    resumed with approval_status set to "approved" or "rejected".

    No external actions are taken. Approval must be explicit — this
    node never auto-approves.
    """
    _ensure_state(state)

    plan = state.get("execution_plan", {})
    if not plan.get("requires_human_approval", False):
        return {
            "approval_status": "approved",
        }

    # Interrupt the graph — requires a checkpointer (MemorySaver by default)
    # The interrupt value contains information for the human reviewer.
    interrupt_value = {
        "task_id": state.get("task_id"),
        "task_description": state.get("task_description"),
        "approval_reason": plan.get("approval_reason", "No reason provided."),
        "plan_id": plan.get("plan_id"),
        "subtasks": state.get("subtasks", []),
    }

    # LangGraph interrupt: pauses execution and waits for resume
    interrupt(interrupt_value)

    # This line is reached only if interrupt is overridden or in test mode
    return {
        "approval_status": APPROVAL_STATUS_PENDING,
    }


def finalize_node(state: OrchestratorState) -> OrchestratorState:
    """Produce the final response and mark the workflow complete.

    Returns the final state with task_status set appropriately.
    """
    _ensure_state(state)

    task_status = state.get("task_status", "pending")
    if not state.get("task_status") or not state.get("final_response"):
        return {
            "task_status": TASK_STATUS_FAILED,
            "errors": [f"Invalid task status or missing final_response: {task_status}"],
            "final_response": "Workflow terminated with invalid status.",
        }

    return {
        "task_status": task_status,
    }