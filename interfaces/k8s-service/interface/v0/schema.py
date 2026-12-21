"""This file defines the schemas for the provider and requirer sides of the k8s-service interface.

There are two formats in use. Charms that use `serialized-data-interface`
(SDI) write `_supported_versions` and a YAML-encoded `data`. Charms that
use the `k8s_service_info` library write `name` and `port`.
"""

from pydantic import BaseModel, ConfigDict, Field

_SUPPORTED_VERSIONS_DESCRIPTION = (
    'The SDI schema versions that this side supports, as a YAML list. Only `v1` exists.'
    ' Only written by charms that use SDI.'
)


class _BareStringDatabag:
    @staticmethod
    def __juju_decoder__(value: str) -> str:
        """Pass Juju's string through unmodified."""
        return value

    @staticmethod
    def __juju_encoder__(value: str | None) -> str:
        """Convert `None` to "", erasing the value; return other values unmodified."""
        return '' if value is None else value


class ProviderAppData(_BareStringDatabag, BaseModel):
    """The provider's app data."""

    model_config = ConfigDict(
        validate_by_name=True,
        json_schema_extra={
            'examples': [
                {
                    '_supported_versions': '- v1\n',
                    'data': "service-name: kfp-api.kubeflow\nservice-port: '8888'\n",
                },
                {
                    'name': 'metadata-grpc-service',
                    'port': '8080',
                },
            ]
        },
    )

    supported_versions: str | None = Field(
        default=None,
        alias='_supported_versions',
        description=_SUPPORTED_VERSIONS_DESCRIPTION,
        title='Supported versions',
        examples=['- v1\n'],
    )
    data: str | None = Field(
        default=None,
        description=(
            'The Kubernetes Service, as a YAML mapping with two strings:'
            ' `service-name`, the name of the Service with its namespace,'
            ' and `service-port`, its port.'
            ' Only written by charms that use SDI.'
        ),
        title='Service data',
        examples=["service-name: kfp-api.kubeflow\nservice-port: '8888'\n"],
    )
    name: str | None = Field(
        default=None,
        description=(
            'The name of the Kubernetes Service, as it is in the resource metadata.'
            ' Only written by charms that use the `k8s_service_info` library.'
        ),
        title='Service name',
        examples=['metadata-grpc-service'],
    )
    port: str | None = Field(
        default=None,
        description=(
            'The port of the Kubernetes Service.'
            ' Only written by charms that use the `k8s_service_info` library.'
        ),
        title='Service port',
        examples=['8080'],
    )


class RequirerAppData(_BareStringDatabag, BaseModel):
    """The requirer's app data."""

    model_config = ConfigDict(
        validate_by_name=True,
        json_schema_extra={
            'examples': [
                {
                    '_supported_versions': '- v1\n',
                },
            ]
        },
    )

    supported_versions: str | None = Field(
        default=None,
        alias='_supported_versions',
        description=_SUPPORTED_VERSIONS_DESCRIPTION,
        title='Supported versions',
        examples=['- v1\n'],
    )


ProviderUnitData = None
RequirerUnitData = None
