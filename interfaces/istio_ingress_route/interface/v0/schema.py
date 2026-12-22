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

"""Schema for the relation data of the `istio_ingress_route` interface.

Each of `ProviderAppData`, `ProviderUnitData`, `RequirerAppData` and `RequirerUnitData`
is a Pydantic model for that part of the relation data, or `None` if nothing is written to it.

The provider writes bare strings rather than JSON. The requirer writes its configuration as
compact JSON, as Pydantic's `model_dump_json` does.
"""

from __future__ import annotations

import json
import typing

import pydantic

_HTTP_LISTENER = {'port': 8080, 'protocol': 'HTTP'}
_GRPC_LISTENER = {'port': 9090, 'protocol': 'GRPC'}
_BACKEND = {'service': 'my-charm', 'port': 8080, 'weight': None}
_PREFIX_MATCH = {
    'headers': None,
    'path': {'type': 'PathPrefix', 'value': '/my-charm'},
    'method': None,
}
_REWRITE = {
    'urlRewrite': {
        'hostname': None,
        'path': {'type': 'ReplacePrefixMatch', 'replacePrefixMatch': '/'},
    },
    'type': 'URLRewrite',
}
_REDIRECT = {
    'requestRedirect': {
        'scheme': None,
        'hostname': None,
        'path': {'type': 'ReplaceFullPath', 'replaceFullPath': '/my-charm/'},
        'port': None,
        'statusCode': 301,
    },
    'type': 'RequestRedirect',
}
_HTTP_ROUTE = {
    'name': 'http-route',
    'listener': _HTTP_LISTENER,
    'backends': [_BACKEND],
    'hostnames': None,
    'matches': [_PREFIX_MATCH],
    'filters': [_REWRITE],
}
_GRPC_ROUTE = {
    'name': 'grpc-route',
    'listener': _GRPC_LISTENER,
    'backends': [{'service': 'my-charm', 'port': 9090, 'weight': None}],
    'hostnames': None,
    'matches': [
        {'headers': None, 'method': {'service': 'myapp.MyService', 'method': 'GetData'}},
    ],
    'filters': None,
}
# A configuration with an HTTP route that rewrites its path prefix.
_HTTP_CONFIG = {
    'model': 'my-model',
    'listeners': [_HTTP_LISTENER],
    'http_routes': [_HTTP_ROUTE],
    'grpc_routes': [],
}
# A configuration with an HTTP listener and a gRPC listener, each with one route.
_HTTP_AND_GRPC_CONFIG = {
    'model': 'my-model',
    'listeners': [_HTTP_LISTENER, _GRPC_LISTENER],
    'http_routes': [
        {
            'name': 'http-route',
            'listener': _HTTP_LISTENER,
            'backends': [_BACKEND],
            'hostnames': None,
            'matches': None,
            'filters': None,
        },
    ],
    'grpc_routes': [_GRPC_ROUTE],
}


def _encode(value: object) -> str:
    """Return `value` as compact JSON, as the library writes it."""
    return json.dumps(value, separators=(',', ':'), ensure_ascii=False)


class Listener(pydantic.BaseModel):
    """A port that the provider's gateway listens on."""

    port: int = pydantic.Field(
        ge=1,
        le=65535,
        description='The port that the gateway listens on.',
        examples=[8080, 443],
    )
    protocol: typing.Literal['HTTP', 'GRPC'] = pydantic.Field(
        description=(
            'The application protocol. The provider serves the listener with TLS '
            '(HTTPS, or gRPC over TLS) when it has a certificate, and in cleartext otherwise.'
        ),
        examples=['HTTP', 'GRPC'],
    )


