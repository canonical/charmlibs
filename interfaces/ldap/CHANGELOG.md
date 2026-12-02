# Changelog

## 1.2.0 - 1 December 2026

- Add directory schema and attribute mapping fields to `LdapProviderBaseData` (`ldap_schema`, `read_only`, `user_filter`, `user_search_bases`, `user_object_class`, `user_name`, `group_search_bases`, `group_object_class`, `group_name`, `group_member`). `ldap_schema` defaults to `'rfc2307bis'` and `read_only` defaults to `True`.

## 1.1.0 - 11 September 2026

- Add `ldaps_enabled` convenience property to `LdapProviderBaseData` (derived from `ldaps_urls`).

## 1.0.0

Initial release. Migrated from `charms.glauth_k8s.v0.ldap` (v0.13).
