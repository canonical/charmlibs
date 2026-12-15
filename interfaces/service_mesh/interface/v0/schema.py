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

"""Schema for the relation data of the `service_mesh` interface.

Each of `ProviderAppData`, `ProviderUnitData`, `RequirerAppData` and `RequirerUnitData`
is a Pydantic model for that part of the relation data, or `None` if nothing is written to it.

Every value is JSON-encoded, as `ops` does by default.
"""

from __future__ import annotations

import json
import typing

import pydantic

_WAYPOINT_LABELS = {
    'istio.io/dataplane-mode': 'ambient',
    'istio.io/use-waypoint': 'istio-beacon-k8s-my-model-waypoint',
    'istio.io/use-waypoint-namespace': 'my-model',
}
_APP_POLICY = {
    'source_namespace': 'my-model',
    'source_app_name': 'my-client',
    'target_namespace': 'my-model',
    'target_app_name': 'my-app',
    'target_selector_labels': None,
    'target_service': None,
    'target_type': 'app',
    'endpoints': [{'hosts': None, 'ports': [8080], 'methods': ['GET'], 'paths': ['/data']}],
}
_UNIT_POLICY = {
    'source_namespace': 'my-model',
    'source_app_name': 'prometheus-k8s',
    'target_namespace': 'my-model',
    'target_app_name': 'my-app',
    'target_selector_labels': None,
    'target_service': None,
    'target_type': 'unit',
    'endpoints': [{'hosts': None, 'ports': [9093], 'methods': None, 'paths': None}],
}
# A policy for an application in another model, which the requirer learns about over a
# `cross_model_mesh` relation.
_CROSS_MODEL_POLICY = {
    'source_namespace': 'cos',
    'source_app_name': 'grafana',
    'target_namespace': 'my-model',
    'target_app_name': 'my-app',
    'target_selector_labels': None,
    'target_service': 'my-app-api',
    'target_type': 'app',
    'endpoints': [
        {
            'hosts': ['my-app-api.my-model.svc.cluster.local'],
            'ports': [80],
            'methods': None,
            'paths': None,
        }
    ],
}


class ProviderAppData(pydantic.BaseModel):
    """The provider's app data."""

    model_config = pydantic.ConfigDict(
        json_schema_extra={
            'examples': [
                {'labels': json.dumps(_WAYPOINT_LABELS), 'mesh_type': '"istio"'},
                {'labels': '{}', 'mesh_type': '"istio"'},
            ]
        }
    )

    labels: dict[str, str] = pydantic.Field(
        description=(
            'The Kubernetes labels that the requirer applies to its pods and service to put '
            'them on the mesh. Empty when the whole model is already on the mesh, so that the '
            'requirer has nothing to apply.'
        ),
        examples=[_WAYPOINT_LABELS, {'istio.io/dataplane-mode': 'ambient'}, {}],
    )
    mesh_type: typing.Literal['istio'] = pydantic.Field(
        description='The type of service mesh that the provider manages.',
        examples=['istio'],
    )


class Endpoint(pydantic.BaseModel):
    """The traffic that a policy allows. A missing (`null`) list doesn't restrict that part."""

    hosts: list[str] | None = pydantic.Field(
        default=None,
        description='The hosts that the source may send requests to.',
        examples=[None, ['my-app-api.my-model.svc.cluster.local']],
    )
    ports: list[int] | None = pydantic.Field(
        default=None,
        description='The ports on the target that the source may connect to.',
        examples=[[8080], [9093], None],
    )
    methods: (
        list[
            typing.Literal[
                'CONNECT', 'DELETE', 'GET', 'HEAD', 'OPTIONS', 'PATCH', 'POST', 'PUT', 'TRACE'
            ]
        ]
        | None
    ) = pydantic.Field(
        default=None,
        description='The HTTP methods that the source may use.',
        examples=[['GET'], ['GET', 'POST'], None],
    )
    paths: list[str] | None = pydantic.Field(
        default=None,
        description='The HTTP paths that the source may request.',
        examples=[['/data'], ['/api/v1/*'], None],
    )


