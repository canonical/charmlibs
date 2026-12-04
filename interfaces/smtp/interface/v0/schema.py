# Copyright 2023 Canonical
# See LICENSE file for licensing details.
"""This file defines the schema for the provider side of the smtp interface.

It defines one model, `ProviderAppData`.
"""

import json
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator


class _BareStringDatabag(BaseModel):
    """Base class for relation data models that don't JSON encode all entries."""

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


class TransportSecurity(str, Enum):
    """Represent the transport security values."""

    NONE = "none"
    STARTTLS = "starttls"
    TLS = "tls"


class AuthType(str, Enum):
    """Represent the auth type values."""

    NONE = "none"
    NOT_PROVIDED = "not_provided"
    PLAIN = "plain"


class ProviderAppData(_BareStringDatabag):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "host": "example.com",
                    "port": "587",
                    "user": "example_user",
                    "password_id": "secret://59060ecc-0495-4a80-8006-5f1fc13fd783/123213123123123123123",
                    "auth_type": "plain",
                    "transport_security": "tls",
                    "domain": "example.com",
                    "skip_ssl_verify": "False",
                },
            ]
        }
    )

    host: str = Field(
        min_length=1,
        description="The hostname or IP address of the outgoing SMTP relay.",
        title="Host",
        examples=["example.com"],
    )
    port: int = Field(
        ge=1,
        le=65536,
        description="The port of the outgoing SMTP relay.",
        title="Port",
        examples=[25, 587, 465],
    )
    user: str | None = Field(
        default=None,
        description="The user to authenticate with the SMTP relay as.",
        title="User",
        examples=["some_user"],
    )
    password: str | None = Field(
        default=None,
        description="SMTP password. Populated instead of password_id when secrets are not supported.",
        title="Password",
        examples=["somepasswd"],
    )
    password_id: str | None = Field(
        default=None,
        description="Juju secret ID for the SMTP password. Populated instead of password when secrets are supported.",
        title="Password ID",
        examples=["secret://59060ecc-0495-4a80-8006-5f1fc13fd783/123213123123123123123"],
    )
    auth_type: AuthType = Field(
        description="The type used to authenticate with the SMTP relay.",
        title="Auth type",
        examples=[AuthType.NONE],
    )
    transport_security: TransportSecurity = Field(
        description="The security protocol to use for the SMTP relay.",
        title="Transport security",
        examples=[TransportSecurity.NONE],
    )
    domain: str | None = Field(
        default=None,
        description="The MAIL FROM domain for the outgoing email.",
        title="Domain",
        examples=["example.com"],
    )
    skip_ssl_verify: bool = Field(
        default=False,
        description="Whether to skip verifying the SMTP relay's certificate. Written as `True` or `False`.",
        title="Skip SSL verify",
        examples=[False, True],
    )
    smtp_sender: str | None = Field(
        default=None,
        description="The email address to send notifications from.",
        title="SMTP sender",
        examples=["no-reply@example.com"],
    )
    recipients: list[str] | None = Field(
        default=None,
        description="The email addresses to send notifications to, as a JSON list.",
        title="Recipients",
        examples=[["ops@example.com"]],
    )

    _load_recipients = field_validator("recipients", mode="before")(_load_json)

    @field_serializer("port", "skip_ssl_verify")
    def _dump_str(self, value: int | bool) -> str:
        # The library writes these with `str()`.
        return str(value)

    @field_serializer("recipients")
    def _dump_recipients(self, value: list[str] | None) -> str | None:
        return None if value is None else json.dumps(value)


ProviderUnitData = None
RequirerAppData = None
RequirerUnitData = None
