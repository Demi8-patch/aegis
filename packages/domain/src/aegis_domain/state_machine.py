"""Processing and stage state machine rules.

Enforces valid lifecycle transitions and raises InvalidStateTransitionError for illegal moves.
Pure Python standard library only.
"""

from aegis_domain.enums import ProcessingRunStatus, StageRunStatus
from aegis_domain.errors import InvalidStateTransitionError

# Valid state transitions for StageRun
VALID_STAGE_TRANSITIONS: dict[StageRunStatus, set[StageRunStatus]] = {
    StageRunStatus.PENDING: {
        StageRunStatus.RUNNING,
        StageRunStatus.CANCELLED,
    },
    StageRunStatus.RUNNING: {
        StageRunStatus.COMPLETED,
        StageRunStatus.FAILED_RETRYABLE,
        StageRunStatus.FAILED_PERMANENT,
        StageRunStatus.NEEDS_REVIEW,
        StageRunStatus.CANCELLED,
    },
    StageRunStatus.FAILED_RETRYABLE: {
        StageRunStatus.PENDING,
        StageRunStatus.RUNNING,
        StageRunStatus.FAILED_PERMANENT,
        StageRunStatus.CANCELLED,
    },
    StageRunStatus.NEEDS_REVIEW: {
        StageRunStatus.PENDING,
        StageRunStatus.RUNNING,
        StageRunStatus.COMPLETED,
        StageRunStatus.FAILED_PERMANENT,
        StageRunStatus.CANCELLED,
    },
    # Terminal states cannot transition further
    StageRunStatus.COMPLETED: set(),
    StageRunStatus.FAILED_PERMANENT: set(),
    StageRunStatus.CANCELLED: set(),
}

# Valid state transitions for ProcessingRun
VALID_PROCESSING_TRANSITIONS: dict[ProcessingRunStatus, set[ProcessingRunStatus]] = {
    ProcessingRunStatus.PENDING: {
        ProcessingRunStatus.RUNNING,
        ProcessingRunStatus.CANCELLED,
    },
    ProcessingRunStatus.RUNNING: {
        ProcessingRunStatus.COMPLETED,
        ProcessingRunStatus.FAILED_RETRYABLE,
        ProcessingRunStatus.FAILED_PERMANENT,
        ProcessingRunStatus.NEEDS_REVIEW,
        ProcessingRunStatus.CANCELLED,
    },
    ProcessingRunStatus.FAILED_RETRYABLE: {
        ProcessingRunStatus.PENDING,
        ProcessingRunStatus.RUNNING,
        ProcessingRunStatus.FAILED_PERMANENT,
        ProcessingRunStatus.CANCELLED,
    },
    ProcessingRunStatus.NEEDS_REVIEW: {
        ProcessingRunStatus.PENDING,
        ProcessingRunStatus.RUNNING,
        ProcessingRunStatus.COMPLETED,
        ProcessingRunStatus.FAILED_PERMANENT,
        ProcessingRunStatus.CANCELLED,
    },
    # Terminal states
    ProcessingRunStatus.COMPLETED: set(),
    ProcessingRunStatus.FAILED_PERMANENT: set(),
    ProcessingRunStatus.CANCELLED: set(),
}


def can_transition_stage(
    current_status: StageRunStatus | str,
    target_status: StageRunStatus | str,
) -> bool:
    """Check if a stage transition is valid without raising."""
    curr = StageRunStatus(current_status)
    target = StageRunStatus(target_status)
    return target in VALID_STAGE_TRANSITIONS.get(curr, set())


def validate_stage_transition(
    current_status: StageRunStatus | str,
    target_status: StageRunStatus | str,
    stage_name: str = "stage",
) -> StageRunStatus:
    """Validate and return target stage status or raise InvalidStateTransitionError."""
    curr = StageRunStatus(current_status)
    target = StageRunStatus(target_status)
    if not can_transition_stage(curr, target):
        raise InvalidStateTransitionError(
            entity_name=f"StageRun ({stage_name})",
            current_state=curr.value,
            target_state=target.value,
        )
    return target


def can_transition_processing_run(
    current_status: ProcessingRunStatus | str,
    target_status: ProcessingRunStatus | str,
) -> bool:
    """Check if a processing run transition is valid without raising."""
    curr = ProcessingRunStatus(current_status)
    target = ProcessingRunStatus(target_status)
    return target in VALID_PROCESSING_TRANSITIONS.get(curr, set())


def validate_processing_run_transition(
    current_status: ProcessingRunStatus | str,
    target_status: ProcessingRunStatus | str,
) -> ProcessingRunStatus:
    """Validate and return target processing run status or raise InvalidStateTransitionError."""
    curr = ProcessingRunStatus(current_status)
    target = ProcessingRunStatus(target_status)
    if not can_transition_processing_run(curr, target):
        raise InvalidStateTransitionError(
            entity_name="ProcessingRun",
            current_state=curr.value,
            target_state=target.value,
        )
    return target
