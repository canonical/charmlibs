"""This file defines the schemas for the provider and requirer sides of the prometheus_remote_write interface."""

import json
from typing import Annotated, Any

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_serializer,
    field_validator,
)


class _JsonDatabag(BaseModel):
    """Base class for relation data models that JSON encode every entry, and leave out unset ones."""

    @staticmethod
    def __juju_decoder__(value: str) -> Any:
        """Decode Juju's string as JSON, as Ops does by default."""
        return json.loads(value)

    @staticmethod
    def __juju_encoder__(value: Any) -> str:
        """Convert `None` to "", erasing the value, rather than writing `null`, which the libraries can't read."""
        return '' if value is None else json.dumps(value)


class _BareStringDatabag(BaseModel):
    """Base class for relation data models that don't JSON encode all entries."""

    @staticmethod
    def __juju_decoder__(value: str) -> str:
        """Pass Juju's string through unmodified to be decoded by individual field validators."""
        return value

    @staticmethod
    def __juju_encoder__(value: str | None) -> str:
        """Convert `None` to "", erasing the value; Ops will error on a non-string."""
        return '' if value is None else value


def _load_alert_rules(value: Any) -> Any:
    if not isinstance(value, str):
        return value  # __init__ argument was already deserialized.
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return value  # A bare compressed string.


def _load_json(value: Any) -> Any:
    if not isinstance(value, str):
        return value  # __init__ argument was already deserialized.
    return json.loads(value)


CompressedAlertRules = Annotated[str, StringConstraints(pattern=r'^/Td6WFoA')]
"""Alert rules, LZMA-compressed and base64-encoded.

`/Td6WFoA` is the base64 encoding of the xz magic bytes, which every compressed payload starts with.
"""


class RemoteWrite(BaseModel):
    """A remote write endpoint."""

    model_config = ConfigDict(extra='allow')

    url: str = Field(
        description='The URL the requirer should send metrics to with remote write.',
        examples=['http://192.168.1.2:9090/api/v1/write'],
    )


class Event(BaseModel):
    """Feedback to the requirer about the alert rules it published.

    Older providers also wrote `valid`, a boolean, which the library still reads.
    """

    model_config = ConfigDict(extra='allow')

    errors: str | None = Field(
        default=None,
        description='Why the requirer\'s alert rules could not be used, for example because they failed validation or could not be decoded. Absent while the rules are usable.',
        examples=[
            'error validating rule: could not parse expression',
            'Could not decode the published alert rules: Alert rules must be a JSON object, not list',
        ],
    )


class AlertRule(BaseModel):
    """An alerting or recording rule, as in a Prometheus rule file.

    Rules can have any other field that Prometheus allows, such as `keep_firing_for`.
    """

    model_config = ConfigDict(extra='allow')

    alert: str | None = Field(
        default=None,
        description='The name of the alert. Set for alerting rules.',
        examples=['ConsumerCharmUnavailable'],
    )
    record: str | None = Field(
        default=None,
        description='The name of the time series to record the result in. Set for recording rules.',
        examples=['job:http_requests:rate5m'],
    )
    expr: str = Field(
        description='The PromQL expression to evaluate.',
        examples=[
            'up{juju_model="some-model",juju_model_uuid="58b48ff0-608b-435f-83b9-ea643e0b98db",juju_application="consumer-charm"} < 1'
        ],
    )
    for_: str | None = Field(
        default=None,
        alias='for',
        description='How long the expression must be true before the alert fires.',
        examples=['0m', '5m'],
    )
    labels: dict[str, str] = Field(
        description='Labels to add to the alert or the recorded series, including the Juju topology labels.',
        examples=[
            {
                'severity': 'critical',
                'juju_model': 'some-model',
                'juju_model_uuid': '58b48ff0-608b-435f-83b9-ea643e0b98db',
                'juju_application': 'consumer-charm',
            }
        ],
    )
    annotations: dict[str, str] | None = Field(
        default=None,
        description='Annotations to add to the alert. The values are templates, expanded when the alert fires.',
        examples=[
            {
                'summary': 'Consumer Charm {{ $labels.juju_model }}/{{ $labels.juju_unit }} unavailable'
            }
        ],
    )


