# Changelog

## 1.2.0 - 3 December 2026

- Add directory schema and attribute mapping fields to `LdapProviderBaseData` (`ldap_schema`, `read_only`, `user_filter`, `user_search_bases`, `user_object_class`, `user_name`, `group_search_bases`, `group_object_class`, `group_name`, `group_member`) and export `LdapSchema`. `ldap_schema` accepts any non-blank string (default `'rfc2307bis'`), `read_only` parses `'true'`/`'false'` case-insensitively (default `True`), and optional fields normalize blank strings and empty search-base lists to `None`.

## 1.1.0 - 11 September 2026

- Add `ldaps_enabled` convenience property to `LdapProviderBaseData` (derived from `ldaps_urls`).

## 1.0.0

Initial release. Migrated from `charms.glauth_k8s.v0.ldap` (v0.13).
