"""Domain-specific errors for DocScope invariants."""


class DomainError(ValueError):
    """Base error for domain rule violations."""


class InvalidIdentifier(DomainError):
    """Raised when an entity identifier is empty or malformed."""


class DomainInvariantError(DomainError):
    """Raised when a domain object violates an invariant."""


class InvalidStateTransition(DomainError):
    """Raised when a lifecycle transition is not allowed."""
