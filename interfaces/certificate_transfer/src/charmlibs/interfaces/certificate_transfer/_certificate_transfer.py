# Copyright 2025 Canonical Ltd.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Source code of ``certificate_transfer_interface.certificate_transfer`` v1.15."""

import hashlib
import json
import logging
from collections.abc import MutableMapping
from typing import Any

import pydantic
from ops import (
    CharmEvents,
    EventBase,
    EventSource,
    Handle,
    Relation,
    RelationBrokenEvent,
    RelationChangedEvent,
    RelationCreatedEvent,
    RelationNotFoundError,
)
from ops.charm import CharmBase
from ops.framework import Object, StoredState

logger = logging.getLogger(__name__)

IS_PYDANTIC_V1 = int(pydantic.version.VERSION.split(".")[0]) < 2


class TLSCertificatesError(Exception):
    """Base class for custom errors raised by this library."""


class DataValidationError(TLSCertificatesError):
    """Raised when data validation fails."""


class DatabagModel(pydantic.BaseModel):
    """Base databag model.

    Supports both pydantic v1 and v2.
    """

    if IS_PYDANTIC_V1:

        class Config:
            """Pydantic config."""

            # ignore any extra fields in the databag
            extra = "ignore"
            """Ignore any extra fields in the databag."""
            allow_population_by_field_name = True
            """Allow instantiating this class by field name (instead of forcing alias)."""

        _NEST_UNDER = None

    model_config = pydantic.ConfigDict(
        # tolerate additional keys in databag
        extra="ignore",
        # Allow instantiating this class by field name (instead of forcing alias).
        populate_by_name=True,
        # Custom config key: whether to nest the whole datastructure (as json)
        # under a field or spread it out at the toplevel.
        _NEST_UNDER=None,
    )  # type: ignore
    """Pydantic config."""

    @classmethod
    def load(cls, databag: MutableMapping[str, Any]):
        """Load this model from a Juju databag."""
        if IS_PYDANTIC_V1:
            return cls._load_v1(databag)
        nest_under = cls.model_config.get("_NEST_UNDER")
        if nest_under:
            return cls.model_validate(json.loads(databag[nest_under]))

        try:
            data = {
                k: json.loads(v)
                for k, v in databag.items()
                # Don't attempt to parse model-external values
                if k in {(f.alias or n) for n, f in cls.model_fields.items()}
            }
        except json.JSONDecodeError as e:
            msg = f"invalid databag contents: expecting json. {databag}"
            logger.error(msg)
            raise DataValidationError(msg) from e

        try:
            return cls.model_validate_json(json.dumps(data))
        except pydantic.ValidationError as e:
            msg = f"failed to validate databag: {databag}"
            logger.debug(msg, exc_info=True)
            raise DataValidationError(msg) from e

    @classmethod
    def _load_v1(cls, databag: MutableMapping[str, Any]):
        """Load implementation for pydantic v1."""
        if cls._NEST_UNDER:
            return cls.parse_obj(json.loads(databag[cls._NEST_UNDER]))  # type: ignore

        try:
            data = {
                k: json.loads(v)
                for k, v in databag.items()
                # Don't attempt to parse model-external values
                if k in {f.alias for f in cls.__fields__.values()}  # type: ignore
            }
        except json.JSONDecodeError as e:
            msg = f"invalid databag contents: expecting json. {databag}"
            logger.error(msg)
            raise DataValidationError(msg) from e

        try:
            return cls.parse_raw(json.dumps(data))  # type: ignore
        except pydantic.ValidationError as e:
            msg = f"failed to validate databag: {databag}"
            logger.debug(msg, exc_info=True)
            raise DataValidationError(msg) from e

    def dump(self, databag: MutableMapping[str, Any] | None = None, clear: bool = True):
        """Write the contents of this model to Juju databag.

        Args:
            databag: The databag to write to.
            clear: Whether to clear the databag before writing.

        Returns:
            MutableMapping: The databag.
        """
        if IS_PYDANTIC_V1:
            return self._dump_v1(databag, clear)
        if clear and databag:
            databag.clear()

        if databag is None:
            databag = {}
        nest_under = self.model_config.get("_NEST_UNDER")
        if nest_under:
            databag[nest_under] = self.model_dump_json(
                by_alias=True,
                # skip keys whose values are default
                exclude_defaults=True,
            )
            return databag

        dct = self.model_dump(mode="json", by_alias=True, exclude_defaults=False)
        databag.update({k: json.dumps(v) for k, v in dct.items()})
        return databag

    def _dump_v1(self, databag: MutableMapping[str, Any] | None = None, clear: bool = True):
        """Dump implementation for pydantic v1."""
        if clear and databag:
            databag.clear()

        if databag is None:
            databag = {}

        if self._NEST_UNDER:
            databag[self._NEST_UNDER] = self.json(by_alias=True, exclude_defaults=False)  # type: ignore
            return databag

        # On pydantic v1, the v2 `model_config` class attribute is a regular field: leave it out.
        dct = json.loads(
            self.json(by_alias=True, exclude_defaults=False, exclude={"model_config"})  # type: ignore
        )
        databag.update({k: json.dumps(v) for k, v in dct.items()})

        return databag


