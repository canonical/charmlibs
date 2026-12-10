# Unreleased

`configure()` now raises `ApplyError` when a write to a key with digits or `-` in its name (such as any `net.ipv4.*` key) is denied. Previously, the denied write was treated as applied, so the snapshot wasn't restored and the value was written to the charm and merged files.

If `sysctl` fails part way through `configure()`, so that `CommandError` is raised, the snapshot is now restored, as it already was for `ApplyError`. If restoring the snapshot also fails, the failure is logged and the original error is still raised. Previously, a failed restore after `ApplyError` raised `CommandError` instead.

# 1.0.1 - 7 December 2026

If `configure()` fails, the merged file and the `Config` mapping keep this charm's current values, instead of the merged file being rewritten without them.

# 1.0.0.post0 - 16 June 2026

Update project URLs.

# 1.0.0 - 13 February 2026

Initial release of migrated `operator_libs_linux.v0.sysctl` library (patch version 4) with minor modifications to satisfy new linter rules.
