# CoDi Gateway para Shopify

<p align="center"><img src="./docs/img/logo.svg" width="96" alt="CoDi Gateway"></p>

<h3 align="center">Tu cliente escanea un QR, paga con su app del banco<br>y el pedido de Shopify pasa solo de <i>Pago pendiente</i> a <i>Pagado</i>.</h3>

<p align="center"><sub>Hackatón México 2026 · Bounty Shopify &nbsp;·&nbsp; Humanos: este README &nbsp;·&nbsp; Agentes de IA: <a href="./AGENTS.md">AGENTS.md</a></sub></p>

## 🔗 Fast links

- **DEMO EN VIVO:** [w1dzhisb8k.execute-api.us-east-1.amazonaws.com](https://w1dzhisb8k.execute-api.us-east-1.amazonaws.com/)
- **PRUEBAS EN PRODUCCIÓN:** [salta a la evidencia](#probado-en-producción)
- **DOCUMENTOS:** [Arquitectura](./docs/arquitectura.md) · [Prueba](./docs/prueba.md) · [Instalación](./docs/instalacion.md) · [Evidencia de AWS](./docs/evidencia-produccion.md) · [Privacidad](./docs/acuerdo-privacidad.md) · [Textos de entrega](./docs/entrega-pey-build.md)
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

## API

| Método | Ruta | Descripción |
| --- | --- | --- |
| `POST` | `/charges` | Crea un cobro (`amount` en MXN, idempotente por `Idempotency-Key`). Por QR por defecto; con `method: "push"` y `phoneNumber` pide el pago a la app del banco |
| `GET` | `/charges/{chargeId}` | Estado del cobro (`pending` → `paid`); concilia con Pey y sincroniza el pedido |
| `POST` | `/webhooks/pey` | Aviso de Pey (firma Standard Webhooks, sin llave de comercio) |

Las rutas de `/charges` exigen `Authorization: Bearer cgshp_live_…`. Un cobro solo es visible para el comercio que lo creó; otro comercio recibe `404`. Sin llave de Pey los cobros responden `503`, y sin firma válida el webhook responde `401`.

## Qué contiene el repositorio

Todo está en carpetas; aparte de este README y de [AGENTS.md](./AGENTS.md) no hace falta leer nada más para entender el proyecto.

```
.
├── README.md · AGENTS.md
├── docs/        arquitectura, prueba, instalación, evidencia de AWS, privacidad, textos de entrega e img/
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
