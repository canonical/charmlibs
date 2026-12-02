# fiveg_n3

## Behavior

Keywords are as in RFC 2119.

### Provider

- MUST write `upf_ip_address` to its app data in every relation from the leader unit.
- SHOULD NOT write anything until the IP address of its N3 (access) interface is known.
- MUST update its app data when the IP address changes.

### Requirer

- MUST NOT write any relation data.
- MUST use the UPF's IP address to establish communication over the N3 interface.
