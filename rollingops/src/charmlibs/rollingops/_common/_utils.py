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

"""Rolling ops common functions."""

import datetime as dt
import logging
import subprocess
from collections.abc import Callable
from logging.handlers import RotatingFileHandler
from typing import TypeVar

from ops import pebble
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_fixed

from charmlibs import pathops
from charmlibs.pathops import PebbleConnectionError

logger = logging.getLogger(__name__)
T = TypeVar('T')

LOCK_GRANTED_HOOK_NAME = 'rollingops_lock_granted'
ETCD_FAILED_HOOK_NAME = 'rollingops_etcd_failed'


@retry(
    retry=retry_if_exception_type((PebbleConnectionError, pebble.APIError, pebble.ChangeError)),
    stop=stop_after_attempt(3),
    wait=wait_fixed(10),
    reraise=True,
)
def with_pebble_retry(func: Callable[[], T]) -> T:
    return func()


def now_timestamp() -> dt.datetime:
    """UTC timestamp."""
    return dt.datetime.now(dt.timezone.utc)


def parse_timestamp(timestamp: str) -> dt.datetime | None:
    """Parse epoch timestamp string. Return None on errors."""
    try:
        return dt.datetime.fromtimestamp(float(timestamp), tz=dt.timezone.utc)
    except Exception:  # noqa: BLE001  # Documented to return None on any error.
        return None


def datetime_to_str(value: dt.datetime) -> str:
    return str(value.timestamp())


def setup_logging(
    base_dir: pathops.LocalPath,
    log_filename: str,
    *,
    unit_name: str,
    cluster_id: str | None = None,
    owner: str | None = None,
) -> None:
    """Configure logging with file rotation.

    This sets up the root logger to write INFO-level (and above) logs
    to a rotating file handler. Log files are capped at 10 MB each,
    with up to 10 backup files retained.

    This functions is used in the context of the background process.

    Args:
        base_dir: base directory used to write the rollingops files
        log_filename: name of the file where logs should be written.
        unit_name: Juju unit name associated with the background process.
        cluster_id: Optional etcd cluster identifier.
        owner: Optional worker owner identifier.
    """
    log_file = base_dir / log_filename
    handler = RotatingFileHandler(
        log_file,
        maxBytes=10 * 1024 * 1024,  # 10 MB
        backupCount=10,
    )

    formatter = logging.Formatter(
        '%(asctime)s [%(levelname)s] [%(process)d] '
        '[unit=%(unit_name)s cluster=%(cluster_id)s owner=%(owner)s] '
        '%(name)s: %(message)s'
    )
    handler.setFormatter(formatter)

    def add_context(record: logging.LogRecord) -> bool:
        record.unit_name = unit_name
        record.cluster_id = cluster_id or '-'
        record.owner = owner or '-'
        return True

    handler.addFilter(add_context)

    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.handlers.clear()
    root.addHandler(handler)


def _dispatch_hook(unit_name: str, charm_dir: str, hook_name: str) -> None:
    """Execute a Juju hook on a specific unit via juju-exec.

    This function triggers a charm hook by invoking the charm's `dispatch`
    script with the appropriate JUJU_DISPATCH_PATH environment variable.

    Args:
        unit_name: The Juju unit name (e.g., "app/0") on which to run the hook.
        charm_dir: Filesystem path to the charm directory containing the dispatch script.
        hook_name: Name of the hook to dispatch (without the "hooks/" prefix).

    Raises:
        subprocess.CalledProcessError: If the juju-exec command fails.
    """
    run_cmd = '/usr/bin/juju-exec'
    dispatch_sub_cmd = f'JUJU_DISPATCH_PATH=hooks/{hook_name} {charm_dir}/dispatch'
    res = subprocess.run([run_cmd, '-u', unit_name, dispatch_sub_cmd], check=False)
    res.check_returncode()
    logger.info('%s hook dispatched.', hook_name)


def dispatch_lock_granted(unit_name: str, charm_dir: str) -> None:
    """Dispatch the LOCK_GRANTED_HOOK_NAME hook on a unit.

    Args:
        unit_name: The Juju unit name (e.g., "app/0").
        charm_dir: Filesystem path to the charm directory.

    Raises:
        subprocess.CalledProcessError: If the hook execution fails.
    """
    _dispatch_hook(unit_name, charm_dir, LOCK_GRANTED_HOOK_NAME)


def dispatch_etcd_failed(unit_name: str, charm_dir: str) -> None:
    """Dispatch the fatal etcd-worker failure hook.

    This notifies the charm that the etcd worker encountered an
    unrecoverable error so that higher-level logic can fall back to the
    peer backend.

    Args:
        unit_name: Name of the unit dispatching the hook.
        charm_dir: Path to the charm root directory.
    """
    _dispatch_hook(unit_name, charm_dir, ETCD_FAILED_HOOK_NAME)
