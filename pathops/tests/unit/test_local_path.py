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

"""Unit tests for methods of LocalPath."""

from __future__ import annotations

import grp
import os
import pathlib
import pwd
from dataclasses import dataclass

import pytest

from charmlibs.pathops import LocalPath


@dataclass
class MockPwdStruct:
    pw_gid: int
    pw_uid: int = 0


@dataclass
class MockGrpStruct:
    gr_gid: int


@pytest.mark.parametrize(
    'method',
    ['write_bytes', 'write_text'],
)
@pytest.mark.parametrize(
    ('user', 'group', 'expected_ids'),
    (
        ('user-name', 'group-name', (7, 2)),
        ('user-name', None, (7, 1)),
        (None, 'group-name', (-1, 2)),
        (None, None, None),
    ),
)
def test_write_methods_chown_the_open_file(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: pathlib.Path,
    method: str,
    user: str | None,
    group: str | None,
    expected_ids: tuple[int, int] | None,
):
    calls: list[tuple[int, int]] = []

    def fchown(_fd: int, uid: int, gid: int) -> None:
        calls.append((uid, gid))

    def getpwnam(_name: str) -> MockPwdStruct:
        return MockPwdStruct(1, 7)

    def getgrnam(_name: str) -> MockGrpStruct:
        return MockGrpStruct(2)

    monkeypatch.setattr(os, 'fchown', fchown)
    monkeypatch.setattr(pwd, 'getpwnam', getpwnam)
    monkeypatch.setattr(grp, 'getgrnam', getgrnam)
    path = LocalPath(tmp_path, 'file')
    getattr(path, method)(b'data' if method == 'write_bytes' else 'data', user=user, group=group)
    assert path.read_bytes() == b'data'
    assert calls == ([expected_ids] if expected_ids else [])


@pytest.mark.parametrize('method', ['write_bytes', 'write_text'])
@pytest.mark.parametrize('mode', [0o600, 0o444])
@pytest.mark.parametrize('existing', [False, True])
def test_write_methods_set_mode_before_writing_content(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: pathlib.Path,
    method: str,
    mode: int,
    existing: bool,
):
    path = LocalPath(tmp_path, 'file')
    if existing:
        path.write_bytes(b'old content that is longer')
        path.chmod(0o644)
    sizes_when_chmodded: list[int] = []
    real_fchmod = os.fchmod

    def fchmod(fd: int, mode: int) -> None:
        # Any old content is gone before the mode changes, and no new content is there yet.
        sizes_when_chmodded.append(os.fstat(fd).st_size)
        real_fchmod(fd, mode)

    monkeypatch.setattr(os, 'fchmod', fchmod)
    getattr(path, method)(b'new' if method == 'write_bytes' else 'new', mode=mode)
    assert sizes_when_chmodded == [0]
    assert path.read_bytes() == b'new'
    assert path.stat().st_mode & 0o777 == mode


@pytest.mark.parametrize('method', ['write_bytes', 'write_text'])
def test_write_methods_leave_an_empty_file_when_chmod_fails(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, method: str
):
    # The old content is truncated before the mode changes, so a failure leaves neither the
    # old content nor the new.
    path = LocalPath(tmp_path, 'file')
    path.write_bytes(b'old secret')

    def fchmod(_fd: int, _mode: int) -> None:
        raise PermissionError('nope')

    monkeypatch.setattr(os, 'fchmod', fchmod)
    with pytest.raises(PermissionError):
        getattr(path, method)(b'new' if method == 'write_bytes' else 'new', mode=0o600)
    assert path.read_bytes() == b''


@pytest.mark.parametrize(
    ('method', 'data'),
    [('write_bytes', 'not bytes'), ('write_text', b'not str')],
)
def test_write_methods_type_check_before_truncating(
    tmp_path: pathlib.Path, method: str, data: object
):
    path = LocalPath(tmp_path, 'file')
    path.write_bytes(b'old content')
    with pytest.raises(TypeError):
        getattr(path, method)(data)
    assert path.read_bytes() == b'old content'


