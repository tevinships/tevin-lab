"""Ergonomic helpers that make auditing *automatic* rather than manual.

* :func:`audited` — a decorator that records one event per function call,
  capturing success or failure automatically.
* :func:`audited_action` — a context manager for auditing a block of code where
  you want to record explicit ``before``/``after`` state.

Both resolve the actor and ambient metadata from
:func:`~audit_trail.context.audit_context`, and both fall back to the
process-wide default trail when no ``trail=`` is passed.
"""

from __future__ import annotations

import functools
import inspect
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager
from typing import Any, TypeVar

from .trail import AuditTrail, get_default_trail

F = TypeVar("F", bound=Callable[..., Any])

# A resource id is either a literal string or a function of the call's bound
# arguments, e.g. ``resource_id=lambda a: a["user_id"]``.
ResourceIdSpec = str | Callable[[Mapping[str, Any]], str | None] | None
CaptureArgsSpec = Iterable[str] | Callable[[Mapping[str, Any]], Mapping[str, Any]] | None
CaptureResultSpec = bool | Callable[[Any], Any]


def _resolve_trail(trail: AuditTrail | None) -> AuditTrail:
    return trail if trail is not None else get_default_trail()


def _resolve_resource_id(spec: ResourceIdSpec, arguments: Mapping[str, Any]) -> str | None:
    if spec is None:
        return None
    if callable(spec):
        value = spec(arguments)
        return None if value is None else str(value)
    return spec


def _resolve_captured_args(spec: CaptureArgsSpec, arguments: Mapping[str, Any]) -> dict[str, Any]:
    if spec is None:
        return {}
    if callable(spec):
        return dict(spec(arguments))
    return {name: arguments[name] for name in spec if name in arguments}


def audited(
    action: str,
    *,
    resource_type: str | None = None,
    resource_id: ResourceIdSpec = None,
    capture_args: CaptureArgsSpec = None,
    capture_result: CaptureResultSpec = False,
    trail: AuditTrail | None = None,
) -> Callable[[F], F]:
    """Record an audit event every time the decorated function is called.

    A successful call records ``status="success"``; an exception records
    ``status="failure"`` (with the exception type in metadata) and is then
    re-raised unchanged, so auditing never swallows errors.

    ``resource_id`` may be a literal string or a callable receiving the call's
    bound arguments. ``capture_args`` selects which arguments to store in
    metadata (by name, or via a callable). ``capture_result`` stores the return
    value when ``True`` or a transformed value when given a callable — captured
    values must be JSON-serialisable.
    """

    def decorator(func: F) -> F:
        signature = inspect.signature(func)

        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            active = _resolve_trail(trail)
            bound = signature.bind_partial(*args, **kwargs)
            bound.apply_defaults()
            arguments = dict(bound.arguments)

            rid = _resolve_resource_id(resource_id, arguments)
            metadata = _resolve_captured_args(capture_args, arguments)

            try:
                result = func(*args, **kwargs)
            except Exception as exc:
                failure_meta = dict(metadata)
                failure_meta["error_type"] = type(exc).__name__
                active.record(
                    action,
                    resource_type=resource_type,
                    resource_id=rid,
                    status="failure",
                    reason=str(exc) or repr(exc),
                    metadata=failure_meta,
                )
                raise

            if capture_result:
                transform = capture_result if callable(capture_result) else (lambda value: value)
                metadata = {**metadata, "result": transform(result)}

            active.record(
                action,
                resource_type=resource_type,
                resource_id=rid,
                status="success",
                metadata=metadata or None,
            )
            return result

        return wrapper  # type: ignore[return-value]

    return decorator


@contextmanager
def audited_action(
    action: str,
    *,
    actor: str | None = None,
    resource_type: str | None = None,
    resource_id: str | None = None,
    before: dict[str, Any] | None = None,
    reason: str | None = None,
    trail: AuditTrail | None = None,
    **metadata: Any,
) -> Iterator[dict[str, Any]]:
    """Audit a block of code, capturing ``before``/``after`` state.

    Yields a mutable ``pending`` dict; set ``pending["after"]`` (and optionally
    ``pending["reason"]``) inside the block to describe the resulting state. On
    a clean exit a ``success`` event is recorded; if the block raises, a
    ``failure`` event is recorded and the exception re-raised.

    >>> from audit_trail import AuditTrail, set_default_trail
    >>> set_default_trail(AuditTrail())
    >>> with audited_action("update", resource_id="u1", before={"tier": "free"}) as p:
    ...     p["after"] = {"tier": "pro"}
    """

    active = _resolve_trail(trail)
    pending: dict[str, Any] = {"after": None, "reason": reason, "metadata": dict(metadata)}
    try:
        yield pending
    except Exception as exc:
        failure_meta = dict(pending["metadata"])
        failure_meta["error_type"] = type(exc).__name__
        active.record(
            action,
            actor=actor,
            resource_type=resource_type,
            resource_id=resource_id,
            before=before,
            after=pending["after"],
            status="failure",
            reason=pending["reason"] or (str(exc) or repr(exc)),
            metadata=failure_meta or None,
        )
        raise
    else:
        active.record(
            action,
            actor=actor,
            resource_type=resource_type,
            resource_id=resource_id,
            before=before,
            after=pending["after"],
            status="success",
            reason=pending["reason"],
            metadata=pending["metadata"] or None,
        )
