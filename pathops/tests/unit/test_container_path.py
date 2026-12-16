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

"""Tests that don't use a real Pebble to test ContainerPath."""

from __future__ import annotations

import datetime
import operator
import pathlib
import typing

import ops
import pytest
from ops import pebble

import utils
from charmlibs.pathops import ContainerPath, LocalPath, RelativePathError, _constants, _fileinfo

if typing.TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any


class TestInit:
    def test_ok(self, container: ops.Container):
        ContainerPath('/', container=container)
        ContainerPath(pathlib.Path('/'), container=container)
        ContainerPath(LocalPath('/'), container=container)

    def test_paths_must_be_absolute(self, container: ops.Container):
        assert issubclass(RelativePathError, ValueError)
        with pytest.raises(RelativePathError):
            ContainerPath('.', container=container)
        with pytest.raises(RelativePathError):
            ContainerPath(pathlib.Path('.'), container=container)
        with pytest.raises(RelativePathError):
            ContainerPath(LocalPath('.'), container=container)

    def test_paths_cant_be_container_path(self, container: ops.Container):
        container_path = ContainerPath('/', container=container)
        with pytest.raises(TypeError):
            ContainerPath(container_path, container=container)  # pyright: ignore[reportArgumentType]


#####################
# pure path methods #
#####################


def test_hash(container: ops.Container):
    paths = ('/foo', '/foo/bar', '/foo/bar/byte')
    di = {ContainerPath(path, container=container): path for path in paths}
    for path in paths:
        assert di[ContainerPath(path, container=container)] == path


def test_str(container: ops.Container):
    path = pathlib.Path('/foo/bar')
    container_path = ContainerPath(path, container=container)
    assert pathlib.Path(str(container_path)) == path
    assert pathlib.Path(container_path.as_posix()) == path
    assert str(container_path) == str(path)
    assert container_path.as_posix() == path.as_posix()


def test_repr(container: ops.Container):
    path = pathlib.Path('/foo/bar')
    container_path = ContainerPath(path, container=container)
    result = repr(container_path)
    assert result.startswith('ContainerPath(')
    assert result.endswith(')')


class TestComparison:
    @pytest.mark.parametrize(
        ('left', 'right'),
        (
            ('/foo', '/bar'),
            ('/foo', '/foo/bar'),
            ('/foo/bar', '/foo/bartholemew'),
            ('/foo/bar', '/foob/ar'),
        ),
    )
    @pytest.mark.parametrize(
        'operation', (operator.lt, operator.le, operator.gt, operator.ge, operator.eq)
    )
    def test_ok(
        self,
        operation: Callable[[object, object], bool],
        left: str,
        right: str,
        container: ops.Container,
    ):
        container_path = ContainerPath(left, container=container)
        container_result = operation(container_path, container_path.with_segments(right))
        pathlib_result = operation(pathlib.PurePosixPath(left), pathlib.PurePosixPath(right))
        assert container_result == pathlib_result

    def test_not_equals_non_container_path(self, container: ops.Container):
        assert ContainerPath('/', container=container) != LocalPath('/')
        assert ContainerPath('/', container=container) != '/'

    def test_not_equals_different_container(
        self, container: ops.Container, another_container: ops.Container
    ):
        container_path = ContainerPath('/', container=container)
        another_container_path = ContainerPath('/', container=another_container)
        assert container_path != another_container_path

    @pytest.mark.parametrize('operation', (operator.lt, operator.le, operator.gt, operator.ge))
    def test_inequality_containers_must_be_same(
        self,
        operation: Callable[[object, object], bool],
        container: ops.Container,
        another_container: ops.Container,
    ):
        with pytest.raises(TypeError):
            operation(
                ContainerPath('/', container=container),
                ContainerPath('/', container=another_container),
            )

    @pytest.mark.parametrize('operation', (operator.lt, operator.le, operator.gt, operator.ge))
    def test_inequality_other_cant_be_path_or_str(
        self, operation: Callable[[object, object], bool], container: ops.Container
    ):
        with pytest.raises(TypeError):
            operation(ContainerPath('/', container=container), LocalPath('/'))
        with pytest.raises(TypeError):
            operation(ContainerPath('/', container=container), pathlib.Path('/'))
        with pytest.raises(TypeError):
            operation(ContainerPath('/', container=container), '/')


