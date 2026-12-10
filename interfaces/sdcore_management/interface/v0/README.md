# sdcore_management

## Behavior

Keywords are as in RFC 2119.

### Provider

- MUST write `management_url` to its app data in every relation from the leader unit.
- SHOULD NOT write anything until the address of the service is known.
- MUST update its app data when the address changes.

### Requirer

- MUST NOT write any relation data.
- MUST use the address from the provider to connect to the configuration service.
