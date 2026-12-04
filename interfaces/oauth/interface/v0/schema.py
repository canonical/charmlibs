# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

"""This file defines the schemas for the provider and requirer sides of the `oauth` interface."""

import json
from enum import Enum
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, Strict, field_serializer, field_validator


class GrantType(str, Enum):
    """The OAuth 2.0 grant types that a client can use."""

    AUTHORIZATION_CODE = 'authorization_code'
    CLIENT_CREDENTIALS = 'client_credentials'
    REFRESH_TOKEN = 'refresh_token'  # noqa: S105
    DEVICE_CODE = 'urn:ietf:params:oauth:grant-type:device_code'


class TokenEndpointAuthMethod(str, Enum):
    """The ways that a client can authenticate with the token endpoint."""

    CLIENT_SECRET_BASIC = 'client_secret_basic'  # noqa: S105
    CLIENT_SECRET_POST = 'client_secret_post'  # noqa: S105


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
                    'issuer_url': 'https://example.com/mymodel-hydra',
                    'authorization_endpoint': 'https://example.com/mymodel-hydra/oauth2/auth',
                    'token_endpoint': 'https://example.com/mymodel-hydra/oauth2/token',
                    'introspection_endpoint': (
                        'http://hydra.mymodel.svc.cluster.local:4445/admin/oauth2/introspect'
                    ),
                    'userinfo_endpoint': 'https://example.com/mymodel-hydra/userinfo',
                    'jwks_endpoint': 'https://example.com/mymodel-hydra/.well-known/jwks.json',
                    'scope': 'openid profile email phone',
                    'jwt_access_token': 'True',
                    'groups': 'groups',
                    'client_id': '07b5e6b2-5c5b-4a3e-9f2e-3c1d2b6a7f10',
                    'client_secret_id': 'secret://59060ecc-0495-4a80-8006-5f1fc13fd783/1ou9idxgecii2pb9cqez',
                },
                {
                    'issuer_url': 'https://idp.example.com',
                    'authorization_endpoint': 'https://idp.example.com/oauth2/auth',
                    'token_endpoint': 'https://idp.example.com/oauth2/token',
                    'introspection_endpoint': 'https://idp.example.com/admin/oauth2/introspect',
                    'userinfo_endpoint': 'https://idp.example.com/userinfo',
                    'jwks_endpoint': 'https://idp.example.com/.well-known/jwks.json',
                    'scope': 'openid profile email phone',
                    'jwt_access_token': 'False',
                    'ca_chain': (
                        '["-----BEGIN CERTIFICATE-----\\nMIIB...\\n-----END CERTIFICATE-----"]'
                    ),
                },
            ]
        },
    )

    issuer_url: str = Field(
        description="The OpenID Connect identity provider's issuer URL.",
        examples=['https://example.com/mymodel-hydra'],
    )
    authorization_endpoint: str = Field(
        description="The URL of the OpenID Connect identity provider's authorization endpoint.",
        examples=['https://example.com/mymodel-hydra/oauth2/auth'],
    )
    token_endpoint: str = Field(
        description="The URL of the OpenID Connect identity provider's token endpoint.",
        examples=['https://example.com/mymodel-hydra/oauth2/token'],
    )
    introspection_endpoint: str = Field(
        description="The URL of the OpenID Connect identity provider's introspection endpoint.",
        examples=['http://hydra.mymodel.svc.cluster.local:4445/admin/oauth2/introspect'],
    )
    userinfo_endpoint: str = Field(
        description="The URL of the OpenID Connect identity provider's userinfo endpoint.",
        examples=['https://example.com/mymodel-hydra/userinfo'],
    )
    jwks_endpoint: str = Field(
        description="The URL of the OpenID Connect identity provider's JWKS endpoint.",
        examples=['https://example.com/mymodel-hydra/.well-known/jwks.json'],
    )
    scope: str = Field(
        description=(
            'The scopes that the OpenID Connect identity provider supports, separated by spaces.'
        ),
        examples=['openid profile email phone'],
    )
    client_id: str | None = Field(
        default=None,
        description="The ID of the requirer's client.",
        examples=['07b5e6b2-5c5b-4a3e-9f2e-3c1d2b6a7f10'],
    )
    client_secret_id: str | None = Field(
        default=None,
        description=(
            "The ID of the Juju secret that holds the client's secret, under the `secret` key."
        ),
        examples=['secret://59060ecc-0495-4a80-8006-5f1fc13fd783/1ou9idxgecii2pb9cqez'],
    )
    groups: str | None = Field(
        default=None,
        description="The name of the claim that has the user's groups.",
        examples=['groups'],
    )
    ca_chain: list[str] | None = Field(
        default=None,
        description=(
            "The CA certificates that the provider's certificates are signed with, "
            'as a JSON list of PEM strings.'
        ),
        examples=[['-----BEGIN CERTIFICATE-----\nMIIB...\n-----END CERTIFICATE-----']],
    )
    jwt_access_token: bool | None = Field(
        default=None,
        description=(
            'Whether the access tokens that the provider issues are JWTs. Written '
            'as `True` or `False`.'
        ),
        examples=[True, False],
        strict=False,
    )

    @field_validator('ca_chain', mode='before')
    @classmethod
    def _load_json(cls, value: Any) -> Any:
        return _load_json(value)

    @field_serializer('ca_chain')
    def _dump_json(self, value: object) -> str | None:
        return _dump_json(value)

    @field_serializer('jwt_access_token')
    def _dump_bool(self, value: bool | None) -> str | None:
        return None if value is None else str(value)