class AlertRuleGroup(BaseModel):
    """A group of rules, as in a Prometheus rule file.

    Groups can have any other field that Prometheus allows, such as `interval`.
    """

    model_config = ConfigDict(extra='allow')

    name: str = Field(
        description='The name of the group.',
        examples=['some-model_58b48ff0-608b-435f-83b9-ea643e0b98db_consumer-charm_alerts'],
    )
    rules: list[AlertRule] = Field(
        description='The rules in the group.',
        examples=[
            [
                {
                    'alert': 'ConsumerCharmUnavailable',
                    'expr': 'up < 1',
                    'for': '0m',
                    'labels': {'severity': 'critical'},
                }
            ]
        ],
    )


class AlertRules(BaseModel):
    """Rules in the format of a Prometheus rule file."""

    model_config = ConfigDict(extra='allow')

    groups: list[AlertRuleGroup] = Field(
        default_factory=list,
        description='The rule groups. Absent when the requirer has no rules.',
        examples=[
            [
                {
                    'name': 'some-model_58b48ff0-608b-435f-83b9-ea643e0b98db_consumer-charm_alerts',
                    'rules': [
                        {
                            'alert': 'ConsumerCharmUnavailable',
                            'expr': 'up < 1',
                            'for': '0m',
                            'labels': {'severity': 'critical'},
                        }
                    ],
                }
            ]
        ],
    )


class ScrapeMetadata(BaseModel):
    """The Juju topology of the requirer."""

    model_config = ConfigDict(extra='allow')

    model: str = Field(description='The name of the model.', examples=['some-model'])
    model_uuid: str = Field(
        description='The UUID of the model.', examples=['58b48ff0-608b-435f-83b9-ea643e0b98db']
    )
    application: str = Field(
        description='The name of the application.', examples=['consumer-charm']
    )
    unit: str | None = Field(
        default=None, description='The name of the unit.', examples=['consumer-charm/0']
    )
    charm_name: str | None = Field(
        default=None, description='The name of the charm.', examples=['consumer-charm']
    )


_JSON_RULES = (
    '{"groups": [{"name": "some-model_58b48ff0-608b-435f-83b9-ea643e0b98db_consumer-charm_alerts", '
    '"rules": [{"alert": "ConsumerCharmUnavailable", "annotations": {"description": "The Consumer Charm '
    '{{ $labels.juju_model }} {{ $labels.juju_unit }} is unavailable LABELS = {{ $labels }}\\n", '
    '"summary": "Consumer Charm {{ $labels.juju_model}}/{{ $labels.juju_unit }} unavailable"}, '
    '"expr": "up{juju_model=\\"some-model\\",juju_model_uuid=\\"58b48ff0-608b-435f-83b9-ea643e0b98db\\", '
    'juju_application=\\"consumer-charm\\"} < 1", "for": "0m", "labels": {"juju_application": '
    '"consumer-charm", "juju_model": "some-model", "juju_model_uuid": "58b48ff0-608b-435f-83b9-ea643e0b98db", '
    '"severity": "critical"}}]}]}'
)
_LZMA_RULES = (
    '/Td6WFoAAATm1rRGAgAhARYAAAB0L+Wj4AKxAUldAD2IiOdj/FO+er8ludNiIOGP157QqGtpLb+UcZYVMe8lCNDoBA+YOz9UYq7lr1d1'
    '+AWVxCe8cSf6Hhn+leOSKiV6jv6TPiLKHweFX1j6LfsZq5toQovN1Fj8s9ghlMN+hvLbGbG3K+M8ikn6d/xEkuTokWrLLiekm06sHk+q'
    'aJ12GJJJ5aUPRUKRPZh1szVPTykg4v1f59WoeYVk7o2whShTf08tuy+dC041cT3Cuxc22PgOd7aMKSxHIXruRVQAo5KJXvpFylMFmfLw'
    'Ll9jlpFjhSyCnxNz9OUCaOo7akJpeCkx3MgBWVlxTXjXx3hHj4pxpaWCElG72kHOzCJVwV+swH6zww/LCca0WddmioS3bLKvksx81LYZ'
    'v4ryCrPTVfwcbVWuHvHiRVlR4NSnDFMKRaUCaNtdJXfvNIF04DQHwGyzu9EKp7+AAAAAAI7v55fSsMp8AAHlArIFAAB2SaxOscRn+wIA'
    'AAAABFla'
)


