# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

"""LDAP relation schema definitions."""

from typing import Literal

from pydantic import AnyUrl, BaseModel, Field


class ProviderAppData(BaseModel):
    """LDAP provider relation data schema."""

    urls: list[AnyUrl] = Field(
        description='List of LDAP URLs',
        title='LDAP URLs',
        example=['ldap://ldap.canonical.com:3893', 'ldap://ldap.ubuntu.com:3893'],
    )
    ldaps_urls: list[AnyUrl] = Field(
        default=[],
        description='List of LDAPS URLs',
        title='LDAPS URLs',
        example=['ldaps://ldap.canonical.com:3894', 'ldaps://ldap.ubuntu.com:3894'],
    )
    base_dn: str = Field(
        description='The base entry as the starting point for LDAP search operation',
        title='Base DN',
        example='dc=canonical,dc=com',
    )
    bind_dn: str = Field(
        description='The distinguished name (DN) of the bind account',
        title='Bind DN',
        example='cn=admin,ou=engineering,dc=canonical,dc=com',
    )
    bind_password_secret: str = Field(
        description="The juju secret ID of the bind account's password",
        example='secret://59060ecc-0495-4a80-8006-5f1fc13fd783/cjqub6vubg2s77p3nio0',
    )
    auth_method: str = Field(
        description='The LDAP authentication method',
        title='Authentication Method',
        example='simple',
    )
    starttls: bool = Field(
        description='The indicator of StartTLS operation enabled or not',
        title='StartTLS',
        example=True,
    )
    ldap_schema: Literal['rfc2307', 'rfc2307bis', 'ad', 'ipa'] | str = Field(
        default='rfc2307bis',
        min_length=1,
        description='The LDAP schema used by the directory server',
        title='LDAP Schema',
        example='rfc2307bis',
    )
    read_only: bool = Field(
        default=True,
        description='Whether the LDAP directory is read-only and disallows MODIFY operations',
        title='Read-Only',
        example=True,
    )
    user_filter: str | None = Field(
        default=None,
        description='An RFC 4515 LDAP filter matching user entries allowed to authenticate',
        title='User Filter',
        example='(ak-active=TRUE)',
    )
    user_search_bases: list[str] | None = Field(
        default=None,
        description='List of search bases for querying user entries',
        title='User Search Bases',
        example=['ou=users,dc=canonical,dc=com'],
    )
    user_object_class: str | None = Field(
        default=None,
        description='The LDAP objectClass for user entries',
        title='User Object Class',
        example='user',
    )
    user_name: str | None = Field(
        default=None,
        description='The LDAP attribute holding the username',
        title='User Name Attribute',
        example='cn',
    )
    group_search_bases: list[str] | None = Field(
        default=None,
        description='List of search bases for querying group entries',
        title='Group Search Bases',
        example=['ou=groups,dc=canonical,dc=com'],
    )
    group_object_class: str | None = Field(
        default=None,
        description='The LDAP objectClass for group entries',
        title='Group Object Class',
        example='group',
    )
    group_name: str | None = Field(
        default=None,
        description='The LDAP attribute holding the group name',
        title='Group Name Attribute',
        example='cn',
    )
    group_member: str | None = Field(
        default=None,
        description='The LDAP attribute holding group membership',
        title='Group Member Attribute',
        example='member',
    )


class RequirerAppData(BaseModel):
    """LDAP requirer relation data schema."""

    user: str | None = Field(
        description='The user name provided by the requirer charmed operator',
    )
    group: str | None = Field(
        description='The group name provided by the requirer charmed operator',
    )


ProviderUnitData = None
RequirerUnitData = None
