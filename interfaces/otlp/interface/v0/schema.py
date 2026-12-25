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

"""Schema for the relation data of the `otlp` interface.

Each of `ProviderAppData`, `ProviderUnitData`, `RequirerAppData` and `RequirerUnitData`
is a Pydantic model for that part of the relation data, or `None` if nothing is written to it.

The requirer's `rules` value is usually LZMA-compressed, which this schema can only describe
as a string.
"""

from __future__ import annotations

import json
from typing import Any

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SerializerFunctionWrapHandler,
    model_serializer,
    model_validator,
)

_ENDPOINTS = [
    {
        'protocol': 'grpc',
        'endpoint': 'https://otelcol.ingress:4317',
        'telemetries': ['logs', 'metrics'],
        'insecure': False,
    },
    {
        'protocol': 'http',
        'endpoint': 'https://otelcol.ingress:4318',
        'telemetries': ['traces'],
        'insecure': False,
    },
]
_INSECURE_ENDPOINT = [
    {
        'protocol': 'http',
        'endpoint': 'http://otelcol-0.otelcol-endpoints.my-model.svc.cluster.local:4318',
        'telemetries': ['metrics', 'logs', 'traces'],
        'insecure': True,
    }
]
_EVENT = {
    'errors': "group 'my_model_f4d59020_my_charm_alerts': "
    '1:3: parse error: unexpected end of input inside braces'
}
_METADATA = {
    'model': 'my-model',
    'model_uuid': 'f4d59020-c8e7-4053-8044-a2c1e5591c7f',
    'application': 'my-charm',
    'unit': 'my-charm/0',
    'charm_name': 'my-charm',
}
# The generic host health rules that the library sends for a charm with no rules of its own.
_RULES = (
    '"'
    '/Td6WFoAAATm1rRGAgAhARQAAAD/5+wJ4ASxAhFdAD2IiYczxD7o0Yw0UWWkVvG8xzsmYIq9Y2KN8XXg'
    '6T4Ru6cLnwNMkl96JI/EEAwZfpcvvoScO6aN4F6oHtY2BkNJvPQ/aQzpaQkiMehh0p5XZgJABbgVHpv0'
    'TVeCPnboj0J1xSeDYAxiQPyWfovrfUy7Lzz8+/ZYbYQ3+Z2cf8RBUU2Y+u3KWkhcPQeUaUZRG2ca74wh'
    'ZUtplWUevfem+Fzd2UGmO4E1oWxjak6DYQwjB5rlCxB7UPQ1NjqRVZrrxGhgPZruhd2Bc7MldAwmM4Wm'
    'itXuw+4SXjG9/IIj09rBxhjwLiPo4XNrJfv3+cWmkylnGkl1ZeaoWhTqbKq7xGiOH0QV2/lc6/lPAoFB'
    'TXocBMj3bfUtnMxA7sXf1tnYm3AYvnOWGUhO1e9e8SjNASXrcJhPFblUSqu0Anr6eZxL8buk12Wu84tC'
    'ygOehGB0aVnvGIMG12EHwrdaJszDi2rNFaTo48N1HLUCVtUUgElN+0x+lvTzSyH/WIU4AUAmhSQkFwsz'
    'ZlIyk/4D9qvvs15DvB5LwHHIQGdQkmrrJdG4KkaWUj+sL/a5M6qeEG4Cl9SPN9atU+Khxh8Pt0y/JqJJ'
    'IFWFiE8ni93TRsjtYI/RQyjSABxhQ3ke6PbYPfxflaN3llOChEwvhpic3wlv5SqwS5YwtPjTMGQ8f6lN'
    'Rp+Hs4cDeNl+IV6DYjXW6wip+NkAAAAAu0uLdIrvZSMAAa0EsgkAALPN/SuxxGf7AgAAAAAEWVo='
    '"'
)


class Endpoint(BaseModel):
    """An OTLP endpoint that the provider offers."""

    protocol: str = Field(
        description='The transport protocol used to send telemetry to the endpoint.',
        examples=['grpc', 'http'],
    )
    endpoint: str = Field(
        description='The URL of the endpoint.',
        examples=['https://otelcol.ingress:4317', 'http://otelcol:4318'],
    )
    telemetries: list[str] = Field(
        description='The telemetry types that the endpoint accepts.',
        examples=[['logs', 'metrics', 'traces'], ['traces']],
    )
    insecure: bool = Field(
        default=False,
        description='Whether the endpoint needs an insecure connection, such as one without TLS.',
        examples=[False, True],
    )


class Event(BaseModel):
    """A report from the provider about the requirer's rules."""

    errors: str = Field(
        description='Why the provider dropped some of the rule groups that the requirer sent.',
        examples=[
            "group 'my_model_f4d59020_my_charm_alerts': "
            '1:3: parse error: unexpected end of input inside braces'
        ],
    )


