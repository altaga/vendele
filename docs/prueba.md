# Guía de prueba — CoDi Gateway para Shopify

No hay modo simulado: un cobro pasa a `paid` solo cuando Pey lo confirma (webhook firmado o conciliación). Sin llave de Pey, esta guía verifica estructura, validaciones y errores explícitos; el pago real requiere tu llave.

## 1. Pruebas automatizadas (65 pruebas)

Necesitan Docker. No llaman a Pey ni a AWS real.

```bash
# DynamoDB Local en segundo plano
docker run -d --name codi-ddb -p 8000:8000 amazon/dynamodb-local -jar DynamoDBLocal.jar -sharedDb -inMemory

# Desde la raíz del proyecto
pip install boto3 -r lambdas/requirements.txt
python local/create_tables.py
AWS_ENDPOINT_URL=http://127.0.0.1:8000 AWS_ACCESS_KEY_ID=local AWS_SECRET_ACCESS_KEY=local AWS_DEFAULT_REGION=us-east-1 \
  python -m unittest discover -s tests -p "test_*.py" -v
```

Sin `AWS_ENDPOINT_URL` corren solo las pruebas unitarias; las de integración se omiten.

| Archivo | Cubre |
| --- | --- |
| `test_shopify_engine.py` | Autenticación, aislamiento entre comercios, idempotencia, `pending` → `paid`, retención de 90 días |
| `test_shopify_hardening.py` | Validación de montos, `orderId` y `shop`; firma Standard Webhooks real |
| `test_shopify_reconcile.py` | Conciliación con Pey |
| `test_shopify_push.py` | CoDi push: cuerpo enviado a Pey, validación del celular, conciliación por transacción, monto exacto |
| `test_shopify_order_sync.py` | Marcado del pedido en Shopify (solo con importe exacto, en MXN y para la tienda configurada) |

## 2. Backend local con Docker

```bash
docker compose -f local/docker-compose.yml up --build
```

API en http://127.0.0.1:4101/health. Humo con PowerShell:

```powershell
$API = "http://127.0.0.1:4101"
Invoke-RestMethod -Uri "$API/health"

# Sin llave de comercio: 401
Invoke-WebRequest -Method POST -Uri "$API/charges" -ContentType "application/json" -Body '{"amount":1,"orderId":"5001"}' -UseBasicParsing
```

Con una llave de comercio pero sin llave de Pey, `POST /charges` responde `503`. Validaciones que responden `400`:

- `amount` ≤ 0, no numérico, con más de 2 decimales o mayor a 100000 MXN.
- `orderId` con caracteres fuera de `A-Za-z0-9._-` o de más de 64 caracteres.
- `shop` que no sea `<tienda>.myshopify.com`.

## 3. Pago real (requiere llave de Pey)

1. `POST /charges` → `201` con `chargeId`, `qrString`, `numRef`, `peyQrId`.
2. Escanea el QR con una app bancaria CoDi.
3. Pey envía `codi.qr.payment_received` a `POST /webhooks/pey`.
4. `GET /charges/{chargeId}` → `status = paid` y `transactionId`; el pedido queda `PAID` en Shopify con la transacción en su nota.

La forma más rápida de verlo: la demo pública https://w1dzhisb8k.execute-api.us-east-1.amazonaws.com (cargo real de $0.01 MXN).

## 4. Despliegue en AWS

Pasos con comandos en el [README](../README.md#úsalo-en-tu-tienda-en-6-pasos).

## Lista de comprobación

- [ ] `/health` responde 200 (local)
- [ ] `POST /charges` sin llave → `401`; con prefijo ajeno → `401`; llave revocada → `401`
- [ ] Cobro de otro comercio: `GET /charges/{id}` → `404`
- [ ] Sin llave de Pey → `503`
- [ ] Montos, `orderId` y `shop` inválidos → `400`
- [ ] Webhook con firma válida marca `paid`; firma inválida → `401`; mismo `transactionId` dos veces → `duplicate`
- [ ] Con llave real: pedido de Shopify `PAID` con la transacción de Pey en la nota
