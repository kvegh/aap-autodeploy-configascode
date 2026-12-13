"""Run the shipped read-only collector against native lookup fixture boundaries.

The fixture lookup verifies selected authentication/TLS, fixed endpoints and
numeric pagination. The shipped projection filter removes protected API fields.
No live services, installation or new test framework is used.
"""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
TOKEN = "fixture-resume-auth-canary"
OPERATION = "fixture-resume-operation-canary"
PROTECTED = "fixture-resume-unrelated-protected-canary"
LOOKUP = r'''
from ansible.plugins.lookup import LookupBase
from ansible.errors import AnsibleError
import json
import os
from pathlib import Path


class LookupModule(LookupBase):
    def run(self, terms, variables=None, **kwargs):
        def require(condition):
            if not condition:
                raise AnsibleError("Unexpected fixture lookup contract")
        require(len(terms) == 1)
        path = str(terms[0])
        require(path.startswith('/api/controller/v2/') and '://' not in path)
        require(kwargs.get('host') == 'https://example.invalid')
        require(kwargs.get('aap_token') == 'fixture-resume-auth-canary')
        require(kwargs.get('verify_ssl') is True)
        require(kwargs.get('request_timeout') == 30)
        require(kwargs.get('max_retries') == 0)
        require(kwargs.get('return_objects') is False)
        require(kwargs.get('return_all') is False)
        params = dict(kwargs.get('query_params', {}))
        log = os.environ['FIXTURE_RESUME_CALLS']
        fd = os.open(log, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        with os.fdopen(fd, 'a') as stream:
            stream.write(json.dumps({'path': path, 'params': params}) + '\n')
        scenario = os.environ.get('FIXTURE_RESUME_SCENARIO', 'normal')
        secret = 'fixture-resume-unrelated-protected-canary'
        start = '2026-01-01T10:00:00Z'
        end = '2026-01-01T10:10:00Z'

        def listing(rows, count=None, next_page=None):
            return {'count': len(rows) if count is None else count,
                    'next': next_page, 'results': rows}

        def event(identifier, name, counter):
            return {'id': identifier, 'job': 41, 'event': name,
                    'counter': counter, 'changed': False, 'created': start,
                    'event_data': {'task': "Apply the use case's effective AAP content"
                                   if counter == 100 else 'Create/Update Project Example project | Wait for finish the project creation',
                                   'task_uuid': 'fixture-task-uuid',
                                   'task_path': '/runner/project/playbooks/usecase-aap-content.yml:87',
                                   'role': 'collect_async_status',
                                   'task_action': 'ansible.builtin.async_status',
                                   'res': {'secret': secret}, 'task_args': secret}}

        if path == '/api/controller/v2/jobs/41/':
            return [{'id': 41, 'name': 'Deploy UseCase AAP content', 'status': 'failed',
                     'failed': True, 'playbook': 'playbooks/usecase-aap-content.yml',
                     'job_template': 40, 'created': start, 'started': start, 'finished': end,
                     'artifacts': {'usecase_operation_token': 'fixture-resume-operation-canary',
                                   'unrelated': secret},
                     'summary_fields': {'created_by': {'id': 7, 'username': 'fixture'},
                                        'job_template': {'id': 40, 'name': 'Deploy UseCase AAP content'}},
                     'extra_vars': json.dumps({'usecase_name': 'Example',
                                               'usecase_target_aap': 'example', 'unrelated': secret}),
                     'job_env': {'secret': secret}}]
        if path == '/api/controller/v2/jobs/41/job_events/':
            if 'search' in params:
                require(params.get('event') == 'playbook_on_task_start')
                rows = [] if scenario == 'missing_marker' else [event(101, 'playbook_on_task_start', 100)]
                return [listing(rows)]
            require(params.get('counter__gte') == 100 and params.get('page_size') == 200)
            if params.get('page') == 1:
                count = 2001 if scenario == 'oversized_events' else 3
                return [listing([event(101, 'playbook_on_task_start', 100),
                                 event(102, 'runner_on_start', 101)], count,
                                'https://unrelated.invalid/do-not-follow')]
            require(params.get('page') == 2)
            identifier = 102 if scenario == 'duplicate_events' else 103
            return [listing([event(identifier, 'runner_on_ok', 102)], 3)]
        if path == '/api/controller/v2/activity_stream/':
            require(params.get('timestamp__gte') == start and params.get('timestamp__lte') == end)
            return [listing([{'id': 501, 'operation': 'create', 'timestamp': start,
                              'changes': secret,
                              'summary_fields': {'actor': {'id': 7, 'password': secret},
                                                 'project': [{'id': 51, 'name': 'Example project',
                                                              'secret': secret}]}}])]
        resources = {
            '/api/controller/v2/projects/51/': (51, 'Example project'),
            '/api/controller/v2/inventories/52/': (52, 'Example inventory'),
            '/api/controller/v2/inventory_sources/53/': (53, 'Example source'),
            '/api/controller/v2/job_templates/54/': (54, 'Example template'),
            '/api/controller/v2/hosts/55/': (55, 'Example host'),
            '/api/controller/v2/groups/56/': (56, 'Example group'),
            '/api/controller/v2/credentials/57/': (57, 'Example credential'),
            '/api/controller/v2/workflow_job_templates/58/': (58, 'Example workflow'),
        }
        if path in resources:
            identifier, name = resources[path]
            return [{'id': identifier, 'name': name, 'created': start, 'modified': start,
                     'inventory': 52, 'source_project': 51, 'source': 'scm',
                     'source_path': 'inventory/hosts.yml', 'inputs': {'secret': secret},
                     'source_vars': secret, 'variables': secret}]
        if path in ('/api/controller/v2/hosts/55/inventory_sources/',
                    '/api/controller/v2/groups/56/inventory_sources/'):
            return [listing([{'id': 53, 'name': 'Example source', 'inventory': 52,
                              'source_project': 51, 'source_vars': secret}])]
        if path == '/api/controller/v2/projects/51/project_updates/' and 'status__in' not in params:
            return [listing([{'id': 601, 'name': 'Example project', 'project': 51,
                              'status': 'successful', 'failed': False, 'started': start,
                              'finished': end, 'extra_vars': secret}])]
        if path == '/api/controller/v2/inventory_sources/53/inventory_updates/' and 'status__in' not in params:
            return [listing([{'id': 602, 'name': 'Example inventory update',
                              'inventory_source': 53, 'source_project_update': 601,
                              'status': 'successful', 'failed': False, 'started': start,
                              'finished': end, 'extra_vars': secret}])]
        active = ('/api/controller/v2/projects/51/project_updates/',
                  '/api/controller/v2/inventory_sources/53/inventory_updates/',
                  '/api/controller/v2/job_templates/54/jobs/',
                  '/api/controller/v2/workflow_job_templates/58/workflow_jobs/')
        if path in active:
            require(params.get('status__in') == 'new,pending,waiting,running')
            rows = []
            if scenario == 'active_job' and path.endswith('/54/jobs/'):
                rows = [{'id': 701, 'job_template': 54, 'status': 'running', 'extra_vars': secret}]
            return [listing(rows)]
        raise AnsibleError('Unrecognized fixture endpoint')
'''


