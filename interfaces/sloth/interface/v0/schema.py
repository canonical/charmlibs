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

"""Schema for the relation data of the `sloth` interface.

Each of `ProviderAppData`, `ProviderUnitData`, `RequirerAppData` and `RequirerUnitData`
is a Pydantic model for that part of the relation data, or `None` if nothing is written to it.

The `slos` value is YAML, which this schema can only describe as a string.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

# The library adds the Juju topology labels to the queries.
_TOPOLOGY = (
    'juju_application="my-charm",juju_charm="my-charm",juju_model="my-model",'
    'juju_model_uuid="f4d59020-c8e7-4053-8044-a2c1e5591c7f"'
)
_SINGLE_SERVICE = """\
- labels:
    team: my-team
  service: my-service
  slos:
  - alerting:
      labels:
        severity: critical
      name: MyServiceHighErrorRate
    description: 99.9% of requests should succeed
    name: requests-availability
    objective: 99.9
    sli:
      events:
        error_query: sum(rate(http_requests_total{status=~"5..",TOPOLOGY}[{{.window}}]))
        total_query: sum(rate(http_requests_total{TOPOLOGY}[{{.window}}]))
  version: prometheus/v1
""".replace('TOPOLOGY', _TOPOLOGY)

_TWO_SERVICES = """\
- labels: {}
  service: my-service
  slos:
  - alerting:
      name: MyServiceHighErrorRate
    name: requests-availability
    objective: 99.9
    sli:
      events:
        error_query: sum(rate(http_requests_total{status=~"5..",TOPOLOGY}[{{.window}}]))
        total_query: sum(rate(http_requests_total{TOPOLOGY}[{{.window}}]))
  version: prometheus/v1
- labels: {}
  service: my-other-service
  slos:
  - alerting:
      name: MyOtherServiceHighErrorRate
    name: jobs-success
    objective: 99.5
    sli:
      events:
        error_query: sum(rate(jobs_failed_total{TOPOLOGY}[{{.window}}]))
        total_query: sum(rate(jobs_total{TOPOLOGY}[{{.window}}]))
  version: prometheus/v1
""".replace('TOPOLOGY', _TOPOLOGY)


class ProviderAppData(BaseModel):
    """The provider's app data."""

    model_config = ConfigDict(
        json_schema_extra={'examples': [{'slos': _SINGLE_SERVICE}, {'slos': _TWO_SERVICES}]}
    )

    slos: str | None = Field(
        default=None,
        description=(
            'A YAML-encoded list of Sloth SLO specifications. '
            'Each specification is a mapping with a `version` string that contains a `/`, '
            'such as `prometheus/v1`, a `service` string, an optional `labels` mapping of '
            'string to string, and a non-empty `slos` list of SLO definitions, '
            "in Sloth's format. "
            'Sloth also needs each SLO to have an `sli`, and an `alerting` name unless its alerts '
            'are disabled, but the library does not check this. '
            'An empty list is written as `[]`. '
            'The examples for the whole app data show the YAML that the library writes.'
        ),
        examples=['[]\n'],
    )

    @staticmethod
    def __juju_decoder__(value: str) -> str:
        """Return the YAML string unchanged."""
        return value

    @staticmethod
    def __juju_encoder__(value: str | None) -> str:
        """Return the YAML string unchanged, or `''` for `None`, which removes the key."""
        return '' if value is None else value


ProviderUnitData = None
RequirerAppData = None
RequirerUnitData = None
