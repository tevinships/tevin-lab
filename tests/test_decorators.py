import pytest

from audit_trail import (
    AuditTrail,
    NoDefaultTrailError,
    audit_context,
    audited,
    audited_action,
    set_default_trail,
)


@pytest.fixture
def trail():
    t = AuditTrail()
    set_default_trail(t)
    yield t
    set_default_trail(None)


def test_audited_records_success(trail):
    @audited("user.promote", resource_type="user", resource_id=lambda a: a["user_id"])
    def promote(user_id, tier):
        return f"{user_id}->{tier}"

    with audit_context("alice"):
        assert promote("u1", "gold") == "u1->gold"

    event = trail.events()[0]
    assert event.action == "user.promote"
    assert event.actor == "alice"
    assert event.resource_id == "u1"
    assert event.status == "success"


def test_audited_records_failure_and_reraises(trail):
    @audited("payment.charge", resource_id="acct-1")
    def charge():
        raise ValueError("card declined")

    with pytest.raises(ValueError, match="card declined"):
        charge()

    event = trail.events()[0]
    assert event.status == "failure"
    assert event.reason == "card declined"
    assert event.metadata["error_type"] == "ValueError"


def test_audited_capture_args_and_result(trail):
    @audited("compute", capture_args=["x", "y"], capture_result=True)
    def add(x, y):
        return x + y

    add(2, 3)
    event = trail.events()[0]
    assert event.metadata == {"x": 2, "y": 3, "result": 5}


def test_audited_capture_result_with_transform(trail):
    @audited("fetch", capture_result=lambda rows: {"count": len(rows)})
    def fetch():
        return [1, 2, 3]

    fetch()
    assert trail.events()[0].metadata == {"result": {"count": 3}}


def test_audited_action_captures_before_after(trail):
    with audit_context("alice"):
        with audited_action(
            "account.update", resource_id="acct-1", before={"plan": "free"}
        ) as pending:
            pending["after"] = {"plan": "pro"}

    event = trail.events()[0]
    assert event.status == "success"
    assert event.changes() == {"plan": {"before": "free", "after": "pro"}}
    assert event.actor == "alice"


def test_audited_action_records_failure(trail):
    with pytest.raises(RuntimeError):
        with audited_action("migrate", resource_id="db-1", before={"v": 1}):
            raise RuntimeError("boom")

    event = trail.events()[0]
    assert event.status == "failure"
    assert event.metadata["error_type"] == "RuntimeError"


def test_decorator_requires_default_trail():
    set_default_trail(None)

    @audited("noop")
    def noop():
        return 1

    with pytest.raises(NoDefaultTrailError):
        noop()


def test_decorator_accepts_explicit_trail():
    explicit = AuditTrail()

    @audited("noop", trail=explicit)
    def noop():
        return 1

    noop()
    assert len(explicit) == 1
