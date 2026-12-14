"""Pruebas del módulo CoDi Gateway para Shopify.

- Unitarias: sin llave → 401 (sin tocar la base), prefijo ajeno rechazado, webhook sin
  secreto → 503.
- Integración (solo si AWS_ENDPOINT_URL apunta a DynamoDB Local): crea tablas temporales
  propias, verifica aislamiento entre comercios, idempotencia y transición pending → paid.
  No llama a Pey ni a AWS real. Las tablas temporales se borran al terminar.

Ejecución (desde la raíz del repo):
    AWS_ENDPOINT_URL=http://host.docker.internal:8000 AWS_ACCESS_KEY_ID=local \
    AWS_SECRET_ACCESS_KEY=local python -m unittest discover -s tests -p "test_*.py" -v
"""

from __future__ import annotations

import base64
import importlib
import json
import os
import secrets
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

PROJECT = Path(__file__).resolve().parents[1]  # raíz del proyecto
SHOPIFY_LAMBDAS = PROJECT / "lambdas"
SHOPIFY_SHARED = SHOPIFY_LAMBDAS / "shared"
SHOPIFY_OPS = PROJECT / "ops"

INTEGRATION = bool(os.environ.get("AWS_ENDPOINT_URL"))

# Entorno mínimo para importar los handlers. Se aplica por clase (patch.dict) y se
# restaura al terminar, para no contaminar a las demás suites que corren en el mismo proceso.
UNIT_ENV = {
    "AWS_DEFAULT_REGION": "us-east-1",
    "CHARGES_TABLE": "codi-shopify-unit-charges",
    "PROCESSED_WEBHOOKS_TABLE": "codi-shopify-unit-processed",
    "API_KEYS_TABLE": "codi-shopify-unit-keys",
}

sys.path.insert(0, str(SHOPIFY_LAMBDAS))
from shared.auth import KEY_RE, AuthError, authenticate, hash_key  # noqa: E402


def _load_handler(folder: str):
    """Importa `<función>.handler` desde cero, como lo hace una Lambda al arrancar.

    Se descartan los módulos ya cargados para que cada prueba lea su propio entorno.
    """
    for name in [m for m in sys.modules if m == "shared" or m.startswith(("shared.", f"{folder}."))]:
        del sys.modules[name]
    return importlib.import_module(f"{folder}.handler").handler


def _event(raw_key: str | None = None, body: dict | None = None, path_params: dict | None = None) -> dict:
    headers = {}
    if raw_key is not None:
        headers["Authorization"] = f"Bearer {raw_key}"
    return {
        "headers": headers,
        "body": json.dumps(body) if body is not None else "",
        "pathParameters": path_params or {},
    }


def _new_key() -> str:
    raw = "cgshp_live_" + secrets.token_urlsafe(32)
    assert KEY_RE.match(raw)
    return raw


def _status(resp: dict) -> int:
    return int(resp["statusCode"])


class AuthFormatTests(unittest.TestCase):
    def test_accepts_shopify_key_format(self) -> None:
        self.assertIsNotNone(KEY_RE.match(_new_key()))

    def test_rejects_other_prefix(self) -> None:
        self.assertIsNone(KEY_RE.match("cgwp_live_" + "a" * 43))

    def test_missing_or_malformed_header_never_reaches_database(self) -> None:
        for event in [{"headers": {}}, {"headers": {"Authorization": "Basic x"}},
                      {"headers": {"Authorization": "Bearer cgshp_live_corta"}}]:
            with self.subTest(event=event):
                with self.assertRaises(AuthError):
                    authenticate(event)

    def test_hash_is_sha256_hex(self) -> None:
        h = hash_key("cgshp_live_" + "a" * 43)
        self.assertEqual(len(h), 64)
        self.assertNotIn("cgshp_", h)


