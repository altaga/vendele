"""POST /charges — crea un cobro CoDi (Pey) ligado a una orden Shopify.

Estándar de pagos 2026:
- Orden estricto: Authenticate -> Validate -> Idempotency claim -> Pey -> Persist.
- Idempotente por cabecera ``Idempotency-Key`` o por ``orderId`` (por comercio):
  reintentar con el mismo monto devuelve el cobro original (200 + ``Idempotent-Replayed: true``);
  reutilizar la clave con otro monto responde 409 Conflict.
- Si Pey falla, se libera el claim para permitir reintento limpio.
"""

from __future__ import annotations

import json
import os
import secrets
import time
import uuid
from decimal import Decimal, InvalidOperation

from botocore.exceptions import ClientError

from shared.auth import AuthError, authenticate
from shared.ddb import resource as ddb_resource
from shared.pey import PeyNotConfigured, PeyUpstreamError, create_codi_push, create_codi_qr
from shared.response import (
    bad_gateway,
    bad_request,
    conflict,
    created,
    internal_error,
    ok,
    payload_too_large,
    service_unavailable,
    unauthorized,
)
from shared.validation import (
    ValidationError,
    amounts_match,
    clean_concept,
    parse_amount,
    validate_idempotency_key,
    validate_method,
    validate_order_id,
    validate_phone,
    validate_shop,
)

MAX_BODY_BYTES = 32_768
# Plazo de conservación: DynamoDB borra el cobro y su clave de idempotencia (atributo ttl).
RETENTION_SECONDS = 90 * 24 * 60 * 60

dynamodb = ddb_resource()
charges_table = dynamodb.Table(os.environ["CHARGES_TABLE"])


def _idempotency_table():
    name = (os.environ.get("IDEMPOTENCY_TABLE") or "").strip()
    return dynamodb.Table(name) if name else None


def _header(event: dict, name: str) -> str:
    headers = event.get("headers") or {}
    target = name.lower()
    for k, v in headers.items():
        if str(k).lower() == target and v is not None:
            return str(v)
    return ""


def _amount_from_body(body: dict) -> object:
    # Legado: amountCents (centavos). Preferido: amount (pesos MXN).
    if "amountCents" in body and "amount" not in body:
        raw = body.get("amountCents")
        if isinstance(raw, bool) or not isinstance(raw, (int, float, str)):
            raise ValidationError("'amountCents' debe ser numérico")
        try:
            return Decimal(str(raw)) / Decimal("100")
        except InvalidOperation as exc:
            raise ValidationError("'amountCents' debe ser numérico") from exc
    return body.get("amount")


def _parse_body(event: dict) -> dict:
    raw = event.get("body") or "{}"
    if isinstance(raw, str) and len(raw.encode("utf-8")) > MAX_BODY_BYTES:
        raise OverflowError("body too large")
    try:
        body = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValidationError("Cuerpo JSON inválido") from exc
    if not isinstance(body, dict):
        raise ValidationError("El cuerpo debe ser un objeto JSON")
    return body


def _public_charge(item: dict) -> dict:
    return {
        "chargeId": item["chargeId"],
        "status": item.get("status", "pending"),
        "amount": float(item["amount"]),
        "currency": "MXN",
        "numRef": item.get("numRef", ""),
        "method": item.get("method", "qr"),
        "peyQrId": item.get("peyQrId", ""),
        "qrString": item.get("qrString", ""),
    }


def _claim_idempotency(
    idem_table, pk: str, tenant_id: str, charge_id: str, amount: Decimal, now_iso: str
) -> bool:
    try:
        idem_table.put_item(
            Item={
                "idempotencyKey": pk,
                "tenantId": tenant_id,
                "chargeId": charge_id,
                "amount": Decimal(str(amount)),
                "status": "creating",
                "createdAt": now_iso,
                "ttl": int(time.time()) + RETENTION_SECONDS,
            },
            ConditionExpression="attribute_not_exists(idempotencyKey)",
        )
        return True
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
            return False
        raise


def _release_claim(idem_table, pk: str, charge_id: str) -> None:
    try:
        idem_table.delete_item(
            Key={"idempotencyKey": pk},
            ConditionExpression="chargeId = :c AND #s = :creating",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={":c": charge_id, ":creating": "creating"},
        )
    except Exception:
        pass


