# tevin-lab — `audit_trail`

Compliance-ready, **automatic**, **tamper-evident** audit trails for Python.

`audit_trail` records *who* did *what*, *when*, and to *which* resource, and
seals every record into a hash chain that auditors can independently verify and
export. It is dependency-free (standard library only) and fully typed.

## Why "compliance-ready"?

Regulatory frameworks (SOC 2, HIPAA, GDPR, SOX, PCI-DSS) all require an audit
trail with the same core properties. This library provides them out of the box:

| Requirement | How `audit_trail` delivers it |
| --- | --- |
| **Append-only / immutable** | `AuditEvent` is frozen; `SQLiteStore` blocks `UPDATE`/`DELETE` with DB triggers |
| **Tamper-evident** | Every event is hash-chained to its predecessor; `verify()` detects any edit, insert, or drop |
| **Attributable** | Each event records an `actor`, resolved automatically from the ambient context |
| **Complete** | who / what / when / where / before / after / why are all captured |
| **Verifiable & exportable** | `verify()`, `export_json()`, `export_csv()` for auditors |
| **Strong integrity option** | Keyed `HmacSha256Hasher` so the chain can't be forged without the secret key |

## Install

```bash
pip install -e ".[dev]"   # from a clone of this repo
```

Requires Python 3.10+.

## Quick start

```python
from audit_trail import AuditTrail, SQLiteStore, audit_context, set_default_trail

trail = AuditTrail(SQLiteStore("audit.db"))
set_default_trail(trail)

# The actor and request metadata are set once, then inherited automatically.
with audit_context("alice@example.com", request_id="req-42"):
    trail.record(
        "account.update",
        resource_type="account",
        resource_id="acct-1",
        before={"plan": "free"},
        after={"plan": "pro"},
    )

assert trail.verify().valid          # nothing has been tampered with
print(trail.export_json())           # hand this to your auditor
```

## Automatic capture

Instead of calling `record()` by hand, decorate the operations you care about:

```python
from audit_trail import audited, audit_context

@audited("user.promote", resource_type="user", resource_id=lambda a: a["user_id"])
def promote(user_id: str, tier: str) -> None:
    ...

with audit_context("admin@example.com"):
    promote("u1", "gold")   # records a success event
                            # (or a failure event if it raises, then re-raises)
```

For a block of code with explicit before/after state, use the context manager:

```python
from audit_trail import audited_action

with audited_action("account.update", resource_id="acct-1", before={"plan": "free"}) as p:
    apply_upgrade()
    p["after"] = {"plan": "pro"}
```

## Tamper-evidence in one picture

Each event stores the hash of the previous event, so the log is a chain:

```
event0.hash ─┐
             ├─▶ event1.prev_hash, event1.hash ─┐
                                                ├─▶ event2.prev_hash, ...
```

Change any past field and that event's recomputed hash no longer matches, and
every later `prev_hash` link is broken. `verify()` walks the chain and reports
the exact `sequence` where integrity failed. With `HmacSha256Hasher`, recomputing
a valid hash requires the secret key, so even an attacker with write access to
the store cannot rewrite history undetectably.

## Development

```bash
ruff check          # lint
mypy                # strict type check
pytest              # tests
python examples/demo.py   # end-to-end demo incl. tamper detection
```
