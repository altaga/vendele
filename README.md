# CoDi Gateway para Shopify

<p align="center"><img src="./docs/img/logo.svg" width="96" alt="CoDi Gateway"></p>

<h3 align="center">Tu cliente escanea un QR, paga con su app del banco<br>y el pedido de Shopify pasa solo de <i>Pago pendiente</i> a <i>Pagado</i>.</h3>

<p align="center"><sub>Hackatón México 2026 · Bounty Shopify &nbsp;·&nbsp; Humanos: este README &nbsp;·&nbsp; Agentes de IA: <a href="./AGENTS.md">AGENTS.md</a></sub></p>

## 🔗 Fast links

- **DEMO EN VIVO:** [w1dzhisb8k.execute-api.us-east-1.amazonaws.com](https://w1dzhisb8k.execute-api.us-east-1.amazonaws.com/)
- **PRUEBAS EN PRODUCCIÓN:** [salta a la evidencia](#probado-en-producción)
- **EN ESTE README:** [Instalación](#instalación) · [API](#api) · [Arquitectura](#cómo-está-hecho) · [Pruebas](#pruebas) · [Evidencia de AWS](#evidencia-de-aws) · [Privacidad](#privacidad-y-datos)
- **CÓDIGO:** [`infra/`](./infra/) · [`lambdas/`](./lambdas/) · [`demo-prod/web/`](./demo-prod/web/) · [`tests/`](./tests/)
- **PARA AGENTES:** [AGENTS.md](./AGENTS.md)

Cada enlace de la demo abre una aplicación real desplegada contra el API real de Pey, no una maqueta.

**Todo en AWS CDK:** dos stacks, `CodiShopifyStack` (backend) y `CodiShopifyDemoStack` (la página de demostración, una Lambda de contenedor detrás de un API Gateway HTTP). Se despliegan con `cdk deploy --all`.

## En 30 segundos

Cobrar con CoDi en una tienda Shopify suele terminar en una revisión manual: ¿ya pagó? ¿cuál pedido era? Este proyecto cierra ese ciclo. El comercio pide un cobro, el cliente paga, Pey avisa con una firma y el backend marca el pedido como pagado, con el número de transacción anotado.

```mermaid
flowchart LR
  A(["🛒 La tienda pide<br/>un cobro"]) --> B["💳 QR de CoDi<br/><i>API de Pey</i>"]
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

El cliente puede pagar de dos formas con CoDi: escaneando el QR, o con una **solicitud en su app del banco** (CoDi push) a partir de su número de celular. Un cobro usa una sola forma, nunca las dos. El celular solo viaja a Pey; no se guarda ni se registra.

Quien marca el pedido es el backend, sin intervención humana, y solo cuando Pey confirmó el pago por el importe exacto, en MXN.

## Probado en producción

Funciona hoy contra el backend real en AWS, el API real de Pey y una tienda real de Shopify de desarrollo.

| Qué | Resultado |
| --- | --- |
| Pedidos | **#1003** y **#1004**, de *Pago pendiente* a **Pagado** |
| Cobros | 2 de $0.01 MXN **reales**, pagados con una app bancaria el 6 dic 2026 |
| Transacciones de Pey | `01M970PAYDK0S5QXRD2TPQZWH8` (#1003) y `01M979NDT6MY9FCP4A564GWXZN` (#1004); ambas están en la nota del pedido |
| Pago por push | Pedido **#1008**: la demo pidió el cobro a un celular, el pago se autorizó en la app del banco el 13 dic 2026 y el pedido pasó a **Pagado** con la transacción `01M9SHMXE27FM1BWEKJ2GT2A1E` |
| Quién marcó el pedido | El backend, al confirmar el pago con Pey |
| Demo viva | https://w1dzhisb8k.execute-api.us-east-1.amazonaws.com/ |

**Compruébalo en 2 minutos:** abre la demo, elige *Pago CoDi QR*, pulsa *Pagar con CoDi QR*, escanea el QR y paga un centavo. La página muestra el pedido pasando a *Pagado*. El cargo es real y no se devuelve.

![La demo en producción](./docs/img/demo-pagina.png)

*La demo pública. Arriba, el botón que crea el pedido y el QR. Abajo, el pedido pagado y las comprobaciones en vivo.*

![Pedido #1003 pagado, con su transacción de Pey, y las comprobaciones del backend](./docs/img/demo-pedido-pagado.png)

*Cada vez que abres la página consulta la tienda y el backend de verdad: la app instalada, la moneda, la llave aceptada, y que sin llave o sin firma el backend rechaza con 401.*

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

**¿Lo ve el comerciante?** Los pedidos en el admin de Shopify, y el #1004 con la nota que escribió el backend y la línea de tiempo:

![Pedidos de Shopify](./docs/img/shopify-pedidos.png)

![Pedido #1004](./docs/img/shopify-pedido-1004.png)

**¿Se movió dinero de verdad?** Las mismas transacciones en el panel de Pey y en la app del banco:

![Panel de Pey](./docs/img/pey-transacciones.png)

![App del banco](./docs/img/banco.png)

En el panel de Pey se ven las transacciones de este proyecto (`01M979NDT6MY9FCP4A564GWXZN` y `01M970PAYDK0S5QXRD2TPQZWH8`). Lo que no pertenece a él está tapado.

## Cómo está hecho

Un backend serverless en la cuenta de AWS de cada comercio: HTTP API Gateway, tres funciones Lambda en Python 3.12, cuatro tablas de DynamoDB y tres secretos en Secrets Manager, todo definido con AWS CDK. El navegador del cliente nunca habla con el backend: lo hace el servidor de la tienda con su llave de comercio.

```mermaid
flowchart LR
  Tienda["Servidor de la tienda<br/>(ejemplo: demo-prod/web)"] -->|"POST /charges · GET /charges/id"| GW["API Gateway HTTP API"]
  GW --> LC["create_charge"]
  GW --> LS["get_status"]
  GW --> LW["webhook_pey"]
  LC --> Pey["API Pey /codi/qr"]
  Pey -->|codi.qr / codi.pn payment_received| LW
  LC --> DDB[(DynamoDB)]
  LS --> DDB
  LW --> DDB
  LS --> Shopify["Shopify Admin API<br/>orderMarkAsPaid"]
  LW --> Shopify
```

El diagrama muestra las dos formas en que un pago llega al pedido: el aviso firmado de Pey y la consulta del estado, que concilia con Pey a lo más una vez cada 15 segundos.

### Qué posee cada parte

| Parte | Hace | Nunca hace |
| --- | --- | --- |
| **`create_charge`** | Crea el cobro y el QR en Pey, con idempotencia por `Idempotency-Key` | Marca pedidos como pagados |
| **`webhook_pey`** | Verifica la firma Standard Webhooks y marca el cobro como pagado una sola vez | Acepta un aviso sin firma válida |
| **`get_status`** | Devuelve el estado, concilia con Pey y sincroniza el pedido | Crear ni borrar cobros |
| **Pedido de Shopify** | Se marca con `orderMarkAsPaid` | Se toca si es de otra tienda o debe otro importe |

Las llaves de Pey, el secreto del webhook y las credenciales de Shopify viven en Secrets Manager; el stack no contiene ningún valor.

### Pago por push (CoDi push)

Con `method: "push"` el backend llama a `POST /codi/pn` de Pey con el celular del cliente, que recibe la solicitud de pago en la app de su banco. El celular solo viaja a Pey: no se guarda en DynamoDB, no se registra y no se devuelve.

El cobro guarda `method: "push"` y el `transactionId` que Pey asigna (`peyPushId`). El aviso `codi.pn.payment_received` no trae el id de un QR, así que se liga al cobro por el `chargeId` que el backend mandó en la metadata y que Pey devuelve firmada. Solo cuenta si el cobro es de tipo push y el monto coincide exactamente. Si el aviso no llega, `GET /charges/{id}` consulta `GET /transaction/{peyPushId}` y exige estado `PAID`, tipo `API_CODI_PN` y el monto exacto. Un cobro usa una sola forma de pago: un aviso de QR nunca paga un cobro por push ni al revés.

### Cómo se marca el pedido

1. Pey avisa el pago (webhook) o `GET /charges/{id}` lo descubre consultando a Pey (como máximo una vez cada 15 s).
2. El cobro pasa a `paid` con una transición condicional (no se paga dos veces).
3. `shared/shopify.py` pide un token a Shopify (credenciales de la app en Secrets Manager), lee el pedido y llama `orderMarkAsPaid` **solo si** el pedido es de la tienda configurada, debe exactamente el importe cobrado y está en MXN. Anota en el pedido la transacción de Pey.
4. Si Shopify falla, el cobro sigue pagado y se reintenta en la siguiente consulta del cobro (no hay tarea en segundo plano).

### Modelo de datos

| Tabla | Clave | Uso |
| --- | --- | --- |
| `codi-shopify-Charges` | `chargeId` · GSIs por `numRef` y `peyQrId` | Cobro: `tenantId`, `amount`, `status` (`pending` → `paid`), `qrString`, `transactionId`, estado de Shopify |
| `codi-shopify-ProcessedWebhooks` | `transactionId` · TTL 7 d | Evita procesar dos veces el mismo pago |
| `codi-shopify-ApiKeys` | `keyHash` | Solo el SHA-256 de cada llave `cgshp_live_…`, con `tenantId`, `label` y `revoked` |
| `codi-shopify-Idempotency` | `idempotencyKey` | `tenantId#<Idempotency-Key>`; reintento con mismo monto → `200` repetido, monto distinto → `409` |

Los cobros y las claves de idempotencia se borran a los 90 días (TTL `ttl`). Las tablas de cobros, llaves e idempotencia tienen recuperación a un punto en el tiempo (PITR) y política `RETAIN`.

### Seguridad

- **Secretos:** llave de Pey, `whsec_` del webhook y credenciales de Shopify viven en Secrets Manager, cargados por el comercio. El stack no contiene valores y la caché en memoria dura 300 s.
- **Autenticación:** llave `cgshp_live_<43>`; sin llave válida o revocada → `401`.
- **Autorización por objeto:** cada cobro guarda su `tenantId`; otro comercio recibe `404`, igual que si no existiera.
- **Webhook de Pey:** firma Standard Webhooks siempre. Sin `whsec_` → `503`; firma inválida → `401`.
- **Falla cerrada:** sin llave de Pey, los cobros responden `503`; sin credenciales de Shopify, los pedidos no se tocan. No hay modo simulado.
- **Sin CORS:** el único cliente es un servidor.
- **Mínimo privilegio:** `get_status` solo puede leer y actualizar un cobro; no crear ni borrar.

### Alcance

Se entrega como backend con llave de comercio (`cgshp_`). No es un método de pago dentro del checkout nativo de Shopify (`payments.offsite.render`): eso requiere aprobación como Shopify Payments Partner y mTLS, y no está construido. Tampoco incluye instalación por OAuth: el comercio crea su app en el Dev Dashboard y guarda sus credenciales en AWS.

## API

| Método | Ruta | Descripción |
| --- | --- | --- |
| `POST` | `/charges` | Crea un cobro (`amount` en MXN, idempotente por `Idempotency-Key`). Por QR por defecto; con `method: "push"` y `phoneNumber` pide el pago a la app del banco |
| `GET` | `/charges/{chargeId}` | Estado del cobro (`pending` → `paid`); concilia con Pey y sincroniza el pedido |
| `POST` | `/webhooks/pey` | Aviso de Pey (firma Standard Webhooks, sin llave de comercio) |

El cuerpo de `POST /charges` lleva `amount` (MXN, hasta 2 decimales, máximo 100000), `orderId`, `shop` y `concept`; opcional `method` y, para push, `phoneNumber` de 10 dígitos.

Las rutas de `/charges` exigen `Authorization: Bearer cgshp_live_…`. Un cobro solo es visible para el comercio que lo creó; otro comercio recibe `404`. Sin llave de Pey los cobros responden `503`, y sin firma válida el webhook responde `401`.

## Instalación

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

El webhook es parte de este proyecto y corre en tu cuenta: `POST /webhooks/pey`, atendido por [`lambdas/webhook_pey`](./lambdas/webhook_pey/handler.py). No pasa por ningún intermediario.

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

**Un ejemplo completo que ya hace todo esto** es la página de la demo: [`demo-prod/web`](./demo-prod/web) (crea el pedido, pide el cobro, muestra el QR y espera el pago). Copia de ahí.

Si algo falta, el sistema no inventa nada: sin llave de Pey responde `503`, sin firma válida el aviso se rechaza con `401`, y un pedido solo se marca como pagado si debe exactamente el importe cobrado, en MXN.

## Pruebas

Necesitan Docker. No llaman a Pey ni a AWS real.

```bash

**Backend local con Docker.**

```bash
docker compose -f local/docker-compose.yml up --build
```

API en http://127.0.0.1:4101/health. Humo con PowerShell:

```powershell
$API = "http://127.0.0.1:4101"
Invoke-RestMethod -Uri "$API/health"

## Evidencia de AWS

Salida real de `aws cloudformation describe-stacks --stack-name codi-gateway-shopify`, tomada el 6 dic 2026, sin ID de cuenta, ARN ni URLs.

- Estado: **UPDATE_COMPLETE**, región us-east-1
- Creado: 2026-12-03T23:15:36 UTC · Última actualización: 2026-12-07T01:48:52 UTC

| Recurso de AWS | Cantidad |
| --- | --- |
| `ApiGatewayV2::Api` | 1 |
| `ApiGatewayV2::Integration` | 3 |
| `ApiGatewayV2::Route` | 3 |
| `ApiGatewayV2::Stage` | 1 |
| `DynamoDB::Table` | 4 |
| `IAM::Policy` | 3 |
| `IAM::Role` | 3 |
| `Lambda::Function` | 3 |
| `Lambda::Permission` | 3 |
| `Logs::LogGroup` | 3 |
| `SecretsManager::Secret` | 3 |

Funciones Lambda:

- `codi-shopify-create-charge` · UPDATE_COMPLETE
- `codi-shopify-get-status` · UPDATE_COMPLETE
- `codi-shopify-webhook-pey` · UPDATE_COMPLETE

## Privacidad y datos

La app crea y consulta pedidos, genera su cobro CoDi y los marca pagados. No usa los datos para nada más, no los vende y no los usa para publicidad ni perfiles.

| Dato | Uso |
| --- | --- |
| Identificador del pedido y dominio de la tienda | Relacionar el cobro con el pedido |
| Total, moneda y estado de pago del pedido | Cobrar el importe correcto y marcarlo pagado |
| Identificadores del cobro, del QR y de la transacción de Pey, referencia numérica y concepto | Confirmar y comprobar el pago |

La app no solicita nombre, correo, teléfono ni dirección de los compradores, y no guarda la cuenta bancaria ni la CLABE de quien paga.

| Registro | Plazo |
| --- | --- |
| Cobros y claves de idempotencia | Se marcan para borrado automático 90 días después de crearse. La base de datos puede tardar unos días en eliminarlos |
| Avisos de pago ya procesados | 7 días |
| Registros técnicos del backend | 1 mes |
| Copias de recuperación de la base de datos | Hasta 35 días después del borrado |

Los pedidos que quedan en Shopify se conservan según la configuración de la tienda del comerciante.

Los datos pasan por Shopify (pedidos), Amazon Web Services en `us-east-1` (backend, base de datos y demo) y Pey (cobro). El cambio de datos tratados, finalidad o plazos se refleja aquí.

## Qué contiene el repositorio

Todo está en carpetas; aparte de este README y de [AGENTS.md](./AGENTS.md) no hace falta leer nada más para entender el proyecto.

```
.
├── README.md · AGENTS.md
├── docs/img/    capturas
├── infra/       CDK (CodiShopifyStack)
├── lambdas/     shared/ (código común) · create_charge · get_status · webhook_pey
├── ops/         keys.py (llaves de comercio) · iam/ (políticas) · deploy-live (actualiza el stack vivo)
├── local/       backend en Docker con DynamoDB Local y .env.example
├── demo-prod/   ejemplo completo y demo pública (Next.js en Lambda, stack `CodiShopifyDemoStack`)
└── tests/       65 pruebas (unitarias y con DynamoDB Local)
```

La demo de [`demo-prod/web`](./demo-prod/web) es un ejemplo completo del lado de la tienda: crea el pedido, pide el cobro, muestra el QR y espera el pago.

## Uso de IA

Para este proyecto se usaron herramientas de inteligencia artificial como apoyo en el código, el diseño y la documentación.
