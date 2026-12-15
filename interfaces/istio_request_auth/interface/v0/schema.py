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

"""Schema for the relation data of the `istio_request_auth` interface.

Each of `ProviderAppData`, `ProviderUnitData`, `RequirerAppData` and `RequirerUnitData`
is a Pydantic model for that part of the relation data, or `None` if nothing is written to it.

The fields of `JWTRule` mirror the `JWTRule` of Istio's `RequestAuthentication` resource:
https://istio.io/latest/docs/reference/config/security/request_authentication/#JWTRule
"""

from __future__ import annotations

import json

import pydantic

# A rule like the one the bookinfo-productpage-k8s charm publishes.
_JWKS_RULE = {
    'issuer': 'https://iam.example.com',
    'jwks_uri': 'https://iam.example.com/.well-known/jwks.json',
    'audiences': None,
    'forward_original_token': True,
    'claim_to_headers': [
        {'header': 'x-jwt-email', 'claim': 'email'},
        {'header': 'x-jwt-sub', 'claim': 'sub'},
    ],
    'from_headers': None,
}
# A rule like the one the request-authentication-configurator charm publishes.
_BEARER_RULE = {
    'issuer': 'https://hydra.example.com',
    'jwks_uri': None,
    'audiences': None,
    'forward_original_token': True,
    'claim_to_headers': [{'header': 'kubeflow-userid', 'claim': 'email'}],
    'from_headers': [{'name': 'Authorization', 'prefix': 'Bearer '}],
}
# A made-up rule, to show `audiences` and a header that holds the JWT with no prefix.
_AUDIENCES_RULE = {
    'issuer': 'https://accounts.example.org',
    'jwks_uri': None,
    'audiences': ['my-app', 'my-other-app'],
    'forward_original_token': None,
    'claim_to_headers': None,
    'from_headers': [{'name': 'x-jwt-assertion', 'prefix': None}],
}


class ClaimToHeader(pydantic.BaseModel):
    """Copies the value of a claim in a validated JWT to a header of the request."""

    header: str = pydantic.Field(
        description='The name of the request header to set.',
        examples=['x-jwt-email', 'kubeflow-userid'],
    )
    claim: str = pydantic.Field(
        description='The name of the JWT claim whose value goes in the header.',
        examples=['email', 'sub'],
    )


class FromHeader(pydantic.BaseModel):
    """A request header that may hold the JWT."""

    name: str = pydantic.Field(
        description='The name of the header.',
        examples=['Authorization', 'x-jwt-assertion'],
    )
    prefix: str | None = pydantic.Field(
        default=None,
        description=(
            'A prefix to strip from the header value to get the JWT, '
            'such as `Bearer ` (with the trailing space). '
            'If null, the whole header value is the JWT.'
        ),
        examples=['Bearer ', None],
    )


class JWTRule(pydantic.BaseModel):
    """How to validate a JWT, and what to do with its claims."""

    issuer: str = pydantic.Field(
        description='The issuer of the JWTs that this rule accepts, usually a URL.',
        examples=['https://iam.example.com', 'https://hydra.example.com'],
    )
    jwks_uri: str | None = pydantic.Field(
        default=None,
        description=(
            "The URL of the issuer's JSON Web Key Set, used to check the JWT signature. "
            'If null, Istio finds it with OpenID Connect discovery from the issuer.'
        ),
        examples=['https://iam.example.com/.well-known/jwks.json', None],
    )
    audiences: list[str] | None = pydantic.Field(
        default=None,
        description=(
            'The audiences that the JWT must have one of. '
            'If null or empty, Istio accepts the service name as the audience.'
        ),
        examples=[['my-app', 'my-other-app'], None],
    )
    forward_original_token: bool | None = pydantic.Field(
        default=None,
        description=(
            'Whether to pass the JWT on to the workload. If null, Istio uses its default, '
            'which is to remove it.'
        ),
        examples=[True, False, None],
    )
    claim_to_headers: list[ClaimToHeader] | None = pydantic.Field(
        default=None,
        description=(
            'Claims of the validated JWT to copy to request headers, '
            "as Istio's `outputClaimToHeaders`. "
            'Claims missing from the JWT are skipped.'
        ),
        examples=[[{'header': 'x-jwt-email', 'claim': 'email'}], None],
    )
    from_headers: list[FromHeader] | None = pydantic.Field(
        default=None,
        description=(
            'Request headers that may hold the JWT, tried in order. '
            'If null, Istio looks in the `Authorization` header, after `Bearer `, '
            'and in the `access_token` query parameter.'
        ),
        examples=[[{'name': 'Authorization', 'prefix': 'Bearer '}], None],
    )


class RequirerAppData(pydantic.BaseModel):
    """The requirer's app data."""

    model_config = pydantic.ConfigDict(
        json_schema_extra={
            'examples': [
                {'jwt_rules': json.dumps([_JWKS_RULE])},
                {'jwt_rules': json.dumps([_BEARER_RULE, _AUDIENCES_RULE])},
            ]
        }
    )

    jwt_rules: list[JWTRule] | None = pydantic.Field(
        default=None,
        description=(
            'The JWT rules for the requirer, which the provider turns into a '
            '`RequestAuthentication` resource for its gateway. '
            'Missing, null, or an empty list means that the requirer is not ready.'
        ),
        examples=[[_JWKS_RULE], [_BEARER_RULE, _AUDIENCES_RULE], []],
    )


ProviderAppData = None
ProviderUnitData = None
RequirerUnitData = None
