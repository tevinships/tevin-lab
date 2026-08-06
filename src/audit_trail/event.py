"""The immutable record at the heart of every audit trail."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from .errors import SerializationError

# The set of fields that are covered by the hash. ``hash`` itself is excluded
# (a value cannot commit to itself), everything else is included so that any
# change to any field invalidates the digest.
_SIGNED_FIELDS = (
    "sequence",
    "timestamp",
    "actor",
    "action",
    "resource_type",
    "resource_id",
    "status",
    "before",
    "after",
    "reason",
    "metadata",
    "prev_hash",
)


def ensure_utc(value: datetime) -> datetime:
    """Return ``value`` as a timezone-aware UTC datetime.

    Naive datetimes are *assumed* to already be UTC. Storing everything in UTC
    keeps timestamps comparable across regions, which auditors expect.
    """

    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _json_default(obj: Any) -> Any:
    if isinstance(obj, datetime):
        return ensure_utc(obj).isoformat()
    raise TypeError(f"Object of type {type(obj).__name__} is not JSON serialisable")


def canonical_bytes(payload: Mapping[str, Any]) -> bytes:
    """Serialise ``payload`` deterministically for hashing.

    Keys are sorted recursively and whitespace is stripped so that two logically
    equal payloads always produce byte-for-byte identical output — the property
    a hash chain depends on.
    """

    try:
        return json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            default=_json_default,
        ).encode("utf-8")
    except TypeError as exc:  # pragma: no cover - message re-raised below
        raise SerializationError(str(exc)) from exc


@dataclass(frozen=True)
class AuditEvent:
    """A single, immutable entry in the audit trail.

    Instances are frozen: once recorded, an event is never mutated. Each event
    carries the hash of the previous event (``prev_hash``) and its own ``hash``,
    forming a chain where altering any past record breaks every later link.
    """

    sequence: int
    timestamp: datetime
    actor: str
    action: str
    status: str
    prev_hash: str
    hash: str
    resource_type: str | None = None
    resource_id: str | None = None
    before: Mapping[str, Any] | None = None
    after: Mapping[str, Any] | None = None
    reason: str | None = None
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def signing_payload(self) -> dict[str, Any]:
        """Return the ordered subset of fields covered by the hash."""

        return {name: getattr(self, name) for name in _SIGNED_FIELDS}

    def canonical_bytes(self) -> bytes:
        """Return the exact bytes that were (or will be) hashed for this event."""

        return canonical_bytes(self.signing_payload())

    def changes(self) -> dict[str, dict[str, Any]]:
        """Return a compact ``{field: {"before": x, "after": y}}`` diff.

        Only fields whose value actually changed are included. This is what an
        auditor usually wants to read, rather than two full state snapshots.
        """

        before = dict(self.before or {})
        after = dict(self.after or {})
        result: dict[str, dict[str, Any]] = {}
        for key in sorted(set(before) | set(after)):
            old = before.get(key)
            new = after.get(key)
            if old != new:
                result[key] = {"before": old, "after": new}
        return result

    def to_dict(self) -> dict[str, Any]:
        """Return a plain JSON-serialisable representation of the event."""

        data = self.signing_payload()
        data["timestamp"] = ensure_utc(self.timestamp).isoformat()
        data["hash"] = self.hash
        return data

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> AuditEvent:
        """Rebuild an event from :meth:`to_dict` output."""

        return cls(
            sequence=int(data["sequence"]),
            timestamp=datetime.fromisoformat(data["timestamp"]),
            actor=data["actor"],
            action=data["action"],
            status=data["status"],
            prev_hash=data["prev_hash"],
            hash=data["hash"],
            resource_type=data.get("resource_type"),
            resource_id=data.get("resource_id"),
            before=data.get("before"),
            after=data.get("after"),
            reason=data.get("reason"),
            metadata=data.get("metadata") or {},
        )
