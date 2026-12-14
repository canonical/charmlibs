# fiveg_nrf

## Behavior

Keywords are as in RFC 2119.

### Provider

- MUST write `url` to its app data in every relation from the leader unit.
- SHOULD NOT write anything until the NRF is running.
- MUST update its app data when the URL changes.

### Requirer

- MUST NOT write any relation data.
- MUST use the provider's URL to register itself, to learn about registered network functions, or both.
