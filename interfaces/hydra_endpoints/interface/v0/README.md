# hydra_endpoints

## Behavior

Keywords are as in RFC 2119.

### Provider

- MUST serve the admin and public APIs at the URLs that it writes.
- MUST write `admin_endpoint` and `public_endpoint` to its app data from the leader unit.
- MUST update its app data when either URL changes.

### Requirer

- MUST NOT write any relation data.
- MUST use the URLs to set up its integration with Hydra.
