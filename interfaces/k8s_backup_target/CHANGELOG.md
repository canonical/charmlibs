# 0.1.1 - 30 November 2026

Require `ops>=2.23.0,<4`, the first release with `Relation.save` and `Relation.load`, and `pydantic>=2.12.0`, since `Relation.save` can't serialise pydantic v1 models and 2.12.0 is the first release with wheels for every Python version this library supports (up to 3.14). Previously neither dependency had a lower bound.

# 0.1.0.post1 - 16 June 2026

Update project URLs.

# 0.1.0.post0 - 13 March 2026

Fix docs link in README.

# 0.1.0 - 5 March 2026

Initial release of the `k8s_backup_target` interface library.
