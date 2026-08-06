from datetime import datetime, timezone

import pytest

from audit_trail import AuditTrail, SerializationError, audit_context
from audit_trail.hashing import GENESIS_HASH


def _fixed_clock():
    return datetime(2026, 8, 6, 12, 0, tzinfo=timezone.utc)


def test_first_event_links_to_genesis():
    trail = AuditTrail()
    event = trail.record("created")
    assert event.sequence == 0
    assert event.prev_hash == GENESIS_HASH


def test_sequence_increments_and_chains():
    trail = AuditTrail()
    first = trail.record("a")
    second = trail.record("b")
    assert second.sequence == 1
    assert second.prev_hash == first.hash


def test_actor_falls_back_to_default_then_context():
    trail = AuditTrail(default_actor="system")
    assert trail.record("x").actor == "system"
    with audit_context("alice"):
        assert trail.record("y").actor == "alice"
    assert trail.record("z", actor="bob").actor == "bob"


def test_metadata_merges_context_and_call():
    trail = AuditTrail()
    with audit_context("alice", request_id="r-1"):
        event = trail.record("x", metadata={"extra": True})
    assert event.metadata == {"request_id": "r-1", "extra": True}


def test_query_filters():
    trail = AuditTrail(clock=_fixed_clock)
    trail.record("login", actor="alice", resource_type="session")
    trail.record("logout", actor="bob", resource_type="session")
    trail.record("login", actor="alice", resource_type="session", status="failure")

    assert len(list(trail.query(actor="alice"))) == 2
    assert len(list(trail.query(action="login"))) == 2
    assert len(list(trail.query(status="failure"))) == 1
    assert len(list(trail.query(actor="bob", action="login"))) == 0


def test_query_time_window_is_inclusive_start_exclusive_end():
    trail = AuditTrail()
    t0 = datetime(2026, 1, 1, tzinfo=timezone.utc)
    t1 = datetime(2026, 1, 2, tzinfo=timezone.utc)
    t2 = datetime(2026, 1, 3, tzinfo=timezone.utc)
    trail.record("a", timestamp=t0)
    trail.record("b", timestamp=t1)
    trail.record("c", timestamp=t2)

    window = [e.action for e in trail.query(since=t0, until=t2)]
    assert window == ["a", "b"]


def test_record_rejects_non_serialisable_payload():
    trail = AuditTrail()
    with pytest.raises(SerializationError):
        trail.record("bad", metadata={"obj": object()})
    # the failed record must not have been appended
    assert len(trail) == 0


def test_export_json_and_csv_roundtrip_shape():
    import csv
    import io
    import json

    trail = AuditTrail(clock=_fixed_clock)
    trail.record("a", resource_id="1", metadata={"k": "v"})
    trail.record("b", resource_id="2")

    parsed = json.loads(trail.export_json())
    assert [e["action"] for e in parsed] == ["a", "b"]

    rows = list(csv.DictReader(io.StringIO(trail.export_csv())))
    assert len(rows) == 2
    assert json.loads(rows[0]["metadata"]) == {"k": "v"}
