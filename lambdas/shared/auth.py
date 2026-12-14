"""Autenticación por llave de comercio de Shopify (Authenticate antes de Validate).

Formato: ``cgshp_live_<43 caracteres base64url>`` (256 bits aleatorios).
Solo se guarda el SHA-256 en la tabla de llaves; la llave en claro se muestra una vez.
"""

from __future__ import annotations

import hashlib
import os
import re
from typing import Any

from shared.ddb import resource as ddb_resource

KEY_RE = re.compile(r"^cgshp_(live|test)_[A-Za-z0-9_-]{43}$")


class AuthError(Exception):
    """Llave ausente, mal formada, desconocida o revocada."""


def hash_key(raw_key: str) -> str:
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def _key_record(key_hash: str) -> dict | None:
    table = ddb_resource().Table(os.environ["API_KEYS_TABLE"])
    return table.get_item(Key={"keyHash": key_hash}).get("Item")


def authenticate(event: dict[str, Any]) -> str:
    """Devuelve el ``tenantId`` dueño de la llave o lanza AuthError."""
    headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
    header = str(headers.get("authorization", ""))
    if not header.startswith("Bearer "):
        raise AuthError("missing bearer token")
    raw_key = header[len("Bearer ") :].strip()
    if not KEY_RE.match(raw_key):
        raise AuthError("malformed key")
    record = _key_record(hash_key(raw_key))
    if not record or record.get("revoked"):
        raise AuthError("unknown or revoked key")
    return str(record["tenantId"])
