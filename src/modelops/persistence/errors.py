"""Typed persistence and coordination failures."""

from __future__ import annotations


class PersistenceError(RuntimeError):
    """Base class for state backend failures."""


class StateRevisionConflictError(PersistenceError):
    """A write was based on a stale record revision."""


class OwnershipConflictError(PersistenceError):
    """A worker attempted to update a record it does not own."""


class CoordinationLockConflictError(PersistenceError):
    """A coordination lock is currently owned by another instance."""


class PostgresUnavailableError(PersistenceError):
    """The PostgreSQL driver or database is unavailable."""