class ProviderApplicationData(DatabagModel):
    """Provider App databag model."""

    if int(pydantic.version.VERSION.split(".")[0]) < 2:
        certificates: set[str] = pydantic.Field(
            description="The set of certificates that will be transferred to a requirer",
            default_factory=set,
        )
    else:
        certificates: set[str] = pydantic.Field(
            description="The set of certificates that will be transferred to a requirer",
            default=set(),
        )
    version: int = pydantic.Field(
        description="Version of the interface used in this databag",
        default=1,
    )

    # Sets serialize in iteration order, which varies between processes (hash randomization).
    # Sort them so that the same certificates always produce the same databag content,
    # avoiding spurious relation-changed events on the requirer.
    if IS_PYDANTIC_V1:

        class Config(DatabagModel.Config):
            """Pydantic config."""

            json_encoders = {set: sorted}  # noqa: RUF012
            """Serialize sets as sorted lists."""

    else:

        @pydantic.field_serializer("certificates")
        def _serialize_certificates(self, certificates: set[str]) -> list[str]:
            return sorted(certificates)


class ProviderUnitDataV0(DatabagModel):
    """Provider Unit databag v0 model."""

    ca: str
    certificate: str
    chain: list[str] | None = None
    version: int = pydantic.Field(
        description="Version of the interface used in this databag",
        default=0,
    )


class RequirerApplicationData(DatabagModel):
    """Requirer App databag model."""

    version: int = pydantic.Field(
        description="Version of the interface supported by this requirer",
        default=1,
    )