class NativeResumeEvidenceTests(unittest.TestCase):
    def run_collector(self, *, scenario="normal", source_id=41, variable="controller_projects"):
        runner = shutil.which("ansible-playbook")
        if not runner:
            self.skipTest("Existing native ansible-playbook is required")
        with tempfile.TemporaryDirectory(prefix="resume-evidence-fixture-") as temporary:
            root = Path(temporary)
            tasks = root / "tasks"
            tasks.mkdir()
            shutil.copyfile(ROOT / "playbooks/tasks/usecase-lifecycle-present-resume-evidence.yml",
                            tasks / "collector.yml")
            filters = root / "filter_plugins"
            filters.mkdir()
            shutil.copyfile(ROOT / "playbooks/filter_plugins/usecase_lifecycle.py", filters / "usecase_lifecycle.py")
            lookup = root / "collections/ansible_collections/ansible/controller/plugins/lookup"
            lookup.mkdir(parents=True)
            (lookup / "controller_api.py").write_text(LOOKUP)
            requests = {
                "source_job_id": source_id,
                "resources": [
                    {"key": "project", "variable": variable, "id": 51, "expected_version": {}},
                    {"key": "inventory", "variable": "controller_inventories", "id": 52},
                    {"key": "source", "variable": "controller_inventory_sources", "id": 53},
                    {"key": "template", "variable": "controller_templates", "id": 54},
                    {"key": "credential", "variable": "controller_credentials", "id": 57},
                    {"key": "workflow", "variable": "controller_workflows", "id": 58},
                ],
                "inventory_sources": [{"key": "source", "id": 53}],
                "inventory_children": [
                    {"inventory_key": "inventory", "inventory_id": 52, "kind": "hosts", "id": 55},
                    {"inventory_key": "inventory", "inventory_id": 52, "kind": "groups", "id": 56},
                ],
            }
            capture = root / "evidence.json"
            calls = root / "calls.jsonl"
            play = [{
                "name": "Exercise the shipped selected evidence collector", "hosts": "localhost",
                "connection": "local", "gather_facts": False,
                "vars": {"aap_hostname": "https://example.invalid", "aap_token": TOKEN,
                         "usecase_present_resume_request": requests},
                "tasks": [
                    {"ansible.builtin.include_tasks": "tasks/collector.yml", "no_log": True},
                    {"ansible.builtin.copy": {"dest": str(capture), "mode": "0600",
                                               "content": "{{ usecase_present_resume_evidence | to_json }}"},
                     "no_log": True},
                ],
            }]
            path = root / "play.yml"
            path.write_text(yaml.safe_dump(play, sort_keys=False))
            environment = dict(os.environ, ANSIBLE_NOCOLOR="1",
                ANSIBLE_LOCAL_TEMP=str(root / "local"), ANSIBLE_REMOTE_TEMP=str(root / "remote"),
                ANSIBLE_COLLECTIONS_PATH=str(root / "collections"),
                ANSIBLE_COLLECTIONS_PATHS=str(root / "collections"),
                FIXTURE_RESUME_CALLS=str(calls), FIXTURE_RESUME_SCENARIO=scenario)
            result = subprocess.run([runner, "-i", "localhost,", str(path)], env=environment,
                                    capture_output=True, text=True, timeout=90)
            output = result.stdout + result.stderr
            for value in (TOKEN, OPERATION, PROTECTED):
                self.assertNotIn(value, output)
            evidence = json.loads(capture.read_text()) if capture.exists() else None
            recorded = [json.loads(line) for line in calls.read_text().splitlines()] if calls.exists() else []
            return result.returncode, evidence, recorded, output

    def test_native_reads_use_fixed_pages_tls_and_project_only_required_metadata(self):
        code, evidence, calls, output = self.run_collector()
        self.assertEqual(code, 0, output[-5000:])
        self.assertNotIn(PROTECTED, json.dumps(evidence))
        self.assertEqual(evidence["source_job"]["artifacts"], {"usecase_operation_token": OPERATION})
        self.assertEqual(len(evidence["job_events"]), 3)
        self.assertEqual(evidence["job_events"][1]["event_data"]["task_uuid"], "fixture-task-uuid")
        self.assertEqual(evidence["inventory_children"][0]["source_ids"], [53])
        self.assertEqual(evidence["project_updates"][0]["id"], 601)
        self.assertEqual(evidence["inventory_updates"][0]["id"], 602)
        self.assertEqual({row["key"] for row in evidence["active_jobs"]},
                         {"project", "source", "template", "workflow"})
        pages = [row["params"]["page"] for row in calls
                 if row["path"].endswith('/job_events/') and 'page' in row["params"]]
        self.assertEqual(pages, [1, 2])
        self.assertTrue(all('://' not in row["path"] for row in calls))
        self.assertLess(len(calls), 25)

    def test_source_job_route_injection_is_rejected_before_lookup(self):
        code, evidence, calls, _ = self.run_collector(source_id="../other")
        self.assertNotEqual(code, 0)
        self.assertIsNone(evidence)
        self.assertEqual(calls, [])

    def test_unsupported_resource_cannot_select_an_arbitrary_endpoint(self):
        code, evidence, calls, _ = self.run_collector(variable="../../users")
        self.assertNotEqual(code, 0)
        self.assertIsNone(evidence)
        self.assertEqual(calls, [])

    def test_missing_native_application_marker_holds_before_broad_reads(self):
        code, evidence, calls, _ = self.run_collector(scenario="missing_marker")
        self.assertNotEqual(code, 0)
        self.assertIsNone(evidence)
        self.assertEqual(len(calls), 2)

    def test_oversized_native_event_result_holds_before_another_page(self):
        code, evidence, calls, _ = self.run_collector(scenario="oversized_events")
        self.assertNotEqual(code, 0)
        self.assertIsNone(evidence)
        pages = [row["params"]["page"] for row in calls if 'page' in row["params"]]
        self.assertEqual(pages, [1])

    def test_duplicate_event_ids_cannot_establish_complete_metadata(self):
        code, evidence, _, _ = self.run_collector(scenario="duplicate_events")
        self.assertNotEqual(code, 0)
        self.assertIsNone(evidence)

    def test_native_active_work_is_retained_for_independent_validation(self):
        code, evidence, _, output = self.run_collector(scenario="active_job")
        self.assertEqual(code, 0, output[-5000:])
        active = next(row for row in evidence["active_jobs"] if row["key"] == "template")
        self.assertEqual(active["count"], 1)
        self.assertEqual(active["results"], [{"id": 701, "job_template": 54, "status": "running"}])


if __name__ == "__main__":
    unittest.main()