class RequirerAppData(_BareStringDatabag):
    """The requirer's app data."""

    model_config = ConfigDict(
        strict=True,
        json_schema_extra={
            'examples': [
                {
                    'redirect_uri': 'https://example.com/mymodel-myapp/callback',
                    'audience': '[]',
                    'scope': 'openid email',
                    'grant_types': '["authorization_code"]',
                    'token_endpoint_auth_method': 'client_secret_basic',
                },
                {
                    'redirect_uri': (
                        '["https://example.com/callback", "https://other.example.com/callback"]'
                    ),
                    'audience': '["myapp"]',
                    'scope': 'openid profile',
                    'grant_types': '["authorization_code", "refresh_token"]',
                    'token_endpoint_auth_method': 'client_secret_post',
                },
                {
                    'audience': '[]',
                    'scope': 'openid',
                    'grant_types': '["client_credentials"]',
                    'token_endpoint_auth_method': 'client_secret_basic',
                },
            ]
        },
    )

    redirect_uri: str | list[str] | None = Field(
        default=None,
        description=(
            "The client's redirect URI, or a JSON list of them. "
            'Required when the client uses the `authorization_code` grant type.'
        ),
        examples=[
            'https://example.com/mymodel-myapp/callback',
            ['https://example.com/callback', 'https://other.example.com/callback'],
        ],
    )
    audience: list[str] = Field(
        description='The audiences that the client can request for its tokens, as a JSON list.',
        examples=[[], ['myapp']],
    )
    scope: str = Field(
        description=(
            "The scopes that the client wants to use, from the provider's "
            'supported scopes, separated by spaces.'
        ),
        examples=['openid email', 'openid profile email phone'],
    )
    # The JSON list holds each grant type as a string, which needs converting to the enum.
    grant_types: list[Annotated[GrantType, Strict(False)]] = Field(
        description='The grant types that the client wants to use, as a JSON list.',
        examples=[
            [GrantType.AUTHORIZATION_CODE],
            [GrantType.AUTHORIZATION_CODE, GrantType.REFRESH_TOKEN],
            [GrantType.CLIENT_CREDENTIALS],
        ],
    )
    token_endpoint_auth_method: TokenEndpointAuthMethod = Field(
        description='How the client authenticates with the token endpoint.',
        examples=[
            TokenEndpointAuthMethod.CLIENT_SECRET_BASIC,
            TokenEndpointAuthMethod.CLIENT_SECRET_POST,
        ],
        strict=False,
    )
    client_id: str | None = Field(
        default=None,
        description=(
            "The ID of the client, if the requirer sets one. Hydra doesn't use it, because it"
            ' creates the client and assigns its ID itself.'
        ),
        examples=['myapp-client'],
    )

    @field_validator('redirect_uri', mode='before')
    @classmethod
    def _load_redirect_uri(cls, value: Any) -> Any:
        # A single URI is written as a bare string, and several as a JSON list.
        if isinstance(value, str) and value.startswith('['):
            return json.loads(value)
        return value

    @field_validator('audience', 'grant_types', mode='before')
    @classmethod
    def _load_json(cls, value: Any) -> Any:
        return _load_json(value)

    @field_serializer('redirect_uri')
    def _dump_redirect_uri(self, value: str | list[str] | None) -> str | None:
        return _dump_json(value) if isinstance(value, list) else value

    @field_serializer('audience', 'grant_types')
    def _dump_json(self, value: object) -> str | None:
        return _dump_json(value)


ProviderUnitData = None
RequirerUnitData = None