@pytest.mark.parametrize(
    ('user', 'group', 'expected_ids'),
    (
        ('user-name', 'group-name', (7, 2)),
        ('user-name', None, (7, 1)),
        (None, 'group-name', (-1, 2)),
        (None, None, None),
    ),
)
def test_mkdir_calls_chown(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: pathlib.Path,
    user: str | None,
    group: str | None,
    expected_ids: tuple[int, int] | None,
):
    calls: list[tuple[pathlib.Path, int, int]] = []

    def chown(path: pathlib.Path, uid: int, gid: int) -> None:
        calls.append((path, uid, gid))

    def getpwnam(_name: str) -> MockPwdStruct:
        return MockPwdStruct(1, 7)

    def getgrnam(_name: str) -> MockGrpStruct:
        return MockGrpStruct(2)

    monkeypatch.setattr(os, 'chown', chown)
    monkeypatch.setattr(pwd, 'getpwnam', getpwnam)
    monkeypatch.setattr(grp, 'getgrnam', getgrnam)
    path = LocalPath(tmp_path, 'subdirectory')
    path.mkdir(user=user, group=group)
    assert path.is_dir()
    assert calls == ([(path, *expected_ids)] if expected_ids else [])


@pytest.mark.parametrize(
    ('data', 'newline', 'result'),
    [
        ('\n', None, '\n'),
        ('\n', '\n', '\n'),
        ('\n', '', '\n'),
        ('\n', '\r\n', '\r\n'),
        ('\n', '\r', '\r'),
        ('\r\n', None, '\r\n'),
        ('\r\n', '\n', '\r\n'),
        ('\r\n', '', '\r\n'),
        ('\r\n', '\r\n', '\r\r\n'),
        ('\r\n', '\r', '\r\r'),
    ],
)
def test_write_text_newline(tmp_path: pathlib.Path, data: str, newline: str | None, result: str):
    path = tmp_path / 'path'
    path.write_text(data, newline=newline)
    assert path.read_bytes() == result.encode()
    LocalPath(path).write_text(data, newline=newline)
    assert path.read_bytes() == result.encode()


def test_write_text_newline_value_error(tmp_path: pathlib.Path):
    path = tmp_path / 'path'
    with pytest.raises(ValueError):
        path.write_text('', newline='bad')
    with pytest.raises(ValueError):
        LocalPath(path).write_text('', newline='bad')


def test_write_text_unknown_encoding(tmp_path: pathlib.Path):
    path = tmp_path / 'path'
    with pytest.raises(LookupError):
        path.write_text('', encoding='not-a-codec')
    with pytest.raises(LookupError):
        LocalPath(path).write_text('', encoding='not-a-codec')


class TestGlobPattern:
    @pytest.fixture
    def populated_dir(self, tmp_path: pathlib.Path) -> pathlib.Path:
        (tmp_path / 'a.txt').write_text('')
        (tmp_path / 'b.txt').write_text('')
        (tmp_path / 'c.md').write_text('')
        return tmp_path

    def test_str_pattern(self, populated_dir: pathlib.Path):
        result = sorted(p.name for p in LocalPath(populated_dir).glob('*.txt'))
        assert result == ['a.txt', 'b.txt']

    def test_pathlib_pattern(self, populated_dir: pathlib.Path):
        pattern = pathlib.PurePosixPath('*.txt')
        result = sorted(p.name for p in LocalPath(populated_dir).glob(pattern))
        assert result == ['a.txt', 'b.txt']

    def test_custom_pathlike_pattern(self, populated_dir: pathlib.Path):
        class _Pattern:
            def __fspath__(self) -> str:
                return '*.md'

        result = sorted(p.name for p in LocalPath(populated_dir).glob(_Pattern()))
        assert result == ['c.md']