def _replay_existing(idem_table, pk: str, tenant_id: str, amount: Decimal, method: str) -> dict:
    existing = idem_table.get_item(Key={"idempotencyKey": pk}).get("Item")
    if not existing or existing.get("tenantId") != tenant_id:
        return conflict("El cobro está siendo procesado; reintenta", {"Retry-After": "2"})

    if existing.get("status") != "created":
        return conflict("El cobro está siendo procesado; reintenta", {"Retry-After": "2"})

    stored_amount = Decimal(str(existing.get("amount", "0")))
    if not amounts_match(stored_amount, amount):
        return conflict("Ya existe un cobro para esta clave/orden con otro monto")

    charge = charges_table.get_item(Key={"chargeId": existing["chargeId"]}).get("Item")
    if not charge or charge.get("tenantId") != tenant_id:
        return conflict("El cobro previo no está disponible; usa una nueva clave")
    if charge.get("method", "qr") != method:
        return conflict("Ya existe un cobro para esta clave/orden con otra forma de pago")

    return ok(_public_charge(charge), {"Idempotent-Replayed": "true"})


def handler(event: dict, context) -> dict:
    try:
        tenant_id = authenticate(event)
    except AuthError:
        return unauthorized("Llave de comercio inválida o ausente")

    try:
        body = _parse_body(event)
        amount = parse_amount(_amount_from_body(body))
        order_id = validate_order_id(body.get("orderId"), required=False)
        shop = validate_shop(body.get("shop"))
        method = validate_method(body.get("method"))
        # El celular solo se reenvía a Pey: no se guarda ni se registra.
        phone = validate_phone(body.get("phoneNumber")) if method == "push" else ""
        concept = clean_concept(body.get("concept"))
        explicit_idem = validate_idempotency_key(_header(event, "Idempotency-Key"))
    except OverflowError:
        return payload_too_large("El cuerpo excede el tamaño máximo permitido (32 KB)")
    except ValidationError as exc:
        return bad_request(str(exc))

    idem_key = explicit_idem or (f"order:{order_id}" if order_id else "")
    idem_table = _idempotency_table() if idem_key else None
    idem_pk = f"{tenant_id}#{idem_key}" if idem_table is not None else ""

    charge_id = f"ch_{uuid.uuid4().hex[:16]}"
    now_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    if idem_table is not None:
        try:
            claimed = _claim_idempotency(
                idem_table, idem_pk, tenant_id, charge_id, amount, now_iso
            )
        except Exception as exc:
            print(f"[ERROR] DynamoDB idempotency claim: {type(exc).__name__}")
            return internal_error("No se pudo verificar idempotencia del cobro")
        if not claimed:
            return _replay_existing(idem_table, idem_pk, tenant_id, amount, method)

    # Referencia numérica de 6 dígitos generada con CSPRNG (no adivinable).
    num_ref = f"{secrets.randbelow(900000) + 100000}"

    metadata = {
        "chargeId": charge_id,
        "orderId": order_id,
        "shop": shop,
        "product": "codi-gateway-shopify",
    }
    try:
        if method == "push":
            pey_resp = create_codi_push(
                amount=float(amount), concept=concept, num_ref=num_ref, phone_number=phone, metadata=metadata
            )
        else:
            pey_resp = create_codi_qr(amount=float(amount), concept=concept, num_ref=num_ref, metadata=metadata)
    except PeyNotConfigured as exc:
        if idem_table is not None:
            _release_claim(idem_table, idem_pk, charge_id)
        print(f"[ERROR] Pey no configurado: {exc}")
        return service_unavailable("Pagos CoDi no configurados en el servidor")
    except PeyUpstreamError as exc:
        if idem_table is not None:
            _release_claim(idem_table, idem_pk, charge_id)
        print(f"[ERROR] Falló crear el cobro en Pey ({method}): {exc}")
        return bad_gateway("No se pudo crear el cobro CoDi con Pey")

    item = {
        "chargeId": charge_id,
        "tenantId": tenant_id,
        "numRef": num_ref,
        "method": method,
        "amount": Decimal(str(amount)),
        "concept": concept,
        "orderId": order_id,
        "shop": shop,
        "status": "pending",
        "createdAt": now_iso,
        "updatedAt": now_iso,
        "ttl": int(time.time()) + RETENTION_SECONDS,
    }
    if method == "push":
        item["peyPushId"] = pey_resp["peyPushId"]
    else:
        item["peyQrId"] = pey_resp["peyQrId"]
        item["qrString"] = item["qrData"] = pey_resp["qrString"]
    try:
        charges_table.put_item(Item=item)
        if idem_table is not None:
            idem_table.update_item(
                Key={"idempotencyKey": idem_pk},
                UpdateExpression="SET #s = :created, updatedAt = :u",
                ConditionExpression="chargeId = :c",
                ExpressionAttributeNames={"#s": "status"},
                ExpressionAttributeValues={
                    ":created": "created",
                    ":u": now_iso,
                    ":c": charge_id,
                },
            )
    except Exception as exc:
        if idem_table is not None:
            _release_claim(idem_table, idem_pk, charge_id)
        print(f"[ERROR] DynamoDB put_item: {type(exc).__name__}")
        return internal_error("No se pudo guardar el cobro")

    return created(_public_charge(item))
