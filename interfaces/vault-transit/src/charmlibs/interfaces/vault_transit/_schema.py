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

"""Schema models for the vault-transit interface.

This module is the source of truth for the databag wire format of the ``vault-transit``
interface, and for the content of the Juju secrets shared over it. It is symlinked from
``interface/v0/schema.py``.

Its only third-party dependency is Pydantic.
"""

from __future__ import annotations

import ipaddress
import re
import urllib.parse
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator

MOUNT_SUFFIX_PATTERN = r'^[a-z0-9]([a-z0-9-]*[a-z0-9])?$'
MOUNT_SUFFIX_MAX_LENGTH = 32
NONCE_PATTERN = r'^[A-Za-z0-9/-]{1,128}$'
_NONCE_RE = re.compile(NONCE_PATTERN)


# --- Requirer -------------------------------------------------------------------------------


class RequirerAppData(BaseModel):
    """The requirer's application databag."""

    mount_suffix: str | None = Field(
        default=None,
        min_length=1,
        max_length=MOUNT_SUFFIX_MAX_LENGTH,
        pattern=MOUNT_SUFFIX_PATTERN,
        description=(
            'Asks for a transit mount for this application, named `charm-<app>-<suffix>`.'
            ' Absent until the requirer asks.'
        ),
        examples=['disks'],
    )


class EgressSubnet(BaseModel, frozen=True):
    """A network that a requirer unit's traffic to Vault comes from."""

    cidr: str | None = Field(
        default=None,
        description='An IPv4 or IPv6 network in CIDR notation.',
        examples=['10.0.0.5/32'],
    )

    @field_validator('cidr')
    @classmethod
    def _normalise_cidr(cls, value: str | None) -> str | None:
        """Normalise the network, or drop a value that isn't one, so readers can filter it out."""
        if value is None:
            return None
        try:
            return str(ipaddress.ip_network(value, strict=False))
        except ValueError:
            return None


class RequirerUnitData(BaseModel):
    """The requirer's unit databag."""

    nonce: str | None = Field(
        default=None,
        pattern=NONCE_PATTERN,
        description=(
            'Identifies this unit on this relation, so that the unit can find its own entries in'
            " the provider's data. Usually the unit's own name, which is the same within a model"
            ' and across models. It never changes for the life of the relation.'
        ),
        examples=['transit-requirer/0'],
    )
    egress_subnets: list[EgressSubnet] | None = Field(
        default=None,
        description=(
            "The networks this unit's traffic to Vault comes from."
            " The provider binds the unit's AppRole secret IDs and tokens to them."
        ),
        examples=[[{'cidr': '10.0.0.5/32'}]],
    )

    @field_serializer('egress_subnets')
    def _dump_sorted(self, value: list[EgressSubnet] | None) -> list[dict[str, Any]] | None:
        """Write a stable, duplicate-free order so that rewriting doesn't change the databag."""
        if value is None:
            return None
        unique = sorted(set(value), key=lambda subnet: (subnet.cidr is None, subnet.cidr or ''))
        return [subnet.model_dump(mode='json') for subnet in unique]


# --- Provider -------------------------------------------------------------------------------


def _validate_nonce_keys(value: dict[str, str] | None) -> dict[str, str] | None:
    if value is None:
        return None
    for nonce in value:
        if not _NONCE_RE.match(nonce):
            raise ValueError(f'{nonce!r} is not a valid nonce')
    return value


