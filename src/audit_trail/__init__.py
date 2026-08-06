"""Compliance-ready, automatic audit trails.

This package records *who* did *what*, *when*, and to *which* resource, and
seals those records into a tamper-evident hash chain that auditors can verify
and export.

Quick start::

    from audit_trail import AuditTrail, SQLiteStore, audit_context, set_default_trail

    trail = AuditTrail(SQLiteStore("audit.db"))
    set_default_trail(trail)

    with audit_context("alice@example.com", request_id="req-42"):
        trail.record("account.update", resource_type="account", resource_id="acct-1",
                      before={"plan": "free"}, after={"plan": "pro"})

    assert trail.verify().valid
"""

from __future__ import annotations

from .context import audit_context, current_actor, current_metadata
from .decorators import audited, audited_action
from .errors import (
    AuditError,
    IntegrityError,
    NoDefaultTrailError,
    SerializationError,
)
from .event import AuditEvent
from .hashing import GENESIS_HASH, HmacSha256Hasher, Sha256Hasher
from .storage import AuditStore, InMemoryStore, SQLiteStore
from .trail import (
    AuditTrail,
    VerificationResult,
    get_default_trail,
    set_default_trail,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    # core
    "AuditTrail",
    "AuditEvent",
    "VerificationResult",
    # storage
    "AuditStore",
    "InMemoryStore",
    "SQLiteStore",
    # hashing
    "Sha256Hasher",
    "HmacSha256Hasher",
    "GENESIS_HASH",
    # automatic capture
    "audited",
    "audited_action",
    "audit_context",
    "current_actor",
    "current_metadata",
    "set_default_trail",
    "get_default_trail",
    # errors
    "AuditError",
    "IntegrityError",
    "SerializationError",
    "NoDefaultTrailError",
]
