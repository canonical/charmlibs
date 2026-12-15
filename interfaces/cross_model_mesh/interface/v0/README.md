# cross_model_mesh

## Behavior

Keywords are as in RFC 2119.

This relation goes alongside another cross-model relation between the same two applications, such as one for metrics or a database. The requirer is the application that sends traffic, and the provider is the one that receives it.

### Provider

- MUST NOT write any relation data.
- MUST match a requirer's `cmr_data` to its other relations with the same application by the name that the provider's model has for that application. For this to work, each offer that includes an endpoint that the provider has a policy for also needs to include the `cross_model_mesh` endpoint.
- SHOULD use `app_name` and `juju_model_name` as the source of its [`service_mesh`](../../../service_mesh/interface/v0/README.md) policies for that application, and SHOULD update those policies when `cmr_data` changes.
- SHOULD ignore a `cmr_data` value that is missing or invalid, and keep using the values from other requirers.

### Requirer

- MUST write `cmr_data` to its app data from the leader unit, and SHOULD do so when the relation is created.
- MUST set `app_name` and `juju_model_name` to the names in its own model, rather than the names of an offer or of a remote application.
