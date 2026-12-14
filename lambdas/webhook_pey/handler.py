"""POST /webhooks/pey — eventos ``codi.qr.payment_received`` y ``codi.pn.payment_received`` (Standard Webhooks).

Garantías:
- Firma verificada siempre (fail-closed).
- Idempotencia: el transactionId se reclama antes de procesar y se libera si la
  escritura falla, para que Pey reintente sin perder el pago.
- Solo transiciona cobros en ``pending`` hacia ``paid`` (escritura condicional).
- El monto pagado debe coincidir con el monto del cobro.
"""

from __future__ import annotations

import json
import os
import time
from decimal import Decimal, InvalidOperation

from boto3.dynamodb.conditions import Key
from shared.config import SecretNotConfigured, pey_webhook_secret
from shared.ddb import resource as ddb_resource
from shared.pey import verify_webhook_signature
from shared.response import bad_request, internal_error, ok, service_unavailable, unauthorized
from shared.shopify import sync_order
from shared.validation import amounts_match

dynamodb = ddb_resource()
charges_table = dynamodb.Table(os.environ["CHARGES_TABLE"])
processed_table = dynamodb.Table(os.environ["PROCESSED_WEBHOOKS_TABLE"])
IDEMPOTENCY_TTL_SECONDS = 7 * 24 * 60 * 60
HANDLED_EVENTS = ("codi.qr.payment_received", "codi.pn.payment_received")


def _verify(raw_body: str, headers: dict) -> bool:
    """Lanza SecretNotConfigured si falta el secreto (el handler responde 503)."""
    headers_lc = {k.lower(): v for k, v in (headers or {}).items()}
    sig_headers = {
        "webhook-id": headers_lc.get("webhook-id", ""),
        "webhook-signature": headers_lc.get("webhook-signature", ""),
        "webhook-timestamp": headers_lc.get("webhook-timestamp", ""),
    }
    return verify_webhook_signature(raw_body.encode("utf-8"), sig_headers, pey_webhook_secret())


def _claim(transaction_id: str) -> bool:
    """True si esta invocación reclama el evento; False si ya fue procesado."""
    now_epoch = int(time.time())
    try:
        processed_table.put_item(
            Item={
                "transactionId": transaction_id,
                "processedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "ttl": now_epoch + IDEMPOTENCY_TTL_SECONDS,
            },
            ConditionExpression="attribute_not_exists(transactionId)",
        )
    except dynamodb.meta.client.exceptions.ConditionalCheckFailedException:
        return False
    return True


def _release(transaction_id: str) -> None:
    try:
        processed_table.delete_item(Key={"transactionId": transaction_id})
    except Exception as exc:  # noqa: BLE001 - se registra; el TTL libera el claim igualmente
        print(f"[ERROR] No se pudo liberar el claim {type(exc).__name__}")


def _find_charge(pey_qr_id: str, num_ref: str) -> dict | None:
    if pey_qr_id:
        items = charges_table.query(
            IndexName="peyQrId-index",
            KeyConditionExpression=Key("peyQrId").eq(pey_qr_id),
            Limit=1,
        ).get("Items", [])
        if items:
            return items[0]
    if num_ref:
        items = charges_table.query(
            IndexName="numRef-index",
            KeyConditionExpression=Key("numRef").eq(num_ref),
            Limit=1,
        ).get("Items", [])
        if items:
            return items[0]
    return None


def _find_push_charge(body: dict) -> dict | None:
    """El aviso del push no trae el id del QR: se liga por el ``chargeId`` que se mandó como
    metadata (Pey la devuelve firmada). Solo cuenta si el cobro es de tipo push."""
    metadata = body.get("metadata") if isinstance(body.get("metadata"), dict) else {}
    external = metadata.get("externalMetadata") if isinstance(metadata.get("externalMetadata"), dict) else {}
    charge_id = str(external.get("chargeId") or "")
    if not charge_id or len(charge_id) > 64:
        return None
    item = charges_table.get_item(Key={"chargeId": charge_id}).get("Item")
    return item if item and item.get("method") == "push" else None


