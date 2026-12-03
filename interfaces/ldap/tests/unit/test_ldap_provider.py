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

import json
import subprocess
import sys
from typing import Any

import pytest
import yaml
from ops import CharmBase
from ops.testing import Context, Relation, State

from charmlibs.interfaces.ldap import (
    LdapProvider,
    LdapProviderBaseData,
    LdapProviderData,
)

PROVIDER_METADATA = """
name: provider-tester
provides:
  ldap:
    interface: ldap
"""


class LdapProviderCharm(CharmBase):
    """Test charm that wraps LdapProvider."""

    def __init__(self, *args: Any) -> None:
        super().__init__(*args)
        self.ldap_provider = LdapProvider(self)


@pytest.fixture
def provider_context() -> Context:
    """ops.testing Context for the test LdapProviderCharm."""
    return Context(LdapProviderCharm, meta=yaml.safe_load(PROVIDER_METADATA), juju_version='3.2.1')


@pytest.mark.parametrize(
    'ldaps_urls, expected_enabled',
    [
        (['ldaps://path.to.glauth:3894'], True),
        ([], False),
    ],
)
def test_update_relations_app_data_ldaps_urls_and_property(
    provider_context: Context, ldaps_urls: list[str], expected_enabled: bool
) -> None:
    relation = Relation('ldap')
    state = State(leader=True, relations=[relation])

    with provider_context(provider_context.on.update_status(), state) as mgr:
        data = LdapProviderData(
            urls=['ldap://path.to.glauth:3893'],
            ldaps_urls=ldaps_urls,
            base_dn='dc=glauth,dc=com',
            bind_dn='cn=serviceuser,ou=svcaccts,dc=glauth,dc=com',
            bind_password='password',
            auth_method='simple',
            starttls=True,
        )
        assert data.ldaps_enabled is expected_enabled

        mgr.charm.ldap_provider.update_relations_app_data(data, relation_id=relation.id)
        state_out = mgr.run()

    app_data = state_out.get_relation(relation.id).local_app_data
    assert app_data['ldaps_urls'] == json.dumps(ldaps_urls)
    assert 'ldaps_enabled' not in app_data


def test_base_data_ldaps_enabled_property() -> None:
    data_with_ldaps = LdapProviderBaseData(
        urls=['ldap://path.to.glauth:3893'],
        ldaps_urls=['ldaps://path.to.glauth:3894'],
        base_dn='dc=glauth,dc=com',
        starttls=True,
    )
    assert data_with_ldaps.ldaps_enabled is True

    data_without_ldaps = LdapProviderBaseData(
        urls=['ldap://path.to.glauth:3893'],
        ldaps_urls=[],
        base_dn='dc=glauth,dc=com',
        starttls=True,
    )
    assert data_without_ldaps.ldaps_enabled is False


def test_update_relations_app_data_directory_schema_fields(provider_context: Context) -> None:
    relation = Relation('ldap')
    state = State(leader=True, relations=[relation])

    with provider_context(provider_context.on.update_status(), state) as mgr:
        data = LdapProviderData(
            urls=['ldap://path.to.authentik:3389'],
            ldaps_urls=['ldaps://path.to.authentik:636'],
            base_dn='dc=ldap,dc=goauthentik,dc=io',
            bind_dn='cn=svc,ou=users,dc=ldap,dc=goauthentik,dc=io',
            bind_password='password',
            auth_method='simple',
            starttls=False,
            ldap_schema='ad',
            read_only=False,
            user_filter='(ak-active=TRUE)',
            user_search_bases=['ou=users,dc=ldap,dc=goauthentik,dc=io'],
            user_object_class='user',
            user_name='cn',
            group_search_bases=[
                'ou=groups,dc=ldap,dc=goauthentik,dc=io',
                'ou=virtual-groups,dc=ldap,dc=goauthentik,dc=io',
            ],
            group_object_class='group',
            group_name='cn',
            group_member='member',
        )
        mgr.charm.ldap_provider.update_relations_app_data(data, relation_id=relation.id)
        state_out = mgr.run()

    app_data = state_out.get_relation(relation.id).local_app_data
    assert app_data['ldap_schema'] == 'ad'
    assert app_data['read_only'] == 'False'
    assert app_data['user_filter'] == '(ak-active=TRUE)'
    assert json.loads(app_data['user_search_bases']) == ['ou=users,dc=ldap,dc=goauthentik,dc=io']
    assert app_data['user_object_class'] == 'user'
    assert app_data['user_name'] == 'cn'
    assert json.loads(app_data['group_search_bases']) == [
        'ou=groups,dc=ldap,dc=goauthentik,dc=io',
        'ou=virtual-groups,dc=ldap,dc=goauthentik,dc=io',
    ]
    assert app_data['group_object_class'] == 'group'
    assert app_data['group_name'] == 'cn'
    assert app_data['group_member'] == 'member'


