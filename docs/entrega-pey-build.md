# Textos de entrega — CoDi Gateway para Shopify

Borradores para pegar en el Portal de pey.build (descripción ≤ 500 palabras, instrucciones de prueba ≤ 1000, español).

## CoDi Gateway para Shopify

### 1. Nombre y descripción

**CoDi Gateway para Shopify**

**Probado en producción:** un cobro real de $0.01 MXN pagado con una app bancaria el 6 dic 2026 dejó el pedido #1003 de una tienda Shopify como pagado, con la transacción de Pey en su nota y backend real en AWS. También se probó el pago por CoDi push: el pedido #1008 pasó a pagado tras autorizar la solicitud en la app del banco el 13 dic 2026. Demo viva: https://w1dzhisb8k.execute-api.us-east-1.amazonaws.com. **Para usarlo:** despliega el backend con `cdk deploy`, guarda tu llave de Pey, conecta tu app de Shopify, emite tu llave de comercio y pide el cobro de cada pedido al backend. Pasos con comandos en el `README.md` del repositorio.

Pasarela de cobros CoDi (QR Banxico) independiente para tiendas Shopify. El comercio genera un cobro CoDi para una orden en MXN, muestra el código QR al cliente y confirma el pago únicamente cuando el backend verifica el evento firmado por Pey.

**Cómo usa el API de Pey**

1. Crea el cobro con `POST /codi/qr` en MXN usando la llave de API de Pey guardada en AWS Secrets Manager del comercio.
2. Recibe el evento `codi.qr.payment_received` en `POST /webhooks/pey`, verifica su firma con Standard Webhooks (`webhook-id`, `webhook-timestamp`, `webhook-signature`) y lo deduplica por `transactionId`.
3. Al confirmarse el pago, el cobro pasa a `paid` con el `transactionId` verificado y la página de la tienda muestra el comprobante de pago.
4. Con ese pago verificado, el backend marca el pedido como pagado en Shopify (Admin GraphQL `orderMarkAsPaid`) solo si el pedido debe exactamente el importe cobrado, en MXN, y guarda en su nota la transacción de Pey. Los cobros se borran a los 90 días.

**Arquitectura BYO (Bring Your Own Infrastructure)**

Cada comercio despliega `CodiShopifyStack` en su propia cuenta AWS con AWS CDK (HTTP API Gateway, Lambdas Python 3.12, 4 tablas DynamoDB `codi-shopify-*`, Secrets Manager) y emite su llave de comercio (`cgshp_live_…`) vía CLI. Como ejemplo incluye una página Next.js que usa Server Actions como proxy, de modo que la llave de comercio y las URLs nunca llegan al navegador. No hay modo simulado: sin llave de Pey, el cobro responde `503`.

**Todo el proyecto se despliega con CDK:** `CodiShopifyStack` (API, Lambdas, tablas y secretos) y `CodiShopifyDemoStack` (la página de demostración: imagen de contenedor construida por CDK, Lambda y API Gateway HTTP) salen de `cdk deploy --all`. No hay servicios fuera de AWS.

Para este proyecto se usaron herramientas de inteligencia artificial como apoyo en el código, el diseño y la documentación.

---

## Instrucciones de prueba · Shopify

Requisito: Docker. Los comandos corren desde la raíz del repositorio.

**Pruebas automatizadas**

- **CoDi Gateway para Shopify (backend):** `python -m unittest discover -s tests -p "test_*.py"` (65 pruebas).

Las pruebas de integración usan DynamoDB Local y no llaman a Pey ni a AWS real.

**Entorno local**

La carpeta `local/` de cada proyecto levanta DynamoDB Local y su backend.

- `GET /health` de cada backend responde `200`.
- Crear un cobro sin llave de comercio responde `401`.
- Crear un cobro sin llave de Pey configurada responde `503` y no simula ningún pago.

**Demo pública con una tienda de desarrollo de Shopify**

https://w1dzhisb8k.execute-api.us-east-1.amazonaws.com

1. Revise «Lo que la tienda y el backend responden ahora mismo»: en ese momento la página consulta la tienda de Shopify y el backend de producción (app instalada con permisos de pedidos, moneda MXN, llave de comercio aceptada, peticiones sin llave rechazadas con 401, aviso de pago sin firma rechazado con 401).
2. En «El entregable», descargue el ZIP. La página muestra su SHA-256 y la lista de archivos.
3. En «Pedidos en la tienda de Shopify» puede ver pedidos reales de la tienda y su estado. Prueba de extremo a extremo ya hecha: los pedidos #1003 y #1004 (6 dic 2026) pasaron de pendiente a pagado tras un cobro CoDi real de $0.01 MXN cada uno; sus notas guardan las transacciones de Pey 01M970PAYDK0S5QXRD2TPQZWH8 y 01M979NDT6MY9FCP4A564GWXZN.
4. Opcional, mueve dinero real: elija «Pago CoDi QR», pulse «Pagar con CoDi QR», escanee el QR con una app bancaria con CoDi y pague $0.01 MXN. La página consulta el estado sola y, cuando Shopify marca el pedido como pagado, muestra la transacción de Pey. No hay devoluciones. El QR dura 10 minutos y la creación de pedidos tiene límite de frecuencia.

Alcance: no es un método de pago dentro del checkout nativo de Shopify, que requiere aprobación como Payments Partner. La página crea el pedido con la Admin API y queda pendiente hasta que se confirma el cobro.

**Instalarlo en una tienda propia**

1. Despliegue el backend con AWS CDK (`CodiShopifyStack`) y cargue la llave de Pey y el secreto del webhook en Secrets Manager.
2. Cree una app en el Dev Dashboard de Shopify con permisos de pedidos, instálela y guarde sus credenciales en el secreto `…-shopify-admin` del backend.
3. Emita su llave de comercio (`cgshp_`) y envíe el número y el dominio de cada pedido al crear su cobro.

Guía completa: el `README.md` del repositorio.

---

## Componentes previos y de terceros

Todo el código de este proyecto se creó durante el Periodo de Construcción.

| Entregable | Componente | Uso |
| --- | --- | --- |
| CoDi Gateway para Shopify | boto3, requests, standardwebhooks (pip) | Backend Lambda y verificación de firma |
| CoDi Gateway para Shopify | aws-cdk-lib, constructs (pip) | Infraestructura CDK (`CodiShopifyStack`) |
| Demo pública de Shopify | Next.js, React, qrcode y server-only (npm); tipografías Schibsted Grotesk e IBM Plex Mono | Página desplegada con CDK en AWS Lambda |

Los entornos locales (DynamoDB Local, FastAPI, uvicorn, WordPress y MySQL en Docker) son herramientas de desarrollo y no forman parte de los entregables.

En este proyecto se usaron herramientas de inteligencia artificial como apoyo en el código, el diseño y la documentación.
