# istio_ingress_route

## Direction

The requirer writes first: it sends the listeners and routes that it wants. Once the provider has set them up on its gateway, it answers with the gateway's external address and whether it serves TLS, and the requirer builds its URL from them.

## Behavior

Keywords are as in RFC 2119.

### Provider

- MUST write `external_host` and `tls_enabled` to its app data from the leader unit.
- MUST leave `external_host` unset while the gateway has no external address.
- MUST set `tls_enabled` to `True` only when the gateway serves the requirer's listeners with TLS, and to `False` otherwise.
- MUST create a gateway listener for each of the requirer's listeners, and a route for each of its HTTP and gRPC routes, sending traffic to the backend services in the namespace given by `model`.
- SHOULD serve each listener with TLS (HTTPS, or gRPC over TLS) when it has a certificate, and in cleartext otherwise.
- SHOULD NOT serve a listener on port 443 in cleartext. While it has no certificate, it SHOULD leave out port 443 listeners and their routes.
- SHOULD ignore a `config` that it can't parse, rather than fail.
- When routes from different applications clash (the same listener port and protocol, and the same path or gRPC method), SHOULD serve none of the routes of those applications, and remove `external_host` and `tls_enabled` from their relations.
- SHOULD stop serving an application's listeners and routes when the relation with it is removed.
- MAY offer this interface on more than one endpoint, with different policies. For example, istio-ingress-k8s never puts the routes from its `istio-ingress-route-unauthenticated` endpoint behind authentication.

### Requirer

- MUST write `config` to its app data from the leader unit.
- MUST write its whole configuration each time, replacing the one it wrote before.
- MUST set `model` to the name of its own model, and name backend services in that model.
- MUST attach each route to a listener that is also in its `listeners`.
- SHOULD give each route a name that is unique among its own routes, since the provider uses it in the names of the resources it creates.
- SHOULD treat the ingress as not ready while `external_host` is unset, and build its URL with `https` when `tls_enabled` is `True` and `http` otherwise.
- SHOULD allow for `external_host` including a port and a path, rather than treating it as only a hostname.
- SHOULD, on the standard ports, listen on 443 when `tls_enabled` is `True` and on 80 otherwise.

## Limitations

istio-ingress-k8s applies only the path of an HTTP match and the method of a gRPC match. It ignores `headers`, the HTTP `method`, `hostnames`, backend `weight`, and the filters on gRPC routes, so a requirer SHOULD NOT rely on them.
