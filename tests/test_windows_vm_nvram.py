"""Offline native NVRAM option/guard tests; no VM or network is contacted."""

import importlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace

import yaml

ROOT = Path(__file__).resolve().parents[1]
TASKS = yaml.safe_load((ROOT / 'playbooks/roles/windows_vm/tasks/main.yml').read_text())


class WindowsNvramTests(unittest.TestCase):
    def run_guard(self, directory, guest):
        selected = [task for task in TASKS if task['name'] in [
            'Validate explicitly bound new Windows VM NVRAM paths',
            'Inspect exact new Windows VM NVRAM paths before any creation effects',
            'Preserve pre-existing NVRAM files and links before creating any guest']]
        play = [{'hosts': 'localhost', 'connection': 'local', 'gather_facts': False,
                 'vars': {'windows_vm_new': [guest], 'windows_vm_dir': directory,
                          'aap_configuration_secure_logging': False}, 'tasks': selected}]
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch) / 'guard.yml'
            path.write_text(yaml.safe_dump(play, sort_keys=False))
            return subprocess.run(['ansible-playbook', '-i', 'localhost,', str(path)],
                                  capture_output=True, text=True, timeout=30)

    def test_native_guards_allow_absent_file_and_preserve_existing_file_or_link(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'example.nvram'
            guest = {'name': 'example', 'uefi': True, 'nvram_path': str(path)}
            result = self.run_guard(directory, guest)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            path.write_text('preexisting')
            result = self.run_guard(directory, guest)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(path.read_text(), 'preexisting')
            path.unlink()
            path.symlink_to(Path(directory) / 'missing-target')
            result = self.run_guard(directory, guest)
            self.assertNotEqual(result.returncode, 0)
            self.assertTrue(path.is_symlink())

    def test_native_guards_preserve_ordinary_calls_and_reject_wrong_location(self):
        with tempfile.TemporaryDirectory() as directory:
            result = self.run_guard(directory, {'name': 'example', 'uefi': True})
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            result = self.run_guard(directory, {'name': 'example', 'uefi': True,
                                                'nvram_path': directory + '/other.nvram'})
            self.assertNotEqual(result.returncode, 0)

    def test_native_collection_builds_explicit_uefi_nvram_option(self):
        # Import the existing installed native utility; do not invoke its effects.
        for path in os.environ.get('ANSIBLE_COLLECTIONS_PATH', '').split(os.pathsep):
            if path:
                sys.path.insert(0, path)
        utility = importlib.import_module('ansible_collections.community.libvirt.plugins.module_utils.virt_install')
        tool = utility.VirtInstallTool(SimpleNamespace(params={'name': 'example', 'boot': 'uefi',
                                                               'boot_opts': {'nvram': '/opt/vms/example.nvram'}}))
        tool._build_installation_options()
        self.assertEqual(tool.command_argv, ['virt-install', '--boot', 'uefi,nvram=/opt/vms/example.nvram'])
        create = next(task['community.libvirt.virt_install'] for task in TASKS
                      if 'community.libvirt.virt_install' in task)
        self.assertIn('item.nvram_path', create['boot_opts'])
        self.assertIn('else omit', create['boot_opts'])
        self.assertLess(next(index for index, task in enumerate(TASKS) if task['name'].startswith('Preserve pre-existing NVRAM')),
                        next(index for index, task in enumerate(TASKS) if 'community.libvirt.virt_net' in task))


if __name__ == '__main__':
    unittest.main()
