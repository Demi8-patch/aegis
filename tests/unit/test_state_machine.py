"""Unit tests for Stage and ProcessingRun state machine transitions."""

import pytest

from aegis_domain.enums import ProcessingRunStatus, StageRunStatus
from aegis_domain.errors import InvalidStateTransitionError
from aegis_domain.state_machine import (
    can_transition_processing_run,
    can_transition_stage,
    validate_processing_run_transition,
    validate_stage_transition,
)


def test_valid_stage_transitions():
    """Verify valid stage transitions."""
    # PENDING -> RUNNING
    assert can_transition_stage(StageRunStatus.PENDING, StageRunStatus.RUNNING)
    assert (
        validate_stage_transition(StageRunStatus.PENDING, StageRunStatus.RUNNING)
        == StageRunStatus.RUNNING
    )

    # RUNNING -> COMPLETED
    assert can_transition_stage(StageRunStatus.RUNNING, StageRunStatus.COMPLETED)

    # RUNNING -> FAILED_RETRYABLE
    assert can_transition_stage(StageRunStatus.RUNNING, StageRunStatus.FAILED_RETRYABLE)

    # RUNNING -> NEEDS_REVIEW
    assert can_transition_stage(StageRunStatus.RUNNING, StageRunStatus.NEEDS_REVIEW)

    # FAILED_RETRYABLE -> RUNNING
    assert can_transition_stage(StageRunStatus.FAILED_RETRYABLE, StageRunStatus.RUNNING)


def test_invalid_stage_transitions():
    """Verify illegal transitions raise InvalidStateTransitionError."""
    # COMPLETED is terminal
    assert not can_transition_stage(StageRunStatus.COMPLETED, StageRunStatus.RUNNING)
    with pytest.raises(InvalidStateTransitionError) as excinfo:
        validate_stage_transition(StageRunStatus.COMPLETED, StageRunStatus.RUNNING)
    assert "COMPLETED" in str(excinfo.value)

    # FAILED_PERMANENT is terminal
    with pytest.raises(InvalidStateTransitionError):
        validate_stage_transition(StageRunStatus.FAILED_PERMANENT, StageRunStatus.RUNNING)

    # PENDING -> COMPLETED directly is disallowed
    with pytest.raises(InvalidStateTransitionError):
        validate_stage_transition(StageRunStatus.PENDING, StageRunStatus.COMPLETED)


def test_processing_run_transitions():
    """Verify processing run lifecycle state machine."""
    # PENDING -> RUNNING -> COMPLETED
    assert can_transition_processing_run(ProcessingRunStatus.PENDING, ProcessingRunStatus.RUNNING)
    assert can_transition_processing_run(ProcessingRunStatus.RUNNING, ProcessingRunStatus.COMPLETED)

    # Terminal state check
    assert not can_transition_processing_run(
        ProcessingRunStatus.COMPLETED, ProcessingRunStatus.RUNNING
    )
    with pytest.raises(InvalidStateTransitionError):
        validate_processing_run_transition(
            ProcessingRunStatus.COMPLETED, ProcessingRunStatus.RUNNING
        )
