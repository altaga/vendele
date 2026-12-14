"""Pruebas de endurecimiento del bounty Shopify.

Sin mocks: la validación se prueba directamente y la firma Standard Webhooks
se genera y verifica con la librería real `standardwebhooks`.

Ejecución (desde la raíz del repo):
    pip install -r lambdas/requirements.txt
    python -m unittest discover -s tests -p "test_*.py" -v
"""

from __future__ import annotations

import base64
import json
import os
import sys
import unittest
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]  # raíz del proyecto
sys.path.insert(0, str(PROJECT / "lambdas"))

from shared.validation import (  # noqa: E402
    ValidationError,
    amounts_match,
    clean_concept,
    parse_amount,
    validate_order_id,
    validate_shop,
)


class ParseAmountTests(unittest.TestCase):
    def test_accepts_valid_amounts(self) -> None:
        self.assertEqual(parse_amount(150), Decimal("150.00"))
        self.assertEqual(parse_amount("99.99"), Decimal("99.99"))
        self.assertEqual(parse_amount(0.5), Decimal("0.50"))

    def test_rejects_invalid_amounts(self) -> None:
        bad = [None, True, False, "", "abc", 0, -1, "0", "NaN", "Infinity", 100001, "1.005", [1], {}]
        for raw in bad:
            with self.subTest(raw=raw), self.assertRaises(ValidationError):
                parse_amount(raw)

    def test_accepts_exact_maximum(self) -> None:
        self.assertEqual(parse_amount(100000), Decimal("100000.00"))


class OrderIdTests(unittest.TestCase):
    def test_required_rejects_empty(self) -> None:
        with self.assertRaises(ValidationError):
            validate_order_id(None, required=True)
        with self.assertRaises(ValidationError):
            validate_order_id("   ", required=True)

    def test_optional_allows_empty(self) -> None:
        self.assertEqual(validate_order_id(None, required=False), "")

    def test_accepts_safe_ids(self) -> None:
        self.assertEqual(validate_order_id("12345", required=True), "12345")
        self.assertEqual(validate_order_id("ORD-2026.11_a", required=True), "ORD-2026.11_a")

    def test_rejects_unsafe_ids(self) -> None:
        for raw in ["a" * 65, "../etc", "id con espacio", "<script>", "id;drop"]:
            with self.subTest(raw=raw), self.assertRaises(ValidationError):
                validate_order_id(raw, required=True)


class ShopTests(unittest.TestCase):
    def test_accepts_myshopify_domain(self) -> None:
        self.assertEqual(validate_shop("Mi-Tienda.myshopify.com"), "mi-tienda.myshopify.com")

    def test_rejects_other_hosts(self) -> None:
        for raw in ["evil.com", "tienda.myshopify.com.evil.com", "http://x.myshopify.com", "-x.myshopify.com"]:
            with self.subTest(raw=raw), self.assertRaises(ValidationError):
                validate_shop(raw)

    def test_empty_is_allowed(self) -> None:
        self.assertEqual(validate_shop(None), "")


class ConceptTests(unittest.TestCase):
    def test_truncates_to_40(self) -> None:
        self.assertEqual(len(clean_concept("x" * 100)), 40)

    def test_default_when_empty(self) -> None:
        self.assertEqual(clean_concept("   ", default="Por defecto"), "Por defecto")


class AmountsMatchTests(unittest.TestCase):
    def test_amount_must_be_exact_to_the_cent(self) -> None:
        self.assertTrue(amounts_match(Decimal("150.00"), Decimal("150.00")))
        self.assertTrue(amounts_match(Decimal("150"), Decimal("150.00")))
        self.assertFalse(amounts_match(Decimal("150.01"), Decimal("150.00")))
        self.assertFalse(amounts_match(Decimal("149.99"), Decimal("150.00")))
        self.assertFalse(amounts_match(Decimal("150.001"), Decimal("150.00")))

    def test_mismatch_rejected(self) -> None:
        self.assertFalse(amounts_match(Decimal("1.00"), Decimal("150.00")))
        self.assertFalse(amounts_match(Decimal("150.02"), Decimal("150.00")))


class WebhookSignatureTests(unittest.TestCase):
    """Firma Standard Webhooks real (librería standardwebhooks)."""

    @classmethod
    def setUpClass(cls) -> None:
        try:
            from standardwebhooks import Webhook  # noqa: F401
        except ImportError as exc:  # pragma: no cover
            raise unittest.SkipTest("standardwebhooks no instalado") from exc
        from shared import pey  # noqa: F401  (módulo real de Shopify)

        cls.pey = pey
        cls.secret = "whsec_" + base64.b64encode(b"clave-de-prueba-shopify-0123456789").decode()

    def _sign(self, body: str, secret: str | None = None) -> dict[str, str]:
        from standardwebhooks import Webhook

        msg_id = "msg_test_1"
        ts = datetime.now(timezone.utc)
        sig = Webhook(secret or self.secret).sign(msg_id, ts, body)
        return {
            "webhook-id": msg_id,
            "webhook-timestamp": str(int(ts.timestamp())),
            "webhook-signature": sig,
        }

    def test_valid_signature_accepted(self) -> None:
        body = json.dumps({"type": "codi.qr.payment_received", "amount": 150})
        self.assertTrue(self.pey.verify_webhook_signature(body.encode(), self._sign(body), self.secret))

    def test_tampered_body_rejected(self) -> None:
        body = json.dumps({"type": "codi.qr.payment_received", "amount": 150})
        headers = self._sign(body)
        tampered = body.replace("150", "1")
        self.assertFalse(self.pey.verify_webhook_signature(tampered.encode(), headers, self.secret))

    def test_wrong_secret_rejected(self) -> None:
        body = "{}"
        other = "whsec_" + base64.b64encode(b"otra-clave-distinta-0123456789ab").decode()
        self.assertFalse(self.pey.verify_webhook_signature(body.encode(), self._sign(body), other))

    def test_missing_secret_fails_closed(self) -> None:
        body = "{}"
        self.assertFalse(self.pey.verify_webhook_signature(body.encode(), self._sign(body), ""))

    def test_missing_headers_rejected(self) -> None:
        self.assertFalse(self.pey.verify_webhook_signature(b"{}", {}, self.secret))


if __name__ == "__main__":
    os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
    unittest.main()
