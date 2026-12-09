# Copyright 2026 Canonical
# See LICENSE file for licensing details.

"""Helpers for managing Pebble layers."""

from ops import pebble


def layer_changed(layer: pebble.Layer, plan: pebble.Plan) -> bool:
    """Return True if adding ``layer`` would change any of its services or checks in ``plan``.

    Pebble versions before 1.33 restart log forwarding from the start of the
    service log buffers every time a layer is added, even if the resulting
    plan is identical, so callers should only add a layer if this is True.
    """
    return any(
        plan.services.get(name) != service for name, service in layer.services.items()
    ) or any(plan.checks.get(name) != check for name, check in layer.checks.items())
