#!/usr/bin/env python3
"""CoDi Gateway para Shopify — AWS CDK entry point."""

from pathlib import Path

import aws_cdk as cdk

from stacks.shopify_stack import CodiShopifyStack

app = cdk.App()

CodiShopifyStack(
    app,
    "CodiShopifyStack",
    stack_name="codi-gateway-shopify",
    description="CoDi payment gateway for Shopify (Pey API) — serverless AWS backend",
)

# La demo pública vive en demo-prod/ (no viaja en el ZIP del entregable): solo se despliega si está.
if (Path(__file__).resolve().parents[1] / "demo-prod" / "web").is_dir():
    from stacks.demo_stack import CodiShopifyDemoStack

    CodiShopifyDemoStack(
        app,
        "CodiShopifyDemoStack",
        stack_name="codi-gateway-shopify-demo",
        description="CoDi Gateway Shopify: demo pública (Next.js en Lambda + API Gateway)",
    )

app.synth()
