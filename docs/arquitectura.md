# Arquitectura — CoDi Gateway para Shopify

## Objetivo

Que una tienda Shopify cobre con **CoDi (API Pey)** usando un backend serverless desplegado en la cuenta AWS del propio comercio, y que el pedido quede **marcado como pagado** sin intervención humana. Es un proyecto independiente.

## Vista general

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

El navegador del cliente nunca habla con el backend: lo hace el servidor de la tienda con su llave de comercio.

## Estructura del código

| Carpeta | Rol |
| --- | --- |
| `infra/` | CDK Python (`CodiShopifyStack`): HTTP API con throttling, 3 Lambdas, 4 tablas DynamoDB, 3 secretos, IAM de mínimo privilegio |
| `lambdas/<función>/handler.py` | Un handler delgado por Lambda: valida, llama a `shared/` y responde |
| `lambdas/shared/` | Código común, una sola copia: `auth`, `config`, `ddb`, `pey`, `reconcile`, `response`, `shopify`, `validation` |
| `ops/keys.py` | Emite y revoca llaves de comercio (CLI con las credenciales AWS del comercio, no es un endpoint) |
| `demo-prod/` | Ejemplo completo y demo pública (página Next.js en una Lambda de contenedor con API Gateway, stack `CodiShopifyDemoStack`) |
| `tests/` | Pruebas unitarias y de integración con DynamoDB Local |

Las tres Lambdas se empaquetan juntas (`lambdas/` entero): cada una arranca su propio `handler` e importa `shared.*`.

## Reglas de los módulos

- Cada módulo de `shared/` hace una cosa y no importa handlers.
- Los handlers no contienen reglas de negocio reutilizables; las dejan en `shared/`.
- Todo error externo (Pey, Shopify, DynamoDB) termina en una respuesta genérica; el detalle solo va al log, sin llaves ni cuerpos.

## Modelo de datos

| Tabla | Clave | Uso |
| --- | --- | --- |
| `codi-shopify-Charges` | `chargeId` · GSIs por `numRef` y `peyQrId` | Cobro: `tenantId`, `amount`, `status` (`pending` → `paid`), `qrString`, `transactionId`, estado de Shopify |
| `codi-shopify-ProcessedWebhooks` | `transactionId` · TTL 7 d | Evita procesar dos veces el mismo pago |
| `codi-shopify-ApiKeys` | `keyHash` | Solo el SHA-256 de cada llave `cgshp_live_…`, con `tenantId`, `label` y `revoked` |
| `codi-shopify-Idempotency` | `idempotencyKey` | `tenantId#<Idempotency-Key>`; reintento con mismo monto → `200` repetido, monto distinto → `409` |

Los cobros y las claves de idempotencia se borran a los 90 días (TTL `ttl`). Las tablas de cobros, llaves e idempotencia tienen recuperación a un punto en el tiempo (PITR) y política `RETAIN`.

## Contratos HTTP

| Método | Ruta | Notas |
| --- | --- | --- |
| `POST` | `/charges` | Body: `amount` (MXN), `orderId`, `shop`, `concept`; opcional `method` (`qr` por defecto o `push`) y, para push, `phoneNumber` de 10 dígitos. Cabecera `Idempotency-Key` |
| `GET` | `/charges/{chargeId}` | Estado del cobro; concilia con Pey y sincroniza el pedido |
| `POST` | `/webhooks/pey` | Firma Standard Webhooks obligatoria; sin llave de comercio |

## Pago por push (CoDi push)

Con `method: "push"` el backend llama a `POST /codi/pn` de Pey con el celular del cliente, que recibe la solicitud de pago en la app de su banco. El celular solo viaja a Pey: no se guarda en DynamoDB, no se registra y no se devuelve.

El cobro guarda `method: "push"` y el `transactionId` que Pey asigna (`peyPushId`). El aviso `codi.pn.payment_received` no trae el id de un QR, así que se liga al cobro por el `chargeId` que el backend mandó en la metadata y que Pey devuelve firmada. Solo cuenta si el cobro es de tipo push y el monto coincide exactamente. Si el aviso no llega, `GET /charges/{id}` consulta `GET /transaction/{peyPushId}` y exige estado `PAID`, tipo `API_CODI_PN` y el monto exacto. Un cobro usa una sola forma de pago: un aviso de QR nunca paga un cobro por push ni al revés.

## Cómo se marca el pedido

1. Pey avisa el pago (webhook) o `GET /charges/{id}` lo descubre consultando a Pey (como máximo una vez cada 15 s).
2. El cobro pasa a `paid` con una transición condicional (no se paga dos veces).
3. `shared/shopify.py` pide un token a Shopify (credenciales de la app en Secrets Manager), lee el pedido y llama `orderMarkAsPaid` **solo si** el pedido es de la tienda configurada, debe exactamente el importe cobrado y está en MXN. Anota en el pedido la transacción de Pey.
4. Si Shopify falla, el cobro sigue pagado y se reintenta en la siguiente consulta del cobro (no hay tarea en segundo plano).

## Seguridad

- **Secretos:** llave de Pey, `whsec_` del webhook y credenciales de Shopify viven en Secrets Manager, cargados por el comercio. El stack no contiene valores y la caché en memoria dura 300 s.
- **Autenticación:** llave `cgshp_live_<43>`; sin llave válida o revocada → `401`.
- **Autorización por objeto:** cada cobro guarda su `tenantId`; otro comercio recibe `404`, igual que si no existiera.
- **Webhook de Pey:** firma Standard Webhooks siempre. Sin `whsec_` → `503`; firma inválida → `401`.
- **Falla cerrada:** sin llave de Pey, los cobros responden `503`; sin credenciales de Shopify, los pedidos no se tocan. No hay modo simulado.
- **Sin CORS:** el único cliente es un servidor.
- **Mínimo privilegio:** `get_status` solo puede leer y actualizar un cobro; no crear ni borrar.

## Alcance

Se entrega como backend con llave de comercio (`cgshp_`). No es un método de pago dentro del checkout nativo de Shopify (`payments.offsite.render`): eso requiere aprobación como Shopify Payments Partner y mTLS, y no está construido. Tampoco incluye instalación por OAuth: el comercio crea su app en el Dev Dashboard y guarda sus credenciales en AWS.
