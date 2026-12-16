# Véndele para Shopify

<p align="center"><img src="./docs/img/logo.svg" width="96" alt="Véndele"></p>

<h3 align="center">Tu cliente paga con CoDi desde la app de su banco<br>y el pedido de Shopify pasa solo de <i>Pago pendiente</i> a <i>Pagado</i>.</h3>

<p align="center"><sub>Hackatón México 2026 · Bounty Shopify · API de Pey · AWS CDK &nbsp;·&nbsp; Humanos: este README &nbsp;·&nbsp; Agentes de IA: <a href="./AGENTS.md">AGENTS.md</a></sub></p>

## 🔗 Fast links

- **VIDEO DEMO:** [youtu.be/QG-A9n2OuMg](https://youtu.be/QG-A9n2OuMg)
- **DEMO EN VIVO (sin login):** [w1dzhisb8k.execute-api.us-east-1.amazonaws.com](https://w1dzhisb8k.execute-api.us-east-1.amazonaws.com/)
- **CÓMO CUMPLE LOS REQUISITOS:** [ir a la tabla](#cómo-cumple-los-requisitos)
- **PAGOS REALES:** [evidencia en producción](#probado-en-producción)
- **INSTALACIÓN CON UN COMANDO:** [AWS CDK](#se-instala-con-un-comando-aws-cdk)
- **CÓDIGO:** [`infra/stacks/`](./infra/stacks/) · [`lambdas/`](./lambdas/) · [`tests/`](./tests/)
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

Se construyeron tres piezas: un **backend serverless en AWS** que habla con Pey y con Shopify, la **integración con Shopify** que marca el pedido, y una **demo pública** que cobra de verdad. Todo se instala con **AWS CDK**, con un solo comando.

## Cómo cumple los requisitos

Cada requisito del hackatón y del bounty, la forma en que Véndele lo cumple y dónde comprobarlo:

| Requisito | Cómo lo cumple Véndele | Evidencia |
| --- | --- | --- |
| **Integración real con el API de Pey** | Crea cobros CoDi por QR (`POST /codi/qr`) y por Push al celular (`POST /codi/pn`) | [`lambdas/shared/pey.py`](./lambdas/shared/pey.py) |
| **Reaccionar al resultado del pago** | Recibe los webhooks `payment_received`, verifica su firma y marca el pedido | [`lambdas/webhook_pey/handler.py`](./lambdas/webhook_pey/handler.py) |
| **Ambiente productivo, dinero real** | Seis pedidos pagados con una app bancaria, por QR y por Push | [Probado en producción](#probado-en-producción) |
| **Integración con Shopify** (bounty) | Marca el pedido con `orderMarkAsPaid` de la Admin API y anota la transacción | [`lambdas/shared/shopify.py`](./lambdas/shared/shopify.py) |
| **Fácil de instalar** | Toda la infraestructura es AWS CDK: un comando la crea en la cuenta del comercio | [`infra/stacks/`](./infra/stacks/) |
| **Demo pública** | Página sin login que cobra $0.01 MXN real y muestra el pedido pasar a *Pagado* | [Demo en vivo](https://w1dzhisb8k.execute-api.us-east-1.amazonaws.com/) |

Las secciones siguientes muestran la prueba de cada fila, con capturas reales.

## Probado en producción

Funciona hoy contra el backend real en AWS, el API real de Pey y una tienda real de Shopify de desarrollo. Todos los cobros son de $0.01 MXN, reales, pagados con una app bancaria.

| Pedido | Forma de pago | Transacción de Pey | Fecha |
| --- | --- | --- | --- |
| **#1003** | QR | `01M970PAYDK0S5QXRD2TPQZWH8` | 6 dic 2026 |
| **#1004** | QR | `01M979NDT6MY9FCP4A564GWXZN` | 6 dic 2026 |
| **#1008** | Push (autorizado en la app del banco) | `01M9SHMXE27FM1BWEKJ2GT2A1E` | 13 dic 2026 |

Los tres pasaron de *Pago pendiente* a **Pagado** sin que nadie tocara Shopify. **Compruébalo en 2 minutos:** abre la [demo](https://w1dzhisb8k.execute-api.us-east-1.amazonaws.com/), elige *Pago CoDi QR*, pulsa *Pagar con CoDi QR*, escanea el QR y paga un centavo. El cargo es real y no se devuelve.

![La demo en producción](./docs/img/demo-pagina.png)

*La demo pública: el botón que crea un pedido real en Shopify y pide su cobro CoDi.*

### Lo que muestra la demo en vivo

Debajo del botón, la página consulta la tienda de Shopify en cada visita. Así se ven hoy sus pedidos: seis pagados con CoDi, cada uno con su transacción de Pey, y dos que nadie pagó y siguen pendientes.

![Pedidos de la tienda Shopify con su estado y su transacción de Pey](./docs/img/demo-pedidos-en-vivo.png)

*Captura del 15 dic 2026. Los pendientes prueban que Véndele no marca nada sin un pago confirmado.*

Cada visita también comprueba contra producción que la tienda y el backend responden como deben:

![Comprobaciones en vivo contra la tienda y el backend](./docs/img/demo-comprobaciones.png)

*La app instalada con permisos de pedidos, la tienda en MXN, la llave del comercio aceptada, y el rechazo con 401 sin llave o sin firma.*

### Las pruebas por dentro

Capturas reales del 6 dic 2026, con el ID de cuenta y las URLs tapados. Cada una responde una pregunta distinta.

**¿Está desplegado en AWS?** El stack `codi-gateway-shopify`, creado por AWS CDK, está en `UPDATE_COMPLETE` en CloudFormation:

![CloudFormation](./docs/img/aws-cloudformation.png)

**¿Es código real?** Las 3 funciones Lambda del proyecto, en Python 3.12:

![Lambda](./docs/img/aws-lambda.png)

**¿Tiene una API pública?** El API Gateway `codi-shopify-api` que atiende a las tiendas y a Pey:

![API Gateway](./docs/img/aws-api-gateway.png)

**¿Guarda los pagos?** La tabla de cobros en DynamoDB: los cobros pagados llevan su transacción de Pey y los que no se pagaron siguen en `pending`:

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

## Se instala con un comando: AWS CDK

Véndele usa **AWS CDK** para que cualquier comercio lo instale sin configurar nada a mano. Toda la infraestructura está escrita como código en Python, y un solo comando la crea completa en la cuenta de AWS del comercio:

```mermaid
flowchart LR
  CMD(["💻 cdk deploy --all"]) --> CF["☁️ AWS CloudFormation"]
  CF --> S1["CodiShopifyStack<br/><i>el backend</i>"]
  CF --> S2["CodiShopifyDemoStack<br/><i>la demo</i>"]
  S1 --> R1["API Gateway"]
  S1 --> R2["3 Lambdas<br/>Python 3.12"]
  S1 --> R3["4 tablas<br/>DynamoDB"]
  S1 --> R4["3 secretos<br/>Secrets Manager"]
  S1 --> R5["Roles IAM<br/>mínimo privilegio"]
  S2 --> R6["Next.js en Lambda<br/>+ API Gateway"]

  classDef cmd fill:#7c3aed,stroke:#3b0764,stroke-width:2px,color:#ffffff,font-weight:bold
  classDef stack fill:#2e1065,stroke:#a78bfa,stroke-width:2px,color:#ffffff
  classDef res fill:#f3e8ff,stroke:#7c3aed,stroke-width:1px,color:#2e1065
  class CMD cmd
  class S1,S2 stack
  class CF,R1,R2,R3,R4,R5,R6 res
```

No hay servidores que mantener, ni recursos creados en la consola, ni pasos que se puedan olvidar. Lo que se ve funcionando en la demo es exactamente lo que define el código:

| Stack | Archivo | Qué crea |
| --- | --- | --- |
| `CodiShopifyStack` | [`shopify_stack.py`](./infra/stacks/shopify_stack.py) | El backend: API Gateway HTTP, 3 Lambdas, 4 tablas de DynamoDB, 3 secretos y un rol de IAM por función |
| `CodiShopifyDemoStack` | [`demo_stack.py`](./infra/stacks/demo_stack.py) | La demo pública: Next.js en una Lambda de contenedor detrás de un API Gateway HTTP |

Como cada comercio lo despliega en su propia cuenta, el dinero, las llaves y los datos nunca pasan por un tercero.

### De cero a cobrar

Después del despliegue, al comercio le quedan cuatro pasos cortos para cobrar su primer pedido:

```mermaid
flowchart LR
  P1["1️⃣ cdk deploy<br/><i>crea el backend</i>"] --> P2["2️⃣ Guarda su llave de Pey<br/><i>Secrets Manager</i>"]
  P2 --> P3["3️⃣ Registra el webhook<br/><i>en Pey</i>"]
  P3 --> P4["4️⃣ Conecta su tienda<br/><i>app de Shopify</i>"]
  P4 --> P5(["5️⃣ Emite su llave<br/>y cobra"])

  classDef step fill:#f3e8ff,stroke:#7c3aed,stroke-width:2px,color:#2e1065
  classDef done fill:#2e1065,stroke:#a78bfa,stroke-width:3px,color:#ffffff,font-weight:bold
  class P1,P2,P3,P4 step
  class P5 done
```

1. **Despliega el backend** con `cdk deploy CodiShopifyStack` desde `infra/`. Al terminar entrega la URL del API y la del webhook.
2. **Guarda su llave de Pey** y el secreto del webhook en AWS Secrets Manager.
3. **Registra en Pey** la URL del webhook para los eventos de pago recibido.
4. **Conecta su tienda:** crea una app de Shopify con permisos de pedidos y guarda sus credenciales en AWS.
5. **Emite su llave de comercio** con `python ops/keys.py issue` y, desde su servidor, pide el cobro de cada pedido con `POST /charges`.

El código completo también se descarga desde la demo, con su huella SHA-256 para comprobar que es el mismo que corre:

![El código descargable desde la demo, con su SHA-256 y la lista de archivos](./docs/img/demo-entregable.png)

*El ZIP trae el backend en AWS CDK, las funciones en Python, las pruebas y la documentación.*

## Cómo está hecho

Véndele es un backend serverless. El navegador del cliente nunca habla con él: lo llama el servidor de la tienda, con una llave de comercio.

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

Las llaves de Pey, el secreto del webhook y las credenciales de Shopify viven en AWS Secrets Manager; ni el código ni el navegador las ven.

### Un pago, paso a paso

El diagrama sigue un cobro real de principio a fin, desde que la tienda lo pide hasta que el pedido queda pagado en Shopify:

```mermaid
sequenceDiagram
  autonumber
  participant T as Tienda
  participant V as Véndele (AWS)
  participant P as Pey
  participant C as Cliente
  participant S as Shopify
  T->>V: POST /charges (pedido y monto)
  V->>P: Crea el cobro CoDi
  P-->>C: QR en pantalla o solicitud en su banco
  C->>P: Paga desde la app del banco
  P->>V: Aviso firmado: pago recibido
  V->>V: Valida firma, monto exacto y que sea nuevo
  V->>S: orderMarkAsPaid + nota con la transacción
  T->>V: GET /charges/{id}
  V-->>T: paid
```

Si el aviso del paso 5 no llega, el paso 8 lo cubre: al consultar el cobro, Véndele le pregunta a Pey (como máximo una vez cada 15 s) y aplica las mismas validaciones. Ningún pago se queda como pendiente.

### Dos formas de pagar: QR y Push

El cliente elige cómo pagar, y Véndele usa una parte distinta del API de Pey para cada forma:

```mermaid
flowchart TB
  Start(["El cliente elige cómo pagar"]) --> Q{"¿Forma de pago?"}
  Q -- "Pago CoDi QR" --> QR["POST /codi/qr<br/><i>la tienda muestra el QR</i>"]
  Q -- "Pago CoDi Push" --> PN["POST /codi/pn<br/><i>la solicitud llega a su banco</i>"]
  QR --> W1["Webhook<br/>codi.qr.payment_received"]
  PN --> W2["Webhook<br/>codi.pn.payment_received"]
  W1 --> OK(["✅ Pedido pagado"])
  W2 --> OK

  classDef step fill:#f3e8ff,stroke:#7c3aed,stroke-width:2px,color:#2e1065
  classDef done fill:#2e1065,stroke:#a78bfa,stroke-width:3px,color:#ffffff,font-weight:bold
  class Q,QR,PN,W1,W2 step
  class Start,OK done
```

Con Push, el celular del cliente solo viaja a Pey y nunca se guarda. Un cobro usa una sola forma: un aviso de QR nunca paga un cobro por Push, ni al revés. Si el aviso no llega, la conciliación con `GET /transaction` exige estado `PAID` y el monto exacto.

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

Cada una de estas reglas está cubierta por las pruebas automatizadas.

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
