# Copyright 2026 Canonical Ltd.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Schema for the relation data of the `gateway_metadata` interface.

Each of `ProviderAppData`, `ProviderUnitData`, `RequirerAppData` and `RequirerUnitData`
is a Pydantic model for that part of the relation data, or `None` if nothing is written to it.
"""

from __future__ import annotations

import json
import typing

import pydantic

# What istio-ingress-k8s publishes when it's deployed as `istio-ingress-k8s` in the
# `kubeflow` model. Its Gateway workload's Deployment and ServiceAccount are named after the
# application, with `-istio` added.
_ISTIO_INGRESS = {
    'namespace': 'kubeflow',
    'gateway_name': 'istio-ingress-k8s',
    'deployment_name': 'istio-ingress-k8s-istio',
    'service_account': 'istio-ingress-k8s-istio',
}
# What envoy-ingress-k8s publishes when it's deployed as `envoy-ingress` in the `ingress`
# model. All four names are the same.
_ENVOY_INGRESS = {
    'namespace': 'ingress',
    'gateway_name': 'envoy-ingress',
    'deployment_name': 'envoy-ingress',
    'service_account': 'envoy-ingress',
}


def _encode(value: object) -> str:
    # The library writes compact JSON, with no spaces after the separators.
    return json.dumps(value, separators=(',', ':'), ensure_ascii=False)


class GatewayMetadata(pydantic.BaseModel):
    """The Kubernetes resources that make up the provider's Gateway workload."""

    namespace: str = pydantic.Field(
        description=(
            'The Kubernetes namespace that the Gateway and its workload are in. '
            "The provider charms use their Juju model's name."
        ),
        examples=['kubeflow'],
    )
    gateway_name: str = pydantic.Field(
        description='The name of the Gateway API `Gateway` resource.',
        examples=['istio-ingress-k8s'],
    )
    deployment_name: str = pydantic.Field(
        description=(
            'The name of the Kubernetes Deployment that runs the Gateway workload. '
            'Some requirers also use this as the name of the Service in front of the workload.'
        ),
        examples=['istio-ingress-k8s-istio'],
    )
    service_account: str = pydantic.Field(
        description=(
            'The name of the Kubernetes ServiceAccount that the Gateway workload runs as, '
            'for use in authorization policies.'
        ),
        examples=['istio-ingress-k8s-istio'],
    )


class ProviderAppData(pydantic.BaseModel):
    """The provider's app data."""

    model_config = pydantic.ConfigDict(
        json_schema_extra={
            'examples': [
                {'metadata': _encode(_ISTIO_INGRESS)},
                {'metadata': _encode(_ENVOY_INGRESS)},
            ]
        }
    )

    metadata: GatewayMetadata | None = pydantic.Field(
        default=None,
        description=(
            "The provider's Gateway workload, as a JSON object. "
            'Not set until the provider has published it.'
        ),
        examples=[_ISTIO_INGRESS, _ENVOY_INGRESS],
    )

    @staticmethod
    def __juju_decoder__(value: str) -> typing.Any:
        """Decode a value from the relation data as JSON."""
        return json.loads(value)

    @staticmethod
    def __juju_encoder__(value: object) -> str:
        """Encode a value as compact JSON, as the library writes it.

        `None` becomes `''`, which erases the value, since the library leaves an unset
        value out rather than writing `null`.
        """
        return '' if value is None else _encode(value)


ProviderUnitData = None
RequirerAppData = None
RequirerUnitData = None
