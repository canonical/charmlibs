# grafana_datasource

## Behavior

Keywords are as in RFC 2119.

### Provider

- MUST serve an API that Grafana can query as a datasource of the `type` it sets. The types are in Grafana's [datasources documentation](https://grafana.com/docs/grafana/latest/datasources/).
- MUST write `grafana_source_data` to its app data from the leader unit.
- MUST write the URL of each unit's server to `grafana_source_host` in that unit's unit data, or a single URL for the whole application to `grafana_source_app_host`, or both.
- If it writes `grafana_source_app_host`, MUST write it to its app data from the leader unit. The URL can be a load balancer or an ingress.
- SHOULD also write `grafana_source_host` if the requirer might use version 0 of the `grafana_source` library, which only reads that field.
- MUST update the URLs when they change.
- MAY share the datasource UIDs that the requirer writes with other charms, for correlation.

### Requirer

- MUST add a datasource to Grafana for each provider unit that has set `grafana_source_host`, and one for the application if the provider has set `grafana_source_app_host`.
- MUST use `extra_fields` as each datasource's `jsonData`, and `secure_extra_fields` as its `secureJsonData`.
- MUST write `grafana_uid`, a unique ID for the Grafana application, to its app data from the leader unit.
- MUST write to `datasource_uids` the UID of each provider unit's datasource, and, if there is a datasource for the application, MUST write its UID to `app_datasource_uid`.
- SHOULD keep each datasource's UID the same for as long as the datasource exists.
- SHOULD write Grafana's base URL, which may be an ingress URL, to `grafana_base_url`.
- MUST remove a datasource when the provider unit or relation that it is for is removed.
