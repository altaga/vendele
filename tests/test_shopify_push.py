"""CoDi push (POST /codi/pn) en CoDi Gateway para Shopify.

Sin llamadas reales a Pey: `requests` se sustituye solo dentro de estas pruebas, para verificar lo que
se envía y cómo se interpreta la respuesta.
"""

from __future__ import annotations

import os
import sys
import unittest
from decimal import Decimal
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lambdas"))
os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-1")

from shared import pey, reconcile  # noqa: E402
from shared.validation import ValidationError, validate_method, validate_phone  # noqa: E402


class Resp:
    def __init__(self, status=200, data=None):
        self.status_code, self._data = status, data

    def json(self):
        if self._data is None:
            raise ValueError("sin JSON")
        return self._data


class ValidationTests(unittest.TestCase):
    def test_method_defaults_to_qr(self):
        self.assertEqual(validate_method(None), "qr")
        self.assertEqual(validate_method(""), "qr")
        self.assertEqual(validate_method("PUSH"), "push")

    def test_method_rejects_unknown(self):
        for bad in ("link", "card", 1, ["push"]):
            with self.subTest(bad=bad), self.assertRaises(ValidationError):
                validate_method(bad)

    def test_phone_needs_exactly_ten_digits(self):
        self.assertEqual(validate_phone("5512345678"), "5512345678")
        for bad in (None, "", True, "551234567", "55123456789", "55 1234 5678", "+525512345678", "55123abc78"):
            with self.subTest(bad=bad), self.assertRaises(ValidationError):
                validate_phone(bad)


class CreatePushTests(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.object(pey, "_api_key", return_value="clave-de-prueba")
        patcher.start()
        self.addCleanup(patcher.stop)

    def _create(self, response):
        with mock.patch("requests.post", return_value=response) as post:
            result = pey.create_codi_push(
                amount=0.01, concept="Pedido 1", num_ref="123456", phone_number="5512345678",
                metadata={"chargeId": "ch_1", "product": "codi-gateway-shopify"},
            )
        return result, post

    def test_posts_to_codi_pn_with_the_exact_fields(self):
        result, post = self._create(Resp(200, {"transactionId": "01M3QR5E7XHXMNZDEPFH3JAWS0", "codiId": "123"}))
        self.assertEqual(result, {"peyPushId": "01M3QR5E7XHXMNZDEPFH3JAWS0", "codiId": "123"})
        args, kwargs = post.call_args
        self.assertTrue(args[0].endswith("/codi/pn"))
        self.assertEqual(kwargs["json"]["phoneNumber"], "5512345678")
        self.assertEqual(kwargs["json"]["amount"], 0.01)
        self.assertEqual(kwargs["json"]["metadata"]["chargeId"], "ch_1")
        self.assertFalse(kwargs["allow_redirects"])
        self.assertGreaterEqual(kwargs["json"]["expiration"], 360)  # mínimo que acepta Pey

    def test_pey_error_is_upstream_error(self):
        for status in (400, 429, 500, 503):
            with self.subTest(status=status), self.assertRaises(pey.PeyUpstreamError):
                self._create(Resp(status, {}))

    def test_response_without_transaction_id_is_rejected(self):
        for data in ({}, {"codiId": "1"}, {"transactionId": "../x"}, None):
            with self.subTest(data=data), self.assertRaises(pey.PeyUpstreamError):
                self._create(Resp(200, data))

    def test_error_message_never_includes_the_phone(self):
        with self.assertRaises(pey.PeyUpstreamError) as ctx:
            self._create(Resp(400, {"error": "5512345678"}))
        self.assertNotIn("5512345678", str(ctx.exception))


class GetTransactionTests(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.object(pey, "_api_key", return_value="clave-de-prueba")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_returns_only_id_status_amount_and_type(self):
        data = {"id": "01ABC", "status": "PAID", "amount": 0.01, "payableType": "API_CODI_PN",
                "metadata": {"clabe": "000000000000000000"}}
        with mock.patch("requests.get", return_value=Resp(200, data)) as get:
            tx = pey.get_transaction("01ABC")
        self.assertTrue(get.call_args[0][0].endswith("/transaction/01ABC"))
        self.assertEqual(set(tx), {"id", "status", "amount", "payableType"})

    def test_rejects_unsafe_ids_without_calling_pey(self):
        with mock.patch("requests.get") as get:
            for bad in ("", "../x", "a/b", "x" * 65):
                with self.subTest(bad=bad), self.assertRaises(pey.PeyUpstreamError):
                    pey.get_transaction(bad)
            get.assert_not_called()


class ReconcilePushTests(unittest.TestCase):
    def test_paid_push_must_match_status_type_and_exact_amount(self):
        ok = {"id": "t", "status": "PAID", "amount": 0.01, "payableType": "API_CODI_PN"}
        self.assertIsNotNone(reconcile.paid_push(ok, Decimal("0.01")))
        for change in ({"status": "PENDING"}, {"amount": 0.02}, {"payableType": "API_CODI_QR"}, {"payableType": ""}, {"id": ""}):
            with self.subTest(change=change):
                self.assertIsNone(reconcile.paid_push({**ok, **change}, Decimal("0.01")))

    def _reconcile(self, charge, tx):
        class Table:
            class meta:
                class client:
                    class exceptions:
                        class ConditionalCheckFailedException(Exception):
                            pass

            def __init__(self):
                self.updates = []

            def update_item(self, **kwargs):
                self.updates.append(kwargs)

            def get_item(self, **_):
                return {"Item": {**charge, "status": "paid"}}

        table = Table()
        with mock.patch.object(reconcile, "get_transaction", return_value=tx) as get, \
                mock.patch.object(reconcile, "list_qr_transactions") as qr:
            result = reconcile.reconcile_charge(table, dict(charge))
        return result, table, get, qr

    def test_push_charge_is_reconciled_with_its_transaction_not_a_qr(self):
        charge = {"chargeId": "ch_1", "status": "pending", "method": "push", "peyPushId": "01ABC", "amount": Decimal("0.01")}
        tx = {"id": "01ABC", "status": "PAID", "amount": 0.01, "payableType": "API_CODI_PN"}
        result, table, get, qr = self._reconcile(charge, tx)
        get.assert_called_once_with("01ABC")
        qr.assert_not_called()
        self.assertEqual(result["status"], "paid")
        self.assertEqual(table.updates[-1]["ExpressionAttributeValues"][":tx"], "01ABC")

    def test_unpaid_push_stays_pending(self):
        charge = {"chargeId": "ch_1", "status": "pending", "method": "push", "peyPushId": "01ABC", "amount": Decimal("0.01")}
        result, _, _, _ = self._reconcile(charge, {"id": "01ABC", "status": "PENDING", "amount": 0.01, "payableType": "API_CODI_PN"})
        self.assertEqual(result["status"], "pending")

    def test_push_charge_without_push_id_is_left_alone(self):
        charge = {"chargeId": "ch_1", "status": "pending", "method": "push", "amount": Decimal("0.01")}
        result, _, get, _ = self._reconcile(charge, {})
        get.assert_not_called()
        self.assertEqual(result["status"], "pending")


if __name__ == "__main__":
    unittest.main()
