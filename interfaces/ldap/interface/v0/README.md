# ldap

## Glossary of LDAP terms

| Abbreviation |            Term            |
|:------------:|:--------------------------:|
|      DN      |     Distinguished Name     |
|     DIT      | Directory Information Tree |

## Behavior

Keywords are as in RFC 2119.

### Provider

- MUST write to its app data from the leader unit.
- MUST create a bind account in the DIT for the requirer and write its DN as `bind_dn`, and SHOULD base the account on the requirer's `user` and `group`.
- MUST put the bind account's password in a Juju secret, under the `password` key, MUST grant the secret to the relation, and MUST write its ID as `bind_password_secret`, rather than putting the password in its app data.
- SHOULD delete the secret when the relation is removed.
- MAY write the URLs, base DN, and StartTLS setting before it has created the bind account.
- MAY describe the directory in `ldap_schema`, `read_only`, `user_filter`, `user_search_bases`, and `group_search_bases`, and name its attributes in `user_object_class`, `user_name`, `group_object_class`, `group_name`, and `group_member`.
- MUST update its app data when any of the data changes.

### Requirer

- MUST write `user` and `group` to its app data from the leader unit, for the provider to name the bind account and its group.
- SHOULD avoid the [special characters in RFC 2253](https://datatracker.ietf.org/doc/html/rfc2253#section-2.4) in `user` and `group`.
- SHOULD treat the relation as not ready until the provider's app data has `urls` and `bind_dn`.
- MUST use the LDAP configuration from the provider to configure its application, and MUST read the bind password from the secret.
- SHOULD treat an absent `ldap_schema` as `rfc2307bis` and an absent `read_only` as `True`, since older providers don't write them.
- SHOULD use its own defaults for the directory's schema when a search base or attribute name is absent.