class ProviderAppData(_JsonDatabag):
    """App data model for the provider side of the prometheus_remote_write interface."""

    model_config = ConfigDict(
        json_schema_extra={
            'examples': [
                {'alert_rules_encodings': '["lzma", "json"]'},
                {
                    'alert_rules_encodings': '["lzma", "json"]',
                    'event': '{"errors": "error validating rule: could not parse expression"}',
                },
            ]
        }
    )

    alert_rules_encodings: list[str] | None = Field(
        default=None,
        description='The encodings that the provider can read the requirer\'s `alert_rules` in. `json` and `lzma` are the encodings so far: `json` is a plain JSON object, and `lzma` is the same object LZMA-compressed and base64-encoded. A provider that does not set this is assumed to read only `json`.',
        examples=[['lzma', 'json']],
    )
    event: Event | None = Field(
        default=None,
        description='Feedback to the requirer about the alert rules it published.',
        examples=[{'errors': 'error validating rule: could not parse expression'}, {}],
    )

    @field_serializer('event')
    def _dump_event(self, value: BaseModel | None) -> dict[str, Any] | None:
        # Only write the keys that are set, as the library does.
        return None if value is None else value.model_dump(mode='json', exclude_unset=True)


class ProviderUnitData(BaseModel):
    """Unit data model for the provider side of the prometheus_remote_write interface."""

    model_config = ConfigDict(
        json_schema_extra={
            'examples': [
                {'remote_write': '{"url": "http://192.168.1.2:9090/api/v1/write"}'},
                {
                    'remote_write': '{"url": "http://prometheus-k8s-0.prometheus-k8s-endpoints.cos.svc.cluster.local:9090/api/v1/write"}'
                },
            ]
        }
    )

    remote_write: RemoteWrite = Field(
        description='The remote write endpoint of the unit.',
        examples=[{'url': 'http://192.168.1.2:9090/api/v1/write'}],
    )


class RequirerAppData(_BareStringDatabag):
    """App data model for the requirer side of the prometheus_remote_write interface."""

    model_config = ConfigDict(
        json_schema_extra={
            'examples': [{'alert_rules': _JSON_RULES}, {'alert_rules': _LZMA_RULES}]
        }
    )

    alert_rules: AlertRules | CompressedAlertRules = Field(
        description='The requirer\'s alert and recording rules, in the format of a Prometheus rule file. The value is either a JSON object, or, if the provider advertises the `lzma` encoding, the same object LZMA-compressed and base64-encoded, which keeps large rule sets below the Juju relation data size limit. The compressed string can also be JSON-encoded. To read compressed rules, pipe the value through `base64 -d | xz -d | jq`.',
        examples=[{}, _LZMA_RULES],
    )
    scrape_metadata: ScrapeMetadata | None = Field(
        default=None,
        description='The Juju topology of the requirer. The provider uses it to name the alert rules if the rules have no topology labels.',
        examples=[
            {
                'model': 'some-model',
                'model_uuid': '58b48ff0-608b-435f-83b9-ea643e0b98db',
                'application': 'consumer-charm',
                'charm_name': 'consumer-charm',
            }
        ],
    )

    _load_rules = field_validator('alert_rules', mode='before')(_load_alert_rules)
    _load_metadata = field_validator('scrape_metadata', mode='before')(_load_json)

    @field_serializer('alert_rules')
    def _dump_alert_rules(self, value: AlertRules | str) -> str:
        if isinstance(value, str):
            return value
        return json.dumps(
            value.model_dump(mode='json', by_alias=True, exclude_unset=True), sort_keys=True
        )

    @field_serializer('scrape_metadata')
    def _dump_metadata(self, value: ScrapeMetadata | None) -> str | None:
        if value is None:
            return None
        return json.dumps(value.model_dump(mode='json', exclude_unset=True))


RequirerUnitData = None
