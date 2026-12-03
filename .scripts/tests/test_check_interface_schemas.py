# Copyright 2026 Canonical Ltd.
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

# ruff: noqa: D103 (function docstrings)

"""Unit tests for the check_interface_schemas script, using deliberately broken schemas."""

from __future__ import annotations

import json
import sys
import textwrap
import typing

import check_interface_schemas as cis
import pytest

if typing.TYPE_CHECKING:
    import pathlib
    from collections.abc import Callable, Iterator

_EMPTY = """
ProviderUnitData = None
RequirerAppData = None
RequirerUnitData = None
"""


def _schema(models: str) -> str:
    """Return a schema defining `models`, with every other databag empty."""
    return textwrap.dedent(models) + _EMPTY


@pytest.fixture
def check(tmp_path: pathlib.Path) -> Iterator[Callable[[str], list[str]]]:
    """Return a function that writes a schema to a file and returns its problems."""
    modules_before = set(sys.modules)

    def check(source: str) -> list[str]:
        path = tmp_path / 'schema.py'
        path.write_text(source)
        return cis._check('fake-interface', path)

    yield check
    for name in set(sys.modules) - modules_before:
        if name.startswith('schema_'):
            del sys.modules[name]


@pytest.mark.parametrize(
    'source',
    [
        pytest.param(
            _schema("""
                import pydantic

                class ProviderAppData(pydantic.BaseModel):
                    port: int = pydantic.Field(examples=[6379])
                    hosts: list[str] | None = None
            """),
            id='pydantic',
        ),
        pytest.param(
            _schema("""
                import dataclasses

                @dataclasses.dataclass
                class ProviderAppData:
                    port: int
                    hosts: list[str] | None = None
            """),
            id='dataclass',
        ),
        pytest.param(
            _schema("""
                import pydantic

                class ProviderAppData(pydantic.BaseModel):
                    port: int | None = None

                    @staticmethod
                    def __juju_decoder__(value: str) -> str:
                        return value

                    @staticmethod
                    def __juju_encoder__(value: object) -> str:
                        return '' if value is None else str(value)
            """),
            id='bare-string-codec',
        ),
        pytest.param(
            _schema("""
                import json
                from collections import abc

                import pydantic
                import pydantic_core
                from typing_extensions import TypedDict

                class Receiver(TypedDict):
                    url: str

                class ProviderAppData(pydantic.BaseModel):
                    receivers: list[Receiver] = pydantic.Field(
                        examples=[[{'url': 'http://tempo:4318'}]],
                    )
            """),
            id='allowed-imports',
        ),
        pytest.param(_schema('ProviderAppData = None'), id='all-empty'),
    ],
)
def test_complies(check: Callable[[str], list[str]], source: str):
    assert check(source) == []


