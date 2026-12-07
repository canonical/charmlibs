"""This file defines the schemas for the provider and requirer sides of the `fiveg_f1` interface."""

import json
from typing import Any

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    IPvAnyAddress,
    conlist,
    field_serializer,
    field_validator,
)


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


class PLMNConfig(BaseModel):
    """Model representing the configuration for a PLMN."""

    mcc: str = Field(
        description="The Mobile Country Code.",
        examples=["001", "208", "302"],
        pattern=r"^[0-9][0-9][0-9]$",
    )
    mnc: str = Field(
        description="The Mobile Network Code.",
        examples=["01", "001", "999"],
        pattern=r"^[0-9][0-9][0-9]?$",
    )
    sst: int = Field(
        description="The Slice/Service Type of the network slice.",
        examples=[1, 2, 3, 4],
        ge=0,
        le=255,
    )
    sd: int | None = Field(
        description="The Slice Differentiator of the network slice. `null` if the slice has none.",
        default=None,
        examples=[1],
        ge=0,
        le=16777215,
    )


class ProviderAppData(_BareStringDatabag):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "f1_ip_address": "192.168.70.132",
                    "f1_port": "2153",
                    "tac": "1",
                    "plmns": '[{"mcc": "001", "mnc": "01", "sst": 1, "sd": 1}]',
                },
            ]
        }
    )

    f1_ip_address: IPvAnyAddress = Field(
        description="The IP address of the CU's network interface for F1 traffic.",
        examples=["192.168.70.132"],
    )
    f1_port: int = Field(
        description="The port that the CU uses for F1 traffic.",
        examples=[2153],
    )
    tac: int = Field(
        description="The Tracking Area Code that the CU is configured with.",
        examples=[1],
        ge=1,
        le=16777215,
    )
    plmns: conlist(PLMNConfig, min_length=1) = Field(
        description="The PLMNs (Public Land Mobile Networks) that the CU serves, as a JSON list.",
        examples=[[{"mcc": "001", "mnc": "01", "sst": 1, "sd": 1}]],
    )

    @field_validator("plmns", mode="before")
    @classmethod
    def _load_plmns(cls, value: Any) -> Any:
        if not isinstance(value, str):
            return value  # The __init__ argument was already decoded.
        return json.loads(value)

    @field_serializer("plmns")
    def _dump_plmns(self, value: list[PLMNConfig]) -> str:
        return json.dumps([plmn.model_dump() for plmn in value])

    @field_serializer("f1_ip_address", "f1_port", "tac")
    def _dump_str(self, value: object) -> str:
        return str(value)


class RequirerAppData(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {"f1_port": "2152"},
            ]
        }
    )

    f1_port: int = Field(
        description="The port that the DU uses for F1 traffic.",
        examples=[2152],
    )


ProviderUnitData = None
RequirerUnitData = None