def test_update_relations_app_data_defaults_and_unset_optional_fields(
    provider_context: Context,
) -> None:
    relation = Relation(
        'ldap',
        local_app_data={
            'user_filter': '(ak-active=TRUE)',
            'user_search_bases': '["ou=users,dc=glauth,dc=com"]',
        },
    )
    state = State(leader=True, relations=[relation])

    with provider_context(provider_context.on.update_status(), state) as mgr:
        data = LdapProviderData(
            urls=['ldap://path.to.glauth:3893'],
            ldaps_urls=[],
            base_dn='dc=glauth,dc=com',
            bind_dn='cn=serviceuser,ou=svcaccts,dc=glauth,dc=com',
            bind_password='password',
            auth_method='simple',
            starttls=True,
        )
        mgr.charm.ldap_provider.update_relations_app_data(data, relation_id=relation.id)
        state_out = mgr.run()

    app_data = state_out.get_relation(relation.id).local_app_data
    assert app_data['ldap_schema'] == 'rfc2307bis'
    assert app_data['read_only'] == 'True'
    assert 'user_filter' not in app_data
    assert 'user_search_bases' not in app_data
    assert 'group_search_bases' not in app_data


def test_update_relations_app_data_read_only_false_is_preserved(
    provider_context: Context,
) -> None:
    relation = Relation('ldap')
    state = State(leader=True, relations=[relation])

    with provider_context(provider_context.on.update_status(), state) as mgr:
        data = LdapProviderData(
            urls=['ldap://path.to.openldap:389'],
            ldaps_urls=[],
            base_dn='dc=example,dc=com',
            bind_dn='cn=admin,dc=example,dc=com',
            bind_password='password',
            auth_method='simple',
            starttls=False,
            read_only=False,
        )
        mgr.charm.ldap_provider.update_relations_app_data(data, relation_id=relation.id)
        state_out = mgr.run()

    app_data = state_out.get_relation(relation.id).local_app_data
    assert app_data['read_only'] == 'False'


def test_import_emits_no_user_warnings() -> None:
    result = subprocess.run(
        [sys.executable, '-W', 'error::UserWarning', '-c', 'import charmlibs.interfaces.ldap'],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr


def test_update_relations_app_data_broadcast_base_data_includes_schema_fields(
    provider_context: Context,
) -> None:
    relation = Relation('ldap')
    state = State(leader=True, relations=[relation])

    with provider_context(provider_context.on.update_status(), state) as mgr:
        base_data = LdapProviderBaseData(
            urls=['ldap://path.to.glauth:3893'],
            ldaps_urls=[],
            base_dn='dc=glauth,dc=com',
            starttls=True,
            ldap_schema='rfc2307',
            read_only=True,
            user_filter='(accountStatus=active)',
            user_search_bases=['dc=glauth,dc=com'],
            group_member='memberUid',
        )
        mgr.charm.ldap_provider.update_relations_app_data(base_data)
        state_out = mgr.run()

    app_data = state_out.get_relation(relation.id).local_app_data
    assert app_data['ldap_schema'] == 'rfc2307'
    assert app_data['read_only'] == 'True'
    assert app_data['user_filter'] == '(accountStatus=active)'
    assert json.loads(app_data['user_search_bases']) == ['dc=glauth,dc=com']
    assert app_data['group_member'] == 'memberUid'


def test_base_data_validation_and_immutability() -> None:
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        LdapProviderBaseData(
            urls=['ldap://path.to.glauth:3893'],
            ldaps_urls=[],
            base_dn='dc=glauth,dc=com',
            starttls=True,
            ldap_schema='   ',
        )

    data = LdapProviderBaseData(
        urls=['ldap://path.to.glauth:3893'],
        ldaps_urls=[],
        base_dn='dc=glauth,dc=com',
        starttls=True,
        ldap_schema=' ad ',
        user_search_bases=[],
    )
    assert data.ldap_schema == 'ad'
    assert data.user_search_bases is None

    with pytest.raises(ValidationError):
        data.ldap_schema = 'ipa'  # type: ignore[misc]
