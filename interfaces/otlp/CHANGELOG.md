# Changelog

All notable changes to the charmlibs.interfaces.otlp library will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0]

### Added

- Initial release of charmlibs.interfaces.otlp
- `OtlpRequirer` for consuming OTLP endpoints from a provider relation
- `OtlpProvider` for publishing OTLP endpoints to requirer relations
- `OtlpEndpoint` pydantic model representing a single OTLP endpoint (protocol, URL, telemetries); used to communicate the required information for a server offering an OTLP API endpoint
- Support for filtering endpoints by protocol (`http`, `grpc`) and telemetry type (`logs`, `metrics`, `traces`)
- `gRPC` is favoured over `HTTP` when multiple endpoints are available
- Support for publishing LogQL and PromQL rules via `OtlpRequirer.publish()`
- LZMA+base64 compression of rules in the requirer databag to avoid Juju databag size limits
- `OtlpProvider.rules()` for fetching rules from all requirer relations with injected Juju topology and validation
- Generic aggregator rules automatically included in every requirer's published rule set
- Python 3.10+ compatibility

## [0.2.0]

### Updated

- Replace the requirer's rule path interface with an interface accepting an object containing rules
- Generic PromQL alert rules for requirer charms that are of the aggregator or application type

## [0.3.0]

### Added

- Added an `insecure` field to the OtlpEndpoint(s) in the databag to communicate TLS, required for some gRPC applications

## [0.4.0]

### Updated

- `OtlpProvider.rules` now returns a mapping of relation ID to a RuleStore object

## [0.5.0]

### Updated

- Separated the package into 2 private modules: _otlp and _rules
- Enable user-defined rule labels

## [0.6.0]

### Updated

- `OtlpProvider.rules` keeps the valid rule groups of a query type when another group of that type fails validation, instead of discarding the whole query type
- Dropped rule groups are logged as a warning per query type
- Minimum `cosl` version raised to 1.12.1

## [0.6.1] - 2026-11-30

### Fixed

- Declare the `ops>=2.23.0,<4` dependency. The library imports `ops` and uses `Relation.save` and `Relation.load`, which ops added in 2.23.0. The cap means a charm doesn't pick up an ops major version the library hasn't been tested with.
- Declare the `pydantic>=2.12.0` dependency. The library uses the pydantic v2 API directly but only got pydantic through `cosl`, which doesn't bound it. 2.12.0 is the first release with wheels for every Python version this library supports.
- Drop the runtime dependency on `requests`. Only the unit tests use it.