class TestTrueDiv:
    @pytest.mark.parametrize(
        ('left', 'right'),
        (
            ('/', 'foo'),
            ('/foo', 'foo/bar'),
            ('/foo/bar', 'bartholemew'),
            ('/foo/bar', '/foo/bartholemew'),
        ),
    )
    def test_ok(self, left: str, right: str, container: ops.Container):
        pathlib_path = pathlib.Path(left)
        container_path = ContainerPath(left, container=container)
        assert str(container_path / right) == str(pathlib_path / right)
        assert str(container_path / pathlib.Path(right)) == str(pathlib_path / pathlib.Path(right))
        assert str(container_path / LocalPath(right)) == str(pathlib_path / LocalPath(right))

    def test_rhs_cant_be_container_path(self, container: ops.Container):
        container_path = ContainerPath('/foo', container=container)
        with pytest.raises(TypeError):
            '/foo' / container_path  # type: ignore
        with pytest.raises(TypeError):
            pathlib.Path('/foo') / container_path  # type: ignore
        with pytest.raises(TypeError):
            LocalPath('/foo') / container_path  # type: ignore
        with pytest.raises(TypeError):
            container_path / container_path  # type: ignore


def test_is_absolute(container: ops.Container):
    assert ContainerPath('/', container=container).is_absolute()
    # no further tests needed unless the case below fails
    # which will mean we've added relative path support
    with pytest.raises(RelativePathError):
        ContainerPath('.', container=container)


class TestIsRelativeTo:
    @pytest.mark.parametrize(
        ('path_str', 'other'),
        (
            ('/foo/bar', '/foo'),
            ('/foo/bar', '/foo/bar'),
            ('/foo/bar', '/baz'),
            ('/foo/bar', '/foo/bartholemew'),
            ('/foo', '/foo/bar'),
        ),
    )
    def test_ok(self, path_str: str, other: str, container: ops.Container):
        container_path = ContainerPath(path_str, container=container)
        pathlib_path = pathlib.PurePosixPath(path_str)
        expected = pathlib_path.is_relative_to(other)
        assert container_path.is_relative_to(other) == expected
        assert container_path.is_relative_to(pathlib.PurePath(other)) == expected
        assert container_path.is_relative_to(LocalPath(other)) == expected


class TestMatch:
    @pytest.mark.parametrize('path_str', ('/', '/foo', '/foo/bar.txt', '/foo/bar_txt'))
    @pytest.mark.parametrize('pattern', ('', '*', '**/bar', '/foo/bar*', '*.txt', '/FoO/bAr.txt'))
    def test_ok(self, path_str: str, pattern: str, container: ops.Container):
        container_path = ContainerPath(path_str, container=container)
        pathlib_path = pathlib.Path(path_str)
        try:
            pathlib_result = pathlib_path.match(pattern)
        except ValueError:
            with pytest.raises(ValueError):
                container_path.match(pattern)
        else:
            assert container_path.match(pattern) == pathlib_result

    def test_pattern_is_case_sensitive(self, container: ops.Container):
        pattern = '/foo/bar.txt'
        path = pathlib.Path(pattern)
        assert path.match(pattern)
        assert not path.match(pattern.upper())
        container_path = ContainerPath(path, container=container)
        assert container_path.match(pattern)
        assert not container_path.match(pattern.upper())

    def test_pattern_cant_be_container_path(self, container: ops.Container):
        # ContainerPath isn't os.PathLike, so it must be rejected as a pattern on every
        # supported Python. Without this guard, pathlib.PurePath.match on 3.14+ would
        # accept it (via the with_segments duck-type), silently dropping the container.
        container_path = ContainerPath('/', container=container)
        with pytest.raises(TypeError):
            container_path.match(container_path)  # type: ignore

    def test_pattern_can_be_pathlib(self, container: ops.Container):
        path = '/foo/bar.txt'
        container_path = ContainerPath(path, container=container)
        assert container_path.match(pathlib.PurePosixPath('*.txt'))
        assert not container_path.match(pathlib.PurePosixPath('*.md'))

    def test_pattern_can_be_pathlike(self, container: ops.Container):
        class _Pattern:
            def __fspath__(self) -> str:
                return '*.txt'

        container_path = ContainerPath('/foo/bar.txt', container=container)
        assert container_path.match(_Pattern())

    def test_pattern_can_be_local_path(self, container: ops.Container):
        # LocalPath is os.PathLike, so it's accepted by os.fspath and treated as a path
        # string pattern, the same as a pathlib.PurePosixPath would be.
        container_path = ContainerPath('/foo/bar.txt', container=container)
        assert container_path.match(LocalPath('*.txt'))


