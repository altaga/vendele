#!/usr/bin/env python3
"""CoDi Gateway para Shopify — AWS CDK entry point."""

import aws_cdk as cdk

from stacks.shopify_stack import CodiShopifyStack

app = cdk.App()

CodiShopifyStack(
    app,
    "CodiShopifyStack",
    stack_name="codi-gateway-shopify",
    description="CoDi payment gateway for Shopify (Pey API) — serverless AWS backend",
)

app.synth()
