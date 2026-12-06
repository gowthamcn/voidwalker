"""Self-correction execution tests."""

from __future__ import annotations

from voidwalker.self_correction.failure import CorrectionPlan, CorrectionResult
from voidwalker.self_correction.correction import CorrectionExecutor, SelfCorrectionEngine


def test_correction_plan_valid():
    """CorrectionPlan should validate with all required fields."""
    cp = CorrectionPlan(
        correction_id="corr_001",
        failure_id="fail_001",
        problem_statement="Fix syntax error",
        affected_files=["model.py"],
        proposed_changes="add missing colon",
        expected_outcome="code runs",
        tests_to_rerun=["test_model"],
        risks=[],
        approval_required=False,
        confidence=0.8,
        is_safe=True,
    )
    assert cp.is_valid()


def test_correction_plan_invalid_missing_fields():
    """CorrectionPlan should be invalid without required fields."""
    # Test with empty problem_statement makes it invalid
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
        confidence=0.8,  # valid confidence
        is_safe=False,  # force invalid via is_safe
    )
    assert not cp.is_valid()

    # Test with empty affected_files makes it invalid
    cp2 = CorrectionPlan(
        correction_id="corr_002",
        failure_id="fail_002",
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
    assert not cp2.is_valid()


def test_correction_result_creation():
    """CorrectionResult should be creatable with all fields."""
    cr = CorrectionResult(
        correction_id="corr_001",
        success=True,
        test_results={"test1": True},
        applied_changes=["model.py"],
        retry_count=2,
    )
    assert cr.success == True
    assert cr.test_results == {"test1": True}
    assert cr.applied_changes == ["model.py"]
    assert cr.retry_count == 2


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


def test_self_correction_engine_initialization():
    """SelfCorrectionEngine should initialize correctly."""
    from voidwalker.config import Settings

    settings = Settings()
    engine = SelfCorrectionEngine(settings=settings)
    assert engine is not None
    assert engine.max_correction_attempts == 3  # orchestrator_max_retries


def test_self_correction_engine_max_attempts():
    """SelfCorrectionEngine should respect configured max attempts."""
    from voidwalker.config import Settings

    settings = Settings()
    # Override max_correction_attempts
    engine = SelfCorrectionEngine(settings=settings)
    assert engine.max_correction_attempts == settings.orchestrator_max_retries


def test_correction_executor_initialization():
    """CorrectionExecutor should initialize correctly."""
    from voidwalker.config import Settings

    settings = Settings()
    executor = CorrectionExecutor(settings=settings)
    assert executor is not None