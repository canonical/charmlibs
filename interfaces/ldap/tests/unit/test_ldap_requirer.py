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

import pytest
from ops.testing import Context, Model, Relation, Secret, State

from charmlibs.interfaces.ldap import LdapReadyEvent, LdapUnavailableEvent
from conftest import create_state


def dict_to_relation_data(dic: dict[str, str]) -> dict[str, str]:
    """Serialise list/dict values to JSON strings."""
    return {k: json.dumps(v) if isinstance(v, (list, dict)) else v for k, v in dic.items()}


def test_data_in_relation_bag(context: Context, requirer_data: dict[str, str]) -> None:
    relation = Relation('ldap')
    # Use a fixed model name so the LdapRequirer's group == requirer_data["group"].
    state = State(model=Model(name='test'), leader=True, relations=[relation])

    state_out = context.run(context.on.relation_created(relation), state)

    relation_data = state_out.get_relation(relation.id).local_app_data
    assert relation_data == dict_to_relation_data(requirer_data)


def test_event_emitted_when_ldap_is_ready(
    context: Context,
    provider_data: dict[str, str],
) -> None:
    password = 'p4ssw0rd'
    secret = Secret(id='secret:bind-0001', tracked_content={'password': password})
    data = {**provider_data, 'bind_password_secret': secret.id}
    relation = Relation('ldap', remote_app_data=data)
    state = create_state(leader=True, relations=[relation], secrets=[secret], containers=[])

    context.run(context.on.relation_changed(relation), state)

    # The requirer identity (user/group) is written on relation_created, not relation_changed.
    # This test's purpose is verifying the ldap_ready event is emitted.
    assert any(isinstance(e, LdapReadyEvent) for e in context.emitted_events)


def test_event_emitted_when_relation_removed(context: Context) -> None:
    relation = Relation('ldap')
    state = create_state(leader=True, relations=[relation], containers=[])

    context.run(context.on.relation_broken(relation), state)

    assert any(isinstance(e, LdapUnavailableEvent) for e in context.emitted_events)


def test_consume_ldap_relation_data(context: Context, provider_data: dict[str, str]) -> None:
    password = 'p4ssw0rd'
    secret = Secret(id='secret:bind-0002', tracked_content={'password': password})
    data = {**provider_data, 'bind_password_secret': secret.id}
    relation = Relation('ldap', remote_app_data=data)
    state = create_state(leader=True, relations=[relation], secrets=[secret], containers=[])

    with context(context.on.relation_changed(relation), state) as mgr:
        mgr.run()
        result = mgr.charm.ldap_requirer.consume_ldap_relation_data()

    assert result is not None
    assert result.auth_method == provider_data['auth_method']
    assert result.base_dn == provider_data['base_dn']
    assert result.bind_dn == provider_data['bind_dn']
    assert result.bind_password == password
    assert result.bind_password_secret == secret.id
    assert result.ldaps_enabled is True
    assert result.ldap_schema == 'rfc2307bis'
    assert result.read_only is True
    assert result.user_filter is None
    assert result.user_search_bases is None
    assert result.user_object_class is None
    assert result.user_name is None
    assert result.group_search_bases is None
    assert result.group_object_class is None
    assert result.group_name is None
    assert result.group_member is None


@pytest.mark.parametrize(
    'ldaps_urls_json, expected',
    [
        ('["ldaps://path.to.glauth:3894"]', True),
        ('[]', False),
    ],
)
def test_consume_ldap_relation_data_ldaps_enabled(
    context: Context, provider_data: dict[str, str], ldaps_urls_json: str, expected: bool
) -> None:
    password = 'p4ssw0rd'
    secret = Secret(id='secret:bind-0003', tracked_content={'password': password})
    data = {**provider_data, 'bind_password_secret': secret.id, 'ldaps_urls': ldaps_urls_json}
    relation = Relation('ldap', remote_app_data=data)
    state = create_state(leader=True, relations=[relation], secrets=[secret], containers=[])

    with context(context.on.relation_changed(relation), state) as mgr:
        mgr.run()
        result = mgr.charm.ldap_requirer.consume_ldap_relation_data()

    assert result is not None
    assert result.ldaps_enabled is expected