class MeshPolicy(pydantic.BaseModel):
    """A request to allow traffic from one application to the requirer."""

    source_namespace: str = pydantic.Field(
        description=(
            'The Kubernetes namespace (the Juju model name) of the application that sends '
            'the traffic.'
        ),
        examples=['my-model', 'cos'],
    )
    source_app_name: str = pydantic.Field(
        description=(
            'The name of the application that sends the traffic. For an application in another '
            'model, this is its name in its own model, not the name of its offer.'
        ),
        examples=['my-client', 'prometheus-k8s', 'grafana'],
    )
    target_namespace: str = pydantic.Field(
        description=(
            'The Kubernetes namespace (the Juju model name) of the application that receives '
            'the traffic.'
        ),
        examples=['my-model'],
    )
    target_app_name: str | None = pydantic.Field(
        default=None,
        description=(
            'The name of the application that receives the traffic. '
            'An `app` policy needs this or `target_service`.'
        ),
        examples=['my-app', None],
    )
    target_selector_labels: dict[str, str] | None = pydantic.Field(
        default=None,
        description=(
            'Labels that select the target pods, in place of `target_app_name`. '
            'Only allowed in a `unit` policy.'
        ),
        examples=[None, {'app.kubernetes.io/name': 'my-app'}],
    )
    target_service: str | None = pydantic.Field(
        default=None,
        description=(
            'The Kubernetes service that receives the traffic. If it is not set, the service '
            'named after `target_app_name` receives it. Only allowed in an `app` policy.'
        ),
        examples=[None, 'my-app-api'],
    )
    target_type: typing.Literal['app', 'unit'] = pydantic.Field(
        default='app',
        description=(
            'Whether the policy is for traffic to the application, through its Kubernetes '
            'service (`app`), or straight to its units (`unit`). '
            'The endpoints of a `unit` policy can only set `ports`.'
        ),
        examples=['app', 'unit'],
    )
    endpoints: list[Endpoint] = pydantic.Field(
        default_factory=list,
        description=(
            'The traffic that the policy allows. An empty list allows any traffic from the '
            'source to the target.'
        ),
        examples=[
            [{'hosts': None, 'ports': [8080], 'methods': ['GET'], 'paths': ['/data']}],
            [{'hosts': None, 'ports': [9093], 'methods': None, 'paths': None}],
            [],
        ],
    )

    @pydantic.model_validator(mode='after')
    def _check_target(self) -> MeshPolicy:
        """Check that the target fields are ones that the target type allows."""
        if self.target_type == 'app':
            if not self.target_app_name and not self.target_service:
                raise ValueError('an app policy needs target_app_name or target_service')
            if self.target_selector_labels:
                raise ValueError('an app policy cannot set target_selector_labels')
        else:
            if self.target_app_name and self.target_selector_labels:
                raise ValueError(
                    'a unit policy cannot set both target_app_name and target_selector_labels'
                )
            if self.target_service:
                raise ValueError('a unit policy cannot set target_service')
        return self


class RequirerAppData(pydantic.BaseModel):
    """The requirer's app data."""

    model_config = pydantic.ConfigDict(
        json_schema_extra={
            'examples': [
                {'policies': json.dumps([_APP_POLICY, _UNIT_POLICY])},
                {'policies': json.dumps([_CROSS_MODEL_POLICY])},
                {'policies': '[]'},
            ]
        }
    )

    policies: list[MeshPolicy] = pydantic.Field(
        default_factory=list,
        description=(
            'The traffic that the requirer wants the mesh to allow to it: one policy for each '
            'application related to it on an endpoint that the requirer has a policy for. '
            'A missing value is the same as an empty list.'
        ),
        examples=[[_UNIT_POLICY], []],
    )


ProviderUnitData = None
RequirerUnitData = None
