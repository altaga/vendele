"""GET /charges/{chargeId} — consulta el estado de un cobro CoDi del comercio autenticado."""

from __future__ import annotations

import os

from shared.auth import AuthError, authenticate
from shared.ddb import resource as ddb_resource
from shared.reconcile import reconcile_charge
from shared.response import bad_request, internal_error, not_found, ok, unauthorized
from shared.shopify import sync_order

dynamodb = ddb_resource()
charges_table = dynamodb.Table(os.environ["CHARGES_TABLE"])


def handler(event: dict, context) -> dict:
    try:
        tenant_id = authenticate(event)
    except AuthError:
        return unauthorized("Llave de comercio inválida o ausente")

    charge_id = (event.get("pathParameters") or {}).get("chargeId", "")
    if not charge_id:
        return bad_request("Falta el parámetro chargeId")

    try:
        resp = charges_table.get_item(Key={"chargeId": charge_id})
    except Exception as exc:
        print(f"[ERROR] DynamoDB get_item: {exc}")
        return internal_error("No se pudo leer el cobro")

    item = resp.get("Item")
    # Dueño por cobro (BOLA): otro comercio recibe 404, igual que un cobro inexistente.
    if not item or item.get("tenantId") != tenant_id:
        return not_found("Cobro no encontrado")

    # Solo tras confirmar la propiedad: si sigue pendiente, se pregunta a Pey.
    item = reconcile_charge(charges_table, item)
    # Pagado pero el pedido aún no: se (re)intenta marcarlo en Shopify.
    item = sync_order(charges_table, item)

    qr = item.get("qrString") or item.get("qrData") or ""
    return ok(
        {
            "chargeId": item["chargeId"],
            "status": item.get("status", "unknown"),
            "amount": float(item["amount"]) if item.get("amount") is not None else None,
            "currency": "MXN",
            "orderId": item.get("orderId", ""),
            "shop": item.get("shop", ""),
            "numRef": item.get("numRef", ""),
            "method": item.get("method", "qr"),
            "peyQrId": item.get("peyQrId", ""),
            "qrString": qr,
            "qrData": qr,
            "transactionId": item.get("transactionId", ""),
            "shopifyStatus": item.get("shopifyStatus", ""),
            "shopifyOrderName": item.get("shopifyOrderName", ""),
            "createdAt": item.get("createdAt", ""),
            "updatedAt": item.get("updatedAt", ""),
        }
    )
