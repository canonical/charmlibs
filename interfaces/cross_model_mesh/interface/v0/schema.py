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

"""Schema for the relation data of the `cross_model_mesh` interface.

Each of `ProviderAppData`, `ProviderUnitData`, `RequirerAppData` and `RequirerUnitData`
is a Pydantic model for that part of the relation data, or `None` if nothing is written to it.

Every value is JSON-encoded, as `ops` does by default.
"""

from __future__ import annotations

import json

import pydantic

_CMR_DATA = {'app_name': 'grafana', 'juju_model_name': 'cos'}


class CMRData(pydantic.BaseModel):
    """The names that identify the requirer in its own model."""

    app_name: str = pydantic.Field(
        description="The name of the requirer's application in its own model.",
        examples=['grafana'],
    )
    juju_model_name: str = pydantic.Field(
        description=(
            "The name of the requirer's Juju model, which is also its Kubernetes namespace."
        ),
        examples=['cos'],
    )


class RequirerAppData(pydantic.BaseModel):
    """The requirer's app data."""

    model_config = pydantic.ConfigDict(
        json_schema_extra={'examples': [{'cmr_data': json.dumps(_CMR_DATA)}]}
    )

    cmr_data: CMRData | None = pydantic.Field(
        default=None,
        description=(
            "The requirer's real application name and model name. "
            'Not set until the requirer has written them.'
        ),
        examples=[_CMR_DATA],
    )


ProviderAppData = None
ProviderUnitData = None
RequirerUnitData = None
