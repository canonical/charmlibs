# Copyright 2024 Canonical
# See LICENSE file for licensing details.
"""This file defines the schema for the provider side of the cloudflared-route interface.

It defines one model, `ProviderAppData`.
"""

from pydantic import BaseModel, ConfigDict, Field, IPvAnyAddress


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


class ProviderAppData(_BareStringDatabag):
    """Provider app data schema for the cloudflared-route interface."""

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "tunnel_token_secret_id": "secret://59060ecc-0495-4a80-8006-5f1fc13fd783/csn5caau557j9bojn7rg",
                    "nameserver": "1.1.1.1",
                },
            ]
        }
    )

    tunnel_token_secret_id: str = Field(
        description=(
            "The ID of a Juju secret that has the cloudflared tunnel token under the "
            "`tunnel-token` key."
        ),
        title="Tunnel token secret ID",
        examples=["secret://59060ecc-0495-4a80-8006-5f1fc13fd783/csn5caau557j9bojn7rg"],
    )
    nameserver: IPvAnyAddress | None = Field(
        default=None,
        description=(
            "The IPv4 or IPv6 address of the DNS nameserver that the cloudflared tunnel uses. "
            "If it's not set, the tunnel uses the system's default nameserver."
        ),
        title="Nameserver",
        examples=["1.1.1.1", "10.152.183.10", "2606:4700:4700::1111"],
    )


ProviderUnitData = None
RequirerAppData = None
RequirerUnitData = None
