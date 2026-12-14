"""Marcado de pedidos en Shopify tras un cobro pagado. Shopify se sustituye solo en la prueba."""

from __future__ import annotations

import json
import os
import sys
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lambdas"))

from shared import shopify  # noqa: E402

SHOP = "tienda-prueba.myshopify.com"
ENV = {"SHOPIFY_ADMIN_JSON": json.dumps({"shop": SHOP, "clientId": "id", "clientSecret": "secreto"}), "SHOPIFY_SECRET_ID": ""}


def _item(**extra):
    base = {"chargeId": "ch_1", "status": "paid", "orderId": "123", "shop": SHOP, "amount": Decimal("0.01"), "transactionId": "TX1"}
    return {**base, **extra}


def _order(amount="0.01", currency="MXN", status="PENDING"):
    return {"order": {"name": "#1002", "displayFinancialStatus": status, "canMarkAsPaid": True, "note": None,
                      "totalOutstandingSet": {"shopMoney": {"amount": amount, "currencyCode": currency}}}}


def _fake(order):
    calls = []

    def graphql(_cfg, query, variables):
        calls.append(query)
        if query == shopify.ORDER_QUERY:
            return order
        if query == shopify.MARK_PAID:
            return {"orderMarkAsPaid": {"order": {"displayFinancialStatus": "PAID"}, "userErrors": []}}
        return {"orderUpdate": {"order": {"id": "x"}, "userErrors": []}}

    return graphql, calls


@patch.dict(os.environ, ENV)
class OrderSyncTests(unittest.TestCase):
    def _run(self, item, order=None):
        graphql, calls = _fake(order or _order())
        table = MagicMock()
        table.meta.client.exceptions.ConditionalCheckFailedException = type("Conditional", (Exception,), {})
        with patch.object(shopify, "graphql", graphql):
            return shopify.sync_order(table, item), calls

    def test_exact_amount_marks_order_paid(self) -> None:
        result, calls = self._run(_item())
        self.assertEqual(result["shopifyStatus"], "paid")
        self.assertIn(shopify.MARK_PAID, calls)

    def test_different_amount_never_marks(self) -> None:
        result, calls = self._run(_item(), _order(amount="100.00"))
        self.assertEqual(result["shopifyStatus"], "amount_mismatch")
        self.assertNotIn(shopify.MARK_PAID, calls)

    def test_other_currency_never_marks(self) -> None:
        _, calls = self._run(_item(), _order(currency="USD"))
        self.assertNotIn(shopify.MARK_PAID, calls)

    def test_pending_charge_or_foreign_shop_does_not_call_shopify(self) -> None:
        for item in (_item(status="pending"), _item(shop="otra.myshopify.com"), _item(orderId="abc"), _item(shopifyStatus="paid")):
            with self.subTest(item=item):
                _, calls = self._run(item)
                self.assertEqual(calls, [])

    def test_shopify_failure_leaves_charge_paid_and_unsynced(self) -> None:
        table = MagicMock()
        table.meta.client.exceptions.ConditionalCheckFailedException = type("Conditional", (Exception,), {})
        with patch.object(shopify, "graphql", side_effect=shopify.ShopifyError("HTTP 500")):
            result = shopify.sync_order(table, _item())
        self.assertEqual(result["status"], "paid")
        self.assertNotIn("shopifyStatus", result)

    def test_unconfigured_secret_is_a_no_op(self) -> None:
        with patch.dict(os.environ, {"SHOPIFY_ADMIN_JSON": "valor-aleatorio"}):
            _, calls = self._run(_item())
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