class CertificateTransferProvides(Object):
    """Certificate Transfer provider class to be instantiated by charms sending certificates."""

    def __init__(self, charm: CharmBase, relationship_name: str):
        super().__init__(charm, relationship_name + "_v1")
        self.charm = charm
        self.relationship_name = relationship_name

    def add_certificates(self, certificates: set[str], relation_id: int | None = None) -> None:
        """Add certificates from a set to relation data.

        Adds certificate to all relations if relation_id is not provided.

        Args:
            certificates (Set[str]): A set of certificate strings in PEM format
            relation_id (int): Juju relation ID

        Returns:
            None
        """
        if not self.charm.unit.is_leader():
            logger.warning("Only the leader unit can add certificates to this relation")
            return
        relations = self._get_active_relations(relation_id)
        if not relations:
            if relation_id is not None:
                logger.debug(
                    "At least 1 matching relation ID not found with the relation name '%s'",
                    self.relationship_name,
                )
            else:
                logger.debug(
                    "No active relations found with the relation name '%s'",
                    self.relationship_name,
                )
            return

        for relation in relations:
            try:
                existing_data = self._get_relation_data(relation)
                existing_data.update(certificates)
                self._set_relation_data(relation, existing_data)
            except RelationNotFoundError:  # noqa: PERF203
                self._log_relation_not_found(relation)

    def remove_all_certificates(self, relation_id: int | None = None) -> None:
        """Remove all certificates from relation data.

        Removes all certificates from all relations if relation_id not given

        Args:
            relation_id (int): Relation ID

        Returns:
            None
        """
        if not self.charm.unit.is_leader():
            logger.warning("Only the leader unit can add certificates to this relation")
            return
        relations = self._get_active_relations(relation_id)
        if not relations:
            if relation_id is not None:
                logger.debug(
                    "At least 1 matching relation ID not found with the relation name '%s'",
                    self.relationship_name,
                )
            else:
                logger.debug(
                    "No active relations found with the relation name '%s'",
                    self.relationship_name,
                )
            return

        for relation in relations:
            try:
                self._set_relation_data(relation, set())
            except RelationNotFoundError:  # noqa: PERF203
                self._log_relation_not_found(relation)

    def remove_certificate(
        self,
        certificate: str,
        relation_id: int | None = None,
    ) -> None:
        """Remove a given certificate from relation data.

        Removes certificate from all relations if relation_id not given

        Args:
            certificate (str): Certificate in PEM format that's in the list
            relation_id (int): Relation ID

        Returns:
            None
        """
        if not self.charm.unit.is_leader():
            logger.warning("Only the leader unit can add certificates to this relation")
            return
        relations = self._get_active_relations(relation_id)
        if not relations:
            if relation_id is not None:
                logger.debug(
                    "At least 1 matching relation ID not found with the relation name '%s'",
                    self.relationship_name,
                )
            else:
                logger.debug(
                    "No active relations found with the relation name '%s'",
                    self.relationship_name,
                )
            return

        for relation in relations:
            try:
                existing_data = self._get_relation_data(relation)
                existing_data.discard(certificate)
                self._set_relation_data(relation, existing_data)
            except RelationNotFoundError:  # noqa: PERF203
                self._log_relation_not_found(relation)

    def _log_relation_not_found(self, relation: Relation) -> None:
        logger.warning(
            "Skipping not found relation %d with the relation name '%s'",
            relation.id,
            self.relationship_name,
        )

    def _get_active_relations(self, relation_id: int | None = None) -> list[Relation]:
        """Get the relation if relation is active and id is given, or all active relations."""
        if relation_id is not None:
            relation = self.model.get_relation(
                relation_name=self.relationship_name, relation_id=relation_id
            )
            if relation and relation.active:
                return [relation]
            return []

        return [
            relation
            for relation in self.model.relations[self.relationship_name]
            if relation.active
        ]

    def _set_relation_data(self, relation: Relation, data: set[str]) -> None:
        """Set the given relation data."""
        if relation.data.get(relation.app, {}).get("version", "0") == "1":
            databag = relation.data[self.model.app]
            ProviderApplicationData(certificates=data).dump(databag, True)
        else:
            if "version" in relation.data.get(relation.app, {}):
                logger.warning(
                    (
                        "Requirer in relation %d is using version %s of the interface,",
                        "defaulting to version 0.",
                        "This is deprecated, please consider upgrading the requirer",
                        "to version 1 of the library.",
                    ),
                    relation.id,
                    relation.data[relation.app]["version"],
                )
            else:
                logger.warning(
                    (
                        "Requirer in relation %d did not provide version field,",
                        "defaulting to version 0.",
                        "This is deprecated, please consider upgrading the requirer",
                        "to version 1 of the library.",
                    ),
                    relation.id,
                )

            app_databag = relation.data[self.model.app]
            ProviderApplicationData(certificates=data).dump(app_databag, True)

            databag = relation.data[self.model.unit]
            if data:
                certificates = sorted(data)
                ProviderUnitDataV0(
                    ca=certificates[0], certificate=certificates[0], chain=certificates
                ).dump(databag, True)

    def _get_relation_data(self, relation: Relation) -> set[str]:
        """Get the given relation data."""
        try:
            if relation.data.get(relation.app, {}).get("version", "0") == "1":
                databag = relation.data[self.model.app]
                return ProviderApplicationData().load(databag).certificates
            else:
                databag = relation.data[self.model.unit]
                certs = ProviderUnitDataV0.load(databag).chain
                if certs is None:
                    return set()
                return set(certs)
        except DataValidationError as e:
            logger.error(
                (
                    "Error parsing relation databag: %s. ",
                    "Make sure not to interact with the databags "
                    "except using the public methods in the provider library "
                    "and use version V1.",
                ),
                e.args,
            )
            return set()


