class DomainError(Exception):
    """Base domain failure."""


class ValidationError(DomainError):
    """A domain invariant was violated."""


class InvalidTransition(DomainError):
    """An incident lifecycle transition is not permitted."""


class UnknownIdentifier(DomainError):
    """An identifier could not be resolved without guessing."""


class EvidenceUnavailable(DomainError):
    """A required evidence source is unavailable."""


class SafetyRefusal(DomainError):
    """A deterministic guard refused an action."""