def test_with_name(container: ops.Container):
    name = 'baz'
    path = pathlib.PurePath('/foo/bar.txt')
    container_path = ContainerPath(path, container=container)
    pathlib_result = path.with_name(name)
    container_result = container_path.with_name(name)
    assert str(container_result) == str(pathlib_result)


def test_with_stem(container: ops.Container):
    stem = 'baz'
    path = pathlib.PurePath('/foo/bar.txt')
    container_path = ContainerPath(path, container=container)
    pathlib_result = path.with_stem(stem)
    container_result = container_path.with_stem(stem)
    assert str(container_result) == str(pathlib_result)


class TestWithSuffix:
    def test_ok(self, container: ops.Container):
        suffix = '.bin'
        path = pathlib.PurePath('/foo/bar.txt')
        container_path = ContainerPath(path, container=container)
        pathlib_result = path.with_suffix(suffix)
        container_result = container_path.with_suffix(suffix)
        assert str(container_result) == str(pathlib_result)

    def test_bad_suffix(self, container: ops.Container):
        suffix = 'bin'  # no leading '.'
        path = pathlib.PurePath('/foo/bar.txt')
        container_path = ContainerPath(path, container=container)
        with pytest.raises(ValueError):
            path.with_suffix(suffix)
        with pytest.raises(ValueError):
            container_path.with_suffix(suffix)


class TestJoinPath:
    def test_ok(self, container: ops.Container):
        other = ('bar', 'baz')
        path = pathlib.PurePath('/foo')
        pathlib_result = path.joinpath(*other)
        container_path = ContainerPath(path, container=container)
        container_result = container_path.joinpath(*other)
        assert str(container_result) == str(pathlib_result)

    def test_other_cant_be_container_path(self, container: ops.Container):
        path = pathlib.PurePath('/foo')
        container_path = ContainerPath(path, container=container)
        with pytest.raises(TypeError):
            path.joinpath(container_path)  # type: ignore
        with pytest.raises(TypeError):
            container_path.joinpath(container_path)  # type: ignore


def test_parents(container: ops.Container):
    path = pathlib.PurePath('/foo/bar/baz')
    pathlib_result = tuple(str(p) for p in path.parents)
    container_path = ContainerPath(path, container=container)
    container_result = tuple(str(p) for p in container_path.parents)
    assert container_result == pathlib_result


def test_parent(container: ops.Container):
    path = pathlib.PurePath('/foo/bar/baz')
    pathlib_result = str(path.parent)
    container_path = ContainerPath(path, container=container)
    container_result = str(container_path.parent)
    assert container_result == pathlib_result


def test_parts(container: ops.Container):
    path = pathlib.PurePath('/foo/bar/baz.txt')
    pathlib_result = path.parts
    container_path = ContainerPath(path, container=container)
    container_result = container_path.parts
    assert container_result == pathlib_result


def test_name(container: ops.Container):
    path = pathlib.PurePath('/foo.txt')
    pathlib_result = path.name
    container_path = ContainerPath(path, container=container)
    container_result = container_path.name
    assert container_result == pathlib_result


def test_suffix(container: ops.Container):
    path = pathlib.PurePath('/foo.txt.zip')
    pathlib_result = path.suffix
    container_path = ContainerPath(path, container=container)
    container_result = container_path.suffix
    assert container_result == pathlib_result


def test_suffixes(container: ops.Container):
    path = pathlib.PurePath('/foo.txt.zip')
    pathlib_result = path.suffixes
    container_path = ContainerPath(path, container=container)
    container_result = container_path.suffixes
    assert container_result == pathlib_result


def test_stem(container: ops.Container):
    path = pathlib.PurePath('/foo.txt.zip')
    pathlib_result = path.stem
    container_path = ContainerPath(path, container=container)
    container_result = container_path.stem
    assert container_result == pathlib_result


#########################
# concrete path methods #
#########################


def test_exists_reraises_unhandled_os_error(
    monkeypatch: pytest.MonkeyPatch, container: ops.Container
):
    monkeypatch.setattr(_fileinfo, 'from_container_path', utils.raise_unknown_os_error)
    with pytest.raises(OSError):
        ContainerPath('/', container=container).exists()


_MODE_OR_OWNER_CASES = (
    (_constants.DEFAULT_MKDIR_MODE, 'user', None),
    (_constants.DEFAULT_MKDIR_MODE, 'user', 'group'),
    (0o700, None, None),
    (0o700, 'user', 'group'),
)


