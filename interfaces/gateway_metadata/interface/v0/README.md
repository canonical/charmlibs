# gateway_metadata

## Behavior

Keywords are as in RFC 2119.

### Provider

- MUST write the metadata to its app data from the leader unit.
- MUST describe the Gateway that it manages, giving the names of the Kubernetes resources as they are in the cluster.
- MUST write the same metadata to every relation on the endpoint, since it describes a single Gateway.
- SHOULD publish the metadata when a relation changes and whenever it reconciles its Gateway, replacing what it wrote before, so that a new relation gets the metadata and existing relations see any change.

### Requirer

- MUST NOT write any relation data.
- SHOULD set `limit: 1` on its endpoint, since the metadata describes a single Gateway.
- SHOULD treat the relation as not ready until the provider's app data has metadata that it can parse.
- SHOULD take the names of the Gateway's resources from the metadata rather than deriving them from the provider's application name, since providers name their Deployment and ServiceAccount differently.
- SHOULD stop using the metadata when the relation is removed.