def test_consume_ldap_relation_data_inaccessible_secret(
    context: Context, provider_data: dict[str, str]
) -> None:
    data = {**provider_data, 'bind_password_secret': 'secret:no-grant'}
    relation = Relation('ldap', remote_app_data=data)
    state = create_state(leader=True, relations=[relation], containers=[])

    with context(context.on.relation_changed(relation), state) as mgr:
        mgr.run()
        result = mgr.charm.ldap_requirer.consume_ldap_relation_data()

    assert result is None


def test_not_ready(context: Context, provider_data: dict[str, str]) -> None:
    data = {k: v for k, v in provider_data.items() if k != 'urls'}
    relation = Relation('ldap', remote_app_data=data)
    state = create_state(leader=True, relations=[relation], containers=[])

    with context(context.on.relation_changed(relation), state) as mgr:
        mgr.run()
        assert not mgr.charm.ldap_requirer.ready()


def test_ready(context: Context, provider_data: dict[str, str]) -> None:
    relation = Relation('ldap', remote_app_data=provider_data)
    state = create_state(leader=True, relations=[relation], containers=[])

    with context(context.on.relation_changed(relation), state) as mgr:
        mgr.run()
        assert mgr.charm.ldap_requirer.ready()


@pytest.mark.parametrize('ldap_schema', ['rfc2307', 'rfc2307bis', 'ad', 'ipa', 'custom'])
@pytest.mark.parametrize(
    'read_only_raw, expected_read_only',
    [('True', True), ('true', True), ('False', False), ('false', False)],
)
def test_consume_ldap_relation_data_directory_schema_fields(
    context: Context,
    provider_data: dict[str, str],
    ldap_schema: str,
    read_only_raw: str,
    expected_read_only: bool,
) -> None:
    password = 'p4ssw0rd'
    secret = Secret(id='secret:bind-0004', tracked_content={'password': password})
    data = {
        **provider_data,
        'bind_password_secret': secret.id,
        'ldap_schema': ldap_schema,
        'read_only': read_only_raw,
        'user_filter': '(ak-active=TRUE)',
        'user_search_bases': '["ou=users,dc=glauth,dc=com"]',
        'user_object_class': 'user',
        'user_name': 'cn',
        'group_search_bases': json.dumps([
            'ou=groups,dc=glauth,dc=com',
            'ou=virtual-groups,dc=glauth,dc=com',
        ]),
        'group_object_class': 'group',
        'group_name': 'cn',
        'group_member': 'member',
    }
    relation = Relation('ldap', remote_app_data=data)
    state = create_state(leader=True, relations=[relation], secrets=[secret], containers=[])

    with context(context.on.relation_changed(relation), state) as mgr:
        mgr.run()
        result = mgr.charm.ldap_requirer.consume_ldap_relation_data()

    assert result is not None
    assert result.ldap_schema == ldap_schema
    assert result.read_only is expected_read_only
    assert result.user_filter == '(ak-active=TRUE)'
    assert result.user_search_bases == ['ou=users,dc=glauth,dc=com']
    assert result.user_object_class == 'user'
    assert result.user_name == 'cn'
    assert result.group_search_bases == [
        'ou=groups,dc=glauth,dc=com',
        'ou=virtual-groups,dc=glauth,dc=com',
    ]
    assert result.group_object_class == 'group'
    assert result.group_name == 'cn'
    assert result.group_member == 'member'


@pytest.mark.parametrize('blank_schema', ['', '   '])
def test_consume_ldap_relation_data_blank_ldap_schema_returns_none(
    context: Context,
    provider_data: dict[str, str],
    blank_schema: str,
) -> None:
    password = 'p4ssw0rd'
    secret = Secret(id='secret:bind-0005', tracked_content={'password': password})
    data = {**provider_data, 'bind_password_secret': secret.id, 'ldap_schema': blank_schema}
    relation = Relation('ldap', remote_app_data=data)
    state = create_state(leader=True, relations=[relation], secrets=[secret], containers=[])

    with context(context.on.relation_changed(relation), state) as mgr:
        mgr.run()
        result = mgr.charm.ldap_requirer.consume_ldap_relation_data()

    assert result is None
    assert not any(isinstance(e, LdapReadyEvent) for e in context.emitted_events)