class ProviderAppData(BaseModel):
    """The provider's app data."""

    model_config = ConfigDict(
        json_schema_extra={
            'examples': [
                {'endpoints': json.dumps(_ENDPOINTS)},
                {'endpoints': json.dumps(_INSECURE_ENDPOINT), 'event': json.dumps(_EVENT)},
            ]
        }
    )

    endpoints: list[Endpoint] | None = Field(
        default=None,
        description='The OTLP endpoints that the provider offers.',
        examples=[_ENDPOINTS, _INSECURE_ENDPOINT, []],
    )
    event: Event | None = Field(
        default=None,
        description=(
            "The most recent error from the provider dropping some of the requirer's rule groups "
            'because they were invalid. The library does not clear this when the rules are fixed, '
            'and keeps only one error when both LogQL and PromQL groups are dropped.'
        ),
        examples=[_EVENT],
    )


class Rule(BaseModel):
    """An alerting or recording rule, in the Prometheus rule file format."""

    alert: str | None = Field(
        default=None,
        description='The name of the alert. Set for an alerting rule.',
        examples=['HostDown'],
    )
    record: str | None = Field(
        default=None,
        description='The name of the time series to record. Set for a recording rule.',
        examples=['code:prometheus_http_requests_total:sum'],
    )
    expr: str = Field(
        description='The PromQL or LogQL expression.',
        examples=['up < 1'],
    )
    duration: str | None = Field(
        default=None,
        description='An alternative to `for`.',
        examples=['5m'],
    )
    for_: str | None = Field(
        default=None,
        alias='for',
        description='How long the condition must hold before the alert fires.',
        examples=['5m'],
    )
    keep_firing_for: str | None = Field(
        default=None,
        description='How long the alert keeps firing after the condition stops holding.',
        examples=['10m'],
    )
    labels: dict[str, str] | None = Field(
        default=None,
        description='Labels to add to the alert or the recorded time series.',
        examples=[{'severity': 'critical'}],
    )
    annotations: dict[str, str] | None = Field(
        default=None,
        description='Annotations to add to the alert.',
        examples=[{'summary': "Host '{{ $labels.instance }}' is down."}],
    )

    @model_validator(mode='after')
    def _check_name(self) -> Rule:
        """Check that the rule is an alerting rule or a recording rule."""
        if self.alert is None and self.record is None:
            raise ValueError('a rule needs alert or record')
        return self

    @model_serializer(mode='wrap')
    def _omit_unset(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        """Leave out fields that are `None`, since the library doesn't accept null for them."""
        return {name: value for name, value in handler(self).items() if value is not None}


class RuleGroup(BaseModel):
    """A named group of rules."""

    name: str = Field(
        description='The name of the group.',
        examples=['my_model_f4d59020_my_charm_HostHealth_rules'],
    )
    rules: list[Rule] = Field(description='The rules in the group.')


class RuleFile(BaseModel):
    """Rules in the Prometheus rule file format."""

    groups: list[RuleGroup] = Field(
        default_factory=list,
        description='The rule groups.',
    )


class Rules(BaseModel):
    """The requirer's rules, by query language."""

    logql: RuleFile = Field(
        default_factory=RuleFile,
        description='LogQL alerting and recording rules.',
    )
    promql: RuleFile = Field(
        default_factory=RuleFile,
        description='PromQL alerting and recording rules.',
    )


class RequirerAppData(BaseModel):
    """The requirer's app data."""

    model_config = ConfigDict(
        json_schema_extra={'examples': [{'rules': _RULES, 'metadata': json.dumps(_METADATA)}]}
    )

    rules: str | Rules = Field(
        description=(
            'The rules that the requirer sends to the provider. '
            'The library writes the JSON-encoded `Rules` object LZMA-compressed (in the `.xz` '
            'format) and base64-encoded, as a JSON string, as in the example for the whole app '
            'data. To read it, remove the quotes and use `base64 -d | xz -d`. '
            'The library also reads the `Rules` object without compression, as in the '
            'example for this field.'
        ),
        examples=[
            {
                'logql': {},
                'promql': {
                    'groups': [
                        {
                            'name': 'my_promql_rules',
                            'rules': [
                                {
                                    'alert': 'HostDown',
                                    'expr': 'up < 1',
                                    'for': '5m',
                                    'labels': {'severity': 'critical'},
                                }
                            ],
                        }
                    ]
                },
            }
        ],
    )
    metadata: dict[str, str] = Field(
        description=(
            'The Juju topology of the requirer, used to label the rules and their expressions.'
        ),
        examples=[_METADATA],
    )


ProviderUnitData = None
RequirerUnitData = None
