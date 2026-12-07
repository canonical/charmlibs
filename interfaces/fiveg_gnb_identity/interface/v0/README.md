# fiveg_gnb_identity

## Behavior

Keywords are as in RFC 2119.

### Provider

- MUST write `gnb_name` and `tac` to its app data in every relation from the leader unit.
- MUST update its app data when the TAC changes.

### Requirer

- MUST NOT write any relation data.
- MUST use the name and TAC from the provider to identify the gNodeB.
