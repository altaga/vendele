# Acuerdo de privacidad y protección de datos — CoDi Gateway para Shopify

> **Borrador.** No es asesoría legal. Tiene efecto solo cuando quien opera la app lo revisa, completa los datos de abajo y lo adopta con el comerciante.

| | |
| --- | --- |
| Operador de la app | ______________________ |
| Contacto de privacidad | ______________________ |
| Comerciante | ______________________ |
| Fecha de adopción | ______________________ |

## 1. Finalidad

La app crea y consulta pedidos en la tienda del comerciante, genera el cobro CoDi (QR) de cada pedido y marca el pedido como pagado cuando se confirma el pago. Los datos no se usan para nada más, no se venden y no se usan para publicidad, perfiles ni decisiones automatizadas sobre personas.

## 2. Datos que se tratan

| Dato | Uso |
| --- | --- |
| Identificador del pedido y dominio de la tienda | Relacionar el cobro con el pedido |
| Total, moneda y estado de pago del pedido | Cobrar el importe correcto y marcarlo pagado |
| Identificadores del cobro, del QR y de la transacción de Pey, referencia numérica y concepto | Confirmar y comprobar el pago |

La app no solicita nombre, correo, teléfono ni dirección de los compradores, y no guarda la cuenta bancaria ni la CLABE de quien paga.

## 3. Conservación y borrado

| Registro | Plazo |
| --- | --- |
| Cobros y claves de idempotencia | Se marcan para borrado automático 90 días después de crearse. La base de datos puede tardar unos días en eliminarlos |
| Avisos de pago ya procesados | 7 días |
| Registros técnicos del backend | 1 mes |
| Copias de recuperación de la base de datos | Hasta 35 días después del borrado |

Los pedidos que quedan en Shopify se conservan según la configuración de la tienda del comerciante.

## 4. Dónde se tratan y quién interviene

| Proveedor | Función |
| --- | --- |
| Shopify | Pedidos de la tienda |
| Amazon Web Services (región `us-east-1`, Estados Unidos) | Backend y base de datos |
| Pey | Generación del cobro CoDi y confirmación del pago |
| Vercel | Página de demostración, cuando se utiliza |

Cuando el comerciante instala el backend en su propia cuenta de AWS, los registros quedan en esa cuenta y bajo su control.

## 5. Seguridad

- Conexiones cifradas con HTTPS y datos cifrados en reposo en AWS.
- Llaves guardadas en el servidor; la llave de comercio se almacena solo como hash.
- Avisos de pago aceptados solo con firma válida.
- Cada comercio puede consultar únicamente sus propios cobros.

## 6. Derechos y obligaciones

- El comerciante puede pedir al operador copia o borrado de los registros de sus cobros, y puede retirar la app y revocar su llave en cualquier momento.
- El operador avisará al comerciante sin demora indebida si detecta un acceso no autorizado a estos datos.
- El comerciante es responsable de informar a sus compradores conforme a la ley que le aplique.
- Un cambio en los datos tratados, la finalidad o los plazos requiere actualizar este acuerdo.