class HandlerWithoutKeyTests(unittest.TestCase):
    """Sin llave válida la respuesta es 401 y no se llega a DynamoDB."""

    @classmethod
    def setUpClass(cls) -> None:
        cls._env = patch.dict(os.environ, UNIT_ENV)
        cls._env.start()
        # staticmethod: los handlers son funciones de módulo, no métodos de la clase.
        cls.create = staticmethod(_load_handler("create_charge"))
        cls.status = staticmethod(_load_handler("get_status"))

    @classmethod
    def tearDownClass(cls) -> None:
        cls._env.stop()

    def test_create_requires_key(self) -> None:
        resp = self.create(_event(None, {"amount": 10}), None)
        self.assertEqual(_status(resp), 401)

    def test_status_requires_key(self) -> None:
        resp = self.status(_event(None, path_params={"chargeId": "ch_x"}), None)
        self.assertEqual(_status(resp), 401)

    def test_foreign_prefix_is_rejected(self) -> None:
        resp = self.status(_event("cgwp_live_" + "a" * 43, path_params={"chargeId": "ch_x"}), None)
        self.assertEqual(_status(resp), 401)


class WebhookWithoutSecretTests(unittest.TestCase):
    def test_missing_secret_fails_closed_with_503(self) -> None:
        event = {"headers": {"webhook-id": "x", "webhook-timestamp": "1", "webhook-signature": "v1,x"},
                 "body": "{}"}
        # Aislado: el entorno se restaura al salir, aunque otra clase haya puesto un secreto.
        with patch.dict(os.environ, UNIT_ENV):
            os.environ.pop("PEY_WEBHOOK_SECRET", None)
            os.environ.pop("PEY_WEBHOOK_SECRET_ID", None)
            handler = _load_handler("webhook_pey")
            self.assertEqual(_status(handler(event, None)), 503)


class SharedHelperTests(unittest.TestCase):
    """Reglas del código común en shared/."""

    def test_pey_does_not_read_key_from_env_directly(self) -> None:
        source = (SHOPIFY_SHARED / "pey.py").read_text(encoding="utf-8")
        self.assertNotIn('os.environ.get("PEY_API_KEY"', source)
        self.assertIn("pey_api_key()", source)


class RetentionTests(unittest.TestCase):
    """Los cobros y sus claves de idempotencia llevan fecha de borrado a 90 días."""

    def test_charge_and_idempotency_set_ttl(self) -> None:
        source = (SHOPIFY_LAMBDAS / "create_charge" / "handler.py").read_text(encoding="utf-8")
        self.assertIn("RETENTION_SECONDS = 90 * 24 * 60 * 60", source)
        self.assertEqual(source.count('"ttl": int(time.time()) + RETENTION_SECONDS'), 2)

    def test_tables_expire_on_ttl(self) -> None:
        stack = (PROJECT / "infra" / "stacks" / "shopify_stack.py").read_text(encoding="utf-8")
        self.assertEqual(stack.count('time_to_live_attribute="ttl"'), 3)


