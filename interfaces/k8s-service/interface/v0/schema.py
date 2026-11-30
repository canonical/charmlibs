"""This file defines the schemas for the provider and requirer sides of the k8s-service interface.

There are two formats in use. Charms that use `serialized-data-interface`
(SDI) write `_supported_versions` and a YAML-encoded `data`. Charms that
use the `k8s_service_info` library write `name` and `port`.
"""

from typing import Annotated, Any

import yaml
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

_SUPPORTED_VERSIONS_DESCRIPTION = (
    'The SDI schema versions that this side supports. Only `v1` exists.'
    ' Only written by charms that use SDI. A YAML list on the wire.'
)


def _load_yaml(value: Any) -> Any:
    return yaml.safe_load(value) if isinstance(value, str) else value


_SupportedVersions = Annotated[list[str] | None, BeforeValidator(_load_yaml)]


class ServiceData(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    service_name: str = Field(
        alias='service-name',
        description='The name of the Kubernetes Service, with its namespace.',
        title='Service name',
        examples=['kfp-api.kubeflow'],
    )
    service_port: str = Field(
        alias='service-port',
        description='The port of the Kubernetes Service.',
        title='Service port',
        examples=['8888'],
    )


class ProviderAppData(BaseModel):
    model_config = ConfigDict(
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
        }
    )

    supported_versions: _SupportedVersions = Field(
        default=None,
        alias='_supported_versions',
        description=_SUPPORTED_VERSIONS_DESCRIPTION,
        title='Supported versions',
        examples=[['v1']],
    )
    data: Annotated[ServiceData | None, BeforeValidator(_load_yaml)] = Field(
        default=None,
        description=(
            'The Kubernetes Service. Only written by charms that use SDI.'
            ' A YAML mapping on the wire.'
        ),
        title='Service data',
        examples=[{'service-name': 'kfp-api.kubeflow', 'service-port': '8888'}],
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


class RequirerAppData(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            'examples': [
                {
                    '_supported_versions': '- v1\n',
                },
            ]
        }
    )

    supported_versions: _SupportedVersions = Field(
        default=None,
        alias='_supported_versions',
        description=_SUPPORTED_VERSIONS_DESCRIPTION,
        title='Supported versions',
        examples=[['v1']],
    )


ProviderUnitData = None
RequirerUnitData = None
