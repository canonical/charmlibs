# sloth

## Behavior

Keywords are as in RFC 2119.

### Provider

- MUST write its SLO specifications to its app data from the leader unit.
- MUST write all of its SLO specifications as a single YAML list in `slos`, replacing any list it wrote before.
- MUST only write SLO specifications that have a `version` that contains a `/` (such as `prometheus/v1`), a `service`, and at least one SLO.
- SHOULD add its Juju topology labels to the `error_query` and `total_query` of each SLI, unless it forwards SLO specifications on behalf of other applications.

### Requirer

- MUST NOT write to the relation data.
- SHOULD collect the SLO specifications from every related application, and treat a missing `slos` value as no SLO specifications.
- SHOULD ignore SLO specifications that aren't valid, and keep using those from other applications. MAY ignore all of an application's SLO specifications if any of them is invalid, as the library does.
- SHOULD stop using an application's SLO specifications when the relation with it is removed.
