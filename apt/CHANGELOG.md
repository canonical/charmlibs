# 1.0.2 - 4 December 2026

Require `opentelemetry-api>=1.16.0`. Older releases import `pkg_resources`, which isn't available in an environment without setuptools, so the library fails to import with them.

# 1.0.1 - 4 December 2026

Raise `PackageNotFoundError` instead of `KeyError` for virtual packages in `from_apt_cache`.

# 1.0.0.post1 - 16 June 2026

Update project URLs.

# 1.0.0.post0 - 14 October 2025

Update project URLs.

# 1.0.0 - 1 September 2025

Initial release of migrated `operator_libs_linux.v0.apt` library (patch version 19).
