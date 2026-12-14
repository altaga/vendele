# Instalación — CoDi Gateway para Shopify

Pasos para que un comercio ponga el proyecto a funcionar en su propia cuenta. Las rutas son relativas a la raíz del repositorio.

## Úsalo en tu tienda en 6 pasos

Necesitas: una cuenta de AWS con AWS CLI configurado, Python 3.12, Node.js, una llave de API de Pey y una tienda Shopify.

**1. Despliega el backend** (una sola vez, en tu cuenta de AWS):

```powershell
cd infra
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
cd ../lambdas
pip install -r requirements.txt -t .
cd ../infra
cdk deploy
```

Al terminar te da `ApiUrl`, `WebhookUrl` y los nombres de tres secretos. Los vas a usar abajo. En el repositorio completo, `cdk deploy --all` despliega también la página de demostración (`CodiShopifyDemoStack`); el ZIP del entregable trae solo el backend.

**2. Guarda tu llave de Pey** en AWS (nunca en el código):

```bash
aws secretsmanager put-secret-value --secret-id <PeyApiKeySecretName> --secret-string "<tu llave de Pey>"
aws secretsmanager put-secret-value --secret-id <PeyWebhookSecretName> --secret-string "whsec_..."
```

**3. En Pey, registra el aviso de pago:** pon la `WebhookUrl` de tu despliegue como destino de los eventos `codi.qr.payment_received` y `codi.pn.payment_received` (este último solo si ofreces el pago por push). El secreto `whsec_...` que Pey te da para ese destino es el que guardaste en el paso 2.

El webhook es parte de este proyecto y corre en tu cuenta: `POST /webhooks/pey`, atendido por [`lambdas/webhook_pey`](../lambdas/webhook_pey/handler.py). No pasa por ningún intermediario.

- Rechaza todo aviso sin una firma Standard Webhooks válida.
- Procesa cada transacción una sola vez; si falla al guardar, la libera para que Pey reintente.
- Solo marca como pagado un cobro pendiente cuyo monto coincide con lo pagado.

Para comprobar que quedó publicado y protegido, un aviso sin firma debe responder `401`:

```powershell
curl.exe -i -X POST "<WebhookUrl>" -d "{}"
```

**4. Conecta tu tienda Shopify:** en el Dev Dashboard crea una app con permisos `read_orders` y `write_orders`, instálala en tu tienda y activa el acceso a datos protegidos de clientes. Guarda sus credenciales en AWS:

```bash
aws secretsmanager put-secret-value --secret-id <ShopifyAdminSecretName> --secret-string '{"shop":"tu-tienda.myshopify.com","clientId":"...","clientSecret":"..."}'
```

**5. Crea tu llave de comercio:**

```powershell
cd ..   # raíz del proyecto
$env:API_KEYS_TABLE = "codi-shopify-ApiKeys"
python ops/keys.py issue --label "Mi tienda"
```

Se muestra una sola vez. Guárdala.

**6. Cobra un pedido.** Desde tu servidor, cuando el cliente elija pagar con CoDi:

```bash
curl -X POST "<ApiUrl>/charges"   -H "Authorization: Bearer cgshp_live_..."   -H "Idempotency-Key: order:<id del pedido>"   -H "Content-Type: application/json"   -d '{"amount": 0.01, "orderId": "<id del pedido>", "shop": "tu-tienda.myshopify.com", "concept": "Pedido #1003"}'
```

La respuesta trae `qrString`: dibújalo como QR. Después consulta `GET <ApiUrl>/charges/<chargeId>` cada pocos segundos. Cuando el cliente paga, el cobro pasa a `paid` y Shopify marca el pedido como pagado.

**Un ejemplo completo que ya hace todo esto** es la página de la demo: [`demo-prod/web`](../demo-prod/web) (crea el pedido, pide el cobro, muestra el QR y espera el pago). Copia de ahí.

Si algo falta, el sistema no inventa nada: sin llave de Pey responde `503`, sin firma válida el aviso se rechaza con `401`, y un pedido solo se marca como pagado si debe exactamente el importe cobrado, en MXN.
