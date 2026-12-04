"""This file defines the schemas for the provider and requirer sides of the grafana_datasource interface."""

import json
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator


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


def _load_json(value: Any) -> Any:
    if not isinstance(value, str):
        return value  # __init__ argument was already deserialized.
    return json.loads(value)


class GrafanaSourceData(BaseModel):
    """Information about the provider's datasource."""

    model: str = Field(
        description="Name of the Juju model where the source is deployed.", examples=['cos']
    )
    model_uuid: str = Field(
        description="UUID of the Juju model where the source is deployed.",
        examples=["f4d59020-c8e7-4053-8044-a2c1e5591c7f"],
    )
    application: str = Field(
        description="Name of the Juju application that is the source.",
        examples=['tempo', 'loki', 'prometheus'],
    )
    type: str = Field(
        description="Type of the datasource. For the possible values, see "
        "https://grafana.com/docs/grafana/latest/datasources/#built-in-core-data-sources.",
        examples=['tempo', 'loki', 'prometheus'],
    )
    extra_fields: Any | None = Field(
        default=None,
        description="Any datasource-type-specific additional configuration. Maps to the datasource's `jsonData`.",
        examples=[{"httpMethod": "POST"}, None],
    )
    secure_extra_fields: Any | None = Field(
        default=None,
        description="Any secure datasource-type-specific additional configuration. Maps to the datasource's `secureJsonData`.",
        examples=[{"password": "secret"}, None],
    )


class ProviderAppData(_BareStringDatabag):
    """App data model for the provider side of this interface."""

    model_config = ConfigDict(
        json_schema_extra={
            'examples': [
                {
                    'grafana_source_data': '{"model": "cos", "model_uuid": "f4d59020-c8e7-4053-8044-a2c1e5591c7f", '
                    '"application": "tempo", "type": "tempo", "extra_fields": null, "secure_extra_fields": null}',
                    'grafana_source_app_host': 'http://tempo.cos.svc.cluster.local:3200',
                },
                {
                    'grafana_source_data': '{"model": "cos", "model_uuid": "f4d59020-c8e7-4053-8044-a2c1e5591c7f", '
                    '"application": "prometheus", "type": "prometheus", "extra_fields": {"httpMethod": "POST"}, '
                    '"secure_extra_fields": null}',
                },
            ]
        }
    )

    grafana_source_data: GrafanaSourceData = Field(
        description="Information about the datasource.",
        examples=[
            {
                'model': 'cos',
                'model_uuid': 'f4d59020-c8e7-4053-8044-a2c1e5591c7f',
                'application': 'tempo',
                'type': 'tempo',
                'extra_fields': None,
                'secure_extra_fields': None,
            }
        ],
    )
    grafana_source_app_host: str | None = Field(
        default=None,
        description="The URL of a single datasource for the whole application, such as a load-balanced or ingress address. "
        "If it has no scheme, `http://` is assumed.",
        examples=[
            'http://tempo.cos.svc.cluster.local:3200',
            'https://example.com/cos-mimir/prometheus',
        ],
    )

    _load_source_data = field_validator('grafana_source_data', mode='before')(_load_json)

    @field_serializer('grafana_source_data')
    def _dump_source_data(self, value: GrafanaSourceData) -> str:
        return json.dumps(value.model_dump(mode='json'))


class ProviderUnitData(_BareStringDatabag):
    """Unit data model for the provider side of this interface."""

    model_config = ConfigDict(
        json_schema_extra={
            'examples': [
                {
                    'grafana_source_host': 'http://prometheus-0.prometheus-endpoints.cos.svc.cluster.local:9090'
                },
                {},
            ]
        }
    )

    grafana_source_host: str | None = Field(
        default=None,
        description="The URL of this unit's datasource. If it has no scheme, `http://` is assumed.",
        examples=[
            'http://prometheus-0.prometheus-endpoints.cos.svc.cluster.local:9090',
            'localhost:80',
        ],
    )


class RequirerAppData(_BareStringDatabag):
    """App data model for the requirer side of this interface."""

    model_config = ConfigDict(
        json_schema_extra={
            'examples': [
                {
                    'grafana_uid': 'juju_cos_f4d59020-c8e7-4053-8044-a2c1e5591c7f_grafana_0',
                    'datasource_uids': '{"prometheus/0": "juju_cos_f4d59020-c8e7-4053-8044-a2c1e5591c7f_prometheus_0", '
                    '"prometheus/1": "juju_cos_f4d59020-c8e7-4053-8044-a2c1e5591c7f_prometheus_1"}',
                    'grafana_base_url': 'http://grafana-0.grafana-endpoints.cos.svc.cluster.local:3000',
                },
                {
                    'grafana_uid': 'juju_cos_f4d59020-c8e7-4053-8044-a2c1e5591c7f_grafana_0',
                    'datasource_uids': '{}',
                    'grafana_base_url': 'https://example.com/cos-grafana',
                    'app_datasource_uid': 'juju_cos_f4d59020-c8e7-4053-8044-a2c1e5591c7f_tempo',
                },
            ]
        }
    )

    datasource_uids: dict[str, str] = Field(
        description="The UID of each unit's datasource, by provider unit name.",
        examples=[{'tempo/0': 'juju_cos_f4d59020-c8e7-4053-8044-a2c1e5591c7f_tempo_0'}],
    )
    grafana_uid: str = Field(
        description="UID of the requirer application.",
        examples=['juju_cos_f4d59020-c8e7-4053-8044-a2c1e5591c7f_grafana_0'],
    )
    grafana_base_url: str | None = Field(
        default=None,
        description="Base URL of the requirer application, which may be ingressed.",
        examples=['http://grafana.example.com/cos-grafana'],
    )
    app_datasource_uid: str | None = Field(
        default=None,
        description="The UID of the datasource for the whole application, if the provider set `grafana_source_app_host`.",
        examples=['juju_cos_f4d59020-c8e7-4053-8044-a2c1e5591c7f_tempo'],
    )

    _load_datasource_uids = field_validator('datasource_uids', mode='before')(_load_json)

    @field_serializer('datasource_uids')
    def _dump_datasource_uids(self, value: dict[str, str]) -> str:
        return json.dumps(value)


RequirerUnitData = None
