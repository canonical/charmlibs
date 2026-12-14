# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.
"""This file defines the schemas for the provider and requirer sides of the `hydra_endpoints` interface."""

from pydantic import BaseModel, ConfigDict, Field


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


class ProviderAppData(_BareStringDatabag):
    """The provider's app data."""

    model_config = ConfigDict(
        strict=True,
        json_schema_extra={
            "examples": [
                {
                    "admin_endpoint": "http://hydra.mymodel.svc.cluster.local:4445",
                    "public_endpoint": "http://hydra.mymodel.svc.cluster.local:4444",
                },
                {
                    "admin_endpoint": "https://hydra.example.com",
                    "public_endpoint": "https://hydra.example.com",
                },
            ]
        },
    )

    admin_endpoint: str = Field(
        description="The URL of Hydra's admin API.",
        examples=["http://hydra.mymodel.svc.cluster.local:4445", "https://hydra.example.com"],
    )
    public_endpoint: str = Field(
        description="The URL of Hydra's public API.",
        examples=["http://hydra.mymodel.svc.cluster.local:4444", "https://hydra.example.com"],
    )


ProviderUnitData = None
RequirerAppData = None
RequirerUnitData = None
