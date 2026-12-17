# smtp

## Behavior

Keywords are as in RFC 2119.

### Provider

- MUST write the SMTP details to its app data from the leader unit.
- MUST NOT set both `password` and `password_id`.
- SHOULD use `password_id` rather than `password`, unless secrets are not supported.
- MAY offer a second endpoint on this interface that always writes `password` and never `password_id`, for requirers that don't read secrets.
- If it sets `password_id`, MUST use a Juju secret that has the password under the `password` key.
- If it owns that secret, MUST grant it to the relation, and SHOULD revoke the grant when the relation is removed. If the secret is a user secret instead, the provider can't grant it, and the secret's owner has to grant it to the requirer application.
- MUST update its app data when the SMTP details change.

### Requirer

- MUST NOT write any relation data.
- SHOULD treat the relation as not ready until the provider's app data is populated.
- If `password_id` is set, MUST read the password from the `password` key of that secret.
- If both `password` and `password_id` are set, SHOULD use `password`, as the library does.
- SHOULD use the latest revision of the secret when it changes.
