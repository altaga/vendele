"""Conciliación: respaldo del webhook consultando a Pey las transacciones del QR.

Un aviso perdido o rechazado dejaría un pago real en ``pending``. Fail-closed: ante
cualquier error el cobro se queda como está.
"""

from __future__ import annotations

import time
from decimal import Decimal, InvalidOperation
from typing import Any

from shared.pey import PeyNotConfigured, PeyUpstreamError, get_transaction, list_qr_transactions

MIN_INTERVAL_SECONDS = 15


def paid_transaction(transactions: list[dict[str, Any]], expected: Any) -> dict[str, Any] | None:
    """La transacción PAID más antigua cuyo monto es exactamente el cobrado."""
    target = Decimal(str(expected))
    for tx in reversed(transactions):  # Pey las entrega de la más nueva a la más antigua
        try:
            amount = Decimal(str(tx.get("amount")))
        except InvalidOperation:
            continue
        if tx.get("status") == "PAID" and tx.get("id") and amount == target:
            return tx
    return None


def paid_push(tx: dict[str, Any], expected: Any) -> dict[str, Any] | None:
    """La transacción del push, solo si está PAID, es de un push CoDi y el monto es exacto."""
    try:
        amount = Decimal(str(tx.get("amount")))
    except InvalidOperation:
        return None
    if tx.get("status") == "PAID" and tx.get("id") and tx.get("payableType") == "API_CODI_PN" and amount == Decimal(str(expected)):
        return tx
    return None


def _conditional(table, **kwargs) -> bool:
    try:
        table.update_item(**kwargs)
    except table.meta.client.exceptions.ConditionalCheckFailedException:
        return False
    return True


def reconcile_charge(table, item: dict[str, Any]) -> dict[str, Any]:
    """Devuelve el cobro, actualizado si Pey confirma que ya se pagó."""
    is_push = item.get("method") == "push"
    if item.get("status") != "pending" or not item.get("peyPushId" if is_push else "peyQrId"):
        return item
    key = {"chargeId": item["chargeId"]}
    now = int(time.time())
    try:
        # Como máximo una consulta a Pey por intervalo y cobro.
        if not _conditional(
            table,
            Key=key,
            UpdateExpression="SET reconciledAt = :now",
            ConditionExpression="#s = :pending AND (attribute_not_exists(reconciledAt) OR reconciledAt <= :limit)",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={":now": now, ":limit": now - MIN_INTERVAL_SECONDS, ":pending": "pending"},
        ):
            return item
        if is_push:
            tx = paid_push(get_transaction(str(item["peyPushId"])), item.get("amount"))
        else:
            tx = paid_transaction(list_qr_transactions(str(item["peyQrId"])), item.get("amount"))
        if not tx:
            return item
        now_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        if _conditional(
            table,
            Key=key,
            UpdateExpression="SET #s = :paid, transactionId = :tx, updatedAt = :u",
            ConditionExpression="#s = :pending",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={":paid": "paid", ":pending": "pending", ":tx": tx["id"], ":u": now_iso},
        ):
            print(f"[INFO] Cobro {item['chargeId']} conciliado con la transacción {tx['id']}")
        return table.get_item(Key=key).get("Item") or item
    except (PeyNotConfigured, PeyUpstreamError) as exc:
        print(f"[WARN] Conciliación no disponible: {exc}")
    except Exception as exc:  # noqa: BLE001 - la consulta de estado no debe caerse por esto
        print(f"[ERROR] Conciliación: {type(exc).__name__}")
    return item