@pytest.mark.parametrize(
    ('source', 'expected'),
    [
        pytest.param(
            'ProviderAppData = None\nProviderUnitData = None\n',
            'does not define `RequirerAppData`, `RequirerUnitData`',
            id='missing-name',
        ),
        pytest.param(
            _schema('ProviderSchema = None\nProviderAppData = None'),
            'defines `ProviderSchema`, from the retired interface tester format',
            id='legacy-name',
        ),
        pytest.param(
            _schema('def decode(value): ...\nProviderAppData = None'),
            'defines a module-level `decode`',
            id='module-level-codec',
        ),
        pytest.param(
            _schema("""
                import pydantic

                class ProviderAppData(pydantic.BaseModel):
                    @staticmethod
                    def __juju_decoder__(value: str) -> str:
                        return value
            """),
            'declares `__juju_decoder__` but not `__juju_encoder__`',
            id='half-codec',
        ),
        pytest.param(
            _schema("""
                import pydantic

                class ProviderAppData(pydantic.BaseModel):
                    __juju_decoder__ = 'json'
                    __juju_encoder__ = 'json'
            """),
            '`ProviderAppData.__juju_decoder__` is not callable',
            id='non-callable-codec',
        ),
        pytest.param(
            _schema("""
                import pydantic

                class ProviderAppData(pydantic.BaseModel):
                    data: pydantic.Json[dict[str, int]]
            """),
            '`ProviderAppData.data` is annotated with `pydantic.Json`',
            id='json-required',
        ),
        pytest.param(
            _schema("""
                import pydantic

                class ProviderAppData(pydantic.BaseModel):
                    data: pydantic.Json[list[int]] | None = None
            """),
            '`ProviderAppData.data` is annotated with `pydantic.Json`',
            id='json-optional',
        ),
        pytest.param(
            _schema("""
                import pydantic

                class ProviderAppData(pydantic.BaseModel):
                    data: pydantic.Json
            """),
            '`ProviderAppData.data` is annotated with `pydantic.Json`',
            id='json-bare',
        ),
        pytest.param(
            _schema("""
                import typing
                import pydantic

                class ProviderAppData(pydantic.BaseModel):
                    data: typing.Annotated[dict[str, int], pydantic.Json]
            """),
            '`ProviderAppData.data` is annotated with `pydantic.Json`',
            id='json-bare-annotated',
        ),
        pytest.param(
            _schema('ProviderAppData = 42'),
            '`ProviderAppData` is int, not a class',
            id='not-a-class',
        ),
        pytest.param(
            _schema('class ProviderAppData: ...'),
            'neither a Pydantic `BaseModel` subclass nor a dataclass',
            id='plain-class',
        ),
        pytest.param(
            _schema('import ops\nProviderAppData = None'),
            'failed to import: ImportError: imports `ops`, but a schema may only import',
            id='imports-ops',
        ),
        pytest.param(
            _schema('import yaml.representer\nProviderAppData = None'),
            'failed to import: ImportError: imports `yaml`, but a schema may only import',
            id='imports-yaml',
        ),
        pytest.param(
            _schema('import interface_tester\nProviderAppData = None'),
            'must not depend on `pytest-interface-tester`',
            id='imports-interface-tester',
        ),
        pytest.param(
            _schema("""
                import pydantic

                class ProviderAppData(pydantic.BaseModel):
                    version: str

                    @pydantic.field_validator('version')
                    @classmethod
                    def _check(cls, value: str) -> str:
                        if value != 'v1':
                            raise ValueError('must be v1')
                        return value
            """),
            "`ProviderAppData`: couldn't build an instance",
            id='unsatisfiable-validator',
        ),
        pytest.param(
            _schema("""
                import pydantic

                class ProviderAppData(pydantic.BaseModel):
                    port: int = pydantic.Field(examples=['not a port'])
            """),
            "`ProviderAppData`: couldn't build an instance",
            id='bad-example',
        ),
        pytest.param(
            _schema("""
                import pydantic

                class ProviderAppData(pydantic.BaseModel):
                    port: int = pydantic.Field(examples=[6379])

                    @pydantic.field_serializer('port')
                    def _dump(self, value: int) -> str:
                        return str(value + 1)
            """),
            '`ProviderAppData`: saving what it loaded wrote',
            id='lossy-round-trip',
        ),
    ],
)
def test_problem(check: Callable[[str], list[str]], source: str, expected: str):
    problems = check(source)
    assert any(expected in problem for problem in problems), problems


@pytest.fixture
def fake_ls(monkeypatch: pytest.MonkeyPatch):
    """Make `ls.py` list `tracing` and `vault-kv` with schemas, and `no-schema` without."""
    entries = [
        {'name': 'no-schema', 'schema_path': ''},
        {'name': 'tracing', 'schema_path': 'tracing.py'},
        {'name': 'vault-kv', 'schema_path': 'vault-kv.py'},
    ]

    def check_output(*args: object, **kwargs: object) -> str:
        return json.dumps(entries)

    monkeypatch.setattr(cis.subprocess, 'check_output', check_output)


@pytest.mark.usefixtures('fake_ls')
@pytest.mark.parametrize(
    ('interfaces', 'expected'),
    [([], ['tracing', 'vault-kv']), (['vault-kv'], ['vault-kv'])],
)
def test_schemas(interfaces: list[str], expected: list[str]):
    assert [name for name, _ in cis._schemas(interfaces)] == expected


@pytest.mark.usefixtures('fake_ls')
def test_schemas_unknown():
    with pytest.raises(ValueError, match=r'named `tracng`, `no-schema`\.'):
        cis._schemas(['tracing', 'tracng', 'no-schema'])
