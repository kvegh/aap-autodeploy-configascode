"""Offline regression checks for shutdown guest methods and escalation.

Run inside the project's Ansible 2.20 execution environment. Real task
expressions are rendered with generic fixtures; no guest or host is contacted.
"""

from pathlib import Path
import unittest

import yaml
from ansible.parsing.dataloader import DataLoader
from ansible.template import Templar, trust_as_template


PROJECT_ROOT = Path(__file__).resolve().parents[1]
GUEST_METHODS = (
    "ansible.builtin.command",
    "ansible.builtin.raw",
    "ansible.windows.win_command",
)


class ShutdownGuestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tasks = yaml.safe_load(
            (PROJECT_ROOT / "playbooks/roles/libvirt_vm/tasks/shutdown.yml").read_text()
        )
        cls.target_expression = next(
            task["ansible.builtin.set_fact"]["libvirt_vm_shutdown_targets"]
            for task in cls.tasks
            if "libvirt_vm_shutdown_targets" in task.get("ansible.builtin.set_fact", {})
        )
        cls.guest_tasks = {
            method: next(task for task in cls.tasks if method in task)
            for method in GUEST_METHODS
        }

    @staticmethod
    def render(expression, variables):
        templar = Templar(loader=DataLoader(), variables=variables)
        return templar.template(trust_as_template(expression))

    def routes(self, vms, running):
        targets = self.render(
            self.target_expression,
            {"libvirt_vm_list": vms, "libvirt_vm_running": {"list_vms": running}},
        )
        routes = {}
        for method, task in self.guest_tasks.items():
            for vm in self.render(task["loop"], {"libvirt_vm_shutdown_targets": targets}):
                routes.setdefault(vm["name"], []).append(method)
        return routes

    def test_each_os_uses_exactly_one_guest_method(self):
        vms = [
            {"name": "worker", "os": "rhel"},
            {"name": "appliance", "os": "linux"},
            {"name": "desktop", "os": "windows"},
        ]
        self.assertEqual(
            self.routes(vms, ["worker", "appliance", "desktop"]),
            {
                "worker": ["ansible.builtin.command"],
                "appliance": ["ansible.builtin.raw"],
                "desktop": ["ansible.windows.win_command"],
            },
        )

    def test_stopped_and_unselected_vms_receive_no_guest_command(self):
        vms = [
            {"name": "appliance", "os": "linux"},
            {"name": "stopped-worker", "os": "rhel"},
        ]
        self.assertEqual(
            self.routes(vms, ["appliance", "unselected-worker"]),
            {"appliance": ["ansible.builtin.raw"]},
        )
        self.assertEqual(self.routes(vms, []), {})
        self.assertEqual(self.routes([], ["unselected-worker"]), {})

    def test_only_the_rhel_command_uses_async(self):
        self.assertEqual(self.guest_tasks["ansible.builtin.command"]["async"], 30)
        self.assertEqual(self.guest_tasks["ansible.builtin.command"]["poll"], 0)
        for method in ("ansible.builtin.raw", "ansible.windows.win_command"):
            self.assertNotIn("async", self.guest_tasks[method])
            self.assertNotIn("poll", self.guest_tasks[method])
        self.assertEqual(self.guest_tasks["ansible.builtin.raw"]["ansible.builtin.raw"], "shutdown -h +0")
        self.assertIsNot(self.guest_tasks["ansible.builtin.raw"].get("become"), False)

    def test_guest_failures_preserve_the_wait_acpi_wait_poweroff_sequence(self):
        for task in self.guest_tasks.values():
            self.assertTrue(task["ignore_unreachable"])
            self.assertTrue(task["ignore_errors"])
        final_guest = max(self.tasks.index(task) for task in self.guest_tasks.values())
        escalation = self.tasks[final_guest + 1 :]
        self.assertEqual(escalation[0]["ansible.builtin.include_tasks"], "shutdown-wait.yml")
        self.assertEqual(escalation[1]["community.libvirt.virt"]["state"], "shutdown")
        self.assertEqual(escalation[2]["ansible.builtin.include_tasks"], "shutdown-wait.yml")
        self.assertEqual(escalation[3]["community.libvirt.virt"]["state"], "destroyed")

    def test_windows_shutdown_behavior_is_preserved(self):
        task = self.guest_tasks["ansible.windows.win_command"]
        self.assertEqual(task["ansible.windows.win_command"], "shutdown.exe /s /t 5 /d p:0:0")
        self.assertFalse(task["become"])
        self.assertEqual(task["delegate_to"], "{{ item.name }}")


if __name__ == "__main__":
    unittest.main()