@unittest.skipUnless(INTEGRATION, "requiere AWS_ENDPOINT_URL (DynamoDB Local)")
class OwnershipIntegrationTests(unittest.TestCase):
    """Dueño por cobro y flujo pending → paid por webhook firmado, contra tablas temporales."""

    @classmethod
    def setUpClass(cls) -> None:
        import boto3

        cls.suffix = secrets.token_hex(4)
        cls.names = {
            "CHARGES_TABLE": f"codi-shopify-test-charges-{cls.suffix}",
            "PROCESSED_WEBHOOKS_TABLE": f"codi-shopify-test-processed-{cls.suffix}",
            "API_KEYS_TABLE": f"codi-shopify-test-keys-{cls.suffix}",
            "IDEMPOTENCY_TABLE": f"codi-shopify-test-idem-{cls.suffix}",
        }
        # Entorno de la clase: tablas temporales y secreto de prueba (desarrollo local).
        cls._env = patch.dict(
            os.environ,
            {
                **cls.names,
                "AWS_DEFAULT_REGION": os.environ.get("AWS_DEFAULT_REGION", "us-east-1"),
                "PEY_WEBHOOK_SECRET": "whsec_" + base64.b64encode(b"clave-prueba-shopify-0123456789").decode(),
            },
        )
        cls._env.start()

        cls.ddb = boto3.resource(
            "dynamodb",
            endpoint_url=os.environ["AWS_ENDPOINT_URL"],
            region_name=os.environ.get("AWS_DEFAULT_REGION", "us-east-1"),
            aws_access_key_id=os.environ.get("AWS_ACCESS_KEY_ID", "local"),
            aws_secret_access_key=os.environ.get("AWS_SECRET_ACCESS_KEY", "local"),
        )
        cls._create_tables()

        cls.create = staticmethod(_load_handler("create_charge"))
        cls.status = staticmethod(_load_handler("get_status"))
        cls.webhook = staticmethod(_load_handler("webhook_pey"))

        cls.key_a = _new_key()
        cls.key_b = _new_key()
        cls.tenant_a = f"tenant-a-{cls.suffix}"
        cls.tenant_b = f"tenant-b-{cls.suffix}"
        cls.ddb.Table(cls.names["API_KEYS_TABLE"]).put_item(
            Item={"keyHash": hash_key(cls.key_a), "tenantId": cls.tenant_a, "revoked": False}
        )
        cls.ddb.Table(cls.names["API_KEYS_TABLE"]).put_item(
            Item={"keyHash": hash_key(cls.key_b), "tenantId": cls.tenant_b, "revoked": False}
        )

    @classmethod
    def tearDownClass(cls) -> None:
        for name in cls.names.values():
            try:
                cls.ddb.Table(name).delete()
            except Exception:  # noqa: BLE001 - limpieza best-effort de tablas temporales
                pass
        cls._env.stop()  # restaura el entorno original para las pruebas siguientes

    @classmethod
    def _create_tables(cls) -> None:
        cls.ddb.create_table(
            TableName=cls.names["CHARGES_TABLE"],
            KeySchema=[{"AttributeName": "chargeId", "KeyType": "HASH"}],
            AttributeDefinitions=[
                {"AttributeName": "chargeId", "AttributeType": "S"},
                {"AttributeName": "numRef", "AttributeType": "S"},
                {"AttributeName": "peyQrId", "AttributeType": "S"},
            ],
            GlobalSecondaryIndexes=[
                {"IndexName": "numRef-index", "KeySchema": [{"AttributeName": "numRef", "KeyType": "HASH"}],
                 "Projection": {"ProjectionType": "ALL"}},
                {"IndexName": "peyQrId-index", "KeySchema": [{"AttributeName": "peyQrId", "KeyType": "HASH"}],
                 "Projection": {"ProjectionType": "ALL"}},
            ],
            BillingMode="PAY_PER_REQUEST",
        ).wait_until_exists()
        for name, attr in (
            ("PROCESSED_WEBHOOKS_TABLE", "transactionId"),
            ("API_KEYS_TABLE", "keyHash"),
            ("IDEMPOTENCY_TABLE", "idempotencyKey"),
        ):
            cls.ddb.create_table(
                TableName=cls.names[name],
                KeySchema=[{"AttributeName": attr, "KeyType": "HASH"}],
                AttributeDefinitions=[{"AttributeName": attr, "AttributeType": "S"}],
                BillingMode="PAY_PER_REQUEST",
            ).wait_until_exists()

    def _seed_pending_charge(self, tenant: str) -> dict:
        """Cobro pendiente guardado directamente en la tabla temporal (sin llamar a Pey)."""
        charge = {
            "chargeId": f"ch_{secrets.token_hex(8)}",
            "tenantId": tenant,
            "numRef": str(secrets.randbelow(900000) + 100000),
            "peyQrId": f"qr_{secrets.token_hex(8)}",
            "amount": 150,
            "status": "pending",
            "orderId": "5001",
            "qrString": "00020101...",
        }
        self.ddb.Table(self.names["CHARGES_TABLE"]).put_item(Item=charge)
        return charge

    def _signed_payment_event(self, charge: dict, transaction_id: str) -> dict:
        from standardwebhooks import Webhook

        body = json.dumps({
            "type": "codi.qr.payment_received",
            "transactionId": transaction_id,
            "codiQrId": charge["peyQrId"],
            "amount": 150,
        })
        ts = datetime.now(timezone.utc)
        sig = Webhook(os.environ["PEY_WEBHOOK_SECRET"]).sign(f"msg_{transaction_id}", ts, body)
        return {
            "headers": {
                "webhook-id": f"msg_{transaction_id}",
                "webhook-timestamp": str(int(ts.timestamp())),
                "webhook-signature": sig,
            },
            "body": body,
        }

    def test_other_tenant_gets_404_on_status(self) -> None:
        charge = self._seed_pending_charge(self.tenant_a)
        resp = self.status(_event(self.key_b, path_params={"chargeId": charge["chargeId"]}), None)
        self.assertEqual(_status(resp), 404)

    def test_owner_sees_own_charge(self) -> None:
        charge = self._seed_pending_charge(self.tenant_a)
        resp = self.status(_event(self.key_a, path_params={"chargeId": charge["chargeId"]}), None)
        self.assertEqual(_status(resp), 200)

    def test_webhook_marks_charge_paid_once_and_owner_sees_receipt(self) -> None:
        charge = self._seed_pending_charge(self.tenant_a)
        tx = f"tx_{secrets.token_hex(8)}"

        resp = self.webhook(self._signed_payment_event(charge, tx), None)
        self.assertEqual(_status(resp), 200)
        self.assertEqual(json.loads(resp["body"]).get("status"), "paid")

        # El segundo webhook con el mismo transactionId no vuelve a pagar.
        dup = self.webhook(self._signed_payment_event(charge, tx), None)
        self.assertTrue(json.loads(dup["body"]).get("duplicate"))

        # El dueño ve el cobro en estado paid con su transactionId; otro comercio recibe 404.
        intruder = self.status(_event(self.key_b, path_params={"chargeId": charge["chargeId"]}), None)
        self.assertEqual(_status(intruder), 404)

        owner = self.status(_event(self.key_a, path_params={"chargeId": charge["chargeId"]}), None)
        self.assertEqual(_status(owner), 200)
        body = json.loads(owner["body"])
        self.assertEqual(body["status"], "paid")
        self.assertEqual(body["transactionId"], tx)

    # --- CoDi push ---------------------------------------------------------------------------

    def _seed_push_charge(self, tenant: str, amount=150) -> dict:
        charge = {
            "chargeId": f"ch_{secrets.token_hex(8)}",
            "tenantId": tenant,
            "numRef": str(secrets.randbelow(900000) + 100000),
            "method": "push",
            "peyPushId": f"01{secrets.token_hex(12).upper()}",
            "amount": amount,
            "status": "pending",
            "orderId": "5002",
        }
        self.ddb.Table(self.names["CHARGES_TABLE"]).put_item(Item=charge)
        return charge

    def _signed_push_event(self, charge: dict, transaction_id: str, amount=150) -> dict:
        from standardwebhooks import Webhook

        body = json.dumps({
            "type": "codi.pn.payment_received",
            "transactionId": transaction_id,
            "amount": amount,
            "numRef": "0",
            "metadata": {"externalMetadata": {"chargeId": charge["chargeId"], "product": "codi-gateway-shopify"}},
        })
        ts = datetime.now(timezone.utc)
        sig = Webhook(os.environ["PEY_WEBHOOK_SECRET"]).sign(f"msg_{transaction_id}", ts, body)
        return {
            "headers": {
                "webhook-id": f"msg_{transaction_id}",
                "webhook-timestamp": str(int(ts.timestamp())),
                "webhook-signature": sig,
            },
            "body": body,
        }

    def test_push_webhook_marks_push_charge_paid_once(self) -> None:
        charge = self._seed_push_charge(self.tenant_a)
        tx = f"tx_{secrets.token_hex(8)}"
        resp = self.webhook(self._signed_push_event(charge, tx), None)
        self.assertEqual(_status(resp), 200)
        self.assertEqual(json.loads(resp["body"]).get("status"), "paid")
        dup = self.webhook(self._signed_push_event(charge, tx), None)
        self.assertTrue(json.loads(dup["body"]).get("duplicate"))
        owner = self.status(_event(self.key_a, path_params={"chargeId": charge["chargeId"]}), None)
        body = json.loads(owner["body"])
        self.assertEqual((body["status"], body["method"], body["transactionId"]), ("paid", "push", tx))

    def test_push_webhook_with_other_amount_does_not_pay(self) -> None:
        charge = self._seed_push_charge(self.tenant_a)
        for amount in (150.01, 149.99):
            resp = self.webhook(self._signed_push_event(charge, f"tx_{secrets.token_hex(8)}", amount), None)
            self.assertEqual(json.loads(resp["body"]).get("status"), "amount_mismatch")
        owner = self.status(_event(self.key_a, path_params={"chargeId": charge["chargeId"]}), None)
        self.assertEqual(json.loads(owner["body"])["status"], "pending")

    def test_push_webhook_for_unknown_or_qr_charge_is_unmatched(self) -> None:
        qr_charge = self._seed_pending_charge(self.tenant_a)  # cobro por QR: no lo paga un aviso de push
        resp = self.webhook(self._signed_push_event(qr_charge, f"tx_{secrets.token_hex(8)}"), None)
        self.assertTrue(json.loads(resp["body"]).get("unmatched"))
        ghost = {"chargeId": "ch_inexistente"}
        resp = self.webhook(self._signed_push_event(ghost, f"tx_{secrets.token_hex(8)}"), None)
        self.assertTrue(json.loads(resp["body"]).get("unmatched"))

    def test_qr_webhook_never_pays_a_push_charge_by_numref(self) -> None:
        charge = self._seed_push_charge(self.tenant_a)
        event = self._signed_payment_event({**charge, "peyQrId": ""}, f"tx_{secrets.token_hex(8)}")
        body = json.loads(event["body"])
        body["numRef"] = charge["numRef"]
        event = self._resign(body)
        resp = self.webhook(event, None)
        self.assertTrue(json.loads(resp["body"]).get("unmatched"))

    def _resign(self, body: dict) -> dict:
        from standardwebhooks import Webhook

        raw = json.dumps(body)
        ts = datetime.now(timezone.utc)
        mid = f"msg_{secrets.token_hex(6)}"
        return {
            "headers": {
                "webhook-id": mid,
                "webhook-timestamp": str(int(ts.timestamp())),
                "webhook-signature": Webhook(os.environ["PEY_WEBHOOK_SECRET"]).sign(mid, ts, raw),
            },
            "body": raw,
        }

    def test_create_push_charge_stores_no_phone_and_checks_input(self) -> None:
        import sys as _sys

        create = _load_handler("create_charge")
        module = _sys.modules["create_charge.handler"]
        fake = {"peyPushId": "01TESTPUSH000000000000000", "codiId": "1"}
        with patch.object(module, "create_codi_push", return_value=fake) as push:
            ev = _event(self.key_a, {"amount": 0.01, "orderId": "6001", "method": "push", "phoneNumber": "5512345678"})
            resp = create(ev, None)
            self.assertEqual(_status(resp), 201)
            body = json.loads(resp["body"])
            self.assertEqual((body["method"], body["qrString"]), ("push", ""))
            self.assertEqual(push.call_args.kwargs["phone_number"], "5512345678")
            self.assertEqual(push.call_args.kwargs["metadata"]["chargeId"], body["chargeId"])
            stored = self.ddb.Table(self.names["CHARGES_TABLE"]).get_item(Key={"chargeId": body["chargeId"]})["Item"]
            self.assertNotIn("5512345678", json.dumps(stored, default=str))
            self.assertEqual(stored["peyPushId"], fake["peyPushId"])
            self.assertNotIn("peyQrId", stored)
            # Reintento idéntico: mismo cobro, sin volver a llamar a Pey. Otra forma de pago: 409.
            again = create(ev, None)
            self.assertEqual(again["headers"].get("Idempotent-Replayed"), "true")
            self.assertEqual(push.call_count, 1)
            other = create(_event(self.key_a, {"amount": 0.01, "orderId": "6001"}), None)
            self.assertEqual(_status(other), 409)

    def test_create_push_requires_a_valid_phone(self) -> None:
        create = _load_handler("create_charge")
        for phone in (None, "", "123", "55123456789"):
            with self.subTest(phone=phone):
                body = {"amount": 0.01, "orderId": f"7{secrets.token_hex(3)}", "method": "push"}
                if phone is not None:
                    body["phoneNumber"] = phone
                self.assertEqual(_status(create(_event(self.key_a, body), None)), 400)

    def test_revoked_key_is_rejected(self) -> None:
        raw = _new_key()
        table = self.ddb.Table(self.names["API_KEYS_TABLE"])
        table.put_item(Item={"keyHash": hash_key(raw), "tenantId": "tenant-rev", "revoked": True})
        charge = self._seed_pending_charge("tenant-rev")
        resp = self.status(_event(raw, path_params={"chargeId": charge["chargeId"]}), None)
        self.assertEqual(_status(resp), 401)
        self.assertEqual(resp["headers"].get("WWW-Authenticate"), "Bearer")
        self.assertIn("Strict-Transport-Security", resp["headers"])
        with self.assertRaises(AuthError):
            authenticate(_event(raw))

    def test_idempotency_replay_conflict_and_release_on_pey_missing(self) -> None:
        # 1) Si ya existe un claim completado para una orden/clave, reintentar con el mismo
        #    monto devuelve el mismo cobro (200 + Idempotent-Replayed: true) sin tocar Pey.
        charge = self._seed_pending_charge(self.tenant_a)
        idem_table = self.ddb.Table(self.names["IDEMPOTENCY_TABLE"])
        idem_key = f"order-replay-{secrets.token_hex(4)}"
        idem_table.put_item(
            Item={
                "idempotencyKey": f"{self.tenant_a}#{idem_key}",
                "tenantId": self.tenant_a,
                "chargeId": charge["chargeId"],
                "amount": 150,
                "status": "created",
            }
        )

        ev = _event(self.key_a, {"amount": 150, "orderId": "5001"})
        ev["headers"]["Idempotency-Key"] = idem_key
        replay = self.create(ev, None)
        self.assertEqual(_status(replay), 200)
        self.assertEqual(replay["headers"].get("Idempotent-Replayed"), "true")
        self.assertEqual(json.loads(replay["body"])["chargeId"], charge["chargeId"])

        # 2) Misma clave con monto distinto -> 409 Conflict (fail-closed).
        ev_diff = _event(self.key_a, {"amount": 200, "orderId": "5001"})
        ev_diff["headers"]["Idempotency-Key"] = idem_key
        conflict = self.create(ev_diff, None)
        self.assertEqual(_status(conflict), 409)

        # 3) Sin llave de Pey -> 503 y el claim temporal se libera (no queda atascado en 409).
        fresh_key = f"fresh-{secrets.token_hex(4)}"
        ev_fresh = _event(self.key_a, {"amount": 99, "orderId": "5002"})
        ev_fresh["headers"]["Idempotency-Key"] = fresh_key
        first_fail = self.create(ev_fresh, None)
        self.assertEqual(_status(first_fail), 503)
        second_fail = self.create(ev_fresh, None)
        self.assertEqual(_status(second_fail), 503)

    def test_rejects_oversized_body_and_invalid_idempotency_key(self) -> None:
        ev_bad_key = _event(self.key_a, {"amount": 10})
        ev_bad_key["headers"]["Idempotency-Key"] = "clave con espacios!!"
        self.assertEqual(_status(self.create(ev_bad_key, None)), 400)

        ev_big = {
            "headers": {"Authorization": f"Bearer {self.key_a}"},
            "body": json.dumps({"amount": 10, "concept": "x" * 40000}),
            "pathParameters": {},
        }
        self.assertEqual(_status(self.create(ev_big, None)), 413)


if __name__ == "__main__":
    unittest.main()
