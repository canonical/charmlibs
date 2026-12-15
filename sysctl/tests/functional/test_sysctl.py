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


from pathlib import Path
from subprocess import check_output

import pytest

from charmlibs import sysctl


def test_configure():
    cfg = sysctl.Config('test1')
    cfg.configure({'net.ipv4.tcp_max_syn_backlog': '4096'})

    result = check_output(['sysctl', 'net.ipv4.tcp_max_syn_backlog'])

    test_file = Path('/etc/sysctl.d/90-juju-test1')
    merged_file = Path('/etc/sysctl.d/95-juju-sysctl.conf')
    assert 'net.ipv4.tcp_max_syn_backlog = 4096' in result.decode()
    assert test_file.exists()
    assert merged_file.exists()


def test_multiple_configure():
    # file from previous test still exists, so we only need to create a new one.
    cfg_2 = sysctl.Config('test2')
    cfg_2.configure({'net.ipv4.tcp_window_scaling': '2'})

    test_file_2 = Path('/etc/sysctl.d/90-juju-test2')
    merged_file = Path('/etc/sysctl.d/95-juju-sysctl.conf')
    result = check_output([
        'sysctl',
        'net.ipv4.tcp_max_syn_backlog',
        'net.ipv4.tcp_window_scaling',
    ])
    assert (
        'net.ipv4.tcp_max_syn_backlog = 4096\nnet.ipv4.tcp_window_scaling = 2\n' in result.decode()
    )
    assert test_file_2.exists()

    with open(merged_file) as f:
        result = f.read()
        assert '# test1\nnet.ipv4.tcp_max_syn_backlog=4096' in result
        assert '# test2\nnet.ipv4.tcp_window_scaling=2' in result


def test_configure_with_read_only_key_restores_snapshot():
    original = check_output(['sysctl', '-n', 'net.core.somaxconn'], text=True).strip()
    new = '1025' if original == '1024' else '1024'
    cfg = sysctl.Config('test-read-only')

    with pytest.raises(sysctl.ApplyError):
        cfg.configure({'net.core.somaxconn': new, 'fs.inode-nr': '1'})

    assert check_output(['sysctl', '-n', 'net.core.somaxconn'], text=True).strip() == original
    assert not Path('/etc/sysctl.d/90-juju-test-read-only').exists()


def test_configure_with_invalid_value_restores_snapshot():
    original = check_output(['sysctl', '-n', 'net.ipv4.tcp_max_syn_backlog'], text=True).strip()
    new = '1025' if original == '1024' else '1024'
    cfg = sysctl.Config('test-invalid-value')

    with pytest.raises(sysctl.CommandError):
        cfg.configure({'net.ipv4.tcp_max_syn_backlog': new, 'net.ipv4.tcp_syncookies': 'x'})

    current = check_output(['sysctl', '-n', 'net.ipv4.tcp_max_syn_backlog'], text=True).strip()
    assert current == original
    assert not Path('/etc/sysctl.d/90-juju-test-invalid-value').exists()


def test_remove():
    cfg = sysctl.Config('test')
    cfg.remove()

    test_file = Path('/etc/sysctl.d/90-juju-test')
    assert not test_file.exists()
