"""DynamoDB resource that works on AWS and DynamoDB Local."""

from __future__ import annotations

import os

import boto3


def resource():
    # Sin región fija: boto3 toma AWS_REGION (Lambda) o AWS_DEFAULT_REGION y falla explícito si no hay ninguna.
    kwargs: dict = {}
    endpoint = os.environ.get("AWS_ENDPOINT_URL")
    if endpoint:
        kwargs["endpoint_url"] = endpoint
        kwargs["aws_access_key_id"] = os.environ.get("AWS_ACCESS_KEY_ID", "local")
        kwargs["aws_secret_access_key"] = os.environ.get(
            "AWS_SECRET_ACCESS_KEY", "local"
        )
    return boto3.resource("dynamodb", **kwargs)
