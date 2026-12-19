# istio_request_auth

## Behavior

Keywords are as in RFC 2119.

### Provider

- MUST NOT write any relation data.
- MUST configure Istio, with a `RequestAuthentication` resource, to validate JWTs on requests through its gateway with the rules of each requirer that has provided a non-empty `jwt_rules`.
- MUST treat a requirer whose `jwt_rules` is missing, empty, or invalid as not ready, and MUST NOT create a `RequestAuthentication` resource for it.
- SHOULD keep using the rules of the other requirers when one requirer's rules are missing or invalid.
- SHOULD fail closed while any requirer is related, including one that is not ready, by denying requests through the gateway that have neither a validated JWT nor another form of authentication that the gateway applies.
- SHOULD stop using a requirer's rules when the relation with it is removed.

### Requirer

- MUST write its rules to its app data from the leader unit.
- MUST write all of its rules as a single `jwt_rules` list, replacing any list it wrote before.
- SHOULD write its rules as soon as the relation is created, and again whenever they change.
- SHOULD map each request header from only one claim, since Istio's API reference says that the headers in `claim_to_headers` must be unique, although Istio doesn't check this.
