from audit_trail import audit_context, current_actor, current_metadata


def test_actor_and_metadata_scoped_to_block():
    assert current_actor() is None
    with audit_context("alice", request_id="r-1"):
        assert current_actor() == "alice"
        assert current_metadata() == {"request_id": "r-1"}
    assert current_actor() is None
    assert current_metadata() == {}


def test_nested_context_merges_and_restores():
    with audit_context("alice", request_id="r-1"):
        with audit_context(tenant="acme"):
            assert current_actor() == "alice"  # inherited
            assert current_metadata() == {"request_id": "r-1", "tenant": "acme"}
        # inner metadata unwound
        assert current_metadata() == {"request_id": "r-1"}


def test_inner_context_can_override_actor_and_metadata():
    with audit_context("alice", role="admin"):
        with audit_context("bob", role="viewer"):
            assert current_actor() == "bob"
            assert current_metadata() == {"role": "viewer"}
        assert current_actor() == "alice"
        assert current_metadata() == {"role": "admin"}
