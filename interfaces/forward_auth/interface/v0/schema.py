# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.
"""This file defines the schemas for the provider and requirer sides of `forward_auth`."""

import json
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator


class _BareStringDatabag(BaseModel):
    """Base class for relation data models that don't strictly JSON encode all entries."""

    @staticmethod
    def __juju_decoder__(value: str) -> str:
        """Pass Juju's string through unmodified to be decoded by individual field validators."""
        return value

    @staticmethod
    def __juju_encoder__(value: str | None) -> str:
        """Convert `None` to "", erasing the value; Ops will error on a non-string."""
        return '' if value is None else value


def _load_json(value: Any) -> Any:
    if not isinstance(value, str):
        return value  # __init__ argument was already deserialized.
    return json.loads(value)


def _dump_json(value: object) -> str | None:
    if value is None:
        return None
    return json.dumps(value)


class ProviderAppData(_BareStringDatabag):
    """The provider's app data."""

    model_config = ConfigDict(
        strict=True,
        json_schema_extra={
            'examples': [
                {
                    'decisions_address': 'http://oauth2-proxy-k8s.mymodel.svc.cluster.local:4180',
                    'app_names': '["myapp", "otherapp"]',
                    'headers': '["X-Auth-Request-User", "X-Auth-Request-Email"]',
                },
                {
                    'decisions_address': 'http://oathkeeper.mymodel.svc.cluster.local:4456/decisions',
                    'app_names': '[]',
                    'headers': '[]',
                },
            ]
        },
    )

    decisions_address: str = Field(
        description=(
            'The address of the endpoint that decides whether a request is authenticated, '
            'which the requirer forwards requests to.'
        ),
        examples=[
            'http://oauth2-proxy-k8s.mymodel.svc.cluster.local:4180',
            'http://oathkeeper.mymodel.svc.cluster.local:4456/decisions',
            'grpc://authorization-service.mymodel.svc.cluster.local:9091',
        ],
    )
    app_names: list[str] = Field(
        description=(
            'The names of the applications that have asked to be protected '
            'by the Identity and Access Proxy, as a JSON list.'
        ),
        examples=[['myapp', 'otherapp'], []],
    )
    headers: list[str] | None = Field(
        default=None,
        description=(
            "The headers to copy from the provider's response to the forwarded request, "
            'as a JSON list.'
        ),
        examples=[['X-Auth-Request-User', 'X-Auth-Request-Email'], []],
    )

    @field_validator('app_names', 'headers', mode='before')
    @classmethod
    def _load_json(cls, value: Any) -> Any:
        return _load_json(value)

    @field_serializer('app_names', 'headers')
    def _dump_json(self, value: object) -> str | None:
        return _dump_json(value)


class RequirerAppData(_BareStringDatabag):
    """The requirer's app data."""

    model_config = ConfigDict(
        strict=True,
        json_schema_extra={
            'examples': [
                {'ingress_app_names': '["myapp", "otherapp"]'},
            ]
        },
    )

    ingress_app_names: list[str] | None = Field(
        default=None,
        description=(
            'The names of the applications that the requirer provides ingress to, as a JSON list.'
        ),
        examples=[['myapp', 'otherapp'], []],
    )

    @field_validator('ingress_app_names', mode='before')
    @classmethod
    def _load_json(cls, value: Any) -> Any:
        return _load_json(value)

    @field_serializer('ingress_app_names')
    def _dump_json(self, value: object) -> str | None:
        return _dump_json(value)


ProviderUnitData = None
RequirerUnitData = None
