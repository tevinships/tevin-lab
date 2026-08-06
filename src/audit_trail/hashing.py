"""Hashers used to seal audit events into a tamper-evident chain.

Two strategies are provided:

* :class:`Sha256Hasher` — a plain SHA-256 digest. Anyone can recompute it, so
  it detects *accidental* corruption and casual tampering.
* :class:`HmacSha256Hasher` — a keyed HMAC-SHA256 digest. Recomputing a valid
  digest requires the secret key, so an attacker who can rewrite the log still
  cannot forge a chain that verifies. This is the recommended choice for
  compliance-sensitive deployments.

Both expose the same tiny interface (:class:`Hasher`), so the trail is agnostic
to which one it uses.
"""

from __future__ import annotations

import hashlib
import hmac
from typing import Protocol, runtime_checkable


@runtime_checkable
class Hasher(Protocol):
    """A deterministic digest function over canonical event bytes."""

    #: Stable identifier recorded alongside events (e.g. ``"sha256"``).
    name: str

    def digest(self, data: bytes) -> str:
        """Return the hex digest of ``data``."""


class Sha256Hasher:
    """Unkeyed SHA-256 hasher."""

    name = "sha256"

    def digest(self, data: bytes) -> str:
        return hashlib.sha256(data).hexdigest()


class HmacSha256Hasher:
    """Keyed HMAC-SHA256 hasher.

    The key never leaves the process and is not stored in the trail. Verifying
    a chain therefore requires supplying the same key that sealed it.
    """

    name = "hmac-sha256"

    def __init__(self, key: bytes | str) -> None:
        if isinstance(key, str):
            key = key.encode("utf-8")
        if not key:
            raise ValueError("HMAC key must not be empty")
        self._key = key

    def digest(self, data: bytes) -> str:
        return hmac.new(self._key, data, hashlib.sha256).hexdigest()


#: Length of a hex-encoded SHA-256/HMAC-SHA256 digest.
HASH_HEX_LENGTH = 64

#: prev_hash of the very first event in a chain.
GENESIS_HASH = "0" * HASH_HEX_LENGTH
