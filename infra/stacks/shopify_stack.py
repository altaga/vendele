"""CDK stack: API Gateway HTTP API + Lambdas + DynamoDB (codi-shopify-*).

Packaging: each lambda folder is an asset. Run once before deploy (no Docker):
  pip install -r requirements.txt -t .
inside each lambda dir that has requirements.txt.
"""

from pathlib import Path

import aws_cdk as cdk
from aws_cdk import (
    CfnOutput,
    Duration,
    RemovalPolicy,
    aws_apigatewayv2 as apigwv2,
    aws_apigatewayv2_integrations as integrations,
    aws_dynamodb as dynamodb,
    aws_lambda as _lambda,
    aws_logs as logs,
    aws_secretsmanager as secretsmanager,
)
from constructs import Construct

LAMBDAS_DIR = Path(__file__).resolve().parents[2] / "lambdas"


class CodiShopifyStack(cdk.Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        charges_table = dynamodb.Table(
            self,
            "ChargesTable",
            table_name="codi-shopify-Charges",
            partition_key=dynamodb.Attribute(
                name="chargeId", type=dynamodb.AttributeType.STRING
            ),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            removal_policy=RemovalPolicy.RETAIN,
            point_in_time_recovery_specification=dynamodb.PointInTimeRecoverySpecification(
                point_in_time_recovery_enabled=True
            ),
            time_to_live_attribute="ttl",  # los cobros se borran a los 90 días
        )
        charges_table.add_global_secondary_index(
            index_name="numRef-index",
            partition_key=dynamodb.Attribute(
                name="numRef", type=dynamodb.AttributeType.STRING
            ),
        )
        charges_table.add_global_secondary_index(
            index_name="peyQrId-index",
            partition_key=dynamodb.Attribute(
                name="peyQrId", type=dynamodb.AttributeType.STRING
            ),
        )

        processed_webhooks_table = dynamodb.Table(
            self,
            "ProcessedWebhooksTable",
            table_name="codi-shopify-ProcessedWebhooks",
            partition_key=dynamodb.Attribute(
                name="transactionId", type=dynamodb.AttributeType.STRING
            ),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            removal_policy=RemovalPolicy.DESTROY,
            time_to_live_attribute="ttl",
        )

        # Llaves de comercio: hash SHA-256 por comercio; la llave en claro nunca se guarda.
        api_keys_table = dynamodb.Table(
            self,
            "ApiKeysTable",
            table_name="codi-shopify-ApiKeys",
            partition_key=dynamodb.Attribute(
                name="keyHash", type=dynamodb.AttributeType.STRING
            ),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            removal_policy=RemovalPolicy.RETAIN,
            point_in_time_recovery_specification=dynamodb.PointInTimeRecoverySpecification(
                point_in_time_recovery_enabled=True
            ),
        )

        # Claves de idempotencia de pagos (por comercio + Idempotency-Key / orderId).
        # Expiran junto con el cobro (90 días); mientras viven, evitan cobros duplicados.
        idempotency_table = dynamodb.Table(
            self,
            "IdempotencyTable",
            table_name="codi-shopify-Idempotency",
            time_to_live_attribute="ttl",
            partition_key=dynamodb.Attribute(
                name="idempotencyKey", type=dynamodb.AttributeType.STRING
            ),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            removal_policy=RemovalPolicy.RETAIN,
            point_in_time_recovery_specification=dynamodb.PointInTimeRecoverySpecification(
                point_in_time_recovery_enabled=True
            ),
        )

        # Secretos de Pey: el stack crea los contenedores SIN valor. El comercio carga la
        # llave real en su cuenta (aws secretsmanager put-secret-value). Nada en el template.
        pey_secret = secretsmanager.Secret(
            self,
            "PeyApiKeySecret",
            description="CoDi Gateway Shopify: llave de API de Pey (cargar manualmente)",
        )
        webhook_secret = secretsmanager.Secret(
            self,
            "PeyWebhookSecret",
            description="CoDi Gateway Shopify: secreto whsec_ del webhook de Pey (cargar manualmente)",
        )

        # Credenciales de la app en la tienda (JSON: shop, clientId, clientSecret). Sin un
        # valor válido, el cobro funciona y los pedidos de Shopify no se tocan.
        shopify_secret = secretsmanager.Secret(
            self,
            "ShopifyAdminSecret",
            description="CoDi Gateway Shopify: credenciales de la app para marcar pedidos (cargar manualmente)",
        )

        shared_env = {
            "CHARGES_TABLE": charges_table.table_name,
            "PROCESSED_WEBHOOKS_TABLE": processed_webhooks_table.table_name,
            "API_KEYS_TABLE": api_keys_table.table_name,
            "IDEMPOTENCY_TABLE": idempotency_table.table_name,
            "PEY_API_BASE": "https://api.pey.mx",
            "PEY_SECRET_ID": pey_secret.secret_name,
            "PEY_WEBHOOK_SECRET_ID": webhook_secret.secret_name,
            "SHOPIFY_SECRET_ID": shopify_secret.secret_name,
        }

        def _make_lambda(name: str, handler_dir: str, timeout: int = 15) -> _lambda.Function:
            log_group = logs.LogGroup(
                self,
                f"{name}Logs",
                log_group_name=f"/aws/lambda/codi-shopify-{name}",
                retention=logs.RetentionDays.ONE_MONTH,
                removal_policy=RemovalPolicy.DESTROY,
            )
            return _lambda.Function(
                self,
                f"{name}Lambda",
                function_name=f"codi-shopify-{name}",
                runtime=_lambda.Runtime.PYTHON_3_12,
                handler=f"{handler_dir}.handler.handler",
                # Un solo paquete para las tres funciones: cada carpeta aporta su handler
                # y todas importan el código común de shared/.
                code=_lambda.Code.from_asset(str(LAMBDAS_DIR), exclude=["__pycache__", "*.pyc", ".venv"]),
                environment=shared_env,
                timeout=Duration.seconds(timeout),
                memory_size=256,
                log_group=log_group,
            )

        create_charge_fn = _make_lambda("create-charge", "create_charge")
        webhook_pey_fn = _make_lambda("webhook-pey", "webhook_pey", timeout=25)
        get_status_fn = _make_lambda("get-status", "get_status", timeout=25)

        charges_table.grant_read_write_data(create_charge_fn)
        charges_table.grant_read_write_data(webhook_pey_fn)
        # Consulta de estado + conciliación: leer un cobro y actualizarlo, nada de crear ni borrar.
        charges_table.grant(get_status_fn, "dynamodb:GetItem", "dynamodb:UpdateItem")
        processed_webhooks_table.grant_read_write_data(webhook_pey_fn)
        idempotency_table.grant_read_write_data(create_charge_fn)

        # Autenticación: solo lectura de llaves, y solo en las rutas que autentican.
        api_keys_table.grant_read_data(create_charge_fn)
        api_keys_table.grant_read_data(get_status_fn)

        # Secretos de Pey: cada función solo lee el que necesita.
        pey_secret.grant_read(create_charge_fn)
        pey_secret.grant_read(get_status_fn)
        webhook_secret.grant_read(webhook_pey_fn)
        shopify_secret.grant_read(webhook_pey_fn)
        shopify_secret.grant_read(get_status_fn)

        # Sin CORS: el único cliente es el BFF del comercio (servidor a servidor).
        api = apigwv2.HttpApi(
            self,
            "CodiShopifyApi",
            api_name="codi-shopify-api",
        )
        # Throttling en el stage por defecto (protección contra abuso / API4:2023).
        if api.default_stage is not None:
            cfn_stage = api.default_stage.node.default_child
            if isinstance(cfn_stage, apigwv2.CfnStage):
                cfn_stage.default_route_settings = apigwv2.CfnStage.RouteSettingsProperty(
                    throttling_burst_limit=100,
                    throttling_rate_limit=50,
                )

        api.add_routes(
            path="/charges",
            methods=[apigwv2.HttpMethod.POST],
            integration=integrations.HttpLambdaIntegration(
                "CreateChargeIntegration", create_charge_fn
            ),
        )
        api.add_routes(
            path="/webhooks/pey",
            methods=[apigwv2.HttpMethod.POST],
            integration=integrations.HttpLambdaIntegration(
                "WebhookPeyIntegration", webhook_pey_fn
            ),
        )
        api.add_routes(
            path="/charges/{chargeId}",
            methods=[apigwv2.HttpMethod.GET],
            integration=integrations.HttpLambdaIntegration(
                "GetStatusIntegration", get_status_fn
            ),
        )

        CfnOutput(self, "ApiUrl", value=api.url or "", description="HTTP API base URL")
        CfnOutput(
            self,
            "WebhookUrl",
            value=f"{api.url}webhooks/pey",
            description="Pey webhook callback URL",
        )
        CfnOutput(
            self,
            "PeyApiKeySecretName",
            value=pey_secret.secret_name,
            description="Secreto para la llave de API de Pey",
        )
        CfnOutput(
            self,
            "PeyWebhookSecretName",
            value=webhook_secret.secret_name,
            description="Secreto para el whsec_ del webhook de Pey",
        )
        CfnOutput(
            self,
            "ShopifyAdminSecretName",
            value=shopify_secret.secret_name,
            description="Secreto para las credenciales de la app de Shopify",
        )
