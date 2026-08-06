"""Append-only storage backends for audit events.

A compliance-grade store must be *append-only*: existing records can never be
updated or deleted through the normal API. Two backends are provided:

* :class:`InMemoryStore` — a simple list, ideal for tests and short-lived jobs.
* :class:`SQLiteStore` — durable, queryable storage. Append-only-ness is
  enforced at the database level by ``BEFORE UPDATE`` / ``BEFORE DELETE``
  triggers, so even a stray ``UPDATE`` statement is rejected by SQLite itself.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from .event import AuditEvent, ensure_utc


@runtime_checkable
class AuditStore(Protocol):
    """The minimal contract the trail needs from a storage backend."""

    def append(self, event: AuditEvent) -> None:
        """Persist ``event``. Implementations must preserve insertion order."""

    def last(self) -> AuditEvent | None:
        """Return the most recently appended event, or ``None`` if empty."""

    def count(self) -> int:
        """Return the number of stored events."""

    def read_all(self) -> Iterator[AuditEvent]:
        """Yield every event in insertion (sequence) order."""


class InMemoryStore:
    """Keeps events in a plain in-process list."""

    def __init__(self) -> None:
        self._events: list[AuditEvent] = []

    def append(self, event: AuditEvent) -> None:
        self._events.append(event)

    def last(self) -> AuditEvent | None:
        return self._events[-1] if self._events else None

    def count(self) -> int:
        return len(self._events)

    def read_all(self) -> Iterator[AuditEvent]:
        yield from self._events


_SCHEMA = """
CREATE TABLE IF NOT EXISTS audit_events (
    sequence      INTEGER PRIMARY KEY,
    timestamp     TEXT    NOT NULL,
    actor         TEXT    NOT NULL,
    action        TEXT    NOT NULL,
    status        TEXT    NOT NULL,
    resource_type TEXT,
    resource_id   TEXT,
    before        TEXT,
    after         TEXT,
    reason        TEXT,
    metadata      TEXT    NOT NULL,
    prev_hash     TEXT    NOT NULL,
    hash          TEXT    NOT NULL UNIQUE
);

CREATE TRIGGER IF NOT EXISTS audit_events_no_update
BEFORE UPDATE ON audit_events
BEGIN
    SELECT RAISE(ABORT, 'audit_events is append-only: updates are forbidden');
END;

CREATE TRIGGER IF NOT EXISTS audit_events_no_delete
BEFORE DELETE ON audit_events
BEGIN
    SELECT RAISE(ABORT, 'audit_events is append-only: deletes are forbidden');
END;
"""


class SQLiteStore:
    """Durable, append-only SQLite backend.

    Pass ``":memory:"`` for an ephemeral database or a filesystem path for a
    persistent one. The store owns its connection; call :meth:`close` when done.
    """

    def __init__(self, path: str | Path = ":memory:") -> None:
        self._conn = sqlite3.connect(str(path))
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    def append(self, event: AuditEvent) -> None:
        self._conn.execute(
            """
            INSERT INTO audit_events (
                sequence, timestamp, actor, action, status,
                resource_type, resource_id, before, after, reason,
                metadata, prev_hash, hash
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                event.sequence,
                ensure_utc(event.timestamp).isoformat(),
                event.actor,
                event.action,
                event.status,
                event.resource_type,
                event.resource_id,
                _dumps(event.before),
                _dumps(event.after),
                event.reason,
                _dumps(dict(event.metadata)),
                event.prev_hash,
                event.hash,
            ),
        )
        self._conn.commit()

    def last(self) -> AuditEvent | None:
        row = self._conn.execute(
            "SELECT * FROM audit_events ORDER BY sequence DESC LIMIT 1"
        ).fetchone()
        return _row_to_event(row) if row is not None else None

    def count(self) -> int:
        (value,) = self._conn.execute("SELECT COUNT(*) FROM audit_events").fetchone()
        return int(value)

    def read_all(self) -> Iterator[AuditEvent]:
        cursor = self._conn.execute("SELECT * FROM audit_events ORDER BY sequence ASC")
        for row in cursor:
            yield _row_to_event(row)

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> SQLiteStore:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


def _dumps(value: Any) -> str | None:
    if value is None:
        return None
    return json.dumps(value, ensure_ascii=False)


def _loads(value: str | None) -> Any:
    if value is None:
        return None
    return json.loads(value)


def _row_to_event(row: sqlite3.Row) -> AuditEvent:
    return AuditEvent.from_dict(
        {
            "sequence": row["sequence"],
            "timestamp": row["timestamp"],
            "actor": row["actor"],
            "action": row["action"],
            "status": row["status"],
            "resource_type": row["resource_type"],
            "resource_id": row["resource_id"],
            "before": _loads(row["before"]),
            "after": _loads(row["after"]),
            "reason": row["reason"],
            "metadata": _loads(row["metadata"]) or {},
            "prev_hash": row["prev_hash"],
            "hash": row["hash"],
        }
    )
