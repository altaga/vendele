"""Shared HTTP response helpers for API Gateway Lambda proxy integrations."""

from __future__ import annotations

import json
from typing import Any


def _resp(status: int, body: Any, extra_headers: dict | None = None) -> dict:
    # Sin CORS: el único cliente es el BFF del comercio (servidor a servidor).
    headers = {
        "Content-Type": "application/json",
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "no-referrer",
        "Strict-Transport-Security": "max-age=63072000; includeSubDomains",
    }
    if extra_headers:
        headers.update(extra_headers)
    return {
        "statusCode": status,
        "headers": headers,
        "body": json.dumps(body, default=str),
    }


def ok(body: Any, extra_headers: dict | None = None) -> dict:
    return _resp(200, body, extra_headers)


def created(body: Any) -> dict:
    return _resp(201, body)


def bad_request(message: str) -> dict:
    return _resp(400, {"error": message})


def unauthorized(message: str = "Unauthorized") -> dict:
    return _resp(401, {"error": message}, {"WWW-Authenticate": "Bearer"})


def forbidden(message: str = "Forbidden") -> dict:
    return _resp(403, {"error": message})


def not_found(message: str = "Not found") -> dict:
    return _resp(404, {"error": message})


def conflict(message: str, extra_headers: dict | None = None) -> dict:
    return _resp(409, {"error": message}, extra_headers)


def payload_too_large(message: str = "Cuerpo demasiado grande") -> dict:
    return _resp(413, {"error": message})


def internal_error(message: str = "Internal server error") -> dict:
    return _resp(500, {"error": message})


def bad_gateway(message: str) -> dict:
    return _resp(502, {"error": message})


def service_unavailable(message: str) -> dict:
    return _resp(503, {"error": message})
