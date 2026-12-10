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

import tempfile
import unittest
from pathlib import Path
from subprocess import STDOUT, CalledProcessError
from typing import Any
from unittest.mock import MagicMock, call, patch

from charmlibs import sysctl
from charmlibs.sysctl import _sysctl

permission_failure_output = """sysctl: permission denied on key "vm.swappiness", ignoring"""
partial_permission_failure_output = """sysctl: permission denied on key "vm.swappiness", ignoring
net.ipv4.tcp_max_syn_backlog = 4096
"""

TEST_OTHER_CHARM_FILE = """# othercharm
vm.swappiness=60
net.ipv4.tcp_max_syn_backlog=4096
"""
TEST_OTHER_CHARM_MERGED = f"""# This config file was produced by sysctl lib v{sysctl.__version__}
#
# This file represents the output of the sysctl lib, which can combine multiple
# configurations into a single file like.
# othercharm
vm.swappiness=60
net.ipv4.tcp_max_syn_backlog=4096
"""
TEST_MERGED_FILE = f"""# This config file was produced by sysctl lib v{sysctl.__version__}
#
# This file represents the output of the sysctl lib, which can combine multiple
# configurations into a single file like.
vm.max_map_count = 262144
vm.swappiness=0

"""
TEST_UPDATE_MERGED_FILE = f"""# This config file was produced by sysctl lib v{sysctl.__version__}
#
# This file represents the output of the sysctl lib, which can combine multiple
# configurations into a single file like.
# test
vm.max_map_count=25500
"""


def check_output_side_effects(*args: Any, **kwargs: Any):
    if args[0] == ['sysctl', '-n', 'vm.swappiness']:
        return '1'
    if args[0] == ['sysctl', '-n', 'other_value']:
        return '5'
    if args[0] == ['sysctl', 'vm.swappiness=1', 'other_value=5']:
        return '1\n5'
    elif args[0] == ['sysctl', 'vm.swappiness=0']:
        return permission_failure_output
    elif args[0] == ['sysctl', 'vm.swappiness=0', 'net.ipv4.tcp_max_syn_backlog=4096']:
        return partial_permission_failure_output
    elif args[0] == ['sysctl', '-n', 'net.ipv4.tcp_max_syn_backlog']:
        return '1024'
    elif args[0] == ['sysctl', 'vm.swappiness=1', 'net.ipv4.tcp_max_syn_backlog=1024']:
        return 'vm.swappiness = 1\nnet.ipv4.tcp_max_syn_backlog = 1024'
    elif args[0] == ['sysctl', 'exception']:
        raise CalledProcessError(returncode=1, cmd=args[0], output='error on command')

    # Tests on 'update()'
    elif args[0] == ['sysctl', '-n', 'vm.max_map_count']:
        return '25000'
    elif args[0] == ['sysctl', 'vm.max_map_count=25500']:
        return '25500'


