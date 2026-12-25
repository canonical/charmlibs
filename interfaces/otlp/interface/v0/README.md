# otlp

## Behavior

Keywords are as in RFC 2119.

### Provider

- MUST write its OTLP endpoints to `endpoints` in its app data from the leader unit.
- SHOULD write its endpoints again whenever they change, such as after an ingress or TLS change.
- MAY offer several endpoints, with different protocols or telemetry types.
- SHOULD use `grpc` or `http` as the `protocol` of an endpoint, and `logs`, `metrics` or `traces` as its `telemetries`.
- SHOULD set `insecure` to `true` for an endpoint that doesn't use TLS.
- MUST accept `rules` either LZMA-compressed (in the `.xz` format) and base64-encoded, or as a plain JSON object.
- SHOULD ignore the requirer's app data if it isn't valid. This means that one rule that doesn't match the schema loses all of the requirer's rules.
- SHOULD label the requirer's rules and their expressions with the requirer's Juju topology from `metadata`.
- SHOULD then check the rules group by group (for example, that the expressions are valid LogQL or PromQL, and that no two groups have the same name after any renaming), and drop only the groups that fail.
- MAY write the reason that it dropped rule groups to `event` in its app data from the leader unit.

### Requirer

- MUST write `rules` and `metadata` together to its app data from the leader unit.
- SHOULD LZMA-compress and base64-encode `rules`, to keep the relation data small.
- MAY include the generic alert rules from cos-lib in `rules`, so that there's an alert when its metrics stop arriving. The library always includes them, and uses the rules for aggregators if the charm is one, such as an OpenTelemetry Collector.
- SHOULD label its rules with its Juju topology.
- SHOULD ignore the provider's app data if it isn't valid.
- MUST ignore endpoints that use a protocol that it doesn't support, and endpoints that offer none of the telemetry types that it sends.
- SHOULD use one endpoint per relation, and prefer `grpc` to `http` when more than one endpoint is suitable.
