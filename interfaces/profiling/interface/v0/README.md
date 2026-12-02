# profiling

## Behavior

Keywords are as in RFC 2119.

### Provider

- MUST write its OTLP gRPC ingestion endpoint to its app data from the leader unit.
- MUST accept profiles on that endpoint.
- If it has ingress, MUST advertise its ingress address, and otherwise MUST advertise its cluster-internal FQDN.
- MUST set `insecure` to `true` if the ingestion endpoint doesn't use TLS.
- MUST update its app data when the endpoint or its TLS configuration changes.

### Requirer

- MUST NOT write any relation data.
- SHOULD treat the relation as not ready until the provider's app data is valid.
- MUST NOT use TLS for the endpoint if `insecure` is `true`, and MUST use TLS otherwise.