def _mark_paid(charge_id: str, transaction_id: str, now_iso: str) -> bool:
    """True si la transición pending -> paid ocurrió; False si el cobro ya no estaba pending."""
    try:
        charges_table.update_item(
            Key={"chargeId": charge_id},
            UpdateExpression="SET #s = :paid, transactionId = :txid, updatedAt = :now",
            ConditionExpression="#s = :pending",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={
                ":paid": "paid",
                ":pending": "pending",
                ":txid": transaction_id,
                ":now": now_iso,
            },
        )
    except dynamodb.meta.client.exceptions.ConditionalCheckFailedException:
        return False
    return True


def _paid_amount(payload_amount) -> Decimal | None:
    if isinstance(payload_amount, bool) or payload_amount is None:
        return None
    try:
        value = Decimal(str(payload_amount))
    except InvalidOperation:
        return None
    return value if value.is_finite() else None


def handler(event: dict, context) -> dict:
    raw_body = event.get("body", "") or ""
    try:
        signature_ok = _verify(raw_body, event.get("headers", {}))
    except SecretNotConfigured:
        return service_unavailable("Webhook no configurado en el servidor")
    if not signature_ok:
        return unauthorized("Firma de webhook inválida")

    try:
        body = json.loads(raw_body)
    except json.JSONDecodeError:
        return bad_request("Cuerpo JSON inválido")
    if not isinstance(body, dict):
        return bad_request("Cuerpo JSON inválido")

    event_type = body.get("type", "")
    if event_type not in HANDLED_EVENTS:
        return ok({"ignored": True, "reason": f"Tipo de evento no manejado: {body.get('type', '')}"})

    data = body.get("data") if isinstance(body.get("data"), dict) else {}
    transaction_id = str(body.get("transactionId") or data.get("transactionId") or data.get("id") or "")
    if not transaction_id or len(transaction_id) > 128:
        return bad_request("transactionId inválido")

    pey_qr_id = str(body.get("codiQrId") or body.get("peyQrId") or data.get("codiQrId") or data.get("qrId") or "")
    num_ref = str(body.get("numRef") or data.get("numRef") or "")
    paid = _paid_amount(body.get("amount", data.get("amount")))
    if paid is None or paid <= 0:
        return bad_request("amount inválido en el evento de pago")

    if not _claim(transaction_id):
        return ok({"duplicate": True, "transactionId": transaction_id})

    try:
        if event_type == "codi.pn.payment_received":
            charge = _find_push_charge(body)
        else:
            charge = _find_charge(pey_qr_id, num_ref)
            if charge and charge.get("method") == "push":
                charge = None  # un aviso de QR nunca paga un cobro por push
    except Exception as exc:  # noqa: BLE001
        print(f"[ERROR] Consulta DynamoDB: {type(exc).__name__}")
        _release(transaction_id)
        return internal_error("No se pudo localizar el cobro")

    if not charge:
        return ok({"ok": True, "unmatched": True, "transactionId": transaction_id})

    charge_id = charge["chargeId"]
    expected = Decimal(str(charge.get("amount", "0")))
    if not amounts_match(paid, expected):
        # Pago distinto al cobro: no se marca pagado; queda para revisión manual.
        print(f"[WARN] Monto no coincide para {charge_id}")
        return ok({"ok": True, "status": "amount_mismatch", "chargeId": charge_id, "transactionId": transaction_id})

    try:
        transitioned = _mark_paid(charge_id, transaction_id, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    except Exception as exc:  # noqa: BLE001
        print(f"[ERROR] Update DynamoDB: {type(exc).__name__}")
        _release(transaction_id)
        return internal_error("No se pudo actualizar el cobro")

    if not transitioned:
        return ok({"ok": True, "alreadyProcessed": True, "chargeId": charge_id})

    # El pago ya quedó registrado; si Shopify falla, la consulta de estado lo reintenta.
    sync_order(charges_table, {**charge, "status": "paid", "transactionId": transaction_id})

    return ok({"ok": True, "chargeId": charge_id, "status": "paid", "transactionId": transaction_id})
