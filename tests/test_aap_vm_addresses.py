"""Run the actual stage-31 address expressions with owned native Ansible fixtures.

Only network-query output is supplied; no hypervisor, lease or guest is changed.
Rationale: ../README.md#aap-vm-address-checks.
"""

import copy
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
OWN_MAC = "52:54:00:00:00:10"
OTHER_MAC = "52:54:00:00:00:20"
HEADER = " Expiry Time   MAC address   Protocol   IP address   Hostname   Client ID\n" + "-" * 80 + "\n"


def lease(address, mac=OTHER_MAC, expiry="2099-01-01 12:00:00", protocol="ipv4"):
    return f" {expiry}   {mac}   {protocol}   {address}/24   fixture   *\n"


class AapVmAddressTests(unittest.TestCase):
    def run_native(self, reservations=(), output=HEADER, end="192.0.2.12",
                   expected="192.0.2.10", expected_leased=(), own=False):
        runner = shutil.which("ansible-playbook")
        self.assertIsNotNone(runner, "The existing target Ansible runtime is required")
        source = yaml.safe_load((ROOT / "playbooks/31-aap-vm-create.yml").read_text())[0]
        require = copy.deepcopy(next(task for task in source["tasks"]
                                     if task.get("name") == "Require a free address for the AAP VM"))
        query = next(task for task in source["tasks"]
                     if task.get("name") == "Read current DHCP leases before allocating a new AAP address")
        variables = copy.deepcopy(source["vars"])
        variables.update({"vm_mac": OWN_MAC,
                          "vm_network_hosts": {"matches": [{"host": item} for item in reservations]},
                          "vm_network_leases": {"skipped": True} if own else {"stdout": output},
                          "net_internal": {"aap_address_range": {"start": "192.0.2.10", "end": end}},
                          "expected_address": expected, "expected_leased": list(expected_leased)})
        checks = ["vm_address == expected_address"]
        if own:
            # Existing same-MAC reservations must bypass the new native read.
            checks.append("not (" + query["when"] + ")")
        else:
            checks.extend([query["when"], "vm_leased_addresses == expected_leased"])
        tasks = [require, {"ansible.builtin.assert": {"that": checks}},
                 {"ansible.builtin.debug": {"msg": "ADDRESS_ALLOCATED"}}]
        with tempfile.TemporaryDirectory(prefix="aap-addresses-") as temporary:
            directory = Path(temporary)
            playbook = directory / "fixture.yml"
            playbook.write_text(yaml.safe_dump([{"hosts": "localhost", "connection": "local",
                "gather_facts": False, "become": False, "vars": variables, "tasks": tasks}]))
            environment = dict(os.environ, ANSIBLE_NOCOLOR="1",
                               ANSIBLE_LOCAL_TEMP=str(directory / "local"))
            result = subprocess.run([runner, "-i", "localhost,", str(playbook)], env=environment,
                                    capture_output=True, text=True, timeout=30)
            return result.returncode, result.stdout + result.stderr

    def assert_allocated(self, **kwargs):
        code, output = self.run_native(**kwargs)
        self.assertEqual(code, 0, output)
        self.assertIn("ADDRESS_ALLOCATED", output)

    def test_no_leases_selects_the_lowest_address(self):
        self.assert_allocated()

    def test_still_leased_retired_address_is_excluded(self):
        self.assert_allocated(output=HEADER + lease("192.0.2.10"),
                              expected="192.0.2.11", expected_leased=["192.0.2.10"])

    def test_reservations_and_current_leases_are_both_excluded(self):
        self.assert_allocated(reservations=[{"mac": OTHER_MAC, "ip": "192.0.2.10"}],
                              output=HEADER + lease("192.0.2.11"),
                              expected="192.0.2.12", expected_leased=["192.0.2.11"])

    def test_same_mac_reservation_is_reused_without_reading_leases(self):
        self.assert_allocated(reservations=[{"mac": OWN_MAC, "ip": "192.0.2.10"}], own=True)

    def test_fully_reserved_or_leased_range_fails_before_creation(self):
        code, output = self.run_native(reservations=[{"mac": OTHER_MAC, "ip": "192.0.2.10"}],
                                      output=HEADER + lease("192.0.2.11"), end="192.0.2.11")
        self.assertNotEqual(code, 0, output)
        self.assertIn("all addresses are reserved or still leased", output)
        self.assertNotIn("ADDRESS_ALLOCATED", output)

    def test_infinite_lease_is_excluded_without_parsing_local_dates(self):
        self.assert_allocated(output=HEADER + lease("192.0.2.10", expiry="never"),
                              expected="192.0.2.11", expected_leased=["192.0.2.10"])

    def test_ipv6_rows_are_ignored_by_the_ipv4_allocator(self):
        self.assert_allocated(output=HEADER + lease("2001:db8::10", protocol="ipv6"))


if __name__ == "__main__":
    unittest.main()