class ProviderAppData(BaseModel):
    """The provider's application databag."""

    vault_url: str | None = Field(
        default=None,
        description=(
            'The base URL of the Vault server: `https`, a host and an optional port only.'
        ),
        examples=['https://vault.example.com:8200'],
    )
    ca_certificate: str | None = Field(
        default=None,
        description=(
            "PEM-encoded CA certificate(s) to validate the Vault server's TLS certificate with."
        ),
        examples=[
            '-----BEGIN CERTIFICATE-----\nMIIBszCCAVmgAwIBAgIU\n-----END CERTIFICATE-----\n'
        ],
    )
    mount_path: str | None = Field(
        default=None,
        description="The path of this application's transit secrets engine mount.",
        examples=['charm-transit-requirer-disks'],
        pattern=r'^[A-Za-z0-9_.-]+(/[A-Za-z0-9_.-]+)*$',
    )
    transit_key_names: dict[str, str] | None = Field(
        default=None,
        description=(
            "Maps each requirer unit's nonce to the name of that unit's own transit key."
        ),
        examples=[{'transit-requirer/0': 'transit-requirer-0'}],
    )
    approle_juju_secret_ids: dict[str, str] | None = Field(
        default=None,
        description=(
            "Maps each requirer unit's nonce to the URI of the Juju secret holding that unit's"
            ' Vault AppRole login credentials. Each secret is granted to that unit only.'
        ),
        examples=[
            {
                'transit-requirer/0': (
                    'secret://4f7cc474-a23d-49a2-8b6e-9835c1e08325/d4bq0mf5ts3s70bjg7ng'
                )
            }
        ],
    )

    @field_validator('vault_url')
    @classmethod
    def _validate_vault_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        parts = urllib.parse.urlsplit(value)
        if parts.scheme != 'https':
            raise ValueError('vault_url must use the https scheme')
        if not parts.hostname:
            raise ValueError('vault_url must have a host')
        if '@' in parts.netloc:
            raise ValueError('vault_url must not contain user information')
        if parts.path not in ('', '/') or parts.query or parts.fragment:
            raise ValueError('vault_url must not have a path, query or fragment')
        _ = parts.port  # Raises ValueError if the port isn't a valid port number.
        return value

    @field_validator('ca_certificate')
    @classmethod
    def _validate_ca_certificate(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if '-----BEGIN CERTIFICATE-----' not in value or '-----END CERTIFICATE-----' not in value:
            raise ValueError('ca_certificate must contain a PEM-encoded certificate')
        return value

    @field_validator('transit_key_names')
    @classmethod
    def _validate_transit_key_names(cls, value: dict[str, str] | None) -> dict[str, str] | None:
        value = _validate_nonce_keys(value)
        for key_name in (value or {}).values():
            if not re.match(r'^[A-Za-z0-9_.-]+$', key_name):
                raise ValueError(f'{key_name!r} is not a valid transit key name')
        return value

    @field_validator('approle_juju_secret_ids')
    @classmethod
    def _validate_approle_juju_secret_ids(
        cls, value: dict[str, str] | None
    ) -> dict[str, str] | None:
        value = _validate_nonce_keys(value)
        for secret_uri in (value or {}).values():
            if not secret_uri.startswith('secret:'):
                raise ValueError(f'{secret_uri!r} is not a Juju secret URI')
        return value

    @field_serializer('transit_key_names', 'approle_juju_secret_ids')
    def _dump_sorted(self, value: dict[str, str] | None) -> dict[str, str] | None:
        """Write keys in a stable order so that rewriting doesn't change the databag."""
        return None if value is None else dict(sorted(value.items()))


ProviderUnitData = None


# --- Juju secret content --------------------------------------------------------------------


class AppRoleCredentials(BaseModel):
    """The content of each Juju secret listed in `approle_juju_secret_ids`.

    Juju secret keys can't contain underscores, so the fields are stored under hyphenated aliases.
    """

    model_config = ConfigDict(validate_by_name=True)

    role_id: str | None = Field(
        default=None,
        alias='role-id',
        description='The AppRole role ID to log in to Vault with.',
        examples=['f8a4c2de-0d4c-4e0f-9b7a-2c1d5e6f7a8b'],
    )
    secret_id: str | None = Field(
        default=None,
        alias='secret-id',
        description='The AppRole secret ID to log in to Vault with.',
        examples=['3b1f9e2a-6c7d-4a8b-9e0f-1a2b3c4d5e6f'],
    )
