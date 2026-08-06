"""End-to-end demonstration of the audit_trail library.

Run with::

    PYTHONPATH=src python examples/demo.py

It records a few events, verifies the chain, then simulates tampering to show
that verification catches it.
"""

from __future__ import annotations

import dataclasses

from audit_trail import (
    AuditTrail,
    InMemoryStore,
    audit_context,
    audited,
    set_default_trail,
)


@audited("user.promote", resource_type="user", resource_id=lambda a: a["user_id"])
def promote(user_id: str, tier: str) -> str:
    return f"{user_id} is now {tier}"


def main() -> None:
    store = InMemoryStore()
    trail = AuditTrail(store)
    set_default_trail(trail)

    with audit_context("alice@example.com", request_id="req-42"):
        trail.record(
            "account.update",
            resource_type="account",
            resource_id="acct-1",
            before={"plan": "free"},
            after={"plan": "pro"},
        )
        promote("u1", "gold")

    print("Recorded events:")
    for event in trail.events():
        print(f"  #{event.sequence} {event.actor} {event.action} -> {event.status}")

    result = trail.verify()
    print(f"\nverify() -> valid={result.valid}, checked={result.checked}")

    # Simulate an attacker rewriting history.
    store._events[0] = dataclasses.replace(store._events[0], after={"plan": "enterprise"})
    tampered = trail.verify()
    print(
        "\nAfter tampering with event #0:"
        f"\nverify() -> valid={tampered.valid}"
        f", failed at sequence={tampered.error.sequence if tampered.error else None}"
        f", reason={tampered.error.reason if tampered.error else None}"
    )


if __name__ == "__main__":
    main()
