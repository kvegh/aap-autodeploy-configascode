"""Verify failing owning runs remove their private keys without touching siblings."""

import copy
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]


class InfraScratchCleanupTests(unittest.TestCase):
    def test_failed_owning_play_removes_registered_scratch_and_preserves_sibling(self):
        runner = shutil.which("ansible-playbook")
        if not runner:
            self.skipTest("Existing native ansible-playbook is required")
        source = yaml.safe_load((ROOT / "playbooks/usecase-aap-infra.yml").read_text())[0]
        block = next(task for task in source["tasks"] if "always" in task)
        with tempfile.TemporaryDirectory(prefix="infra-cleanup-test-") as temporary:
            directory = Path(temporary)
            private = directory / "invocation"
            (private / "nested").mkdir(parents=True)
            canary = "synthetic-private-key-canary"
            (private / "nested/key").write_text(canary)
            sibling = directory / "unrelated"
            sibling.write_text("preserve")
            play = [{"hosts": "localhost", "connection": "local", "gather_facts": False,
                     "vars": {"usecase_public_scratch": {"path": str(private)}},
                     "tasks": [{"no_log": True, "block": [{"ansible.builtin.fail": {"msg": "owning fixture failed"}}],
                                "always": copy.deepcopy(block["always"])}]}]
            path = directory / "check.yml"
            path.write_text(yaml.safe_dump(play, sort_keys=False))
            environment = dict(os.environ, ANSIBLE_NOCOLOR="1",
                               ANSIBLE_LOCAL_TEMP=str(directory / "local"),
                               ANSIBLE_REMOTE_TEMP=str(directory / "remote"))
            result = subprocess.run([runner, "-i", "localhost,", str(path)], env=environment,
                                    capture_output=True, text=True, timeout=30)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(private.exists(), result.stdout + result.stderr)
            self.assertEqual(sibling.read_text(), "preserve")
            self.assertNotIn(canary, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