class BackendRef(pydantic.BaseModel):
    """A Kubernetes service that a route sends traffic to."""

    service: str = pydantic.Field(
        description='The name of the Kubernetes service, in the namespace given by `model`.',
        examples=['my-charm'],
    )
    port: int = pydantic.Field(
        ge=1,
        le=65535,
        description='The port on the service to send traffic to.',
        examples=[8080],
    )
    weight: int | None = pydantic.Field(
        default=None,
        ge=1,
        le=100,
        description='The share of the traffic that this backend gets.',
        examples=[None, 50],
    )


class HTTPPathMatch(pydantic.BaseModel):
    """A match on the request path."""

    type: typing.Literal['Exact', 'PathPrefix', 'RegularExpression'] = pydantic.Field(
        default='PathPrefix',
        description='How to compare the request path with `value`.',
        examples=['PathPrefix', 'Exact'],
    )
    value: str = pydantic.Field(
        description='The path to match.',
        examples=['/my-charm', '/api/v1/health'],
    )


class HTTPRouteMatch(pydantic.BaseModel):
    """Conditions that an HTTP request must meet to match a route."""

    headers: dict[str, str] | None = pydantic.Field(
        default=None,
        description='Request headers and the values they must have.',
        examples=[None, {'x-my-header': 'my-value'}],
    )
    path: HTTPPathMatch | None = pydantic.Field(
        default=None,
        description='A match on the request path.',
        examples=[{'type': 'PathPrefix', 'value': '/my-charm'}],
    )
    method: (
        typing.Literal[
            'GET', 'POST', 'PUT', 'DELETE', 'PATCH', 'HEAD', 'OPTIONS', 'CONNECT', 'TRACE'
        ]
        | None
    ) = pydantic.Field(
        default=None,
        description='The HTTP method that the request must use.',
        examples=[None, 'GET'],
    )


class GRPCMethodMatch(pydantic.BaseModel):
    """A match on the gRPC method, `/service/method`."""

    service: str = pydantic.Field(
        description='The gRPC service, which can be package-qualified.',
        examples=['myapp.MyService', 'MyService'],
    )
    method: str | None = pydantic.Field(
        default=None,
        description='The gRPC method. If it is not set, every method of the service matches.',
        examples=['GetData', None],
    )


class GRPCRouteMatch(pydantic.BaseModel):
    """Conditions that a gRPC request must meet to match a route."""

    headers: dict[str, str] | None = pydantic.Field(
        default=None,
        description='Request headers and the values they must have.',
        examples=[None, {'x-my-header': 'my-value'}],
    )
    method: GRPCMethodMatch | None = pydantic.Field(
        default=None,
        description='A match on the gRPC method.',
        examples=[{'service': 'myapp.MyService', 'method': 'GetData'}],
    )


class ReplaceFullPath(pydantic.BaseModel):
    """A path modifier that replaces the whole request path."""

    type: typing.Literal['ReplaceFullPath'] = pydantic.Field(
        default='ReplaceFullPath',
        description='The kind of path modifier.',
        examples=['ReplaceFullPath'],
    )
    replaceFullPath: str = pydantic.Field(  # noqa: N815
        description='The path that replaces the request path.',
        examples=['/my-charm/'],
    )


class ReplacePrefixMatch(pydantic.BaseModel):
    """A path modifier that replaces the part of the request path that the route matched."""

    type: typing.Literal['ReplacePrefixMatch'] = pydantic.Field(
        default='ReplacePrefixMatch',
        description='The kind of path modifier.',
        examples=['ReplacePrefixMatch'],
    )
    replacePrefixMatch: str = pydantic.Field(  # noqa: N815
        description='The prefix that replaces the matched prefix of the request path.',
        examples=['/'],
    )


class URLRewriteSpec(pydantic.BaseModel):
    """How to rewrite the request URL before it is sent to the backends."""

    hostname: str | None = pydantic.Field(
        default=None,
        description='The hostname to rewrite the request to.',
        examples=[None, 'my-charm.example.com'],
    )
    path: ReplaceFullPath | ReplacePrefixMatch | None = pydantic.Field(
        default=None,
        description='How to rewrite the request path.',
        examples=[{'type': 'ReplacePrefixMatch', 'replacePrefixMatch': '/'}],
    )


