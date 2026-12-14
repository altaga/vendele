"""Punto de entrada de CDK para actualizar el stack que ya está desplegado.

El stack vivo tiene nombres fijos (secretos) que el código del repositorio no declara.
Desplegar sin ellos reemplazaría los secretos. Este archivo los reproduce sin cambiar el stack.
Lo usa ops/deploy-live.ps1.
"""

import sys
import types
from pathlib import Path

import aws_cdk as cdk
import importlib
from aws_cdk import aws_secretsmanager as sm

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "infra"))
mod = importlib.import_module("stacks.shopify_stack")
name = "codi-gateway-shopify"
suffix = {"PeyApiKeySecret": "pey-api", "PeyWebhookSecret": "pey-webhook", "ShopifyAdminSecret": "shopify-admin"}


class Overlay(types.SimpleNamespace):
    """Un módulo de CDK con algunos constructores sustituidos."""

    def __init__(self, base, **overrides):
        super().__init__(**overrides)
        self._base = base

    def __getattr__(self, attr):
        return getattr(self._base, attr)


mod.secretsmanager = Overlay(sm, Secret=lambda s, i, **k: sm.Secret(s, i, secret_name=f"{name}-{suffix[i]}", **k))

app = cdk.App()
mod.CodiShopifyStack(app, "CodiShopifyStack", stack_name=name, description="CoDi payment gateway for Shopify (Pey API) — serverless AWS backend")
app.synth()
