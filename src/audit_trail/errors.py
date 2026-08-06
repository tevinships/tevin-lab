"""Exception types raised by :mod:`audit_trail`."""

from __future__ import annotations


class AuditError(Exception):
    """Base class for every error raised by the audit trail library."""


class SerializationError(AuditError):
    """Raised when event data cannot be canonicalised to JSON.

    Audit records must be deterministically serialisable so that their hash is
    reproducible. Passing a non JSON-serialisable value for ``before``,
    ``after`` or ``metadata`` triggers this error at *record* time, so a bad
    payload can never enter the trail in the first place.
    """


class IntegrityError(AuditError):
    """Raised when the tamper-evident hash chain fails verification.

    The ``sequence`` attribute points at the first event where the chain broke,
    and ``reason`` describes what went wrong (a rewritten record, a broken link
    between records, or a missing genesis link).
    """

    def __init__(
        self, message: str, *, sequence: int | None = None, reason: str | None = None
    ) -> None:
        super().__init__(message)
        self.sequence = sequence
        self.reason = reason


class NoDefaultTrailError(AuditError):
    """Raised when a decorator needs a trail but none has been configured."""
