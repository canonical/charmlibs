# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.


from charmlibs.interfaces import vault_transit as vault_transit
from charmlibs.interfaces import vault_transit_testing as vault_transit_testing


def test_versions_match():
    assert vault_transit_testing.__version__ == vault_transit.__version__
