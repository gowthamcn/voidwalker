"""Controlled correction execution using the Developer Agent and approved tools."""

from __future__ import annotations

import asyncio
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from voidwalker.config import Settings, get_settings
from voidwalker.knowledge_service import KnowledgeService, KnowledgeSearchFilter
from voidwalker.self_correction.failure import (
    CorrectionPlan,
    CorrectionResult,
    FailureInfo,
)
from voidwalker.tools.executor import ToolExecutor, ToolResult, ApprovalGate
from voidwalker.tools.registry import get_tool_registry
from voidwalker.agents.developer import DeveloperAgent
from voidwalker.agents.base import BaseAgent, BaseAgentInput, BaseAgentOutput


class CorrectionExecutor:
    """Executes corrections using the Developer Agent and approved tools."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self.tool_executor = ToolExecutor()
        self.agent = DeveloperAgent()
        self.knowledge_service = KnowledgeService()

    def _validate_workspace_path(self, path_str: str, workspace: str) -> bool:
        """Validate that a path stays within the authorized workspace."""
        import os
        norm_path = os.path.normpath(path_str)
        norm_workspace = os.path.normpath(workspace)
        # Must start with workspace + separator or be exactly the workspace
        return norm_path.startswith(norm_workspace + os.sep) or norm_path == norm_workspace

    def _safe_apply_patch(
        self, file_path: str, old_text: str, new_text: str, workspace: str
    ) -> bool:
        """Safely apply a text patch to a file within the workspace."""
        import os
        abs_path = os.path.join(workspace, file_path)
        # Security checks
        if not os.path.exists(abs_path):
            return False
        if not self._validate_workspace_path(abs_path, workspace):
            return False
        try:
            with open(abs_path, "r", encoding="utf-8") as f:
                content = f.read()
            if old_text not in content:
                return False
            # Replace the old text with new text
            new_content = content.replace(old_text, new_text)
            with open(abs_path, "w", encoding="utf-8") as f:
                f.write(new_content)
            return True
        except Exception:
            return False

    async def apply_correction_plan(self, plan: CorrectionPlan, workspace: str) -> CorrectionResult:
        """Apply a correction plan using the Developer Agent and tools."""
        result = CorrectionResult(
            correction_id=plan.correction_id,
            success=False,
            retry_count=0,
            applied_changes=[],
        )

        # Check approval requirements
        if plan.requires_human_approval and not await self._check_approval(plan):
            result.new_error = "Correction requires human approval that was not granted"
            return result

        # Apply changes to each affected file
        for file_path in plan.affected_files:
            if not self._validate_workspace_path(file_path, workspace):
                result.new_error = f"File {file_path} is outside the authorized workspace"
                continue

            # Try to apply the patch
            success = self._safe_apply_patch(
                file_path, 
                plan.problem_statement or "", 
                plan.proposed_changes, 
                workspace
            )
            if success:
                result.applied_changes.append(file_path)

        result.retry_count = 1

        # If we have changes, run the relevant tests
        if result.applied_changes:
            # Run tests related to the corrected files
            test_result = await self._run_relevant_tests(workspace, result.applied_changes)
            result.test_results = test_result

            # Determine success
            all_passed = all(
                test_result.get(t, False) for t in plan.tests_to_rerun
            ) if plan.tests_to_rerun else True
            result.success = all_passed

        return result

    async def _check_approval(self, plan: CorrectionPlan) -> bool:
        """Check if human approval was granted for the correction."""
        # In a real system, this would check a persistent approval state
        # For now, we return False (approval not granted) to maintain safety
        # The dashboard would update this state after human interaction
        return False

    async def _run_relevant_tests(self, workspace: str, changed_files: list[str]) -> dict[str, bool]:
        """Run tests related to the changed files."""
        # Use the tool executor to run pytest on the workspace
        import subprocess
        import os

        # Find test files
        test_dir = workspace
        if not os.path.isdir(test_dir):
            return {}

        # Run pytest on the test files
        try:
            result = subprocess.run(
                ["__results", "-q", "--tb=no"],
                cwd=test_dir,
                capture_output=True,
                text=True,
                timeout=60,
            )
            # Parse output minimally
            # In a real system, we'd have structured test output
            return {"test_run": result.returncode == 0}
        except Exception:
            return {}


class SelfCorrectionEngine:
    """Orchestrates the full self-correction workflow."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self.diagnosis = None
        self.correction_plan = None
        self.correction_result = None
        self.retry_count = 0
        self.max_correction_attempts = getattr(
            self.settings, "orchestrator_max_retries", 3
        )
        self.tool_executor = None
        self.knowledge_service = KnowledgeService()

    def set_debugger(self, debugger: Any) -> None:
        """Set the debugger agent for diagnosis."""
        self.debugger = debugger

    async def run_correction_workflow(
        self,
        failure: FailureInfo,
        workspace: str,
        agent: Any,
    ) -> CorrectionResult:
        """Run the full self-correction workflow for a failure."""

        # Step 1: Diagnose the failure
        self.diagnosis = await self._diagnose_failure(failure)

        # Step 2: Generate correction plan
        self.correction_plan = await self._generate_correction_plan(
            self.diagnosis, failure
        )

        # Step 3: Validate the correction plan
        if not self.correction_plan or not self.correction_plan.is_valid():
            return CorrectionResult(
                correction_id="",
                success=False,
                new_error="Invalid or generated correction plan",
                retry_count=0,
            )

        # Step 4: Apply the correction
        self.correction_result = await self._apply_correction(
            self.correction_plan, workspace
        )

        # Step 5: Record in memory and retry if needed
        self.retry_count += 1

        return self.correction_result

    async def _diagnose_failure(self, failure: FailureInfo) -> Diagnosis:
        """Run the debugger agent to diagnose the failure."""
        if hasattr(self, "debugger") and self.debugger:
            # Use the existing debugger agent
            diagnosis_agent = self.debugger
        else:
            # Create a minimal debugger instance
            from voidwalker.agents.debugger import DebuggerAgent
            diagnosis_agent = DebuggerAgent()

        # Prepare diagnosis input
        diagnosis_input = (
            f"FAILURE ANALYSIS\n"
            f"Task ID: {failure.task_id}\n"
            f"Agent: {failure.agent or 'unknown'}\n"
            f"Category: {failure.category.value}\n"
            f"Error Message: {failure.error_message}\n"
            f"Traceback: {failure.traceback or 'none'}\n"
            f"Subtask ID: {failure.subtask_id or 'none'}\n"
            f"Output Snapshot: {failure.output_snapshot or 'none'}\n\n"
            "Provide a structured root-cause analysis with:"
            "- What failed and why"
            "- The root cause"
            "- Affected component(s)"
            "- Proposed correction strategy"
            "- Whether automatic correction is safe"
            "- Confidence level (0.0-1.0)"
        )

        try:
            debug_output = await diagnosis_agent.execute(
                BaseAgentInput(task_description=diagnosis_input), {}
            )
            # Parse the output into our structured diagnosis
            # (In a real system, we'd parse the agent's structured output)
            diagnosis = Diagnosis(
                diagnosis_id=f"diag-{failure.failure_id}",
                failure_id=failure.failure_id,
                task_id=failure.task_id,
                agent=failure.agent or "debugger",
                category=failure.category,
                root_cause=debug_output.result if debug_output else "Unable to determine",
                evidence=[failure.error_message] + (failure.traceback or []),
                affected_component=failure.subtask_id,
                proposed_correction="See correction plan generation",
                confidence=0.6,
                automatic_correction_safe=False,
                requires_human_approval=True,
            )
            return diagnosis
        except Exception as e:
            # Fallback diagnosis if the debugger fails
            return Diagnosis(
                diagnosis_id=f"diag-{failure.failure_id}",
                failure_id=failure.failure_id,
                task_id=failure.task_id,
                agent=failure.agent or "debugger",
                category=failure.category,
                root_cause=f"Diagnosis failed: {e}",
                evidence=[failure.error_message],
                affected_component=failure.subtask_id,
                proposed_correction="Manual review required",
                confidence=0.3,
                automatic_correction_safe=False,
                requires_human_approval=True,
            )

    async def _generate_correction_plan(
        self, diagnosis: Diagnosis, failure: FailureInfo
    ) -> CorrectionPlan | None:
        """Generate a structured correction plan from the diagnosis."""
        # Use the Developer Agent to help generate the plan
        # (In a real system, this would use the model to generate a plan)
        # For now, generate a basic plan based on the diagnosis

        # Determine affected files based on the failure category and component
        affected_files = []
        if diagnosis.affected_component:
            affected_files.append(diagnosis.affected_component)

        # Generate a problem statement
        problem_statement = (
            f"Fix the {diagnosis.category.value} encountered in {diagnosis.agent}. "
            f"Root cause: {diagnosis.root_cause}"
        )

        # Generate proposed changes based on the error type
        proposed_changes = ""
        if diagnosis.category.value == "syntax_error":
            proposed_changes = (
                "Review the generated code for syntax issues. "
                "Remove or fix invalid Python syntax, "
                "ensure proper indentation, and "
                "check for missing colons, brackets, or quotes."
            )
        elif diagnosis.category.value == "validation_error":
            proposed_changes = (
                "Review the code for validation issues. "
                "Ensure all inputs are properly validated, "
                "check for missing required fields, "
                "and verify type constraints are correct."
            )
        else:
            proposed_changes = (
                "Review the code and error context. "
                "Identify the specific issue and apply a targeted fix. "
                "Ensure changes are confined to the affected component."
            )

        # Build the correction plan
        plan = CorrectionPlan(
            correction_id=f"corr-{failure.failure_id}",
            failure_id=failure.failure_id,
            problem_statement=problem_statement,
            affected_files=affected_files,
            proposed_changes=proposed_changes,
            expected_outcome="The failure is resolved and the affected tests pass.",
            tests_to_rerun=[],  # Will be populated based on affected component
            risks=["Introducing new bugs", "Breaking unrelated functionality"],
            approval_required=diagnosis.requires_human_approval,
            confidence=diagnosis.confidence,
            is_safe=diagnosis.is_safe_automatic_correction(),
        )

        return plan if plan.is_valid() else None

    async def _apply_correction(
        self, plan: CorrectionPlan, workspace: str
    ) -> CorrectionResult:
        """Apply the correction plan using the Developer Agent and tools."""
        executor = CorrectionExecutor(self.settings)
        return await executor.apply_correction_plan(plan, workspace)

    async def should_retry(self) -> bool:
        """Check if another correction attempt is allowed."""
        return self.retry_count < self.max_correction_attempts

    async def escalate(self, failure: FailureInfo, reason: str) -> dict[str, Any]:
        """Escalate an unresolved failure for human intervention."""
        return {
            "escalation_id": f"esc-{failure.failure_id}",
            "failure_id": failure.failure_id,
            "reason": reason,
            "retry_count": self.retry_count,
            "escalated_at": __import__("time").time(),
            "task_id": failure.task_id,
            "status": "escalated_for_human_intervention",
        }