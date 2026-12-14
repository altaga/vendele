"""Emisión y revocación de llaves de comercio de Shopify.

Se corre con las credenciales AWS del propio comercio y apuntando a su tabla de llaves.
No es un endpoint HTTP: emitir llaves requiere acceso a la cuenta, así que no hay
superficie de red para hacerlo.

    set API_KEYS_TABLE=codi-shopify-ApiKeys
    python keys.py issue --label "Tienda principal"
    python keys.py issue --label "Sucursal 2" --tenant <tenantId>
    python keys.py revoke --key cgshp_live_...

La llave se imprime una sola vez. Solo se guarda su SHA-256 (keyHash).
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import secrets
import sys
import time
import uuid

import boto3
from botocore.exceptions import ClientError

KEY_RE = re.compile(r"^cgshp_(live|test)_[A-Za-z0-9_-]{43}$")


def hash_key(raw_key: str) -> str:
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def _table():
    name = os.environ.get("API_KEYS_TABLE", "").strip()
    if not name:
        raise SystemExit("Define API_KEYS_TABLE con el nombre de la tabla de llaves")
    return boto3.resource("dynamodb", endpoint_url=os.environ.get("AWS_ENDPOINT_URL") or None).Table(name)


def issue(label: str, tenant_id: str | None) -> None:
    raw = "cgshp_live_" + secrets.token_urlsafe(32)
    if not KEY_RE.match(raw):  # pragma: no cover - invariante del generador
        raise SystemExit("formato de llave inesperado")
    tenant = tenant_id or str(uuid.uuid4())
    _table().put_item(
        Item={
            "keyHash": hash_key(raw),
            "tenantId": tenant,
            "label": label[:80],
            "revoked": False,
            "createdAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        },
        ConditionExpression="attribute_not_exists(keyHash)",
    )
    print(f"tenantId: {tenant}")
    print(f"llave (guárdala ahora; no se volverá a mostrar): {raw}")


def revoke(raw_key: str) -> None:
    if not KEY_RE.match(raw_key):
        raise SystemExit("formato de llave inválido")
    try:
        _table().update_item(
            Key={"keyHash": hash_key(raw_key)},
            UpdateExpression="SET revoked = :r",
            ConditionExpression="attribute_exists(keyHash)",
            ExpressionAttributeValues={":r": True},
        )
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
            raise SystemExit("la llave no existe") from exc
        raise
    print("llave revocada")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_issue = sub.add_parser("issue", help="emite una llave nueva")
    p_issue.add_argument("--label", required=True)
    p_issue.add_argument("--tenant", default=None, help="tenantId existente (opcional)")
    p_revoke = sub.add_parser("revoke", help="revoca una llave")
    p_revoke.add_argument("--key", required=True)
    args = parser.parse_args()
    if args.cmd == "issue":
        issue(args.label, args.tenant)
    else:
        revoke(args.key)
    return 0


if __name__ == "__main__":
    sys.exit(main())
