"""Ambient actor and metadata, propagated with :mod:`contextvars`.

The whole point of an *automatic* audit trail is that application code should
not have to thread "who is doing this and in what request" through every
function call. Instead the caller establishes an :func:`audit_context` once (for
example in web middleware), and every event recorded inside that block inherits
the actor and metadata automatically.

``contextvars`` makes this safe under both threads and asyncio: each task sees
its own values, and nested contexts stack and unwind cleanly.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from types import MappingProxyType
from typing import Any

# An immutable empty mapping, safe to share as the context default.
_EMPTY_METADATA: Mapping[str, Any] = MappingProxyType({})

_actor: ContextVar[str | None] = ContextVar("audit_actor", default=None)
_metadata: ContextVar[Mapping[str, Any]] = ContextVar(
    "audit_metadata", default=_EMPTY_METADATA
)


def current_actor() -> str | None:
    """Return the actor for the current context, if any."""

    return _actor.get()


def current_metadata() -> dict[str, Any]:
    """Return a copy of the metadata accumulated in the current context."""

    return dict(_metadata.get())


@contextmanager
def audit_context(actor: str | None = None, **metadata: Any) -> Iterator[None]:
    """Bind an ``actor`` and ambient ``metadata`` for the enclosed block.

    Nested contexts merge: an inner context adds to (and may override) the outer
    context's metadata, and restores the previous state on exit. Passing
    ``actor=None`` inherits the actor from the surrounding context.

    >>> with audit_context("alice", request_id="r-1"):
    ...     with audit_context(tenant="acme"):
    ...         current_actor(), sorted(current_metadata())
    ('alice', ['request_id', 'tenant'])
    """

    merged = dict(_metadata.get())
    merged.update(metadata)

    actor_token = _actor.set(actor if actor is not None else _actor.get())
    metadata_token = _metadata.set(merged)
    try:
        yield
    finally:
        _metadata.reset(metadata_token)
        _actor.reset(actor_token)