def _target_call(mode: int, user: str | None, group: str | None) -> dict[str, object]:
    return {
        'path': pathlib.PurePosixPath('/a/b/c'),
        'make_parents': False,
        'permissions': mode,
        'user': user,
        'group': group,
    }


def _not_exists(self: ContainerPath) -> bool:
    return False


@pytest.mark.parametrize(('mode', 'user', 'group'), _MODE_OR_OWNER_CASES)
def test_mkdir_parents_tries_target_first(
    monkeypatch: pytest.MonkeyPatch,
    container: ops.Container,
    mode: int,
    user: str | None,
    group: str | None,
):
    calls: list[dict[str, object]] = []

    def make_dir(**kwargs: object) -> None:
        calls.append(kwargs)

    monkeypatch.setattr(container, 'make_dir', make_dir)
    monkeypatch.setattr(ContainerPath, 'exists', _not_exists)
    ContainerPath('/a/b/c', container=container).mkdir(
        mode=mode, parents=True, user=user, group=group
    )
    assert calls == [_target_call(mode, user, group)]


@pytest.mark.parametrize(('mode', 'user', 'group'), _MODE_OR_OWNER_CASES)
def test_mkdir_parents_dont_get_mode_or_ownership(
    monkeypatch: pytest.MonkeyPatch,
    container: ops.Container,
    mode: int,
    user: str | None,
    group: str | None,
):
    calls: list[dict[str, object]] = []

    def make_dir(**kwargs: object) -> None:
        calls.append(kwargs)
        if len(calls) == 1:
            raise pebble.PathError('not-found', 'mkdir /a/b/c: no such file or directory')

    monkeypatch.setattr(container, 'make_dir', make_dir)
    monkeypatch.setattr(ContainerPath, 'exists', _not_exists)
    ContainerPath('/a/b/c', container=container).mkdir(
        mode=mode, parents=True, user=user, group=group
    )
    assert calls == [
        _target_call(mode, user, group),
        {
            'path': pathlib.PurePosixPath('/a/b'),
            'make_parents': True,
            'permissions': _constants.DEFAULT_MKDIR_MODE,
            'user': None,
            'group': None,
        },
        _target_call(mode, user, group),
    ]


def test_mkdir_parents_exist_ok_existing_directory(
    monkeypatch: pytest.MonkeyPatch, container: ops.Container
):
    calls: list[dict[str, object]] = []

    def make_dir(**kwargs: object) -> None:
        calls.append(kwargs)
        raise pebble.PathError('generic-file-error', 'mkdir /a/b/c: file exists')

    def is_dir(self: ContainerPath) -> bool:
        return True

    monkeypatch.setattr(container, 'make_dir', make_dir)
    monkeypatch.setattr(ContainerPath, 'is_dir', is_dir)
    ContainerPath('/a/b/c', container=container).mkdir(
        mode=0o700, parents=True, exist_ok=True, user='user'
    )
    assert calls == [_target_call(0o700, 'user', None)]


def test_mkdir_parents_exist_ok_existing_file_raises(
    monkeypatch: pytest.MonkeyPatch, container: ops.Container
):
    calls: list[dict[str, object]] = []

    def make_dir(**kwargs: object) -> None:
        calls.append(kwargs)
        raise pebble.PathError('generic-file-error', 'mkdir /a/b/c: file exists')

    def is_dir(self: ContainerPath) -> bool:
        return False

    monkeypatch.setattr(container, 'make_dir', make_dir)
    monkeypatch.setattr(ContainerPath, 'is_dir', is_dir)
    with pytest.raises(FileExistsError):
        ContainerPath('/a/b/c', container=container).mkdir(
            mode=0o700, parents=True, exist_ok=True, user='user'
        )
    assert calls == [_target_call(0o700, 'user', None)]


@pytest.mark.parametrize(
    ('user', 'group'),
    (
        (None, None),  # default mode, no owner
        (None, 'group'),  # Pebble rejects a group without a user before creating anything
    ),
)
def test_mkdir_parents_single_call(
    monkeypatch: pytest.MonkeyPatch,
    container: ops.Container,
    user: str | None,
    group: str | None,
):
    calls: list[dict[str, object]] = []

    def make_dir(**kwargs: object) -> None:
        calls.append(kwargs)

    monkeypatch.setattr(container, 'make_dir', make_dir)
    monkeypatch.setattr(ContainerPath, 'exists', _not_exists)
    ContainerPath('/a/b/c', container=container).mkdir(parents=True, user=user, group=group)
    assert calls == [
        {
            'path': pathlib.PurePosixPath('/a/b/c'),
            'make_parents': True,
            'permissions': _constants.DEFAULT_MKDIR_MODE,
            'user': user,
            'group': group,
        }
    ]


