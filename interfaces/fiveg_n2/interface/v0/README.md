# fiveg_n2

## Behavior

Keywords are as in RFC 2119.

### Provider

- MUST write `amf_ip_address`, `amf_hostname`, and `amf_port` to its app data in every relation from the leader unit.
- SHOULD NOT write anything until the AMF is running and its IP address and hostname are known.
- MUST update its app data when the IP address, hostname, or port changes.

### Requirer

- MUST NOT write any relation data.
- MUST use the IP address, the hostname, and the port from the provider (or a subset of them) to connect to the N2 interface.
- SHOULD treat the relation as not ready until the provider's app data is valid.
