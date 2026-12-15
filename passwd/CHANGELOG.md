# 1.0.2 - 7 December 2026

Fix `remove_user(remove_home=True)`, which didn't remove the user's home directory.
`remove_user` passed `-f` to `userdel` instead of `--remove`.

Charms that already pass `remove_home=True` will now lose the user's home directory
and mail spool. `remove_user(remove_home=True)` can also now raise
`CalledProcessError` in two cases where it used to return `True`:

- The user still has running processes. `userdel` exits 8 and the user isn't removed.
- The home directory isn't owned by the user. `userdel` exits 12; the user is removed,
  but the home directory isn't.

# 1.0.1.post0 - 16 June 2026

Update project URLs.

# 1.0.1 - 17 March 2026

Fix the `TypeError` messages generated when an invalid type of user/group was used.

# 1.0.0 - 20 January 2026

Initial release of migrated `operator_libs_linux.v0.passwd` library (patch version 4)
with minor modifications to satisfy new linter rules.
