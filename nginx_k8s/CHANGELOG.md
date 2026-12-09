# 1.1.1 - 30 November 2026

- `Nginx` and `NginxPrometheusExporter` now only add their Pebble layer when its services or checks differ from the current plan. Previously, every reconcile added the layer, and with Pebble versions before 1.33 (including the one shipped with Juju 3.6) this re-sent the services' recent logs to every log target, which Loki rejects as "entry too far behind".

# 1.1.0 - 25 November 2026

- Added the `client_max_body_size` argument to `NginxConfig` (default `'1m'`, matching the nginx default), rendering the `client_max_body_size` directive in the `http` block.

# 1.0.2 - 16 November 2026

- Updated project URLs.
- Require `crossplane>=0.5.4`. Releases 0.4.10 to 0.5.3 use the `unicode-internal` codec, which Python 3.8 removed, so `crossplane.build` fails with them.

# 1.0.1 - 22 June 2026

This change ensures that _tls_config checks the correct path for a CA cert. If the module checks the wrong path, it cannot correctly determine whether TLS is enabled or not.

# 1.0.0 - 22 June 2026

This change introduces necessary fixes to logic related to the Nginx Prometheus Exporter. As part of this fix, a breaking change is introduced, warranting a bump of the major version. The changes include:
- ensure that the NginxPrometheusExporter correctly configures based on the availability of TLS certificates

# 0.1.1 - 19 June 2026

This includes a small bugfix only.
- Server locations are now sorted, to prevent noisy config diffs which in turn would trigger spurious workload restarts.

# 0.1.0 - 24 October 2025

This includes a few features that were introduced in the parent library while this one was being reviewed, approved and merged.
- extra directive support for locations
- headers and rewrite rule support for locations
- tracing configuration for nginx

Additionally, we renamed 'groups' to more proper nginx terminology: 'address_lookup_key'.

# 0.0.1 - 9 October 2025

Initial library release.
