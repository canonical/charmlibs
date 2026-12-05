# Copyright 2024 Canonical Ltd.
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

"""Implementation of LocalPath class."""

from __future__ import annotations

import grp
import os
import pathlib
import pwd
import typing

from . import _constants

if typing.TYPE_CHECKING:
    from collections.abc import Iterator

    from typing_extensions import Buffer, Self


class LocalPath(pathlib.PosixPath):
    r""":class:`pathlib.PosixPath` subclass with extended file-creation method arguments.

    .. note::
        The :meth:`write_bytes`, :meth:`write_text`, and :meth:`mkdir` methods are extended with
        file permission and ownership arguments, for compatibility with :class:`PathProtocol`.

    Args:
        \*parts: :class:`str` or :class:`os.PathLike`. ``LocalPath`` takes no keyword arguments.

    ::

        LocalPath(pathlib.Path('/foo'))
        LocalPath('/', 'foo')
    """

    def write_bytes(
        self,
        data: Buffer,
        *,
        mode: int | None = None,
        user: str | None = None,
        group: str | None = None,
    ) -> int:
        """Write the provided data to the corresponding local filesystem path.

        Compared to :meth:`pathlib.Path.write_bytes`, this method adds ``mode``, ``user``
        and ``group`` args. These are used to set the permissions and ownership of the file.

        Args:
            data: The bytes to write, typically a :class:`bytes` object, but may also be a
                :class:`bytearray` or :class:`memoryview`.
            mode: The permissions to set on the file. Defaults to 0o644 (-rw-r--r--) for new files.
                If the file already exists, its permissions will be changed, using
                :func:`os.fchmod`, unless ``mode`` is ``None`` (default).
            user: The name of the user to set for the file using :func:`os.fchown`.
                Validated to be an existing user before writing.
                If the file already exists, its user and group will be changed,
                unless ``user`` is ``None`` (default).
            group: The name of the group to set for the file using :func:`os.fchown`.
                Validated to be an existing group before writing.
                If the file already exists, its group will be changed,
                unless ``user`` and ``group`` are ``None`` (default).

        Returns:
            The number of bytes written.

        Raises:
            FileNotFoundError: if the parent directory does not exist.
            LookupError: if the user or group is unknown.
            NotADirectoryError: if the parent exists as a non-directory file.
            PermissionError: if the local user does not have permissions for the operation.
        """
        _validate_user_and_group(user=user, group=group)
        view = memoryview(data)  # Type check for buffer interface before truncation.
        fd = self._open_fd_for_write(mode=mode, user=user, group=group)
        # open() owns the descriptor from here, and closes it itself if it fails.
        with open(fd, 'wb') as f:
            return f.write(view)

    def write_text(
        self,
        data: str,
        encoding: str | None = None,
        errors: str | None = None,
        newline: str | None = None,
        *,
        mode: int | None = None,
        user: str | None = None,
        group: str | None = None,
    ) -> int:
        r"""Write the provided string to the corresponding local filesystem path.

        Compared to :meth:`pathlib.Path.write_bytes`, this method adds ``mode``, ``user``
        and ``group`` args. These are used to set the permissions and ownership of the file.

        .. warning::
            :class:`ContainerPath` and :class:`PathProtocol` do not support the ``encoding``,
            ``errors``, and ``newline`` arguments of :meth:`pathlib.Path.write_text`.
            For :class:`ContainerPath` compatible code, do not use these arguments.
            They are provided to allow :class:`LocalPath` to be used as a drop-in
            replacement for :class:`pathlib.Path` if needed.

        Args:
            data: The string to write. Newlines are not modified on writing.
            encoding: The encoding to use when writing the data, defaults to 'UTF-8'.
            errors: 'strict' to raise any encoding errors, 'ignore' to ignore them.
                Defaults to 'strict'.
            newline: If ``None``, ``''``, or ``'\n'``, then '\n' will be written as is.
                This is the default behaviour. If ``newline`` is ``'\r'`` or ``'\r\n'``,
                then ``'\n'`` will be replaced with ``newline`` in memory before writing.
            mode: The permissions to set on the file. Defaults to 0o644 (-rw-r--r--) for new files.
                If the file already exists, its permissions will be changed, using
                :func:`os.fchmod`, unless ``mode`` is ``None`` (default).
            user: The name of the user to set for the file using :func:`os.fchown`.
                Validated to be an existing user before writing.
                If the file already exists, its user and group will be changed,
                unless ``user`` is ``None`` (default).
            group: The name of the group to set for the file using :func:`os.fchown`.
                Validated to be an existing group before writing.
                If the file already exists, its group will be changed,
                unless ``user`` and ``group`` are ``None`` (default).

        Returns:
            The number of bytes written.

        Raises:
            FileNotFoundError: if the parent directory does not exist.
            LookupError: if the user or group is unknown.
            NotADirectoryError: if the parent exists as a non-directory file.
            PermissionError: if the local user does not have permissions for the operation.
            ValueError: if ``newline`` is any value other than those documented above.
        """
        _validate_user_and_group(user=user, group=group)
        # Type check before truncation, following pathlib.
        if not isinstance(data, str):  # pyright: ignore[reportUnnecessaryIsInstance]
            raise TypeError(f'data must be str, not {data.__class__.__name__}')
        if newline in ('\r', '\r\n'):
            data = data.replace('\n', newline)
        elif newline not in ('', '\n', None):
            raise ValueError(f'illegal newline value: {newline!r}')
        fd = self._open_fd_for_write(mode=mode, user=user, group=group)
        # open() owns the descriptor from here, and closes it itself if it fails.
        # newline='' because newlines were already handled above.
        with open(fd, 'w', encoding=encoding, errors=errors, newline='') as f:
            return f.write(data)

    def _open_fd_for_write(self, *, mode: int | None, user: str | None, group: str | None) -> int:
        """Open the file for writing, with its owner and mode set, and return the file descriptor.

        The caller owns the returned file descriptor and must close it.

        Call to set the permissions and ownership on a file before any content is written to it,
        so the new content is never readable with the wrong permissions or owner. This works for
        non-writable modes because the file descriptor is opened first. The file is emptied with
        O_TRUNC first, so its old content isn't readable with the new permissions or owner either.
        If setting the owner or mode fails, the descriptor is closed and the file is left empty.
        """
        # A new file is created with 0o600 (only the owner can read/write) if a mode was specified.
        # Otherwise Pebble's default write mode is used. The umask only ever removes permissions.
        # If the file already exists, its permissions aren't changed by os.open.
        create_mode = _constants.DEFAULT_WRITE_MODE if mode is None else 0o600
        fd = os.open(self, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, create_mode)
        try:
            _fchown_if_needed(fd, user=user, group=group)
            if mode is not None:
                # explicitly set the mode if the user requested it
                os.fchmod(fd, mode)
        except BaseException:
            os.close(fd)
            raise
        return fd

    def glob(  # pyright: ignore[reportIncompatibleMethodOverride]
        self, pattern: str | os.PathLike[str]
    ) -> Iterator[Self]:
        # On Python 3.12 and earlier, pathlib.Path.glob only accepts a str pattern.
        # ContainerPath.glob accepts str | os.PathLike[str], so we normalise here to match.
        return super().glob(os.fspath(pattern))

    def mkdir(
        self,
        mode: int = _constants.DEFAULT_MKDIR_MODE,
        parents: bool = False,
        exist_ok: bool = False,
        *,
        user: str | None = None,
        group: str | None = None,
    ) -> None:
        """Create a new directory at the corresponding local filesystem path.

        Compared to :meth:`pathlib.Path.mkdir`, this method adds ``user`` and ``group`` args.
        These are used to set the ownership of the created directory. Any created parents
        will not have their ownership set.

        Args:
            mode: The permissions to set on the created directory. Any parents created will have
                their permissions set to the default value of 0o755 (drwxr-xr-x).
                The permissions are not changed if the directory already exists.
            parents: Whether to create any missing parent directories as well. If ``False``
                (default) and a parent directory does not exist, a :class:`FileNotFound` error will
                be raised.
            exist_ok: Whether to raise an error if the directory already exists.
                If ``False`` (default) and the directory already exists,
                a :class:`FileExistsError` will be raised.
            user: The name of the user to set for the directory using :func:`os.chown`.
                Validated to be an existing user before writing.
                The user and group are not changed if the directory already exists.
            group: The name of the group to set for the directory using :func:`os.chown`.
                Validated to be an existing group before writing.
                The user and group are not changed if the directory already exists.

        Raises:
            FileExistsError: if the directory already exists and ``exist_ok`` is ``False``.
            FileNotFoundError: if the parent directory does not exist and ``parents`` is ``False``.
            LookupError: if the user or group is unknown.
            NotADirectoryError: if the parent exists as a non-directory file.
            PermissionError: if the local user does not have permissions for the operation.
        """
        _validate_user_and_group(user=user, group=group)
        already_exists = self.exists()
        super().mkdir(mode=mode, parents=parents, exist_ok=exist_ok)
        if not already_exists:
            _chown_if_needed(self, user=user, group=group)


def _validate_user_and_group(user: str | None, group: str | None) -> None:
    if user is not None:
        pwd.getpwnam(user)
    if group is not None:
        grp.getgrnam(group)


def _resolve_uid_gid(user: str | None, group: str | None) -> tuple[int, int]:
    """Return the uid and gid to pass to chown, with -1 meaning unchanged."""
    uid = -1
    gid = -1
    if user is not None:
        info = pwd.getpwnam(user)
        uid = info.pw_uid
        gid = info.pw_gid  # use the user's group, following Pebble
    if group is not None:
        gid = grp.getgrnam(group).gr_gid
    return uid, gid


def _fchown_if_needed(fd: int, user: str | None, group: str | None) -> None:
    if user is None and group is None:
        return
    os.fchown(fd, *_resolve_uid_gid(user, group))


def _chown_if_needed(path: pathlib.Path, user: str | None, group: str | None) -> None:
    if user is None and group is None:
        return
    os.chown(path, *_resolve_uid_gid(user, group))
