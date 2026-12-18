# Unreleased

`ContainerPath.mkdir(parents=True)` no longer applies `mode`, `user` and `group` to the parent directories it creates, matching `pathlib.Path.mkdir` and the docstring. Created parents now get the default permissions and Pebble's user and group. If your workload writes into a parent created this way, it may now get a `PermissionError`.
`ContainerPath.write_bytes` and `ContainerPath.write_text` now keep the group of an existing file when neither `user` nor `group` is given, as `LocalPath` does and the docstring says. Previously, the group was changed to the owner's default group. If Pebble isn't allowed to keep the group, the owner's default group is still used, or Pebble's user and group if it can't name the owner.
When `ContainerPath.write_bytes` and `ContainerPath.write_text` keep the owner and group of an existing file, they now pass the user and group IDs to Pebble, rather than the names. Previously, a file whose owner Pebble couldn't name became owned by Pebble's user, and a file whose group Pebble couldn't name (such as an LDAP group) got the owner's default group. Passing only `group` for a file whose owner Pebble can't name also works now. Previously, it raised `LookupError`.

# 1.4.3 - 7 December 2026

`ContainerPath.glob` now treats `?` and `[...]` in any component of the pattern as wildcards, not only `*`, so `a?/*.txt` and `[ab]c/*.txt` match like they do with `pathlib`. Previously, a non-final component without `*` was matched as a literal directory name. If you glob through a directory whose name contains `?` or `[`, escape those characters as `[?]` and `[[]`.
`ContainerPath.glob` now raises `ValueError` for a pattern that Pebble can't parse, such as one with an unmatched `[`, instead of `pebble.APIError`.

# 1.4.2 - 1 December 2026

`LocalPath.write_bytes` and `LocalPath.write_text` now set the ownership and permissions on the open file before writing any content, so content is never briefly exposed with the default permissions or owner.

# 1.4.1 - 10 November 2026

`ContainerPath.is_symlink`, `rmdir` and `unlink` now treat the path's name literally, rather than as a glob pattern. Previously, names containing `*`, `?`, `[` or `\` could match the wrong entry, or none, and a name matching several entries raised an `AssertionError`.

# 1.4.0 - 9 November 2026

`ContainerPath` now provides `is_relative_to` and `with_stem`, matching `pathlib.Path` on Python 3.9+.
`with_stem` is also part of `PathProtocol`; `is_relative_to` is not, because `pathlib`'s signature doesn't settle until Python 3.12.
`ContainerPath.match` now accepts a `str | os.PathLike[str]` pattern, matching `pathlib.Path.match` on Python 3.12+.
`ContainerPath.match` also explicitly rejects `ContainerPath` arguments with a `TypeError` (since `ContainerPath` is not `os.PathLike`), restoring the pre-3.14 behaviour: Python 3.14's `pathlib.PurePath.match` accepts any object that implements `with_segments`, which would otherwise silently let a `ContainerPath` through.

# 1.3.0.post0 - 16 June 2026

Update project URLs.

# 1.3.0 - 2 June 2026

`PathProtocol.glob` and `LocalPath.glob` now accept a `str | os.PathLike[str]` pattern, matching `ContainerPath.glob` and `pathlib.Path.glob` on Python 3.13+.

# 1.2.1 - 6 February 2026

`PathProtocol` `iterdir` and `glob` now only promise to return an `Iterator` rather than a `Generator`.
This is technically a breaking change for users that expected to be able to use the `Generator` `send` method with these values.
However, this is being treated as a fix rather than a breaking change because:
1. Sending values to these generators was never meaningful -- the values were ignored, both by `LocalPath` and by `ContainerPath`.
2. `LocalPath` on Python 3.13+ already no longer returns a `Generator`, because `pathlib.Path` instead returns a `map` `Iterator`.
3. This is a type-annotation-only change, and only for `PathProtocol` -- `ContainerPath` still returns `Generator` objects and is typed as such, while `LocalPath` returns whatever `pathlib.Path` does.

# 1.2.0.post0 - 14 October 2025

Update project URLs.

# 1.2.0 - 8 September 2025

Drop Python 3.8 and 3.9 support.

# 1.1.1 - 3 Sep 2025

Add `missing_ok` argument to unlink method.

# 1.0.0.post0 - 8 Aug 2025

Small docstring update.

# 1.0.0 - 25 April 2025

Stable release.

# 0.0.0 - 24 April 2025

Beta release.
