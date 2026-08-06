"""The :class:`AuditTrail`: record events, verify integrity, query and export."""

from __future__ import annotations

import csv
import io
import json
import threading
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from .context import current_actor, current_metadata
from .errors import IntegrityError, NoDefaultTrailError
from .event import AuditEvent, canonical_bytes, ensure_utc
from .hashing import GENESIS_HASH, Hasher, Sha256Hasher
from .storage import AuditStore, InMemoryStore


@dataclass(frozen=True)
class VerificationResult:
    """Outcome of :meth:`AuditTrail.verify`."""

    valid: bool
    checked: int
    error: IntegrityError | None = None

    def __bool__(self) -> bool:
        return self.valid


class AuditTrail:
    """An append-only, tamper-evident log of who did what, when.

    Events are sealed into a hash chain as they are recorded. Each event commits
    to the previous event's hash, so any later attempt to alter, insert or drop
    a record is detectable via :meth:`verify`.
    """

    def __init__(
        self,
        store: AuditStore | None = None,
        *,
        hasher: Hasher | None = None,
        default_actor: str = "system",
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._store: AuditStore = store if store is not None else InMemoryStore()
        self._hasher: Hasher = hasher if hasher is not None else Sha256Hasher()
        self._default_actor = default_actor
        self._clock: Callable[[], datetime] = clock or (lambda: datetime.now(tz=timezone.utc))
        self._lock = threading.Lock()

    # -- recording ---------------------------------------------------------

    def record(
        self,
        action: str,
        *,
        actor: str | None = None,
        resource_type: str | None = None,
        resource_id: str | None = None,
        before: dict[str, Any] | None = None,
        after: dict[str, Any] | None = None,
        status: str = "success",
        reason: str | None = None,
        metadata: dict[str, Any] | None = None,
        timestamp: datetime | None = None,
    ) -> AuditEvent:
        """Append a new event and return it.

        ``actor`` and ``metadata`` fall back to the ambient
        :func:`~audit_trail.context.audit_context` when omitted, so most callers
        only need to pass an ``action`` and the affected resource.
        """

        resolved_actor = actor or current_actor() or self._default_actor
        merged_metadata = current_metadata()
        if metadata:
            merged_metadata.update(metadata)
        ts = ensure_utc(timestamp) if timestamp is not None else self._clock()

        with self._lock:
            last = self._store.last()
            sequence = (last.sequence + 1) if last is not None else 0
            prev_hash = last.hash if last is not None else GENESIS_HASH

            payload: dict[str, Any] = {
                "sequence": sequence,
                "timestamp": ts,
                "actor": resolved_actor,
                "action": action,
                "status": status,
                "resource_type": resource_type,
                "resource_id": resource_id,
                "before": before,
                "after": after,
                "reason": reason,
                "metadata": merged_metadata,
                "prev_hash": prev_hash,
            }
            digest = self._hasher.digest(canonical_bytes(payload))
            event = AuditEvent(
                sequence=sequence,
                timestamp=ts,
                actor=resolved_actor,
                action=action,
                status=status,
                prev_hash=prev_hash,
                hash=digest,
                resource_type=resource_type,
                resource_id=resource_id,
                before=before,
                after=after,
                reason=reason,
                metadata=merged_metadata,
            )
            self._store.append(event)
            return event

    # -- integrity ---------------------------------------------------------

    def verify(self, *, raise_on_error: bool = False) -> VerificationResult:
        """Recompute the hash chain and confirm nothing has been tampered with.

        Three failure modes are detected:

        * a rewritten event (its recomputed hash no longer matches),
        * a broken link (an event's ``prev_hash`` does not match its predecessor),
        * a bad genesis link (the first event does not point at ``GENESIS_HASH``),
        * a non-contiguous sequence number (an inserted or dropped record).
        """

        expected_prev = GENESIS_HASH
        expected_sequence = 0
        checked = 0

        for event in self._store.read_all():
            error: IntegrityError | None = None
            if event.sequence != expected_sequence:
                error = IntegrityError(
                    f"non-contiguous sequence at {event.sequence} (expected {expected_sequence})",
                    sequence=event.sequence,
                    reason="sequence",
                )
            elif event.prev_hash != expected_prev:
                error = IntegrityError(
                    f"broken chain link at sequence {event.sequence}",
                    sequence=event.sequence,
                    reason="link",
                )
            else:
                recomputed = self._hasher.digest(event.canonical_bytes())
                if recomputed != event.hash:
                    error = IntegrityError(
                        f"record at sequence {event.sequence} has been modified",
                        sequence=event.sequence,
                        reason="content",
                    )

            if error is not None:
                if raise_on_error:
                    raise error
                return VerificationResult(valid=False, checked=checked, error=error)

            expected_prev = event.hash
            expected_sequence += 1
            checked += 1

        return VerificationResult(valid=True, checked=checked)

    # -- reading -----------------------------------------------------------

    def events(self) -> list[AuditEvent]:
        """Return every event as a list, in order."""

        return list(self._store.read_all())

    def __len__(self) -> int:
        return self._store.count()

    def query(
        self,
        *,
        actor: str | None = None,
        action: str | None = None,
        resource_type: str | None = None,
        resource_id: str | None = None,
        status: str | None = None,
        since: datetime | None = None,
        until: datetime | None = None,
    ) -> Iterator[AuditEvent]:
        """Yield events matching every supplied filter.

        ``since`` is inclusive and ``until`` is exclusive. Naive datetimes are
        treated as UTC, matching how timestamps are stored.
        """

        since_utc = ensure_utc(since) if since is not None else None
        until_utc = ensure_utc(until) if until is not None else None

        for event in self._store.read_all():
            if actor is not None and event.actor != actor:
                continue
            if action is not None and event.action != action:
                continue
            if resource_type is not None and event.resource_type != resource_type:
                continue
            if resource_id is not None and event.resource_id != resource_id:
                continue
            if status is not None and event.status != status:
                continue
            ts = ensure_utc(event.timestamp)
            if since_utc is not None and ts < since_utc:
                continue
            if until_utc is not None and ts >= until_utc:
                continue
            yield event

    # -- export ------------------------------------------------------------

    def export_json(self, events: Iterable[AuditEvent] | None = None) -> str:
        """Return the trail (or a subset) as a pretty-printed JSON array."""

        source = events if events is not None else self._store.read_all()
        return json.dumps([e.to_dict() for e in source], indent=2, ensure_ascii=False)

    def export_csv(self, events: Iterable[AuditEvent] | None = None) -> str:
        """Return the trail (or a subset) as CSV, one row per event.

        Nested ``before``/``after``/``metadata`` objects are serialised to JSON
        strings so the output stays a flat, spreadsheet-friendly table.
        """

        source = events if events is not None else self._store.read_all()
        buffer = io.StringIO()
        fieldnames = [
            "sequence",
            "timestamp",
            "actor",
            "action",
            "status",
            "resource_type",
            "resource_id",
            "before",
            "after",
            "reason",
            "metadata",
            "prev_hash",
            "hash",
        ]
        writer = csv.DictWriter(buffer, fieldnames=fieldnames)
        writer.writeheader()
        for event in source:
            data = event.to_dict()
            for key in ("before", "after", "metadata"):
                if data.get(key) is not None:
                    data[key] = json.dumps(data[key], ensure_ascii=False, sort_keys=True)
            writer.writerow(data)
        return buffer.getvalue()


# -- process-wide default trail --------------------------------------------

_default_trail: AuditTrail | None = None
_default_lock = threading.Lock()


def set_default_trail(trail: AuditTrail | None) -> None:
    """Install ``trail`` as the process-wide default used by the decorators."""

    global _default_trail
    with _default_lock:
        _default_trail = trail


def get_default_trail() -> AuditTrail:
    """Return the configured default trail, or raise if none is set."""

    if _default_trail is None:
        raise NoDefaultTrailError(
            "No default audit trail configured; call set_default_trail(...) "
            "or pass trail=... to the decorator."
        )
    return _default_trail
