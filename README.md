# Véndele para Shopify

<p align="center"><img src="./docs/img/logo.svg" width="96" alt="Véndele"></p>

<h3 align="center">Tu cliente paga con CoDi desde la app de su banco<br>y el pedido de Shopify pasa solo de <i>Pago pendiente</i> a <i>Pagado</i>.</h3>

<p align="center"><sub>Hackatón México 2026 · Bounty Shopify · API de Pey · AWS CDK &nbsp;·&nbsp; Humanos: este README &nbsp;·&nbsp; Agentes de IA: <a href="./AGENTS.md">AGENTS.md</a></sub></p>

## 🔗 Fast links

- **VIDEO DEMO:** [youtu.be/QG-A9n2OuMg](https://youtu.be/QG-A9n2OuMg)
- **DEMO EN VIVO (sin login):** [w1dzhisb8k.execute-api.us-east-1.amazonaws.com](https://w1dzhisb8k.execute-api.us-east-1.amazonaws.com/)
- **VERIFICA CADA AFIRMACIÓN:** [pagos reales en producción](#probado-en-producción) · [evidencia de AWS](#evidencia-de-aws)
- **INFRAESTRUCTURA AWS CDK:** [`infra/stacks/`](./infra/stacks/)
- **CÓDIGO:** [`lambdas/`](./lambdas/) · [`demo-prod/web/`](./demo-prod/web/) · [`tests/`](./tests/)
- **PARA AGENTES DE IA:** [AGENTS.md](./AGENTS.md)

Cada enlace de la demo abre una aplicación real desplegada contra el API real de Pey, no una maqueta. En el código y en la demo el proyecto aparece con su nombre interno, **CoDi Gateway para Shopify** (`codi-gateway-shopify`).

## En 30 segundos

Cobrar con CoDi en una tienda Shopify suele terminar en una revisión manual: ¿ya pagó? ¿cuál pedido era? Véndele cierra ese ciclo. El comercio pide un cobro, el cliente paga, Pey avisa con una firma y el backend marca el pedido como pagado, con el número de transacción anotado.

```mermaid
flowchart LR
  A(["🛒 La tienda pide<br/>un cobro"]) --> B["💳 CoDi QR o Push<br/><i>API de Pey</i>"]
  B --> C["📱 El cliente paga<br/>desde su banco"]
  C --> D["🔔 Pey avisa<br/><i>webhook firmado</i>"]
  D --> E["🧠 El backend valida<br/><i>firma y monto exacto</i>"]
  E --> F(["✅ Pedido de Shopify<br/><b>Pagado</b>"])

  classDef start fill:#7c3aed,stroke:#3b0764,stroke-width:2px,color:#ffffff,font-weight:bold
  classDef step fill:#f3e8ff,stroke:#7c3aed,stroke-width:2px,color:#2e1065
  classDef done fill:#2e1065,stroke:#a78bfa,stroke-width:3px,color:#ffffff,font-weight:bold
  class A start
  class B,C,D,E step
  class F done
  linkStyle default stroke:#7c3aed,stroke-width:2px
```

El cliente paga de una de dos formas: escaneando el **QR**, o aceptando una **solicitud en la app de su banco** (CoDi Push) que llega a su celular. Un cobro usa una sola forma, nunca las dos, y el celular solo viaja a Pey: no se guarda ni se registra.

Quien marca el pedido es el backend, sin intervención humana, y solo cuando Pey confirmó el pago por el importe exacto, en MXN.

## Probado en producción

Funciona hoy contra el backend real en AWS, el API real de Pey y una tienda real de Shopify de desarrollo. Todos los cobros son de $0.01 MXN, reales, pagados con una app bancaria.

| Pedido | Forma de pago | Transacción de Pey | Fecha |
| --- | --- | --- | --- |
| **#1003** | QR | `01M970PAYDK0S5QXRD2TPQZWH8` | 6 dic 2026 |
| **#1004** | QR | `01M979NDT6MY9FCP4A564GWXZN` | 6 dic 2026 |
| **#1008** | Push (autorizado en la app del banco) | `01M9SHMXE27FM1BWEKJ2GT2A1E` | 13 dic 2026 |

Los tres pasaron de *Pago pendiente* a **Pagado** sin que nadie tocara Shopify: lo hizo el backend al confirmar el pago con Pey, y la transacción quedó en la nota de cada pedido. La demo muestra en vivo estos y los demás pedidos pagados de la tienda (#1005, #1007 y #1010).

**Compruébalo en 2 minutos:** abre la [demo](https://w1dzhisb8k.execute-api.us-east-1.amazonaws.com/), elige *Pago CoDi QR*, pulsa *Pagar con CoDi QR*, escanea el QR y paga un centavo. La página muestra el pedido pasando a *Pagado*. El cargo es real y no se devuelve.

![La demo en producción](./docs/img/demo-pagina.png)

*La demo pública. Arriba, el botón que crea el pedido y el QR. Abajo, los pedidos de la tienda y las comprobaciones en vivo.*

La misma página también ofrece el **código completo para descargar** (`codi-gateway-shopify.zip`, con su SHA-256 y la lista de archivos) y hace cinco comprobaciones contra producción cada vez que se abre:

![Pedido #1003 pagado, con su transacción de Pey, y las comprobaciones del backend](./docs/img/demo-pedido-pagado.png)

*La app instalada con permisos de pedidos, la tienda en MXN, la llave del comercio aceptada, y el rechazo con 401 sin llave o sin firma.*

### Las pruebas por dentro

Capturas reales del 6 dic 2026, con el ID de cuenta y las URLs tapados. Cada una responde una pregunta distinta.

**¿Está en AWS?** Los stacks de CloudFormation, `codi-gateway-shopify` entre ellos, están en `UPDATE_COMPLETE`:

![CloudFormation](./docs/img/aws-cloudformation.png)

**¿Es código real?** Las 3 funciones Lambda de este proyecto, en Python 3.12:

![Lambda](./docs/img/aws-lambda.png)

**¿Guarda los pagos?** La tabla `codi-shopify-Charges`: los dos cobros pagados llevan su transacción de Pey; los dos sin pagar siguen en `pending`.

![DynamoDB](./docs/img/aws-dynamodb.png)

**¿Hay una API pública?** API Gateway con la API `codi-shopify-api`:

![API Gateway](./docs/img/aws-api-gateway.png)

**¿Lo ve el comerciante?** A la izquierda, los pedidos en el admin de Shopify; a la derecha, el #1004 con la nota que escribió el backend y su línea de tiempo:

<table>
  <tr>
    <td><img src="./docs/img/shopify-pedidos.png" alt="Pedidos en el admin de Shopify"></td>
    <td><img src="./docs/img/shopify-pedido-1004.png" alt="Pedido #1004 con la nota del backend"></td>
  </tr>
</table>

**¿Se movió dinero de verdad?** Las mismas transacciones aparecen en el panel de Pey:

![Transacciones en el panel de Pey](./docs/img/pey-transacciones.png)

En el panel se ven las transacciones de este proyecto (`01M979NDT6MY9FCP4A564GWXZN` y `01M970PAYDK0S5QXRD2TPQZWH8`); lo que no pertenece a él está tapado. Del otro lado, la app del banco de quien pagó muestra el mismo cargo:

<p align="center"><img src="./docs/img/banco.png" alt="El cargo de $0.01 en la app del banco" width="260"></p>
<p align="center"><sub>La app bancaria con el cobro CoDi de $0.01 MXN.</sub></p>

## Cómo está hecho

Un backend serverless en la cuenta de AWS de cada comercio, **definido por completo con AWS CDK** en Python: un API Gateway HTTP, tres funciones Lambda en Python 3.12, cuatro tablas de DynamoDB y tres secretos en Secrets Manager. El navegador del cliente nunca habla con el backend: lo hace el servidor de la tienda con su llave de comercio.

```mermaid
flowchart LR
  Tienda["Servidor de la tienda<br/>(ejemplo: demo-prod/web)"] -->|"POST /charges · GET /charges/id"| GW["API Gateway HTTP API"]
  GW --> LC["create_charge"]
  GW --> LS["get_status"]
  GW --> LW["webhook_pey"]
  LC -->|"POST /codi/qr · /codi/pn"| Pey["API de Pey"]
  LS -.->|"conciliación<br/>GET /transaction"| Pey
  Pey -->|"codi.qr / codi.pn<br/>payment_received"| LW
  LC --> DDB[(DynamoDB)]
  LS --> DDB
  LW --> DDB
  LS --> Shopify["Shopify Admin API<br/>orderMarkAsPaid"]
  LW --> Shopify
```

El diagrama muestra las dos formas en que un pago llega al pedido: el aviso firmado de Pey y la consulta del estado, que concilia con Pey a lo más una vez cada 15 segundos.

### AWS CDK

Toda la infraestructura es código; no hay recursos creados a mano en la consola. El proyecto tiene dos stacks:

| Stack | Archivo | Qué crea |
| --- | --- | --- |
| `CodiShopifyStack` (`codi-gateway-shopify`) | [`infra/stacks/shopify_stack.py`](./infra/stacks/shopify_stack.py) | El backend: API Gateway HTTP, 3 Lambdas, 4 tablas, 3 secretos y un rol de IAM con mínimo privilegio por función |
| `CodiShopifyDemoStack` (`codi-gateway-shopify-demo`) | [`infra/stacks/demo_stack.py`](./infra/stacks/demo_stack.py) | La demo pública: la página Next.js en una Lambda de contenedor detrás de un API Gateway HTTP |

`cdk deploy --all` despliega los dos. El stack de la demo solo se crea si existe `demo-prod/web`, así que el ZIP del entregable trae únicamente el backend.

### Qué posee cada parte

Cada función tiene una sola responsabilidad, y ninguna puede hacer el trabajo de otra:

| Parte | Hace | Nunca hace |
| --- | --- | --- |
| **`create_charge`** | Crea el cobro en Pey (QR o push), con idempotencia por `Idempotency-Key` | Marca pedidos como pagados |
| **`webhook_pey`** | Verifica la firma Standard Webhooks y marca el cobro como pagado una sola vez | Acepta un aviso sin firma válida |
| **`get_status`** | Devuelve el estado, concilia con Pey y sincroniza el pedido | Crea ni borra cobros |
| **Pedido de Shopify** | Se marca con `orderMarkAsPaid` | Se toca si es de otra tienda o debe otro importe |

Las llaves de Pey, el secreto del webhook y las credenciales de Shopify viven en Secrets Manager; el stack no contiene ningún valor.

### Pago por push (CoDi Push)

Con `method: "push"` el backend llama a `POST /codi/pn` de Pey con el celular del cliente, que recibe la solicitud de pago en la app de su banco. El celular solo viaja a Pey: no se guarda en DynamoDB, no se registra y no se devuelve.

El cobro guarda `method: "push"` y el `transactionId` que asigna Pey (`peyPushId`). Como el aviso `codi.pn.payment_received` no trae el id de un QR, se liga al cobro por el `chargeId` que el backend mandó en la metadata y que Pey devuelve firmada. Solo cuenta si el cobro es de tipo push y el monto coincide exactamente.

Si el aviso no llega, `GET /charges/{id}` consulta `GET /transaction/{peyPushId}` y exige estado `PAID`, tipo `API_CODI_PN` y el monto exacto. Un aviso de QR nunca paga un cobro por push, ni al revés.

### Cómo se marca el pedido

1. Pey avisa el pago (webhook) o `GET /charges/{id}` lo descubre consultando a Pey, como máximo una vez cada 15 s.
2. El cobro pasa a `paid` con una transición condicional, así que no se paga dos veces.
3. `shared/shopify.py` pide un token a Shopify con las credenciales de la app, lee el pedido y llama `orderMarkAsPaid` **solo si** el pedido es de la tienda configurada, debe exactamente el importe cobrado y está en MXN. Anota en el pedido la transacción de Pey.
4. Si Shopify falla, el cobro sigue pagado y se reintenta en la siguiente consulta del cobro. No hay tarea en segundo plano.

### Modelo de datos

Cuatro tablas, cada una con un solo propósito:

| Tabla | Clave | Uso |
| --- | --- | --- |
| `codi-shopify-Charges` | `chargeId` · GSIs por `numRef` y `peyQrId` | Cobro: `tenantId`, `amount`, `status` (`pending` → `paid`), `qrString`, `transactionId`, estado de Shopify |
| `codi-shopify-ProcessedWebhooks` | `transactionId` · TTL 7 d | Evita procesar dos veces el mismo pago |
| `codi-shopify-ApiKeys` | `keyHash` | Solo el SHA-256 de cada llave `cgshp_live_…`, con `tenantId`, `label` y `revoked` |
| `codi-shopify-Idempotency` | `idempotencyKey` | `tenantId#<Idempotency-Key>`; mismo monto → `200` repetido, monto distinto → `409` |

Los cobros y las claves de idempotencia se borran a los 90 días (TTL `ttl`). Las tablas de cobros, llaves e idempotencia tienen recuperación a un punto en el tiempo (PITR) y política `RETAIN`.

### Seguridad

- **Secretos:** la llave de Pey, el `whsec_` del webhook y las credenciales de Shopify viven en Secrets Manager, cargados por el comercio. El stack no contiene valores y la caché en memoria dura 300 s.
- **Autenticación:** llave `cgshp_live_<43>`; sin llave válida o con llave revocada → `401`.
- **Autorización por objeto:** cada cobro guarda su `tenantId`; otro comercio recibe `404`, igual que si no existiera.
- **Webhook de Pey:** firma Standard Webhooks siempre. Sin `whsec_` → `503`; firma inválida → `401`.
- **Falla cerrada:** sin llave de Pey, los cobros responden `503`; sin credenciales de Shopify, los pedidos no se tocan. No hay modo simulado.
- **Sin CORS:** el único cliente es un servidor.
- **Mínimo privilegio:** `get_status` solo puede leer y actualizar un cobro; no puede crear ni borrar.

### Alcance

Véndele se entrega como backend con llave de comercio (`cgshp_`). No es un método de pago dentro del checkout nativo de Shopify (`payments.offsite.render`): eso requiere aprobación como Shopify Payments Partner y mTLS, y no está construido. Tampoco incluye instalación por OAuth: el comercio crea su app en el Dev Dashboard y guarda sus credenciales en AWS.

## API

Tres rutas. Las de `/charges` las llama el servidor de la tienda; la del webhook, solo Pey.

| Método | Ruta | Autenticación | Descripción |
| --- | --- | --- | --- |
| `POST` | `/charges` | `Bearer cgshp_live_…` | Crea un cobro, idempotente por `Idempotency-Key`. QR por defecto; con `method: "push"` y `phoneNumber` pide el pago a la app del banco |
| `GET` | `/charges/{chargeId}` | `Bearer cgshp_live_…` | Estado del cobro (`pending` → `paid`); concilia con Pey y sincroniza el pedido |
| `POST` | `/webhooks/pey` | Firma Standard Webhooks | Aviso de pago de Pey |

El cuerpo de `POST /charges` lleva `amount` (MXN, hasta 2 decimales, máximo 100000), `orderId`, `shop` y `concept`; opcionalmente `method` y, para push, `phoneNumber` de 10 dígitos. Un cobro solo es visible para el comercio que lo creó: otro comercio recibe `404`.

## Instalación

Necesitas una cuenta de AWS con AWS CLI configurado, Python 3.12, Node.js, una llave de API de Pey y una tienda Shopify.

**1. Despliega el backend** con AWS CDK, una sola vez, en tu cuenta de AWS:

```powershell
cd infra
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
cd ../lambdas
pip install -r requirements.txt -t .
cd ../infra
cdk deploy CodiShopifyStack
```

Al terminar te da `ApiUrl`, `WebhookUrl` y los nombres de tres secretos, que usarás en los pasos siguientes. En el ZIP del entregable el backend es el único stack, así que basta `cdk deploy`.

**2. Guarda tu llave de Pey** en AWS, nunca en el código:

```bash
aws secretsmanager put-secret-value --secret-id <PeyApiKeySecretName> --secret-string "<tu llave de Pey>"
aws secretsmanager put-secret-value --secret-id <PeyWebhookSecretName> --secret-string "whsec_..."
```

**3. En Pey, registra el aviso de pago:** pon la `WebhookUrl` de tu despliegue como destino de los eventos `codi.qr.payment_received` y `codi.pn.payment_received` (este último solo si ofreces el pago por push). El secreto `whsec_...` que Pey te da para ese destino es el que guardaste en el paso 2.

El webhook es parte de este proyecto y corre en tu cuenta: `POST /webhooks/pey`, atendido por [`lambdas/webhook_pey`](./lambdas/webhook_pey/handler.py), sin intermediarios. Rechaza todo aviso sin firma válida, procesa cada transacción una sola vez y solo marca como pagado un cobro pendiente cuyo monto coincide. Para comprobar que quedó protegido, un aviso sin firma debe responder `401`:

```powershell
curl.exe -i -X POST "<WebhookUrl>" -d "{}"
```

**4. Conecta tu tienda Shopify:** en el Dev Dashboard crea una app con permisos `read_orders` y `write_orders`, instálala en tu tienda y activa el acceso a datos protegidos de clientes. Guarda sus credenciales en AWS:

```bash
aws secretsmanager put-secret-value --secret-id <ShopifyAdminSecretName> \
  --secret-string '{"shop":"tu-tienda.myshopify.com","clientId":"...","clientSecret":"..."}'
```

**5. Crea tu llave de comercio.** Se muestra una sola vez; guárdala.

```powershell
cd ..   # raíz del proyecto
$env:API_KEYS_TABLE = "codi-shopify-ApiKeys"
python ops/keys.py issue --label "Mi tienda"
```

**6. Cobra un pedido** desde tu servidor, cuando el cliente elija pagar con CoDi:

```bash
curl -X POST "<ApiUrl>/charges" \
  -H "Authorization: Bearer cgshp_live_..." \
  -H "Idempotency-Key: order:<id del pedido>" \
  -H "Content-Type: application/json" \
  -d '{"amount": 0.01, "orderId": "<id del pedido>", "shop": "tu-tienda.myshopify.com", "concept": "Pedido #1003"}'
```

La respuesta trae `qrString`: dibújalo como QR. Después consulta `GET <ApiUrl>/charges/<chargeId>` cada pocos segundos; cuando el cliente paga, el cobro pasa a `paid` y Shopify marca el pedido como pagado.

La demo de [`demo-prod/web`](./demo-prod/web) es un ejemplo completo del lado de la tienda que ya hace todo esto: crea el pedido, pide el cobro, muestra el QR y espera el pago.

## Pruebas

**65 pruebas automatizadas**, todas en verde el 15 dic 2026 contra DynamoDB Local. No llaman a Pey ni a AWS real.

| Archivo | Pruebas | Cubre |
| --- | --- | --- |
| [`test_shopify_engine.py`](./tests/test_shopify_engine.py) | 23 | Autenticación, aislamiento entre comercios, idempotencia, `pending` → `paid`, retención de 90 días |
| [`test_shopify_hardening.py`](./tests/test_shopify_hardening.py) | 19 | Validación de montos, `orderId` y `shop`; firma Standard Webhooks real |
| [`test_shopify_push.py`](./tests/test_shopify_push.py) | 13 | CoDi Push: cuerpo enviado a Pey, celular, conciliación por transacción, monto exacto |
| [`test_shopify_order_sync.py`](./tests/test_shopify_order_sync.py) | 6 | Marcado del pedido en Shopify: importe exacto, MXN y tienda configurada |
| [`test_shopify_reconcile.py`](./tests/test_shopify_reconcile.py) | 4 | Conciliación con Pey |

Para correrlas, desde la raíz del repositorio. Sin `AWS_ENDPOINT_URL` corren solo las unitarias y las de integración se omiten.

```bash
pip install boto3 -r lambdas/requirements.txt

# DynamoDB Local para las pruebas de integración
docker run -d --name codi-ddb -p 8000:8000 amazon/dynamodb-local -jar DynamoDBLocal.jar -sharedDb -inMemory
export AWS_ENDPOINT_URL=http://127.0.0.1:8000 AWS_ACCESS_KEY_ID=local AWS_SECRET_ACCESS_KEY=local AWS_DEFAULT_REGION=us-east-1
python local/create_tables.py

python -m unittest discover -s tests -p "test_*.py" -v
```

### Backend local con Docker

`local/` levanta el backend completo con DynamoDB Local, sin AWS:

```bash
docker compose -f local/docker-compose.yml up --build
```

La API responde en `http://127.0.0.1:4101`. Una prueba de humo rápida con PowerShell:

```powershell
$API = "http://127.0.0.1:4101"
Invoke-RestMethod -Uri "$API/health"

# Sin llave de comercio: 401
Invoke-WebRequest -Method POST -Uri "$API/charges" -ContentType "application/json" -Body '{"amount":1,"orderId":"5001"}' -UseBasicParsing
```

Con una llave de comercio pero sin llave de Pey, `POST /charges` responde `503`: no hay modo simulado. Estas entradas responden `400`:

- `amount` ≤ 0, no numérico, con más de 2 decimales o mayor a 100000 MXN.
- `orderId` con caracteres fuera de `A-Za-z0-9._-` o de más de 64 caracteres.
- `shop` que no sea `<tienda>.myshopify.com`.

## Evidencia de AWS

Salida real de `aws cloudformation describe-stacks --stack-name codi-gateway-shopify`, tomada el 6 dic 2026, sin ID de cuenta, ARN ni URLs. Estado **UPDATE_COMPLETE** en `us-east-1`; creado el 2026-12-03 a las 23:15:36 UTC y actualizado por última vez el 2026-12-07 a las 01:48:52 UTC.

| Recurso de AWS | Cantidad |
| --- | --- |
| `ApiGatewayV2::Api` · `Stage` | 1 · 1 |
| `ApiGatewayV2::Integration` · `Route` | 3 · 3 |
| `Lambda::Function` · `Permission` | 3 · 3 |
| `DynamoDB::Table` | 4 |
| `SecretsManager::Secret` | 3 |
| `IAM::Role` · `Policy` · `Logs::LogGroup` | 3 · 3 · 3 |

Las tres funciones Lambda, `codi-shopify-create-charge`, `codi-shopify-get-status` y `codi-shopify-webhook-pey`, están en `UPDATE_COMPLETE`.

## Privacidad y datos

La app crea y consulta pedidos, genera su cobro CoDi y los marca pagados. No usa los datos para nada más, no los vende y no los usa para publicidad ni perfiles.

| Dato | Uso |
| --- | --- |
| Identificador del pedido y dominio de la tienda | Relacionar el cobro con el pedido |
| Total, moneda y estado de pago del pedido | Cobrar el importe correcto y marcarlo pagado |
| Identificadores del cobro, del QR y de la transacción de Pey, referencia numérica y concepto | Confirmar y comprobar el pago |

La app no solicita nombre, correo, teléfono ni dirección de los compradores, y no guarda la cuenta bancaria ni la CLABE de quien paga. Cada registro tiene un plazo de conservación fijo:

| Registro | Plazo |
| --- | --- |
| Cobros y claves de idempotencia | Borrado automático 90 días después de crearse; la base de datos puede tardar unos días en eliminarlos |
| Avisos de pago ya procesados | 7 días |
| Registros técnicos del backend | 1 mes |
| Copias de recuperación de la base de datos | Hasta 35 días después del borrado |

Los pedidos que quedan en Shopify se conservan según la configuración de la tienda del comerciante. Los datos pasan por Shopify (pedidos), Amazon Web Services en `us-east-1` (backend, base de datos y demo) y Pey (cobro). Cualquier cambio en los datos tratados, su finalidad o sus plazos se refleja aquí.

## Qué contiene el repositorio

Todo está en carpetas; aparte de este README y de [AGENTS.md](./AGENTS.md) no hace falta leer nada más para entender el proyecto.

```
.
├── README.md · AGENTS.md
├── docs/img/    capturas y logo
├── infra/       AWS CDK: CodiShopifyStack (backend) y CodiShopifyDemoStack (demo)
├── lambdas/     shared/ (código común) · create_charge · get_status · webhook_pey
├── ops/         keys.py (llaves de comercio) · iam/ (políticas) · deploy-live (actualiza el stack vivo)
├── local/       backend en Docker con DynamoDB Local y .env.example
├── demo-prod/   demo pública: web/ (Next.js en Lambda) · sync-secrets.ps1 · tools/build_zip.py
└── tests/       65 pruebas (unitarias y de integración con DynamoDB Local)
```

## Uso de IA

Para este proyecto se usaron herramientas de inteligencia artificial como apoyo en el código, el diseño y la documentación.