@pytest.mark.parametrize(
    ('user', 'group'),
    (
        ('root', 'daemon'),
        ('root', ''),  # Pebble can't name the group
        ('', ''),  # Pebble can't name the user or the group
    ),
)
def test_write_bytes_keeps_existing_ownership(
    monkeypatch: pytest.MonkeyPatch, container: ops.Container, user: str, group: str
):
    def from_container_path(path: ContainerPath) -> pebble.FileInfo:
        return pebble.FileInfo(
            path=str(path),
            name=path.name,
            type=pebble.FileType.FILE,
            size=0,
            permissions=0o640,
            last_modified=datetime.datetime.now(),
            user_id=1000,
            user=user,
            group_id=1001,
            group=group,
        )

    pushed: dict[str, object] = {}

    def push(**kwargs: object) -> None:
        pushed.update(kwargs)

    monkeypatch.setattr(_fileinfo, 'from_container_path', from_container_path)
    monkeypatch.setattr(container, 'push', push)
    ContainerPath('/a/b', container=container).write_bytes(b'data')
    assert pushed['permissions'] == 0o640
    assert pushed['user_id'] == 1000
    assert pushed['user'] is None
    assert pushed['group_id'] == 1001
    assert pushed['group'] is None


def _root_daemon_file_info(path: ContainerPath) -> pebble.FileInfo:
    return pebble.FileInfo(
        path=str(path),
        name=path.name,
        type=pebble.FileType.FILE,
        size=0,
        permissions=0o640,
        last_modified=datetime.datetime.now(),
        user_id=0,
        user='root',
        group_id=1,
        group='daemon',
    )


def test_write_bytes_explicit_user_uses_default_group(
    monkeypatch: pytest.MonkeyPatch, container: ops.Container
):
    pushed: dict[str, object] = {}

    def push(**kwargs: object) -> None:
        pushed.update(kwargs)

    monkeypatch.setattr(_fileinfo, 'from_container_path', _root_daemon_file_info)
    monkeypatch.setattr(container, 'push', push)
    ContainerPath('/a/b', container=container).write_bytes(b'data', user='other')
    assert pushed['user_id'] is None
    assert pushed['user'] == 'other'
    assert pushed['group_id'] is None
    assert pushed['group'] is None


def test_write_bytes_explicit_group_keeps_user_id(
    monkeypatch: pytest.MonkeyPatch, container: ops.Container
):
    pushed: dict[str, object] = {}

    def push(**kwargs: object) -> None:
        pushed.update(kwargs)

    monkeypatch.setattr(_fileinfo, 'from_container_path', _root_daemon_file_info)
    monkeypatch.setattr(container, 'push', push)
    ContainerPath('/a/b', container=container).write_bytes(b'data', group='other')
    assert pushed['user_id'] == 0
    assert pushed['user'] is None
    assert pushed['group_id'] is None
    assert pushed['group'] == 'other'


def test_write_bytes_retries_without_kept_group_on_permission_error(
    monkeypatch: pytest.MonkeyPatch, container: ops.Container
):
    calls: list[dict[str, object]] = []

    def push(**kwargs: object) -> None:
        calls.append(kwargs)
        if len(calls) == 1:
            raise pebble.PathError('permission-denied', 'chown: operation not permitted')

    monkeypatch.setattr(_fileinfo, 'from_container_path', _root_daemon_file_info)
    monkeypatch.setattr(container, 'push', push)
    ContainerPath('/a/b', container=container).write_bytes(b'data')
    assert len(calls) == 2
    assert calls[0]['group_id'] == 1
    assert calls[1].get('user_id') is None
    assert calls[1]['user'] == 'root'
    assert calls[1].get('group_id') is None
    assert calls[1].get('group') is None
    assert calls[1]['source'] == b'data'


