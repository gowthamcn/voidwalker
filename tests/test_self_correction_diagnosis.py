"""Self-correction diagnosis tests."""

from __future__ import annotations

from typing import Optional

from voidwalker.self_correction.failure import FailureCategory
from voidwalker.self_correction.diagnosis import Diagnosis


def test_diagnosis_rebuild_and_creation():
    """Diagnosis should be creatable after import."""
    # Diagnosis schemas are creatable after import (forward refs resolved via pydantic)

    diag = Diagnosis(
        diagnosis_id="diag_001",
        failure_id="fail_001",
        task_id="task_001",
        agent="debugger",
        category=FailureCategory(value="syntax_error", label="Syntax Error", description="Python syntax error"),
        root_cause="Missing colon in function definition",
        evidence=["invalid syntax (colon)", "line 5"],
        affected_component="model.py",
        proposed_correction="Add missing colon after function definition",
        confidence=0.9,
        automatic_correction_safe=True,
        requires_human_approval=False,
    )

    assert diag.diagnosis_id == "diag_001"
    assert diag.failure_id == "fail_001"
    assert diag.task_id == "task_001"
    assert diag.agent == "debugger"
    assert diag.category.value == "syntax_error"
    assert diag.root_cause == "Missing colon in function definition"
    assert diag.evidence == ["invalid syntax (colon)", "line 5"]
    assert diag.affected_component == "model.py"
    assert diag.proposed_correction == "Add missing colon after function definition"
    assert diag.confidence == 0.9
    assert diag.automatic_correction_safe == True
    assert diag.requires_human_approval == False


def test_diagnosis_is_safe_automatic_correction():
    """Diagnosis.is_safe_automatic_correction should evaluate correctly."""
    # Safe case: high confidence, no approval needed, not a permanent failure category
    diag_safe = Diagnosis(
        diagnosis_id="diag_safe",
        failure_id="fail_safe",
        task_id="task_safe",
        agent="debugger",
        category=FailureCategory(value="validation_error", label="Validation Error", description="Input validation failed"),
        root_cause="Missing required field in input",
        evidence=["missing field"],
        affected_component="validator.py",
        proposed_correction="Add field validation",
        confidence=0.95,
        automatic_correction_safe=True,
        requires_human_approval=False,
    )
    assert diag_safe.is_safe_automatic_correction() == True

    # Unsafe case: low confidence
    diag_unsafe = Diagnosis(
        diagnosis_id="diag_unsafe",
        failure_id="fail_unsafe",
        task_id="task_unsafe",
        agent="debugger",
        category=FailureCategory(value="syntax_error", label="Syntax Error", description="Python syntax error"),
        root_cause="Random syntax issue",
        evidence=["syntax error"],
        affected_component="code.py",
        proposed_correction="Fix syntax",
        confidence=0.3,
        automatic_correction_safe=False,
        requires_human_approval=True,
    )
    assert diag_unsafe.is_safe_automatic_correction() == False

    # Unsafe case: requires human approval
    diag_approval = Diagnosis(
        diagnosis_id="diag_approval",
        failure_id="fail_approval",
        task_id="task_approval",
        agent="debugger",
        category=FailureCategory(value="resource_error", label="Resource Error", description="Memory exhaustion"),
        root_cause="Out of memory",
        evidence=["OOM"],
        affected_component="generator.py",
        proposed_correction="Optimize memory usage",
        confidence=0.8,
        automatic_correction_safe=False,
        requires_human_approval=True,
    )
    assert diag_approval.is_safe_automatic_correction() == False


def test_diagnosis_evidence_preservation():
    """Diagnosis should preserve evidence list."""
    diag = Diagnosis(
        diagnosis_id="diag_evidence",
        failure_id="fail_evidence",
        task_id="task_evidence",
        agent="debugger",
        category=FailureCategory(value="import_error", label="Import Error", description="Failed to import module"),
        root_cause="Module not found",
        evidence=["ModuleNotFoundError: No module named 'foo'"],
        affected_component="main.py",
        proposed_correction="Install missing dependency",
        confidence=0.7,
        automatic_correction_safe=False,
        requires_human_approval=True,
    )
    assert "ModuleNotFoundError: No module named 'foo'" in diag.evidence