"""Self-correction failure classification tests."""

from __future__ import annotations

from voidwalker.self_correction.failure import (
    FailureCategory,
    FailureInfo,
    CorrectionPlan,
    CorrectionResult,
)


def test_failure_category_syntax_error():
    """FailureCategory should classify syntax errors."""
    fc = FailureCategory(value="syntax_error", label="Syntax Error", description="Python syntax error")
    assert fc.value == "syntax_error"
    assert fc.label == "Syntax Error"


def test_failure_category_timeout():
    """FailureCategory should classify timeout errors."""
    fc = FailureCategory(value="timeout", label="Timeout Error", description="Operation exceeded time limit")
    assert fc.value == "timeout"
    assert fc.label == "Timeout Error"


def test_failure_category_resource_error():
    """FailureCategory should classify resource errors."""
    fc = FailureCategory(value="resource_error", label="Resource Error", description="Memory or resource exhaustion")
    assert fc.value == "resource_error"
    assert fc.label == "Resource Error"


def test_failure_info_creation():
    """FailureInfo should be creatable with all required fields."""
    fi = FailureInfo(
        failure_id="fail_001",
        task_id="task_001",
        agent="developer",
        category=FailureCategory(value="syntax_error", label="Syntax Error", description="Python syntax error"),
        error_message="invalid syntax",
        subtask_id="subtask_1",
        execution_attempt=1,
    )
    assert fi.failure_id == "fail_001"
    assert fi.task_id == "task_001"
    assert fi.agent == "developer"
    assert fi.category.value == "syntax_error"
    assert fi.error_message == "invalid syntax"
    assert fi.subtask_id == "subtask_1"
    assert fi.execution_attempt == 1


def test_failure_info_defaults():
    """FailureInfo should work with minimal fields."""
    fi = FailureInfo(
        failure_id="fail_002",
        task_id="task_002",
        agent="tester",
        category=FailureCategory(value="validation_error", label="Validation Error", description="Input validation failed"),
        error_message="missing required field",
    )
    assert fi.failure_id == "fail_002"
    assert fi.category.value == "validation_error"


def test_correction_plan_creation():
    """CorrectionPlan should be creatable and valid."""
    cp = CorrectionPlan(
        correction_id="corr_001",
        failure_id="fail_001",
        problem_statement="Fix syntax error in code",
        affected_files=["model.py"],
        proposed_changes="add missing colon after function definition",
        expected_outcome="code runs without error",
        tests_to_rerun=["test_model"],
        risks=[],
        approval_required=False,
        confidence=0.8,
        is_safe=True,
    )
    assert cp.is_valid()


def test_correction_plan_invalid_without_problem_statement():
    """CorrectionPlan should be invalid without problem_statement."""
    cp = CorrectionPlan(
        correction_id="corr_001",
        failure_id="fail_001",
        problem_statement="",
        affected_files=["model.py"],
        proposed_changes="fix it",
        expected_outcome="works",
        tests_to_rerun=[],
        risks=[],
        approval_required=False,
        confidence=0.8,
        is_safe=True,
    )
    assert not cp.is_valid()


def test_correction_plan_invalid_without_affected_files():
    """CorrectionPlan should be invalid without affected_files."""
    cp = CorrectionPlan(
        correction_id="corr_001",
        failure_id="fail_001",
        problem_statement="Fix something",
        affected_files=[],
        proposed_changes="fix it",
        expected_outcome="works",
        tests_to_rerun=[],
        risks=[],
        approval_required=False,
        confidence=0.8,
        is_safe=True,
    )
    assert not cp.is_valid()


def test_correction_plan_invalid_without_proposed_changes():
    """CorrectionPlan should be invalid without proposed_changes."""
    cp = CorrectionPlan(
        correction_id="corr_001",
        failure_id="fail_001",
        problem_statement="Fix something",
        affected_files=["model.py"],
        proposed_changes="",
        expected_outcome="works",
        tests_to_rerun=[],
        risks=[],
        approval_required=False,
        confidence=0.8,
        is_safe=True,
    )
    assert not cp.is_valid()


def test_correction_result_creation():
    """CorrectionResult should be creatable."""
    cr = CorrectionResult(
        correction_id="corr_001",
        success=True,
        test_results={"test1": True, "test2": False},
        applied_changes=["model.py"],
        retry_count=1,
    )
    assert cr.success == True
    assert cr.test_results == {"test1": True, "test2": False}
    assert cr.applied_changes == ["model.py"]
    assert cr.retry_count == 1


def test_correction_result_defaults():
    """CorrectionResult should have reasonable defaults."""
    cr = CorrectionResult(
        correction_id="corr_001",
        success=False,
    )
    assert cr.success == False
    assert cr.test_results == {}
    assert cr.applied_changes == []
    assert cr.retry_count == 0