class URLRewriteFilter(pydantic.BaseModel):
    """A filter that rewrites the request URL before it is sent to the backends."""

    urlRewrite: URLRewriteSpec = pydantic.Field(  # noqa: N815
        description='How to rewrite the request URL.',
        examples=[_REWRITE['urlRewrite']],
    )
    type: typing.Literal['URLRewrite'] = pydantic.Field(
        default='URLRewrite',
        description='The kind of filter.',
        examples=['URLRewrite'],
    )


class RequestRedirectSpec(pydantic.BaseModel):
    """Where to redirect the request to."""

    scheme: str | None = pydantic.Field(
        default=None,
        description='The scheme to redirect to, `http` or `https`.',
        examples=[None, 'https'],
    )
    hostname: str | None = pydantic.Field(
        default=None,
        description='The hostname to redirect to.',
        examples=[None, 'my-charm.example.com'],
    )
    path: ReplaceFullPath | ReplacePrefixMatch | None = pydantic.Field(
        default=None,
        description='How to change the path in the redirect.',
        examples=[{'type': 'ReplaceFullPath', 'replaceFullPath': '/my-charm/'}],
    )
    port: int | None = pydantic.Field(
        default=None,
        ge=1,
        le=65535,
        description='The port to redirect to.',
        examples=[None, 443],
    )
    statusCode: int = pydantic.Field(  # noqa: N815
        default=301,
        description='The HTTP status code of the redirect response.',
        examples=[301, 302],
    )


class RequestRedirectFilter(pydantic.BaseModel):
    """A filter that answers the request with a redirect."""

    requestRedirect: RequestRedirectSpec = pydantic.Field(  # noqa: N815
        description='Where to redirect the request to.',
        examples=[_REDIRECT['requestRedirect']],
    )
    type: typing.Literal['RequestRedirect'] = pydantic.Field(
        default='RequestRedirect',
        description='The kind of filter.',
        examples=['RequestRedirect'],
    )


class HTTPRoute(pydantic.BaseModel):
    """A route for HTTP traffic."""

    name: str = pydantic.Field(
        description="The name of the route, unique among the requirer's routes.",
        examples=['http-route'],
    )
    listener: Listener = pydantic.Field(
        description='The listener that the route is attached to.',
        examples=[_HTTP_LISTENER],
    )
    backends: list[BackendRef] = pydantic.Field(
        description=(
            'The services to send matching requests to. Empty for a route that only redirects.'
        ),
        examples=[[_BACKEND], []],
    )
    hostnames: list[str] | None = pydantic.Field(
        default=None,
        description='The hostnames that the request must be for.',
        examples=[None, ['my-charm.example.com']],
    )
    matches: list[HTTPRouteMatch] | None = pydantic.Field(
        default=None,
        description=(
            'The conditions for a request to match the route. '
            'A request matches if it meets any of them.'
        ),
        examples=[[_PREFIX_MATCH], None],
    )
    filters: list[URLRewriteFilter | RequestRedirectFilter] | None = pydantic.Field(
        default=None,
        description='Filters to apply to the requests that match the route.',
        examples=[[_REWRITE], [_REDIRECT], None],
    )


class GRPCRoute(pydantic.BaseModel):
    """A route for gRPC traffic."""

    name: str = pydantic.Field(
        description="The name of the route, unique among the requirer's routes.",
        examples=['grpc-route'],
    )
    listener: Listener = pydantic.Field(
        description='The listener that the route is attached to.',
        examples=[_GRPC_LISTENER],
    )
    backends: list[BackendRef] = pydantic.Field(
        description='The services to send matching requests to.',
        examples=[[{'service': 'my-charm', 'port': 9090, 'weight': None}]],
    )
    hostnames: list[str] | None = pydantic.Field(
        default=None,
        description='The hostnames that the request must be for.',
        examples=[None, ['my-charm.example.com']],
    )
    matches: list[GRPCRouteMatch] | None = pydantic.Field(
        default=None,
        description=(
            'The conditions for a request to match the route. '
            'A request matches if it meets any of them.'
        ),
        examples=[_GRPC_ROUTE['matches'], None],
    )
    filters: list[RequestRedirectFilter] | None = pydantic.Field(
        default=None,
        description='Filters to apply to the requests that match the route.',
        examples=[None, [_REDIRECT]],
    )