class CertificatesAvailableEvent(EventBase):
    """Charm Event triggered when the set of provided certificates is updated."""

    def __init__(
        self,
        handle: Handle,
        certificates: set[str],
        relation_id: int,
    ):
        super().__init__(handle)
        self.certificates = certificates
        self.relation_id = relation_id

    def snapshot(self) -> dict[str, set[str] | int]:
        """Return snapshot."""
        return {
            "certificates": self.certificates,
            "relation_id": self.relation_id,
        }

    def restore(self, snapshot: dict[str, set[str] | int]):
        """Restores snapshot."""
        self.certificates = snapshot["certificates"]
        self.relation_id = snapshot["relation_id"]


class CertificatesRemovedEvent(EventBase):
    """Charm Event triggered when the set of provided certificates is removed."""

    def __init__(self, handle: Handle, relation_id: int):
        super().__init__(handle)
        self.relation_id = relation_id

    def snapshot(self) -> dict[str, int]:
        """Return snapshot."""
        return {"relation_id": self.relation_id}

    def restore(self, snapshot: dict[str, int]):
        """Restores snapshot."""
        self.relation_id = snapshot["relation_id"]


class CertificateTransferRequirerCharmEvents(CharmEvents):
    """List of events that the Certificate Transfer requirer charm can leverage."""

    certificate_set_updated = EventSource(CertificatesAvailableEvent)
    certificates_removed = EventSource(CertificatesRemovedEvent)


