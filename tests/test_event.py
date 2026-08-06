from datetime import datetime, timezone

import pytest

from audit_trail import AuditEvent, SerializationError
from audit_trail.event import canonical_bytes


def _event(**overrides):
    base = dict(
        sequence=0,
        timestamp=datetime(2026, 1, 1, tzinfo=timezone.utc),
        actor="alice",
        action="thing.happened",
        status="success",
        prev_hash="0" * 64,
        hash="deadbeef",
    )
    base.update(overrides)
    return AuditEvent(**base)


def test_canonical_bytes_is_key_order_independent():
    assert canonical_bytes({"b": 1, "a": 2}) == canonical_bytes({"a": 2, "b": 1})


def test_canonical_bytes_datetime_is_utc_normalised():
    from datetime import timedelta

    utc = canonical_bytes({"t": datetime(2026, 1, 1, 12, tzinfo=timezone.utc)})
    offset = canonical_bytes(
        {"t": datetime(2026, 1, 1, 7, tzinfo=timezone(timedelta(hours=-5)))}
    )
    assert utc == offset


def test_canonical_bytes_rejects_non_serialisable():
    with pytest.raises(SerializationError):
        canonical_bytes({"bad": object()})


def test_to_dict_from_dict_roundtrip():
    event = _event(
        resource_type="account",
        resource_id="acct-1",
        before={"plan": "free"},
        after={"plan": "pro"},
        metadata={"request_id": "r-1"},
    )
    restored = AuditEvent.from_dict(event.to_dict())
    assert restored == event


def test_changes_reports_only_modified_fields():
    event = _event(
        before={"plan": "free", "seats": 5},
        after={"plan": "pro", "seats": 5},
    )
    assert event.changes() == {"plan": {"before": "free", "after": "pro"}}


def test_changes_handles_added_and_removed_keys():
    event = _event(before={"a": 1}, after={"b": 2})
    assert event.changes() == {
        "a": {"before": 1, "after": None},
        "b": {"before": None, "after": 2},
    }
