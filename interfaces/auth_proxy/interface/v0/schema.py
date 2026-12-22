"""This file defines the schemas for the provider and requirer sides of the `auth_proxy` interface."""

import json
from typing import Any

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, field_serializer, field_validator


class _BareStringDatabag(BaseModel):
    """Base class for relation data models that don't strictly JSON encode all entries."""

    @staticmethod
    def __juju_decoder__(value: str) -> str:
        """Pass Juju's string through unmodified to be decoded by individual field validators."""
        return value

    @staticmethod
    def __juju_encoder__(value: str | None) -> str:
        """Convert `None` to "", erasing the value; Ops will error on a non-string."""
        return "" if value is None else value


def _load_json(value: Any) -> Any:
    if not isinstance(value, str):
        return value  # __init__ argument was already deserialized.
    return json.loads(value)


def _dump_json(value: object) -> str | None:
    if value is None:
        return None
    # The URLs are Pydantic URL objects, which JSON can't encode directly.
    return json.dumps(value, default=str)


class RequirerAppData(_BareStringDatabag):
    """The requirer's app data."""

    model_config = ConfigDict(
        strict=True,
        json_schema_extra={
            "examples": [
                {
                    "protected_urls": '["https://10.64.140.43/model-myapp", "https://ingress.example.com/model-myapp"]',
                    "headers": '["X-Auth-Request-User", "X-Auth-Request-Email"]',
                    "allowed_endpoints": '["welcome", "about/app"]',
                    "authenticated_emails": '["alice@example.com"]',
                    "authenticated_email_domains": '["example.com"]',
                    "app_name": "myapp",
                },
                {
                    "protected_urls": '["https://ingress.example.com/model-myapp"]',
                    "headers": '["X-User"]',
                    "allowed_endpoints": "[]",
                },
            ]
        },
    )

    protected_urls: list[AnyHttpUrl] = Field(
        description="The externally accessible URLs of the requirer (its ingress URLs) that the Identity and Access Proxy protects, as a JSON list.",
        examples=[["https://ingress.example.com/model-myapp"], []],
    )
    allowed_endpoints: list[str] = Field(
        description="The paths under the protected URLs that don't need authentication, as a JSON list.",
        examples=[["welcome", "about/app"], []],
    )
    headers: list[str] = Field(
        description="The headers to set on requests after a successful authentication, as a JSON list. Which headers are supported depends on the provider: `oauth2-proxy-k8s` supports `X-Auth-Request-User`, `X-Auth-Request-Groups`, `X-Auth-Request-Email`, and `X-Auth-Request-Preferred-Username`, and `oathkeeper` supports `X-User`, `X-Email`, and `X-Name`.",
        examples=[["X-Auth-Request-User", "X-Auth-Request-Email"], ["X-User"], []],
    )
    authenticated_emails: list[str] | None = Field(
        default=None,
        description="The email addresses of the users that are allowed access, as a JSON list.",
        examples=[["alice@example.com"], []],
    )
    authenticated_email_domains: list[str] | None = Field(
        default=None,
        description="The email domains of the users that are allowed access, as a JSON list.",
        examples=[["example.com"], []],
    )
    app_name: str | None = Field(
        default=None,
        description="The name of the requirer application.",
        examples=["myapp"],
    )

    @field_validator(
        "protected_urls",
        "allowed_endpoints",
        "headers",
        "authenticated_emails",
        "authenticated_email_domains",
        mode="before",
    )
    @classmethod
    def _load_json(cls, value: Any) -> Any:
        return _load_json(value)

    @field_serializer(
        "protected_urls",
        "allowed_endpoints",
        "headers",
        "authenticated_emails",
        "authenticated_email_domains",
    )
    def _dump_json(self, value: object) -> str | None:
        return _dump_json(value)


ProviderAppData = None
ProviderUnitData = None
RequirerUnitData = None