class TestSysctlConfig(unittest.TestCase):
    def setUp(self) -> None:
        tmp_dir = tempfile.TemporaryDirectory()
        self.tmp_dir = Path(tmp_dir.name)
        self.addCleanup(tmp_dir.cleanup)

        # configured paths
        _sysctl.SYSCTL_DIRECTORY = self.tmp_dir
        _sysctl.SYSCTL_FILENAME = self.tmp_dir / '95-juju-sysctl.conf'

        self.loaded_values = {'vm.swappiness': '60', 'vm.max_map_count': '25500'}

    @patch.object(_sysctl, 'check_output')
    def test_update_new_values(self, mock_output: MagicMock):
        mock_output.side_effect = check_output_side_effects
        config = sysctl.Config('test')

        config.configure({'vm.max_map_count': '25500'})

        self.assertEqual(config._desired_config, {'vm.max_map_count': '25500'})
        with open(self.tmp_dir / '95-juju-sysctl.conf') as f:
            assert f.read() == TEST_UPDATE_MERGED_FILE

    @patch.object(_sysctl.Config, '_load_data')
    def test_update_with_validation_error(self, mock_load: MagicMock):
        mock_load.return_value = self.loaded_values
        config = sysctl.Config('test')

        with self.assertRaises(sysctl.ValidationError) as e:
            config.configure({'vm.max_map_count': '25000'})

        self.assertEqual(e.exception.message, "Validation error for keys: ['vm.max_map_count']")

    @patch.object(_sysctl, 'check_output')
    def test_update_with_permission_error(self, mock_output: MagicMock):
        mock_output.side_effect = check_output_side_effects
        config = sysctl.Config('test')

        with self.assertRaises(sysctl.ApplyError) as e:
            config.configure({'vm.swappiness': '0', 'net.ipv4.tcp_max_syn_backlog': '4096'})

        self.assertEqual(e.exception.message, "Unable to set params: ['vm.swappiness']")
        mock_output.assert_called_with(
            ['sysctl', 'vm.swappiness=1', 'net.ipv4.tcp_max_syn_backlog=1024'],
            stderr=STDOUT,
            universal_newlines=True,
        )
        self.assertFalse((self.tmp_dir / '90-juju-test').exists())
        self.assertFalse((self.tmp_dir / '95-juju-sysctl.conf').exists())
        self.assertFalse((self.tmp_dir / '90-juju-test').exists())
        self.assertFalse((self.tmp_dir / '95-juju-sysctl.conf').exists())

    @patch('pathlib.Path.unlink')
    @patch.object(_sysctl.Config, '_merge')
    @patch.object(_sysctl.Config, '_load_data')
    def test_remove(self, mock_load: MagicMock, mock_merge: MagicMock, mock_unlink: MagicMock):
        mock_load.return_value = self.loaded_values
        config = sysctl.Config('test')

        config.remove()

        mock_unlink.assert_called()
        mock_merge.assert_called()

    def test_load_data(self):
        with open(self.tmp_dir / '95-juju-sysctl.conf', 'w') as f:
            f.write(TEST_MERGED_FILE)

        config = sysctl.Config(name='test')

        assert config._data == {'vm.swappiness': '0', 'vm.max_map_count': '262144'}

    def test_load_data_no_path(self):
        config = sysctl.Config(name='test')

        assert len(config) == 0

    @patch.object(_sysctl.Config, '_load_data')
    def test_merge(self, mock_load: MagicMock):
        mock_load.return_value = self.loaded_values
        config = sysctl.Config('test')
        with open(self.tmp_dir / '90-juju-othercharm', 'w') as f:
            f.write(TEST_OTHER_CHARM_FILE)

        config._merge()

        assert (self.tmp_dir / '95-juju-sysctl.conf').exists
        with open(self.tmp_dir / '95-juju-sysctl.conf') as f:
            assert f.read() == TEST_OTHER_CHARM_MERGED

    @patch.object(_sysctl.Config, '_load_data')
    def test_merge_without_own_file(self, mock_load: MagicMock):
        mock_load.return_value = self.loaded_values
        config = sysctl.Config('test')

        with open(self.tmp_dir / '90-juju-test', 'w') as f:
            f.write('# test\nvalue=1\n')
        with open(self.tmp_dir / '90-juju-othercharm', 'w') as f:
            f.write(TEST_OTHER_CHARM_FILE)

        config._merge(add_own_charm=False)

        assert (self.tmp_dir / '95-juju-sysctl.conf').exists
        with open(self.tmp_dir / '95-juju-sysctl.conf') as f:
            assert f.read() == TEST_OTHER_CHARM_MERGED

    def _set_up_configured_charm(self) -> tuple[sysctl.Config, str]:
        with open(self.tmp_dir / '90-juju-test', 'w') as f:
            f.write('# test\nvm.max_map_count=262144\n')
        with open(self.tmp_dir / '90-juju-othercharm', 'w') as f:
            f.write('# othercharm\nvm.swappiness=10\n')
        config = sysctl.Config('test')
        config._merge()
        with open(self.tmp_dir / '95-juju-sysctl.conf') as f:
            merged = f.read()
        assert 'vm.max_map_count=262144' in merged
        return config, merged

    def _assert_configured_charm_kept(self, config: sysctl.Config, merged: str):
        with open(self.tmp_dir / '95-juju-sysctl.conf') as f:
            assert f.read() == merged
        with open(self.tmp_dir / '90-juju-test') as f:
            assert f.read() == '# test\nvm.max_map_count=262144\n'
        assert config['vm.max_map_count'] == '262144'
        assert config['vm.swappiness'] == '10'

    @patch.object(_sysctl, 'check_output')
    def test_update_again_with_validation_error_keeps_merged_file(self, mock_output: MagicMock):
        config, merged = self._set_up_configured_charm()

        with self.assertRaises(sysctl.ValidationError) as e:
            config.configure({'vm.max_map_count': '262144', 'vm.swappiness': '20'})

        self.assertEqual(e.exception.message, "Validation error for keys: ['vm.swappiness']")
        mock_output.assert_not_called()
        self._assert_configured_charm_kept(config, merged)

    @patch.object(_sysctl, 'check_output')
    def test_update_again_with_apply_error_keeps_merged_file(self, mock_output: MagicMock):
        config, merged = self._set_up_configured_charm()
        mock_output.side_effect = [
            '262144',  # snapshot of vm.max_map_count
            '0',  # snapshot of vm.dirty_ratio
            'vm.max_map_count = 300000\n'
            'sysctl: permission denied on key "vm.dirty_ratio", ignoring',  # apply
            '',  # restore
        ]

        with self.assertRaises(sysctl.ApplyError) as e:
            config.configure({'vm.max_map_count': '300000', 'vm.dirty_ratio': '5'})

        self.assertEqual(e.exception.message, "Unable to set params: ['vm.dirty_ratio']")
        self.assertEqual(mock_output.call_count, 4)
        self._assert_configured_charm_kept(config, merged)

    @patch.object(_sysctl, 'check_output')
    def test_update_again_with_command_error_keeps_merged_file(self, mock_output: MagicMock):
        config, merged = self._set_up_configured_charm()
        mock_output.side_effect = [
            '262144',  # snapshot
            CalledProcessError(returncode=255, cmd='sysctl', output='sysctl: error'),  # apply
            'vm.max_map_count = 262144',  # restore
        ]

        with self.assertRaises(sysctl.CommandError):
            config.configure({'vm.max_map_count': '300000'})

        self.assertEqual(mock_output.call_count, 3)
        self._assert_configured_charm_kept(config, merged)

    @patch.object(_sysctl, 'check_output')
    def test_update_with_command_error_restores_snapshot(self, mock_output: MagicMock):
        mock_output.side_effect = [
            '60',  # snapshot of vm.swappiness
            '1024',  # snapshot of net.ipv4.tcp_max_syn_backlog
            CalledProcessError(
                returncode=1,
                cmd='sysctl',
                output='net.ipv4.tcp_max_syn_backlog = 4096\n'
                'sysctl: setting key "vm.swappiness": Invalid argument',
            ),  # apply
            'vm.swappiness = 60\nnet.ipv4.tcp_max_syn_backlog = 1024',  # restore
        ]
        config = sysctl.Config('test')

        with self.assertRaises(sysctl.CommandError):
            config.configure({'vm.swappiness': 'x', 'net.ipv4.tcp_max_syn_backlog': '4096'})

        self.assertEqual(mock_output.call_count, 4)
        mock_output.assert_called_with(
            ['sysctl', 'vm.swappiness=60', 'net.ipv4.tcp_max_syn_backlog=1024'],
            stderr=STDOUT,
            universal_newlines=True,
        )
        self.assertFalse((self.tmp_dir / '90-juju-test').exists())
        self.assertFalse((self.tmp_dir / '95-juju-sysctl.conf').exists())

    @patch.object(_sysctl, 'check_output')
    def test_update_with_command_error_and_failed_restore(self, mock_output: MagicMock):
        mock_output.side_effect = [
            '60',  # snapshot
            CalledProcessError(returncode=1, cmd='sysctl', output='apply error'),  # apply
            CalledProcessError(returncode=1, cmd='sysctl', output='restore error'),  # restore
        ]
        config = sysctl.Config('test')

        with self.assertLogs(_sysctl.logger, 'ERROR') as logs:
            with self.assertRaises(sysctl.CommandError) as e:
                config.configure({'vm.swappiness': 'x'})

        self.assertEqual(
            e.exception.message, "Error executing '['sysctl', 'vm.swappiness=x']': apply error"
        )
        self.assertIn(
            'ERROR:charmlibs.sysctl._sysctl:'
            "Unable to restore snapshot for keys: ['vm.swappiness']",
            logs.output,
        )
        self.assertEqual(mock_output.call_count, 3)

    @patch.object(_sysctl, 'check_output')
    def test_update_with_apply_error_and_failed_restore(self, mock_output: MagicMock):
        mock_output.side_effect = [
            '60',  # snapshot
            'sysctl: permission denied on key "vm.swappiness", ignoring',  # apply
            CalledProcessError(returncode=1, cmd='sysctl', output='restore error'),  # restore
        ]
        config = sysctl.Config('test')

        with self.assertLogs(_sysctl.logger, 'ERROR') as logs:
            with self.assertRaises(sysctl.ApplyError) as e:
                config.configure({'vm.swappiness': '0'})

        self.assertEqual(e.exception.message, "Unable to set params: ['vm.swappiness']")
        self.assertIn(
            'ERROR:charmlibs.sysctl._sysctl:'
            "Unable to restore snapshot for keys: ['vm.swappiness']",
            logs.output,
        )
        self.assertEqual(mock_output.call_count, 3)

    @patch.object(_sysctl.Config, '_load_data')
    def test_validate_different_keys(self, mock_load: MagicMock):
        mock_load.return_value = self.loaded_values
        config = sysctl.Config('test')

        config._desired_config = {'non_conflicting': '0'}
        result = config._validate()

        assert result == []

    @patch.object(_sysctl.Config, '_load_data')
    def test_validate_same_keys_and_values(self, mock_load: MagicMock):
        mock_load.return_value = self.loaded_values
        config = sysctl.Config('test')

        config._desired_config = {'vm.swappiness': '60'}
        result = config._validate()

        assert result == []

    @patch.object(_sysctl.Config, '_load_data')
    def test_validate_same_keys_different_values(self, mock_load: MagicMock):
        mock_load.return_value = self.loaded_values
        config = sysctl.Config('test')

        config._desired_config = {'vm.swappiness': '1'}
        result = config._validate()

        assert result == ['vm.swappiness']

    def test_create_charm_file(self):
        config = sysctl.Config('test')

        config._desired_config = {'vm.swappiness': '0', 'other_value': '10'}
        config._create_charm_file()

        with open(self.tmp_dir / '90-juju-test') as f:
            assert f.read() == '# test\nvm.swappiness=0\nother_value=10\n'

    @patch.object(_sysctl, 'check_output')
    @patch.object(_sysctl.Config, '_load_data')
    def test_create_snapshot(self, mock_load: MagicMock, mock_output: MagicMock):
        mock_load.return_value = self.loaded_values
        mock_output.side_effect = check_output_side_effects
        config = sysctl.Config('test')

        config._desired_config = {'vm.swappiness': '0', 'other_value': '10'}
        snapshot = config._create_snapshot()

        self.assertEqual(
            mock_output.call_args_list,
            [
                call(['sysctl', '-n', 'vm.swappiness'], stderr=-2, universal_newlines=True),
                call(['sysctl', '-n', 'other_value'], stderr=-2, universal_newlines=True),
            ],
        )
        assert snapshot == {'vm.swappiness': '1', 'other_value': '5'}

    @patch.object(_sysctl, 'check_output')
    def test_update_with_directory_key_restores_other_keys(self, mock_output: MagicMock):
        mock_output.side_effect = [
            # snapshot of net.ipv4.conf: a line for every key below it
            '1\n0\n1',
            '60',  # snapshot of vm.swappiness
            'sysctl: setting key "net.ipv4.conf": Operation not permitted\n'
            'vm.swappiness = 10',  # apply
            'vm.swappiness = 60',  # restore
        ]
        config = sysctl.Config('test')

        with self.assertRaises(sysctl.ApplyError) as e:
            config.configure({'net.ipv4.conf': '1', 'vm.swappiness': '10'})

        self.assertEqual(e.exception.message, "Unable to set params: ['net.ipv4.conf']")
        mock_output.assert_called_with(
            ['sysctl', 'vm.swappiness=60'], stderr=STDOUT, universal_newlines=True
        )

    @patch.object(_sysctl, 'check_output')
    def test_update_with_write_only_key_restores_other_keys(self, mock_output: MagicMock):
        mock_output.side_effect = [
            '',  # snapshot of net.ipv4.route.flush: a write-only key prints nothing
            '4096',  # snapshot of net.core.somaxconn
            '15314 0',  # snapshot of fs.inode-nr
            'net.ipv4.route.flush = 1\n'
            'net.core.somaxconn = 1024\n'
            'sysctl: setting key "fs.inode-nr": Operation not permitted',  # apply
            'net.core.somaxconn = 4096',  # restore
        ]
        config = sysctl.Config('test')

        with self.assertRaises(sysctl.ApplyError) as e:
            config.configure({
                'net.ipv4.route.flush': '1',
                'net.core.somaxconn': '1024',
                'fs.inode-nr': '1',
            })

        self.assertEqual(e.exception.message, "Unable to set params: ['fs.inode-nr']")
        mock_output.assert_called_with(
            ['sysctl', 'net.core.somaxconn=4096', 'fs.inode-nr=15314 0'],
            stderr=STDOUT,
            universal_newlines=True,
        )

    @patch.object(_sysctl, 'check_output')
    @patch.object(_sysctl.Config, '_load_data')
    def test_restore_snapshot(self, mock_load: MagicMock, mock_output: MagicMock):
        mock_load.return_value = self.loaded_values
        mock_output.side_effect = check_output_side_effects
        config = sysctl.Config('test')

        snapshot = {'vm.swappiness': '1', 'other_value': '5'}
        config._restore_snapshot(snapshot)

        mock_output.assert_called_once_with(
            ['sysctl', 'vm.swappiness=1', 'other_value=5'], stderr=-2, universal_newlines=True
        )

    @patch.object(_sysctl, 'check_output')
    @patch.object(_sysctl.Config, '_load_data')
    def test_syctl(self, mock_load: MagicMock, mock_output: MagicMock):
        mock_load.return_value = self.loaded_values
        mock_output.side_effect = check_output_side_effects
        config = sysctl.Config('test')

        result = config._sysctl(['-n', 'vm.swappiness'])

        mock_output.assert_called_once_with(
            ['sysctl', '-n', 'vm.swappiness'], stderr=-2, universal_newlines=True
        )
        assert result == ['1']

    @patch.object(_sysctl, 'check_output')
    @patch.object(_sysctl.Config, '_load_data')
    def test_syctl_error(self, mock_load: MagicMock, mock_output: MagicMock):
        mock_load.return_value = self.loaded_values
        mock_output.side_effect = check_output_side_effects
        config = sysctl.Config('test')

        with self.assertRaises(sysctl.CommandError) as e:
            config._sysctl(['exception'])

        mock_output.assert_called_once_with(
            ['sysctl', 'exception'], stderr=-2, universal_newlines=True
        )
        assert e.exception.message == "Error executing '['sysctl', 'exception']': error on command"

    @patch.object(_sysctl.Config, '_sysctl')
    @patch.object(_sysctl.Config, '_load_data')
    def test_apply_without_failed_values(self, mock_load: MagicMock, mock_sysctl: MagicMock):
        mock_load.return_value = self.loaded_values
        mock_sysctl.return_value = ['vm.swappiness = 0']
        config = sysctl.Config('test')

        config._desired_config = {'vm.swappiness': '0'}
        config._apply()

        mock_sysctl.assert_called_with(['vm.swappiness=0'])

    @patch.object(_sysctl.Config, '_sysctl')
    @patch.object(_sysctl.Config, '_load_data')
    def test_apply_with_failed_values(self, mock_load: MagicMock, mock_sysctl: MagicMock):
        mock_load.return_value = self.loaded_values
        mock_sysctl.return_value = [permission_failure_output]
        config = sysctl.Config('test')

        config._desired_config = {'vm.swappiness': '0'}
        with self.assertRaises(sysctl.ApplyError) as e:
            config._apply()

        mock_sysctl.assert_called_with(['vm.swappiness=0'])
        self.assertEqual(e.exception.message, "Unable to set params: ['vm.swappiness']")

    @patch.object(_sysctl.Config, '_sysctl')
    @patch.object(_sysctl.Config, '_load_data')
    def test_apply_with_partial_failed_values(self, mock_load: MagicMock, mock_sysctl: MagicMock):
        mock_load.return_value = self.loaded_values
        mock_sysctl.return_value = [permission_failure_output]
        config = sysctl.Config('test')

        config._desired_config = {'vm.swappiness': '0', 'net.ipv4.tcp_max_syn_backlog': '4096'}
        with self.assertRaises(sysctl.ApplyError) as e:
            config._apply()

        mock_sysctl.assert_called_with(['vm.swappiness=0', 'net.ipv4.tcp_max_syn_backlog=4096'])
        self.assertEqual(e.exception.message, "Unable to set params: ['vm.swappiness']")

    @patch.object(_sysctl.Config, '_sysctl')
    @patch.object(_sysctl.Config, '_load_data')
    def test_apply_with_failed_values_with_digits_in_key(
        self, mock_load: MagicMock, mock_sysctl: MagicMock
    ):
        mock_load.return_value = self.loaded_values
        mock_sysctl.return_value = [
            'sysctl: permission denied on key "net.ipv4.ip_forward", ignoring',
            'sysctl: permission denied on key "net.ipv6.conf.enp0s3.disable_ipv6", ignoring',
        ]
        config = sysctl.Config('test')

        config._desired_config = {
            'net.ipv4.ip_forward': '1',
            'net.ipv6.conf.enp0s3.disable_ipv6': '1',
        }
        with self.assertRaises(sysctl.ApplyError) as e:
            config._apply()

        self.assertEqual(
            e.exception.message,
            "Unable to set params: ['net.ipv4.ip_forward', 'net.ipv6.conf.enp0s3.disable_ipv6']",
        )

    @patch.object(_sysctl.Config, '_sysctl')
    @patch.object(_sysctl.Config, '_load_data')
    def test_apply_with_keys_not_set_without_exit_code(
        self, mock_load: MagicMock, mock_sysctl: MagicMock
    ):
        mock_load.return_value = self.loaded_values
        mock_sysctl.return_value = [
            'vm.swappiness = 0',
            'sysctl: setting key "fs.inode-nr": Operation not permitted',
            'sysctl: setting key "net.ipv4.conf": Operation not permitted',
            'sysctl: setting key "net.core.somaxconn", ignoring: Read-only file system',
            'sysctl: setting key "vm.dirty_ratio": Invalid argument',
            'sysctl: net.ipv4.neigh.default.base_reachable_time is deprecated, value not set',
        ]
        config = sysctl.Config('test')

        config._desired_config = {
            'vm.swappiness': '0',
            'fs.inode-nr': '1',
            'net.ipv4.conf': '1',
            'net.core.somaxconn': '1024',
            'vm.dirty_ratio': 'x',
            'net.ipv4.neigh.default.base_reachable_time': '30',
        }
        with self.assertRaises(sysctl.ApplyError) as e:
            config._apply()

        self.assertEqual(
            e.exception.message,
            "Unable to set params: ['fs.inode-nr', 'net.ipv4.conf', 'net.core.somaxconn', "
            "'vm.dirty_ratio', 'net.ipv4.neigh.default.base_reachable_time']",
        )

    @patch.object(_sysctl, 'check_output')
    def test_update_with_read_only_key(self, mock_output: MagicMock):
        mock_output.side_effect = [
            '60',  # snapshot of vm.swappiness
            '0',  # snapshot of fs.inode-nr
            'vm.swappiness = 10\n'
            'sysctl: setting key "fs.inode-nr": Operation not permitted',  # apply
            'vm.swappiness = 60',  # restore
        ]
        config = sysctl.Config('test')

        with self.assertRaises(sysctl.ApplyError) as e:
            config.configure({'vm.swappiness': '10', 'fs.inode-nr': '1'})

        self.assertEqual(e.exception.message, "Unable to set params: ['fs.inode-nr']")
        mock_output.assert_called_with(
            ['sysctl', 'vm.swappiness=60', 'fs.inode-nr=0'],
            stderr=STDOUT,
            universal_newlines=True,
        )
        self.assertFalse((self.tmp_dir / '90-juju-test').exists())
        self.assertFalse((self.tmp_dir / '95-juju-sysctl.conf').exists())

    @patch.object(_sysctl.Config, '_load_data')
    def test_parse_config(self, _):
        config = sysctl.Config('test')

        config._parse_config({'key1': '10', 'key2': '20'})

        self.assertEqual(config._desired_config, {'key1': '10', 'key2': '20'})

    @patch.object(_sysctl.Config, '_load_data')
    def test_class_methods(self, mock_load: MagicMock):
        mock_load.return_value = self.loaded_values
        config = sysctl.Config('test')

        # __contains__
        self.assertIn('vm.swappiness', config)
        # __len__
        self.assertEqual(len(config), 2)
        # __iter__
        self.assertListEqual(list(config), list(self.loaded_values.keys()))
        # __getitem__
        for key, value in self.loaded_values.items():
            self.assertEqual(config[key], value)