def test_write_bytes_retries_without_owner_if_pebble_cant_name_them(
    monkeypatch: pytest.MonkeyPatch, container: ops.Container
):
    def from_container_path(path: ContainerPath) -> pebble.FileInfo:
        return pebble.FileInfo(
            path=str(path),
            name=path.name,
            type=pebble.FileType.FILE,
            size=0,
            permissions=0o640,
            last_modified=datetime.datetime.now(),
            user_id=1000,
            user='',  # Pebble can't name the owner
            group_id=1,
            group='daemon',
        )

    calls: list[dict[str, object]] = []

    def push(**kwargs: object) -> None:
        calls.append(kwargs)
        if len(calls) == 1:
            raise pebble.PathError('permission-denied', 'chown: operation not permitted')

    monkeypatch.setattr(_fileinfo, 'from_container_path', from_container_path)
    monkeypatch.setattr(container, 'push', push)
    ContainerPath('/a/b', container=container).write_bytes(b'data')
    assert len(calls) == 2
    assert calls[0]['user_id'] == 1000
    assert calls[0]['group_id'] == 1
    assert calls[1].get('user_id') is None
    assert calls[1].get('user') is None
    assert calls[1].get('group_id') is None
    assert calls[1].get('group') is None
    assert calls[1]['source'] == b'data'


def test_write_bytes_doesnt_retry_kept_group_on_other_errors(
    monkeypatch: pytest.MonkeyPatch, container: ops.Container
):
    calls: list[dict[str, object]] = []

    def push(**kwargs: object) -> None:
        calls.append(kwargs)
        raise pebble.PathError('generic-file-error', 'write: no space left on device')

    monkeypatch.setattr(_fileinfo, 'from_container_path', _root_daemon_file_info)
    monkeypatch.setattr(container, 'push', push)
    with pytest.raises(pebble.PathError):
        ContainerPath('/a/b', container=container).write_bytes(b'data')
    assert len(calls) == 1
    assert calls[0]['group_id'] == 1


def test_write_bytes_doesnt_retry_explicit_group_on_permission_error(
    monkeypatch: pytest.MonkeyPatch, container: ops.Container
):
    calls: list[dict[str, object]] = []

    def push(**kwargs: object) -> None:
        calls.append(kwargs)
        raise pebble.PathError('permission-denied', 'chown: operation not permitted')

    monkeypatch.setattr(_fileinfo, 'from_container_path', _root_daemon_file_info)
    monkeypatch.setattr(container, 'push', push)
    with pytest.raises(PermissionError):
        ContainerPath('/a/b', container=container).write_bytes(
            b'data', user='root', group='daemon'
        )
    assert len(calls) == 1


@pytest.mark.parametrize(
    ('path_method', 'container_method', 'args', 'kwargs'),
    (
        ('read_bytes', 'pull', (), {}),
        ('read_text', 'pull', (), {}),
        ('is_symlink', 'list_files', (), {}),
        ('rmdir', 'list_files', (), {}),
        ('unlink', 'list_files', (), {}),
        ('_remove_path', 'remove_path', (), {}),
        ('write_bytes', 'list_files', (b'',), {}),
        ('write_bytes', 'push', (b'',), {'mode': _constants.DEFAULT_WRITE_MODE, 'user': ''}),
        ('write_text', 'list_files', ('',), {}),
        ('write_text', 'push', ('',), {'mode': _constants.DEFAULT_WRITE_MODE, 'user': ''}),
        ('mkdir', 'make_dir', (), {}),
    ),
)
@pytest.mark.parametrize(
    ('mock', 'error'),
    (
        (utils.raise_connection_error, pebble.ConnectionError),
        (utils.raise_unknown_path_error, pebble.PathError),
        (utils.raise_permission_denied, PermissionError),
    ),
)
def test_methods_handle_or_reraise_pebble_errors(
    monkeypatch: pytest.MonkeyPatch,
    container: ops.Container,
    mock: Callable[[Any], None],
    error: type[Exception],
    path_method: str,
    container_method: str,
    args: tuple[object],
    kwargs: dict[str, object],
):
    monkeypatch.setattr(container, container_method, mock)
    containerpath_method = getattr(ContainerPath, path_method)
    with pytest.raises(error):
        containerpath_method(ContainerPath('/', container=container), *args, **kwargs)


@pytest.mark.parametrize(
    'attr',
    (
        '__rtruediv__',
        '__fspath__',
        '__bytes__',
        'as_uri',
        'relative_to',
        'rglob',
        'stat',
        'lstat',
        'is_mount',
        'is_block_device',
        'is_char_device',
        'chmod',
        'lchmod',
        'symlink_to',
        'resolve',
        'samefile',
        'open',
        'touch',
    ),
)
def test_not_provided(attr: str):
    assert hasattr(pathlib.Path, attr)
    assert not hasattr(ContainerPath, attr)
