# Véndele para Shopify

<p align="center"><img src="./docs/img/logo.svg" width="96" alt="Véndele"></p>

<h3 align="center">Tu cliente paga con CoDi desde la app de su banco<br>y el pedido de Shopify pasa solo de <i>Pago pendiente</i> a <i>Pagado</i>.</h3>

<p align="center"><sub>Hackatón México 2026 · Bounty Shopify · API de Pey · AWS CDK &nbsp;·&nbsp; Humanos: este README &nbsp;·&nbsp; Agentes de IA: <a href="./AGENTS.md">AGENTS.md</a></sub></p>

## 🔗 Fast links

- **VIDEO DEMO:** [youtu.be/QG-A9n2OuMg](https://youtu.be/QG-A9n2OuMg)
- **DEMO EN VIVO (sin login):** [w1dzhisb8k.execute-api.us-east-1.amazonaws.com](https://w1dzhisb8k.execute-api.us-east-1.amazonaws.com/)
- **CÓMO CUMPLE LOS REQUISITOS:** [ir a la tabla](#cómo-cumple-los-requisitos)
- **PAGOS REALES:** [evidencia en producción](#probado-en-producción)
- **CÓDIGO:** [`infra/stacks/`](./infra/stacks/) (AWS CDK) · [`lambdas/`](./lambdas/) · [`tests/`](./tests/)
- **PARA AGENTES DE IA:** [AGENTS.md](./AGENTS.md)

En el código y en la demo el proyecto aparece con su nombre interno, **CoDi Gateway para Shopify** (`codi-gateway-shopify`).

## Qué se hizo

Una tienda Shopify en México que acepta transferencias tiene que revisar a mano si ya le pagaron y a qué pedido corresponde cada pago. **Véndele elimina esa revisión:** el cliente paga con CoDi desde la app de su banco y el pedido de Shopify se marca como pagado solo, con la transacción de Pey anotada.

```mermaid
flowchart LR
  A(["🛒 La tienda pide<br/>un cobro"]) --> B["💳 CoDi QR o Push<br/><i>API de Pey</i>"]
  B --> C["📱 El cliente paga<br/>desde su banco"]
  C --> D["🔔 Pey avisa<br/><i>webhook firmado</i>"]
  D --> E["🧠 Véndele valida<br/><i>firma y monto exacto</i>"]
  E --> F(["✅ Pedido de Shopify<br/><b>Pagado</b>"])

  classDef start fill:#7c3aed,stroke:#3b0764,stroke-width:2px,color:#ffffff,font-weight:bold
  classDef step fill:#f3e8ff,stroke:#7c3aed,stroke-width:2px,color:#2e1065
  classDef done fill:#2e1065,stroke:#a78bfa,stroke-width:3px,color:#ffffff,font-weight:bold
  class A start
  class B,C,D,E step
  class F done
  linkStyle default stroke:#7c3aed,stroke-width:2px
```

Se construyeron tres piezas: un **backend serverless en AWS**, definido por completo con AWS CDK, que habla con Pey y con Shopify; la **integración con Shopify**, que marca el pedido; y una **demo pública** que cobra de verdad y muestra todo funcionando.

## Cómo cumple los requisitos

Cada requisito del hackatón y del bounty, la forma en que Véndele lo cumple y dónde comprobarlo:

| Requisito | Cómo lo cumple Véndele | Evidencia |
| --- | --- | --- |
| **Integración real con el API de Pey** | Crea cobros CoDi por QR (`POST /codi/qr`) y por Push al celular (`POST /codi/pn`) | [`lambdas/shared/pey.py`](./lambdas/shared/pey.py) |
| **Reaccionar al resultado del pago** | Recibe los webhooks `codi.qr` y `codi.pn.payment_received`, verifica su firma y marca el pedido | [`lambdas/webhook_pey/handler.py`](./lambdas/webhook_pey/handler.py) |
| **Ambiente productivo, dinero real** | Pedidos #1003, #1004 (QR) y #1008 (Push) pagados con una app bancaria | [Probado en producción](#probado-en-producción) |
| **Integración con Shopify** (bounty) | Marca el pedido con `orderMarkAsPaid` de la Admin API y anota la transacción | [`lambdas/shared/shopify.py`](./lambdas/shared/shopify.py) |
| **Infraestructura en AWS con CDK** | Dos stacks de AWS CDK en Python; nada creado a mano en la consola | [`infra/stacks/`](./infra/stacks/) |
| **Demo pública** | Página sin login que cobra $0.01 MXN real y muestra el pedido pasar a *Pagado* | [Demo en vivo](https://w1dzhisb8k.execute-api.us-east-1.amazonaws.com/) |

La tabla resume; las secciones siguientes muestran la prueba de cada fila.

## Probado en producción

Funciona hoy contra el backend real en AWS, el API real de Pey y una tienda real de Shopify de desarrollo. Todos los cobros son de $0.01 MXN, reales, pagados con una app bancaria.

| Pedido | Forma de pago | Transacción de Pey | Fecha |
| --- | --- | --- | --- |
| **#1003** | QR | `01M970PAYDK0S5QXRD2TPQZWH8` | 6 dic 2026 |
| **#1004** | QR | `01M979NDT6MY9FCP4A564GWXZN` | 6 dic 2026 |
| **#1008** | Push (autorizado en la app del banco) | `01M9SHMXE27FM1BWEKJ2GT2A1E` | 13 dic 2026 |

Los tres pasaron de *Pago pendiente* a **Pagado** sin que nadie tocara Shopify. La demo muestra en vivo estos y los demás pedidos pagados de la tienda (#1005, #1007 y #1010).

**Compruébalo en 2 minutos:** abre la [demo](https://w1dzhisb8k.execute-api.us-east-1.amazonaws.com/), elige *Pago CoDi QR*, pulsa *Pagar con CoDi QR*, escanea el QR y paga un centavo. La página muestra el pedido pasando a *Pagado*. El cargo es real y no se devuelve.

![La demo en producción](./docs/img/demo-pagina.png)

*La demo pública. Arriba, el botón que crea el pedido y el QR. Abajo, los pedidos de la tienda y su estado en Shopify.*

La misma página ofrece el código completo para descargar, con su SHA-256, y cada vez que se abre comprueba contra producción que todo responde:

![Pedido #1003 pagado, con su transacción de Pey, y las comprobaciones del backend](./docs/img/demo-pedido-pagado.png)

*La app instalada con permisos de pedidos, la tienda en MXN, la llave del comercio aceptada, y el rechazo con 401 sin llave o sin firma.*

### Las pruebas por dentro

Capturas reales del 6 dic 2026, con el ID de cuenta y las URLs tapados. Cada una responde una pregunta distinta.

**¿Está desplegado en AWS?** El stack `codi-gateway-shopify` de CloudFormation, creado por AWS CDK, está en `UPDATE_COMPLETE`:

![CloudFormation](./docs/img/aws-cloudformation.png)

**¿Es código real?** Las 3 funciones Lambda del proyecto, en Python 3.12:

![Lambda](./docs/img/aws-lambda.png)

**¿Guarda los pagos?** La tabla de cobros en DynamoDB: los dos cobros pagados llevan su transacción de Pey y los dos sin pagar siguen en `pending`:

![DynamoDB](./docs/img/aws-dynamodb.png)

**¿Lo ve el comerciante?** A la izquierda, los pedidos en el admin de Shopify; a la derecha, el #1004 con la nota que escribió Véndele:

<table>
  <tr>
    <td><img src="./docs/img/shopify-pedidos.png" alt="Pedidos en el admin de Shopify"></td>
    <td><img src="./docs/img/shopify-pedido-1004.png" alt="Pedido #1004 con la nota del backend"></td>
  </tr>
</table>

**¿Se movió dinero de verdad?** Las mismas transacciones aparecen en el panel de Pey:

![Transacciones en el panel de Pey](./docs/img/pey-transacciones.png)

En el panel se ven las transacciones de este proyecto (`01M979NDT6MY9FCP4A564GWXZN` y `01M970PAYDK0S5QXRD2TPQZWH8`); lo demás está tapado. Del otro lado, la app del banco de quien pagó muestra el mismo cargo:

<p align="center"><img src="./docs/img/banco.png" alt="El cargo de $0.01 en la app del banco" width="260"></p>
<p align="center"><sub>La app bancaria con el cobro CoDi de $0.01 MXN.</sub></p>

## Cómo está hecho

Véndele es un backend serverless que cada comercio despliega en **su propia cuenta de AWS**, con su propia llave de Pey. El navegador del cliente nunca habla con él: lo llama el servidor de la tienda.

```mermaid
flowchart LR
  Tienda["Servidor de la tienda"] -->|"POST /charges<br/>GET /charges/id"| GW["API Gateway"]
  GW --> L["3 Lambdas<br/>Python 3.12"]
  L -->|"crea el cobro"| Pey["API de Pey"]
  Pey -->|"webhook firmado"| L
  L --> DDB[(DynamoDB)]
  L -->|"orderMarkAsPaid"| Shopify["Shopify<br/>Admin API"]
  SM["Secrets Manager<br/>llaves de Pey y Shopify"] -.-> L
```

### AWS CDK

Toda la infraestructura es código, escrito con **AWS CDK en Python**, y se despliega con un solo comando, `cdk deploy --all`.

| Stack | Archivo | Qué crea |
| --- | --- | --- |
| `CodiShopifyStack` | [`shopify_stack.py`](./infra/stacks/shopify_stack.py) | API Gateway HTTP, 3 Lambdas, 4 tablas de DynamoDB, 3 secretos y un rol de IAM con mínimo privilegio por función |
| `CodiShopifyDemoStack` | [`demo_stack.py`](./infra/stacks/demo_stack.py) | La demo pública: Next.js en una Lambda de contenedor detrás de un API Gateway HTTP |

Así, la demo y el backend que se ven funcionando son exactamente lo que define el código del repositorio.

### Integración con Pey

Véndele usa cuatro partes del API de Pey, cada una con un propósito:

- **`POST /codi/qr`:** crea el cobro con QR que el cliente escanea.
- **`POST /codi/pn`:** CoDi Push; la solicitud llega a la app del banco del cliente. El celular solo viaja a Pey y nunca se guarda.
- **Webhooks `payment_received`:** el aviso de pago, que solo se acepta con una firma Standard Webhooks válida.
- **`GET /transaction`:** la conciliación. Si el aviso no llega, Véndele le pregunta a Pey, como máximo una vez cada 15 s, y exige estado `PAID` y el monto exacto.

### Integración con Shopify

Cuando el pago queda confirmado, Véndele llama a `orderMarkAsPaid` de la Admin API de Shopify y escribe en la nota del pedido la transacción de Pey. Solo lo hace si el pedido es de la tienda configurada, debe exactamente el importe cobrado y está en MXN.

### Por qué es confiable

Cada falla termina en un rechazo, nunca en un pago inventado:

| Situación | Resultado |
| --- | --- |
| El monto pagado no es exactamente el del pedido | El pedido no se marca |
| El aviso de Pey no trae una firma válida | Se rechaza con `401` |
| El mismo pago llega dos veces | Se procesa una sola vez |
| No hay llave de Pey configurada | `503`; no existe un modo simulado |
| Otro comercio pide un cobro ajeno | `404`, como si no existiera |

Las llaves de Pey, el secreto del webhook y las credenciales de Shopify viven en AWS Secrets Manager; ni el código ni el navegador las ven.

## Pruebas

**65 pruebas automatizadas**, todas en verde el 15 dic 2026. Cubren cada regla del backend sin mover dinero.

| Archivo | Pruebas | Qué comprueba |
| --- | --- | --- |
| [`test_shopify_engine.py`](./tests/test_shopify_engine.py) | 23 | Llaves, aislamiento entre comercios, cobros que no se repiten |
| [`test_shopify_hardening.py`](./tests/test_shopify_hardening.py) | 19 | Validación de entradas y firma real de los webhooks |
| [`test_shopify_push.py`](./tests/test_shopify_push.py) | 13 | CoDi Push de punta a punta y monto exacto |
| [`test_shopify_order_sync.py`](./tests/test_shopify_order_sync.py) | 6 | El pedido de Shopify se marca solo cuando debe |
| [`test_shopify_reconcile.py`](./tests/test_shopify_reconcile.py) | 4 | Conciliación con Pey |

Se corren desde la raíz con `python -m unittest discover -s tests -p "test_*.py"`. Sin una base de datos de prueba, las 12 de integración se omiten y las demás corren igual.

## Cómo lo usa un comercio

Un comercio pone en marcha Véndele en cinco pasos, todos en su propia cuenta:

1. **Despliega el backend** con AWS CDK: `cdk deploy CodiShopifyStack` desde `infra/`.
2. **Guarda su llave de Pey** y el secreto del webhook en AWS Secrets Manager.
3. **Registra en Pey** la `WebhookUrl` que entrega el despliegue.
4. **Conecta su tienda:** crea una app de Shopify con permisos de pedidos y guarda sus credenciales en AWS.
5. **Emite su llave de comercio** con `python ops/keys.py issue` y, desde su servidor, pide el cobro de cada pedido con `POST /charges`.

La demo en [`demo-prod/web`](./demo-prod/web) es un ejemplo completo del lado de la tienda: crea el pedido, pide el cobro, muestra el QR y espera el pago.

> [!NOTE]
> **Alcance.** Véndele es un backend que la tienda llama con su llave de comercio. No es un botón dentro del checkout nativo de Shopify, que exige ser Shopify Payments Partner.

## Qué contiene el repositorio

```
.
├── infra/       AWS CDK: CodiShopifyStack (backend) y CodiShopifyDemoStack (demo)
├── lambdas/     create_charge · get_status · webhook_pey · shared/ (Pey, Shopify, conciliación)
├── tests/       65 pruebas
├── demo-prod/   la demo pública (Next.js en Lambda)
├── ops/         llaves de comercio y políticas de IAM
└── docs/img/    capturas
```

## Uso de IA

Para este proyecto se usaron herramientas de inteligencia artificial como apoyo en el código, el diseño y la documentación.
