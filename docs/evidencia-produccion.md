# Evidencia de producción — CoDi Gateway para Shopify

Salida real de `aws cloudformation` sobre el backend desplegado, el 6 dic 2026. Se omiten el ID de cuenta, los ARN y las URLs. Cualquiera con acceso a la cuenta puede repetirla: `aws cloudformation describe-stacks --stack-name codi-gateway-shopify`.

## Shopify: `codi-gateway-shopify`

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

## Capturas

Las capturas de la consola de AWS, del panel de Pey y de la app del banco están en la sección «Las pruebas por dentro» del [README](../README.md#las-pruebas-por-dentro).

## Pago por CoDi push

Cobro real de $0.01 MXN pedido desde la demo pública con la forma de pago «Solicitud en mi app del banco», el 13 dic 2026, contra el stack `codi-gateway-shopify` ya actualizado.

| Dato | Valor |
| --- | --- |
| Pedido de Shopify | **#1008**, creado a las 23:50 (CDMX) |
| Resultado | De *Pago pendiente* a **Pagado**, marcado por el backend |
| Transacción de Pey | `01M9SHMXE27FM1BWEKJ2GT2A1E` |

Se comprueba en la tabla «Pedidos en la tienda de Shopify» de la demo, que lee la tienda en vivo.
