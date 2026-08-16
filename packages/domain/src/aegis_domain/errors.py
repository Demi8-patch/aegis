"""Domain exceptions for Aegis.

Zero external framework dependencies.
"""


class AegisDomainError(Exception):
    """Base domain error for Aegis."""

    def __init__(self, message: str, details: dict | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class InvalidStateTransitionError(AegisDomainError):
    """Raised when an invalid state transition is attempted."""

    def __init__(
        self,
        entity_name: str,
        current_state: str,
        target_state: str,
        message: str | None = None,
    ) -> None:
        msg = message or f"Cannot transition {entity_name} from {current_state} to {target_state}"
        super().__init__(
            msg,
            {
                "entity_name": entity_name,
                "current_state": current_state,
                "target_state": target_state,
            },
        )


class LeaseExpiredError(AegisDomainError):
    """Raised when a worker lease has expired and cannot be extended/released."""

    def __init__(self, stage_run_id: str, worker_id: str) -> None:
        super().__init__(
            f"Lease for stage_run {stage_run_id} held by worker {worker_id} has expired",
            {"stage_run_id": stage_run_id, "worker_id": worker_id},
        )


class LeaseConflictError(AegisDomainError):
    """Raised when another worker currently holds an active lease."""

    def __init__(self, operation_key: str, active_worker_id: str) -> None:
        super().__init__(
            f"Active lease on {operation_key} is held by worker {active_worker_id}",
            {"operation_key": operation_key, "active_worker_id": active_worker_id},
        )


class IdempotencyConflictError(AegisDomainError):
    """Raised when concurrent operations attempt duplicate work."""

    def __init__(self, operation_key: str, status: str) -> None:
        super().__init__(
            f"Operation {operation_key} is already in state {status}",
            {"operation_key": operation_key, "status": status},
        )


class UnsupportedClaimError(AegisDomainError):
    """Raised when a knowledge claim cannot be published due to missing/insufficient evidence."""

    def __init__(self, item_title: str, reason: str) -> None:
        super().__init__(
            f"Knowledge claim '{item_title}' is unsupported: {reason}",
            {"item_title": item_title, "reason": reason},
        )


class EntityNotFoundError(AegisDomainError):
    """Raised when a required domain entity is not found."""

    def __init__(self, entity_type: str, entity_id: str) -> None:
        super().__init__(
            f"{entity_type} with ID '{entity_id}' was not found",
            {"entity_type": entity_type, "entity_id": entity_id},
        )


class ValidationError(AegisDomainError):
    """Raised when domain-level business validation fails."""

    def __init__(self, message: str, validation_errors: list[str] | None = None) -> None:
        super().__init__(message, {"validation_errors": validation_errors or []})


class PublicationGateError(AegisDomainError):
    """Raised when knowledge publication gate criteria are not satisfied."""

    def __init__(self, package_id: str, reason: str, checks: dict | None = None) -> None:
        super().__init__(
            f"Publication gate failed for package '{package_id}': {reason}",
            {"package_id": package_id, "reason": reason, "checks": checks or {}},
        )