class IstioIngressRouteConfig(pydantic.BaseModel):
    """The listeners and routes that the requirer asks for."""

    model: str = pydantic.Field(
        description=(
            'The name of the model that the backend services are in, '
            'which is their Kubernetes namespace.'
        ),
        examples=['my-model'],
    )
    listeners: list[Listener] = pydantic.Field(
        default_factory=list,
        description='The ports that the gateway listens on.',
        examples=[[_HTTP_LISTENER], [_HTTP_LISTENER, _GRPC_LISTENER]],
    )
    http_routes: list[HTTPRoute] = pydantic.Field(
        default_factory=list,
        description='The routes for HTTP traffic.',
        examples=[[_HTTP_ROUTE], []],
    )
    grpc_routes: list[GRPCRoute] = pydantic.Field(
        default_factory=list,
        description='The routes for gRPC traffic.',
        examples=[[_GRPC_ROUTE], []],
    )


class ProviderAppData(pydantic.BaseModel):
    """The provider's app data."""

    model_config = pydantic.ConfigDict(
        json_schema_extra={
            'examples': [
                {'external_host': 'ingress.example.com', 'tls_enabled': 'True'},
                {'external_host': '10.43.8.34', 'tls_enabled': 'False'},
            ]
        }
    )

    external_host: str | None = pydantic.Field(
        default=None,
        description=(
            'The external address of the gateway, without a scheme: a hostname or IP address, '
            'which can include a port, and a path if the gateway is behind another ingress. '
            'Written as a bare string. Not set while the provider has no external address.'
        ),
        examples=[
            'ingress.example.com',
            '10.43.8.34',
            'ingress.example.com/istio-system-istio-ingress-k8s',
        ],
    )
    tls_enabled: typing.Literal['True', 'False'] | None = pydantic.Field(
        default=None,
        description=(
            'Whether the gateway serves the listeners with TLS. '
            'Written as the bare string `True` or `False`.'
        ),
        examples=['True', 'False'],
    )

    @staticmethod
    def __juju_decoder__(value: str) -> str:
        """Return the bare string unchanged."""
        return value

    @staticmethod
    def __juju_encoder__(value: str | None) -> str:
        """Return the string unchanged, or `''` for `None`, which removes the key."""
        return '' if value is None else value


ProviderUnitData = None


class RequirerAppData(pydantic.BaseModel):
    """The requirer's app data."""

    model_config = pydantic.ConfigDict(
        json_schema_extra={
            'examples': [
                {'config': _encode(_HTTP_CONFIG)},
                {'config': _encode(_HTTP_AND_GRPC_CONFIG)},
            ]
        }
    )

    config: IstioIngressRouteConfig | None = pydantic.Field(
        default=None,
        description=(
            'The listeners and routes that the requirer asks for, as compact JSON. '
            'Not set until the requirer has submitted a configuration.'
        ),
        examples=[_HTTP_CONFIG, _HTTP_AND_GRPC_CONFIG],
    )

    @staticmethod
    def __juju_decoder__(value: str) -> typing.Any:
        """Decode the JSON value."""
        return json.loads(value)

    @staticmethod
    def __juju_encoder__(value: object) -> str:
        """Encode the value as compact JSON, or `''` for `None`, which removes the key."""
        return '' if value is None else _encode(value)


RequirerUnitData = None
