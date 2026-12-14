"""Conciliación de Shopify. DynamoDB y Pey se sustituyen solo dentro de estas pruebas."""

from __future__ import annotations

import os
import sys
import unittest
from decimal import Decimal
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lambdas"))
os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-1")

from shared import reconcile  # noqa: E402

PENDING = {"chargeId": "ch_1", "status": "pending", "peyQrId": "35abc", "amount": Decimal("0.01")}


class Table:
    class meta:
        class client:
            class exceptions:
                class ConditionalCheckFailedException(Exception):
                    pass

    def __init__(self, throttled=False):
        self.throttled, self.updates = throttled, []

    def update_item(self, **kwargs):
        if self.throttled:
            raise self.meta.client.exceptions.ConditionalCheckFailedException()
        self.updates.append(kwargs)

    def get_item(self, **_):
        return {"Item": {**PENDING, "status": "paid"}}


class ReconcileTests(unittest.TestCase):
    def _run(self, table, transactions=(), error=None):
        with mock.patch.object(reconcile, "list_qr_transactions", return_value=list(transactions), side_effect=error) as q:
            return reconcile.reconcile_charge(table, dict(PENDING)), q

    def test_marks_paid(self):
        table = Table()
        result, _ = self._run(table, [{"id": "t1", "status": "PAID", "amount": 0.01}])
        self.assertEqual(result["status"], "paid")
        self.assertEqual(table.updates[-1]["ExpressionAttributeValues"][":tx"], "t1")

    def test_wrong_amount_stays_pending(self):
        table = Table()
        result, _ = self._run(table, [{"id": "t1", "status": "PAID", "amount": 0.02}])
        self.assertEqual(result["status"], "pending")
        self.assertEqual(len(table.updates), 1)  # solo el turno de consulta

    def test_throttled_does_not_query(self):
        result, query = self._run(Table(throttled=True))
        query.assert_not_called()
        self.assertEqual(result["status"], "pending")

    def test_pey_failure_stays_pending(self):
        result, _ = self._run(Table(), error=reconcile.PeyUpstreamError("x"))
        self.assertEqual(result["status"], "pending")


if __name__ == "__main__":
    unittest.main()
