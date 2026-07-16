"""Reliability domain exceptions."""


class ReliabilityError(RuntimeError):
    """Base reliability error."""


class ReliabilityUnavailableError(ReliabilityError):
    """Raised when a reliability dependency cannot be queried."""
