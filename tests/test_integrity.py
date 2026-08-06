import dataclasses

import pytest

from audit_trail import (
    AuditTrail,
    HmacSha256Hasher,
    InMemoryStore,
    IntegrityError,
)


def test_verify_passes_for_untouched_chain():
    trail = AuditTrail()
    for i in range(5):
        trail.record("event", metadata={"i": i})
    result = trail.verify()
    assert result.valid is True
    assert result.checked == 5
    assert bool(result) is True


def test_verify_detects_modified_record():
    store = InMemoryStore()
    trail = AuditTrail(store)
    trail.record("a")
    trail.record("b")

    # Tamper: rewrite event 0's action but keep its (now stale) hash.
    store._events[0] = dataclasses.replace(store._events[0], action="hacked")

    result = trail.verify()
    assert result.valid is False
    assert result.error is not None
    assert result.error.sequence == 0
    assert result.error.reason == "content"


def test_verify_detects_broken_link():
    store = InMemoryStore()
    trail = AuditTrail(store)
    trail.record("a")
    trail.record("b")

    store._events[1] = dataclasses.replace(store._events[1], prev_hash="f" * 64)

    result = trail.verify()
    assert result.valid is False
    assert result.error is not None
    assert result.error.reason == "link"


def test_verify_detects_dropped_record():
    store = InMemoryStore()
    trail = AuditTrail(store)
    trail.record("a")
    trail.record("b")
    trail.record("c")

    del store._events[1]  # drop the middle record -> sequence gap

    result = trail.verify()
    assert result.valid is False
    assert result.error is not None
    assert result.error.reason == "sequence"


def test_verify_can_raise():
    store = InMemoryStore()
    trail = AuditTrail(store)
    trail.record("a")
    store._events[0] = dataclasses.replace(store._events[0], actor="mallory")

    with pytest.raises(IntegrityError):
        trail.verify(raise_on_error=True)


def test_hmac_chain_cannot_be_reverified_with_wrong_key():
    store = InMemoryStore()
    sealed = AuditTrail(store, hasher=HmacSha256Hasher("correct-key"))
    sealed.record("a")
    sealed.record("b")
    assert sealed.verify().valid is True

    attacker_view = AuditTrail(store, hasher=HmacSha256Hasher("wrong-key"))
    assert attacker_view.verify().valid is False
