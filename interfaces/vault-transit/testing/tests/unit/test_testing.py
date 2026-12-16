# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

from ops import testing

from charmlibs.interfaces import vault_transit as vault_transit
from charmlibs.interfaces import vault_transit_testing as vault_transit_testing


def test_local_provider():
    rel = vault_transit_testing.relation_for_provider('foo')
    assert isinstance(rel, testing.Relation)
    assert rel.endpoint == 'foo'
    assert rel.interface == 'vault-transit'


def test_local_requirer():
    rel = vault_transit_testing.relation_for_requirer('bar')
    assert isinstance(rel, testing.Relation)
    assert rel.endpoint == 'bar'
    assert rel.interface == 'vault-transit'
