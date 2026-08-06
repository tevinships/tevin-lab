import sqlite3

import pytest

from audit_trail import AuditTrail, SQLiteStore


def test_sqlite_roundtrip_preserves_events():
    with SQLiteStore(":memory:") as store:
        trail = AuditTrail(store)
        trail.record(
            "account.update",
            actor="alice",
            resource_type="account",
            resource_id="acct-1",
            before={"plan": "free"},
            after={"plan": "pro"},
            metadata={"request_id": "r-1"},
        )
        trail.record("account.delete", actor="bob", resource_id="acct-1")

        events = trail.events()
        assert [e.action for e in events] == ["account.update", "account.delete"]
        assert events[0].before == {"plan": "free"}
        assert events[0].metadata == {"request_id": "r-1"}
        assert store.count() == 2
        assert store.last().action == "account.delete"
        assert trail.verify().valid is True


def test_sqlite_is_append_only_no_update():
    with SQLiteStore(":memory:") as store:
        AuditTrail(store).record("a")
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            store._conn.execute("UPDATE audit_events SET action = 'x'")


def test_sqlite_is_append_only_no_delete():
    with SQLiteStore(":memory:") as store:
        AuditTrail(store).record("a")
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            store._conn.execute("DELETE FROM audit_events")


def test_sqlite_persists_across_connections(tmp_path):
    db = tmp_path / "audit.db"
    store = SQLiteStore(db)
    AuditTrail(store).record("persisted", resource_id="1")
    store.close()

    reopened = SQLiteStore(db)
    trail = AuditTrail(reopened)
    assert trail.events()[0].action == "persisted"
    assert trail.verify().valid is True
    reopened.close()