@pytest.mark.parametrize('blank', ['', '   ', '\t\n'])
def test_consume_ldap_relation_data_empty_optional_strings_become_none(
    context: Context,
    provider_data: dict[str, str],
    blank: str,
) -> None:
    password = 'p4ssw0rd'
    secret = Secret(id='secret:bind-0006', tracked_content={'password': password})
    data = {
        **provider_data,
        'bind_password_secret': secret.id,
        'user_filter': blank,
        'user_search_bases': blank,
        'group_search_bases': blank,
        'user_name': blank,
    }
    relation = Relation('ldap', remote_app_data=data)
    state = create_state(leader=True, relations=[relation], secrets=[secret], containers=[])

    with context(context.on.relation_changed(relation), state) as mgr:
        mgr.run()
        result = mgr.charm.ldap_requirer.consume_ldap_relation_data()

    assert result is not None
    assert result.user_filter is None
    assert result.user_search_bases is None
    assert result.group_search_bases is None
    assert result.user_name is None


@pytest.mark.parametrize('invalid_read_only', ['yes', '1', '', 'garbage'])
def test_consume_ldap_relation_data_invalid_read_only_returns_none(
    context: Context,
    provider_data: dict[str, str],
    invalid_read_only: str,
) -> None:
    password = 'p4ssw0rd'
    secret = Secret(id='secret:bind-0007', tracked_content={'password': password})
    data = {**provider_data, 'bind_password_secret': secret.id, 'read_only': invalid_read_only}
    relation = Relation('ldap', remote_app_data=data)
    state = create_state(leader=True, relations=[relation], secrets=[secret], containers=[])

    with context(context.on.relation_changed(relation), state) as mgr:
        mgr.run()
        result = mgr.charm.ldap_requirer.consume_ldap_relation_data()

    assert result is None
    assert not any(isinstance(e, LdapReadyEvent) for e in context.emitted_events)


def test_consume_ldap_relation_data_malformed_search_bases_returns_none(
    context: Context,
    provider_data: dict[str, str],
) -> None:
    password = 'p4ssw0rd'
    secret = Secret(id='secret:bind-0008', tracked_content={'password': password})
    data = {
        **provider_data,
        'bind_password_secret': secret.id,
        'user_search_bases': 'ou=users,dc=glauth,dc=com',
    }
    relation = Relation('ldap', remote_app_data=data)
    state = create_state(leader=True, relations=[relation], secrets=[secret], containers=[])

    with context(context.on.relation_changed(relation), state) as mgr:
        mgr.run()
        result = mgr.charm.ldap_requirer.consume_ldap_relation_data()

    assert result is None
    assert not any(isinstance(e, LdapReadyEvent) for e in context.emitted_events)


@pytest.mark.parametrize('raw_bases', ['null', '[]'])
def test_consume_ldap_relation_data_empty_or_null_search_bases_become_none(
    context: Context,
    provider_data: dict[str, str],
    raw_bases: str,
) -> None:
    password = 'p4ssw0rd'
    secret = Secret(id='secret:bind-0009', tracked_content={'password': password})
    data = {
        **provider_data,
        'bind_password_secret': secret.id,
        'user_search_bases': raw_bases,
        'group_search_bases': raw_bases,
    }
    relation = Relation('ldap', remote_app_data=data)
    state = create_state(leader=True, relations=[relation], secrets=[secret], containers=[])

    with context(context.on.relation_changed(relation), state) as mgr:
        mgr.run()
        result = mgr.charm.ldap_requirer.consume_ldap_relation_data()

    assert result is not None
    assert result.user_search_bases is None
    assert result.group_search_bases is None


@pytest.mark.parametrize('invalid_bases', ['["", " "]', '[1, 2]', '{"a": 1}'])
def test_consume_ldap_relation_data_invalid_search_base_entries_return_none(
    context: Context,
    provider_data: dict[str, str],
    invalid_bases: str,
) -> None:
    password = 'p4ssw0rd'
    secret = Secret(id='secret:bind-0010', tracked_content={'password': password})
    data = {
        **provider_data,
        'bind_password_secret': secret.id,
        'user_search_bases': invalid_bases,
    }
    relation = Relation('ldap', remote_app_data=data)
    state = create_state(leader=True, relations=[relation], secrets=[secret], containers=[])

    with context(context.on.relation_changed(relation), state) as mgr:
        mgr.run()
        result = mgr.charm.ldap_requirer.consume_ldap_relation_data()

    assert result is None
    assert not any(isinstance(e, LdapReadyEvent) for e in context.emitted_events)
