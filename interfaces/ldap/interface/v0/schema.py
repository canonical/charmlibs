# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

"""LDAP relation schema definitions."""

import json
from typing import Any, Literal

from pydantic import AnyUrl, BaseModel, ConfigDict, Field, field_serializer, field_validator


class _BareStringDatabag(BaseModel):
    """Base class for relation data models that don't strictly JSON encode all entries."""

    @staticmethod
    def __juju_decoder__(value: str) -> str:
        """Pass Juju's string through unmodified to be decoded by individual field validators."""
        return value

    @staticmethod
    def __juju_encoder__(value: str | None) -> str:
        """Convert `None` to "", erasing the value; Ops will error on a non-string."""
        return '' if value is None else value


def _load_json(value: Any) -> Any:
    if not isinstance(value, str):
        return value  # __init__ argument was already deserialized.
    return json.loads(value)


def _dump_json(value: object) -> str | None:
    if value is None:
        return None
    # The URLs are Pydantic URL objects, which JSON can't encode directly.
    return json.dumps(value, default=str)


class ProviderAppData(_BareStringDatabag):
    """LDAP provider relation data schema."""

    model_config = ConfigDict(
        strict=True,
        json_schema_extra={
            'examples': [
                {
                    'urls': '["ldap://ldap.canonical.com:3893", "ldap://ldap.ubuntu.com:3893"]',
                    'ldaps_urls': '["ldaps://ldap.canonical.com:3894", "ldaps://ldap.ubuntu.com:3894"]',
                    'base_dn': 'dc=canonical,dc=com',
                    'bind_dn': 'cn=sssd,ou=mymodel,dc=canonical,dc=com',
                    'bind_password_secret': 'secret://59060ecc-0495-4a80-8006-5f1fc13fd783/cjqub6vubg2s77p3nio0',
                    'auth_method': 'simple',
                    'starttls': 'True',
                    'ldap_schema': 'rfc2307bis',
                    'read_only': 'True',
                    'user_filter': '(ak-active=TRUE)',
                    'user_search_bases': '["ou=users,dc=canonical,dc=com"]',
                    'user_object_class': 'user',
                    'user_name': 'cn',
                    'group_search_bases': (
                        '["ou=groups,dc=canonical,dc=com", '
                        '"ou=virtual-groups,dc=canonical,dc=com"]'
                    ),
                    'group_object_class': 'group',
                    'group_name': 'cn',
                    'group_member': 'member',
                },
                {
                    'urls': '["ldap://glauth-k8s.mymodel.svc.cluster.local:3893"]',
                    'ldaps_urls': '[]',
                    'base_dn': 'dc=glauth,dc=com',
                    'starttls': 'False',
                },
            ]
        },
    )

    urls: list[AnyUrl] = Field(
        description='The LDAP URLs of the server, as a JSON list.',
        title='LDAP URLs',
        examples=[['ldap://ldap.canonical.com:3893', 'ldap://ldap.ubuntu.com:3893']],
    )
    ldaps_urls: list[AnyUrl] | None = Field(
        default=None,
        description='The LDAPS URLs of the server, as a JSON list, which is empty without LDAPS.',
        title='LDAPS URLs',
        examples=[['ldaps://ldap.canonical.com:3894', 'ldaps://ldap.ubuntu.com:3894'], []],
    )
    base_dn: str = Field(
        description='The base entry, as the starting point for LDAP search operations.',
        title='Base DN',
        examples=['dc=canonical,dc=com'],
    )
    bind_dn: str | None = Field(
        default=None,
        description='The distinguished name (DN) of the bind account for the requirer.',
        title='Bind DN',
        examples=['cn=sssd,ou=mymodel,dc=canonical,dc=com'],
    )
    bind_password_secret: str | None = Field(
        default=None,
        description=(
            "The ID of the Juju secret that holds the bind account's password, "
            'under the `password` key.'
        ),
        title='Bind password secret',
        examples=['secret://59060ecc-0495-4a80-8006-5f1fc13fd783/cjqub6vubg2s77p3nio0'],
    )
    auth_method: str | None = Field(
        default=None,
        description='The LDAP authentication method.',
        title='Authentication method',
        examples=['simple'],
    )
    starttls: bool = Field(
        description='Whether the server supports StartTLS. Written as `True` or `False`.',
        title='StartTLS',
        examples=[True, False],
        strict=False,
    )
    ldap_schema: Literal['rfc2307', 'rfc2307bis', 'ad', 'ipa'] | str = Field(
        default='rfc2307bis',
        min_length=1,
        description='The LDAP schema that the directory uses.',
        title='LDAP schema',
        examples=['rfc2307bis', 'ad'],
    )
    read_only: bool = Field(
        default=True,
        description=(
            "Whether the directory is read-only, so the requirer can't modify entries. "
            'Written as `True` or `False`.'
        ),
        title='Read-only',
        examples=[True, False],
        strict=False,
    )
    user_filter: str | None = Field(
        default=None,
        description='An RFC 4515 LDAP filter that matches the user entries that can authenticate.',
        title='User filter',
        examples=['(ak-active=TRUE)'],
    )
    user_search_bases: list[str] | None = Field(
        default=None,
        description='The DNs to search for user entries under, as a JSON list.',
        title='User search bases',
        examples=[['ou=users,dc=canonical,dc=com']],
    )
    user_object_class: str | None = Field(
        default=None,
        description='The `objectClass` of user entries.',
        title='User object class',
        examples=['user'],
    )
    user_name: str | None = Field(
        default=None,
        description='The attribute that holds the user name.',
        title='User name attribute',
        examples=['cn'],
    )
    group_search_bases: list[str] | None = Field(
        default=None,
        description='The DNs to search for group entries under, as a JSON list.',
        title='Group search bases',
        examples=[['ou=groups,dc=canonical,dc=com', 'ou=virtual-groups,dc=canonical,dc=com']],
    )
    group_object_class: str | None = Field(
        default=None,
        description='The `objectClass` of group entries.',
        title='Group object class',
        examples=['group'],
    )
    group_name: str | None = Field(
        default=None,
        description='The attribute that holds the group name.',
        title='Group name attribute',
        examples=['cn'],
    )
    group_member: str | None = Field(
        default=None,
        description='The attribute that holds the members of a group.',
        title='Group member attribute',
        examples=['member'],
    )

    @field_validator(
        'urls', 'ldaps_urls', 'user_search_bases', 'group_search_bases', mode='before'
    )
    @classmethod
    def _load_json(cls, value: Any) -> Any:
        return _load_json(value)

    @field_serializer('urls', 'ldaps_urls', 'user_search_bases', 'group_search_bases')
    def _dump_json(self, value: object) -> str | None:
        return _dump_json(value)

    @field_serializer('starttls', 'read_only')
    def _dump_bool(self, value: bool) -> str:
        return str(value)


class RequirerAppData(_BareStringDatabag):
    """LDAP requirer relation data schema."""

    model_config = ConfigDict(
        strict=True,
        json_schema_extra={
            'examples': [
                {'user': 'sssd', 'group': 'machine-localhost'},
                {'user': 'postgresql', 'group': 'mymodel'},
            ]
        },
    )

    user: str = Field(
        description=(
            'The user name for the bind account. The library writes the application name if '
            "the charm doesn't give one."
        ),
        examples=['sssd'],
    )
    group: str = Field(
        description=(
            'The group name for the bind account. The library writes the model name if the '
            "charm doesn't give one."
        ),
        examples=['machine-localhost', 'mymodel'],
    )


ProviderUnitData = None
RequirerUnitData = None
