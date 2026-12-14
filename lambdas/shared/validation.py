"""Validación de entrada en el borde de la API (Validate tras Authenticate/Authorize).

Reglas sin excepciones: montos en MXN con máximo 2 decimales, identificadores acotados,
dominio de tienda Shopify estricto. Cualquier valor fuera de regla se rechaza con 400.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Any

MAX_AMOUNT_MXN = Decimal("100000")
DEFAULT_CONCEPT = "Pago CoDi · Shopify"
MAX_CONCEPT_LENGTH = 40

_ORDER_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
_SHOP_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,60}\.myshopify\.com$")
_PHONE_RE = re.compile(r"^[0-9]{10}$")
METHODS = ("qr", "push")
_IDEMPOTENCY_RE = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")


class ValidationError(ValueError):
    """Entrada inválida. El mensaje es seguro para devolver al cliente."""


def parse_amount(raw: Any) -> Decimal:
    """Monto en pesos MXN: numérico, > 0, ≤ 100000, máximo 2 decimales."""
    if isinstance(raw, bool) or not isinstance(raw, (int, float, str, Decimal)):
        raise ValidationError("'amount' debe ser numérico (pesos MXN)")
    try:
        value = Decimal(str(raw))
    except InvalidOperation as exc:
        raise ValidationError("'amount' debe ser numérico (pesos MXN)") from exc
    if not value.is_finite() or value <= 0:
        raise ValidationError("'amount' debe ser mayor a 0")
    if value > MAX_AMOUNT_MXN:
        raise ValidationError("'amount' excede el máximo permitido de 100000 MXN")
    if value.as_tuple().exponent < -2:
        raise ValidationError("'amount' admite como máximo 2 decimales")
    return value.quantize(Decimal("0.01"))


def validate_order_id(raw: Any, *, required: bool) -> str:
    text = "" if raw is None else str(raw).strip()
    if not text:
        if required:
            raise ValidationError("'orderId' es obligatorio")
        return ""
    if not _ORDER_ID_RE.match(text):
        raise ValidationError("'orderId' inválido: 1-64 caracteres (letras, números, . _ -)")
    return text


def validate_shop(raw: Any) -> str:
    text = "" if raw is None else str(raw).strip().lower()
    if text and not _SHOP_RE.match(text):
        raise ValidationError("'shop' debe ser un dominio <tienda>.myshopify.com")
    return text


def clean_concept(raw: Any, default: str = DEFAULT_CONCEPT) -> str:
    text = str(raw or "").strip()[:MAX_CONCEPT_LENGTH]
    return text or default


def validate_idempotency_key(raw: Any) -> str:
    text = "" if raw is None else str(raw).strip()
    if not text:
        return ""
    if not _IDEMPOTENCY_RE.match(text):
        raise ValidationError(
            "'Idempotency-Key' inválido: 1-128 caracteres (letras, números, . _ : -)"
        )
    return text


def validate_method(raw: Any) -> str:
    """Forma de pago: ``qr`` (por defecto) o ``push`` (notificación en la app del banco)."""
    text = "qr" if raw is None or raw == "" else str(raw).strip().lower()
    if text not in METHODS:
        raise ValidationError("'method' debe ser 'qr' o 'push'")
    return text


def validate_phone(raw: Any) -> str:
    """Celular de 10 dígitos para el push. Solo se reenvía a Pey; nunca se guarda."""
    text = "" if raw is None or isinstance(raw, bool) else str(raw).strip()
    if not _PHONE_RE.match(text):
        raise ValidationError("'phoneNumber' debe tener 10 dígitos")
    return text


def amounts_match(paid: Decimal, expected: Decimal) -> bool:
    """El pago debe ser exactamente el monto del cobro, al centavo."""
    return paid == expected