class CertificateTransferRequires(Object):
    """Certificate transfer requirer class to be instantiated by charms expecting certificates."""

    on = CertificateTransferRequirerCharmEvents()  # type: ignore
    _stored = StoredState()

    def __init__(
        self,
        charm: CharmBase,
        relationship_name: str,
    ):
        """Observe events related to the relation.

        Args:
            charm: Charm object
            relationship_name: Juju relation name
        """
        super().__init__(charm, relationship_name + "_v1")
        self.relationship_name = relationship_name
        self.charm = charm
        self._stored.set_default(certificate_hashes={})
        self.framework.observe(
            charm.on[relationship_name].relation_changed, self._on_relation_changed
        )
        self.framework.observe(
            charm.on[relationship_name].relation_broken, self._on_relation_broken
        )
        self.framework.observe(
            charm.on[relationship_name].relation_created, self._on_relation_created
        )

    def _on_relation_changed(self, event: RelationChangedEvent) -> None:
        """Emit certificate set updated event if the set of certificates has changed.

        Args:
            event: Juju event

        Returns:
            None
        """
        certificates = self.get_all_certificates(event.relation.id)
        key = self._stored_hash_key(event.relation)
        certificates_hash = self._hash_certificates(certificates)
        previous_hash = self._stored.certificate_hashes.get(key)
        remote_unit = event.unit.name if event.unit else None
        if previous_hash == certificates_hash:
            logger.info(
                "Relation %s changed (remote unit %s) but its %d certificate(s) are unchanged "
                "(hash %s), not emitting certificate_set_updated",
                key,
                remote_unit,
                len(certificates),
                certificates_hash,
            )
            return
        logger.info(
            "Certificates in relation %s changed (remote unit %s): now %d certificate(s), "
            "hash %s (previously %s), emitting certificate_set_updated",
            key,
            remote_unit,
            len(certificates),
            certificates_hash,
            previous_hash,
        )
        self._stored.certificate_hashes[key] = certificates_hash
        self.on.certificate_set_updated.emit(
            certificates=certificates,
            relation_id=event.relation.id,
        )

    @staticmethod
    def _stored_hash_key(relation: Relation) -> str:
        """Return the key for a relation's certificate hash, in Juju's ``<endpoint>:<id>`` form."""
        return f"{relation.name}:{relation.id}"

    @staticmethod
    def _hash_certificates(certificates: set[str]) -> str:
        """Return a hash of the certificates that doesn't depend on their order."""
        return hashlib.sha256(json.dumps(sorted(certificates)).encode()).hexdigest()

    def _on_relation_broken(self, event: RelationBrokenEvent) -> None:
        """Handle relation broken event.

        Args:
            event: Juju event

        Returns:
            None
        """
        self._stored.certificate_hashes.pop(self._stored_hash_key(event.relation), None)
        self.on.certificates_removed.emit(relation_id=event.relation.id)

    def _on_relation_created(self, event: RelationCreatedEvent) -> None:
        """Handle relation created event.

        Args:
            event: Juju event

        Returns:
            None
        """
        if not self.model.unit.is_leader():
            logger.debug("Only leader unit sets the version number in the app databag")
            return
        databag = event.relation.data[self.model.app]
        RequirerApplicationData().dump(databag, False)

    def get_all_certificates(self, relation_id: int | None = None) -> set[str]:
        """Get transferred certificates.

        If no relation id is given, certificates from all relations will be
        provided in a concatenated list.

        Args:
            relation_id: The id of the relation to get the certificates from.
        """
        relations = self._get_active_relations(relation_id)
        result: set[str] = set()
        for relation in relations:
            data = self._get_relation_data(relation)
            result = result.union(data)
        return result

    def get_all_certificates_by_relation(
        self, relation_id: int | None = None
    ) -> dict[int, list[str]]:
        """Get a deterministic list of certificates grouped by relation.

        - Grouped by relation_id.
        - The list order is sorted lexicographically by PEM content.

        Args:
            relation_id: If provided, only certificates for this relation are returned.

        Returns:
            Dict where keys are relation IDs and values are ordered lists of PEMs.
        """
        relations = self._get_active_relations(relation_id)
        result: dict[int, list[str]] = {}
        for relation in relations:
            certificates = sorted(self._get_relation_data(relation))
            result[relation.id] = certificates
        return result

    def is_ready(self, relation: Relation) -> bool:
        """Check if the relation is ready by checking that it has valid relation data."""
        databag = relation.data[relation.app]
        try:
            ProviderApplicationData().load(databag)
            return True
        except DataValidationError:
            return False

    def _get_relation_data(self, relation: Relation) -> set[str]:
        """Get the given relation data."""
        try:
            databag = relation.data[relation.app]
            certificates = ProviderApplicationData().load(databag).certificates
            if not certificates and databag.get("version", "0") != "1" and relation.units:
                unit = next(iter(relation.units))
                databag = relation.data.get(unit, {})
                certs = ProviderUnitDataV0.load(databag).chain
                if certs is None:
                    return set()
                return set(certs)
            return certificates
        except DataValidationError as e:
            logger.error(
                (
                    "Error parsing relation databag: %s. ",
                    "Make sure not to interact with the databags "
                    "except using the public methods in the provider library "
                    "and use version V1.",
                ),
                e.args,
            )
            return set()

    def _get_active_relations(self, relation_id: int | None = None) -> list[Relation]:
        """Get the active relation if relation_id is given, all active relations otherwise."""
        if relation_id is not None and (
            relation := self.model.get_relation(
                relation_name=self.relationship_name, relation_id=relation_id
            )
        ):
            return [relation]
        return [
            relation
            for relation in self.model.relations[self.relationship_name]
            if relation.active
        ]
