"""Refleja en Shopify un cobro CoDi ya pagado: marca el pedido como pagado.

Solo actúa sobre la tienda configurada en el secreto del comercio y solo si el pedido
debe exactamente el importe cobrado, en MXN. Fail-closed: sin configuración, con montos
distintos o ante cualquier error, el pedido se queda como está y se reintenta en la
siguiente consulta del cobro.
"""

from __future__ import annotations

import json
import os
import re
import time
from decimal import Decimal, InvalidOperation
from typing import Any

from shared.config import SecretNotConfigured, _resolve

API_VERSION = "2026-10"
TIMEOUT_SECONDS = 4
MIN_INTERVAL_SECONDS = 15
# Estados que ya no se reintentan.
FINAL = {"paid", "amount_mismatch"}

_SHOP_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,60}\.myshopify\.com$")
_ORDER_RE = re.compile(r"^\d{1,20}$")
_token: dict[str, Any] = {}

ORDER_QUERY = """query($id: ID!) { order(id: $id) {
  name displayFinancialStatus canMarkAsPaid note
  totalOutstandingSet { shopMoney { amount currencyCode } }
} }"""
MARK_PAID = """mutation($input: OrderMarkAsPaidInput!) { orderMarkAsPaid(input: $input) {
  order { displayFinancialStatus } userErrors { message }
} }"""
ADD_NOTE = """mutation($input: OrderInput!) { orderUpdate(input: $input) {
  order { id } userErrors { message }
} }"""


class ShopifyError(RuntimeError):
    """Shopify no respondió como se esperaba (sin detalles sensibles)."""


def settings() -> dict[str, str]:
    raw = _resolve("SHOPIFY_ADMIN_JSON", "SHOPIFY_SECRET_ID")
    try:
        data = json.loads(raw)
        cfg = {k: str(data[k]).strip() for k in ("shop", "clientId", "clientSecret")}
    except (ValueError, TypeError, KeyError) as exc:
        raise SecretNotConfigured("La tienda Shopify no está configurada") from exc
    if not _SHOP_RE.match(cfg["shop"]) or not cfg["clientId"] or not cfg["clientSecret"]:
        raise SecretNotConfigured("La tienda Shopify no está configurada")
    return cfg


def _post(url: str, **kwargs) -> dict[str, Any]:
    import requests

    try:
        resp = requests.post(url, timeout=TIMEOUT_SECONDS, allow_redirects=False, **kwargs)
    except requests.RequestException as exc:
        raise ShopifyError(f"sin conexión: {type(exc).__name__}") from exc
    if resp.status_code != 200:
        raise ShopifyError(f"HTTP {resp.status_code}")
    try:
        return resp.json()
    except ValueError as exc:
        raise ShopifyError("respuesta no válida") from exc


def _access_token(cfg: dict[str, str]) -> str:
    """Client credentials grant; el token dura 24 h y se reutiliza en la Lambda caliente."""
    cache_key = f"{cfg['shop']}:{cfg['clientId']}"
    if _token.get("key") == cache_key and _token.get("until", 0) > time.time():
        return _token["value"]
    data = _post(
        f"https://{cfg['shop']}/admin/oauth/access_token",
        data={"grant_type": "client_credentials", "client_id": cfg["clientId"], "client_secret": cfg["clientSecret"]},
        headers={"Accept": "application/json"},
    )
    value = str(data.get("access_token") or "")
    if not value:
        raise ShopifyError("sin token de acceso")
    _token.update(key=cache_key, value=value, until=time.time() + int(data.get("expires_in") or 0) - 300)
    return value


def graphql(cfg: dict[str, str], query: str, variables: dict[str, Any]) -> dict[str, Any]:
    data = _post(
        f"https://{cfg['shop']}/admin/api/{API_VERSION}/graphql.json",
        json={"query": query, "variables": variables},
        headers={"X-Shopify-Access-Token": _access_token(cfg), "Accept": "application/json"},
    )
    if data.get("errors") or not isinstance(data.get("data"), dict):
        raise ShopifyError("consulta rechazada")
    return data["data"]


def mark_order_paid(cfg: dict[str, str], order_id: str, amount: Decimal, transaction_id: str) -> tuple[str, str]:
    """Devuelve ``(estado, nombre del pedido)``. Estados: paid, amount_mismatch, not_payable."""
    gid = f"gid://shopify/Order/{order_id}"
    order = graphql(cfg, ORDER_QUERY, {"id": gid}).get("order")
    if not order:
        return "not_payable", ""
    name = str(order.get("name") or "")
    if order.get("displayFinancialStatus") == "PAID":
        return "paid", name
    money = ((order.get("totalOutstandingSet") or {}).get("shopMoney")) or {}
    try:
        due = Decimal(str(money.get("amount")))
    except InvalidOperation:
        return "not_payable", name
    if money.get("currencyCode") != "MXN" or due != amount:
        return "amount_mismatch", name
    if not order.get("canMarkAsPaid"):
        return "not_payable", name
    result = graphql(cfg, MARK_PAID, {"input": {"id": gid}}).get("orderMarkAsPaid") or {}
    if result.get("userErrors") or not result.get("order"):
        raise ShopifyError("Shopify no aceptó marcar el pedido como pagado")
    note = f"Pagado con CoDi. Transacción de Pey: {transaction_id}"
    previous = str(order.get("note") or "").strip()
    try:  # la nota es informativa: si falla, el pedido ya quedó pagado
        graphql(cfg, ADD_NOTE, {"input": {"id": gid, "note": f"{previous}\n{note}".strip()}})
    except ShopifyError as exc:
        print(f"[WARN] No se pudo anotar el pedido: {exc}")
    return "paid", name


def sync_order(table, item: dict[str, Any]) -> dict[str, Any]:
    """Si el cobro está pagado y pertenece a la tienda configurada, marca el pedido."""
    order_id = str(item.get("orderId") or "")
    if item.get("status") != "paid" or item.get("shopifyStatus") in FINAL or not _ORDER_RE.match(order_id):
        return item
    if not os.environ.get("SHOPIFY_SECRET_ID") and not os.environ.get("SHOPIFY_ADMIN_JSON"):
        return item
    key = {"chargeId": item["chargeId"]}
    try:
        cfg = settings()
        if str(item.get("shop") or "") != cfg["shop"]:
            return item
        now = int(time.time())
        try:  # un solo intento a la vez por cobro
            table.update_item(
                Key=key,
                UpdateExpression="SET shopifyAttemptAt = :now",
                ConditionExpression="attribute_not_exists(shopifyAttemptAt) OR shopifyAttemptAt <= :limit",
                ExpressionAttributeValues={":now": now, ":limit": now - MIN_INTERVAL_SECONDS},
            )
        except table.meta.client.exceptions.ConditionalCheckFailedException:
            return item
        status, name = mark_order_paid(
            cfg, order_id, Decimal(str(item["amount"])), str(item.get("transactionId") or "")
        )
        table.update_item(
            Key=key,
            UpdateExpression="SET shopifyStatus = :s, shopifyOrderName = :n",
            ExpressionAttributeValues={":s": status, ":n": name},
        )
        print(f"[INFO] Pedido de Shopify del cobro {item['chargeId']}: {status}")
        return {**item, "shopifyStatus": status, "shopifyOrderName": name}
    except SecretNotConfigured:
        return item
    except ShopifyError as exc:
        print(f"[WARN] Shopify no disponible: {exc}")
    except Exception as exc:  # noqa: BLE001 - el cobro ya está pagado; no debe fallar por esto
        print(f"[ERROR] Sincronización con Shopify: {type(exc).__name__}")
    return item
