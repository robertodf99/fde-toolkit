from pathlib import Path
import subprocess
import re
import sys
import tempfile
import unittest

from helpers import copy_fixture, mutate
from prd_twin.model import load_model
from prd_twin.mermaid import render


class MermaidTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = copy_fixture(Path(temp.name) / 'repo')

    def test_deterministic_grouped_graph_has_labelled_edges_and_core_styles(self):
        model = load_model(self.root)
        result = render(model)
        self.assertEqual(result, render(load_model(self.root)))
        self.assertTrue(result.startswith('flowchart LR\n'))
        self.assertEqual(result.count('  subgraph '), 4)
        self.assertIn('-->|"enqueues"|', result)
        self.assertIn('classDef Queue', result)
        self.assertNotIn('web.router[', result)

    def test_requirement_and_module_filters_exclude_unrelated_nodes_and_edges(self):
        model = load_model(self.root)
        requirement = render(model, requirement='FR-1')
        self.assertIn('Documents router', requirement)
        self.assertIn('extraction_jobs', requirement)
        self.assertNotIn('External API', requirement)
        self.assertNotIn('LLM provider', requirement)
        self.assertIn('enqueues', requirement)
        module = render(model, module='M-3')
        self.assertIn('ExternalSyncService', module)
        self.assertNotIn('DocumentService', module)
        self.assertNotIn('extraction_jobs', module)
        with self.assertRaises(ValueError):
            render(model, requirement='missing')

    def test_containment_replaces_runs_in_edges_but_other_runs_in_remain(self):
        self.assertNotIn('-->|"runs_in"|', render(load_model(self.root)))
        def change(data):
            data['relations'].append({'from': 'web.router', 'to': 'worker.worker', 'kind': 'runs_in'})
            data['relations'].append({'from': 'web.handler', 'to': 'data.jobs', 'kind': 'runs_in'})
        mutate(self.root, 'components/web.yaml', change)
        graph = render(load_model(self.root))
        self.assertEqual(graph.count('-->|"runs_in"|'), 2)
        self.assertIn('-->|"transitions"|', graph)

    def test_node_ids_stay_stable_when_earlier_or_colliding_ids_are_added(self):
        def declarations(graph):
            return {line.strip().split('"')[1]: re.match(r'\s+([A-Za-z0-9_]+)', line).group(1)
                    for line in graph.splitlines() if ':::' in line}
        before = declarations(render(load_model(self.root)))
        def change(data):
            for id, name in [('0.earlier', 'Earlier service'),
                             ('api.documents_router', 'Underscore router'),
                             ('api_documents.router', 'Other router'),
                             ('api_2edocuments_2drouter', 'Escape-like router')]:
                data['nodes'].append({'id': id, 'kind': 'service', 'name': name, 'description': ''})
        mutate(self.root, 'components/web.yaml', change)
        graph = render(load_model(self.root))
        after = declarations(graph)
        for name, id in before.items():
            self.assertEqual(after[name], id, name)
        self.assertEqual(len(set(after.values())), 20)
        self.assertEqual(graph, render(load_model(self.root)))

    def test_label_encoding_and_id_sanitizing_prevent_mermaid_injection(self):
        mutate(self.root, 'components/web.yaml', lambda d: d['nodes'][0].update(name='" ]\nend\nclick x "javascript:alert(1)" <script>'))
        result = render(load_model(self.root))
        self.assertNotIn('<script>', result)
        self.assertNotIn('\nclick ', result)
        self.assertIn('#34;', result)

    def test_export_cli_stdout_file_and_usage(self):
        command = [sys.executable, '-m', 'prd_twin.cli', 'export', '--root', str(self.root)]
        output = subprocess.run(command + ['--mermaid', '--requirement', 'FR-1'], capture_output=True, text=True)
        self.assertEqual(output.returncode, 0, output.stderr)
        self.assertTrue(output.stdout.startswith('---\ntitle: '))
        self.assertIn('(document)\n---\nflowchart LR', output.stdout)
        path = self.root / 'diagram.mmd'
        written = subprocess.run(command + ['--mermaid', '--requirement', 'FR-1', '--out', str(path)], capture_output=True, text=True)
        self.assertEqual(written.returncode, 0, written.stderr)
        self.assertEqual(path.read_text(), output.stdout)
        self.assertEqual(subprocess.run(command, capture_output=True).returncode, 2)
        self.assertEqual(subprocess.run(command + ['--mermaid', '--requirement', 'missing'], capture_output=True).returncode, 2)
        self.assertEqual(subprocess.run(command + ['--mermaid', '--requirement', 'FR-1', '--module', 'M-1'], capture_output=True).returncode, 2)

    def test_overview_export_lifts_and_aggregates_edges_and_supports_filters(self):
        model = load_model(self.root)
        graph = render(model, overview=True)
        self.assertNotIn('DocumentService', graph)
        self.assertNotIn('Item extraction prompt', graph)
        self.assertEqual(graph.count(' -->|'), 10)
        self.assertIn('n_worker_2eworker -->|"http_call #40;1#41;"| n_worker_2econverter', graph)
        filtered = render(model, requirement='FR-1', overview=True)
        self.assertEqual(filtered.count(' -->|'), 3)
        self.assertEqual(render(model, requirement='FR-1', overview=True, flow=False).count(' -->|'), 2)
        result = subprocess.run([sys.executable, '-m', 'prd_twin.cli', 'export', '--root', str(self.root), '--mermaid', '--overview', '--requirement', 'FR-1'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, filtered)

    def test_requirement_and_module_follow_queue_hops_unless_no_flow_is_requested(self):
        def change(data):
            data['nodes'].append({'id': 'extraction.followup', 'kind': 'table_queue', 'name': 'Follow-up queue', 'description': ''})
            data['relations'].extend([
                {'from': 'worker.worker', 'to': 'extraction.followup', 'kind': 'enqueues'},
                {'from': 'sync.service', 'to': 'extraction.followup', 'kind': 'consumes'},
                {'from': 'sync.service', 'to': 'data.jobs', 'kind': 'enqueues'}])
        mutate(self.root, 'components/worker.yaml', change)
        model = load_model(self.root)
        for flag, id, kwargs in [('--requirement', 'FR-1', {'requirement': 'FR-1'}), ('--module', 'M-1', {'module': 'M-1'})]:
            graph = render(model, **kwargs)
            self.assertIn('Extraction worker', graph)
            self.assertIn('ExternalSyncService', graph)
            self.assertNotIn('External API', graph)  # Calls do not expand the slice.
            without = render(model, flow=False, **kwargs)
            self.assertNotIn('Extraction worker', without)
            self.assertNotIn('ExternalSyncService', without)
            command = [sys.executable, '-m', 'prd_twin.cli', 'export', '--root', str(self.root), '--mermaid', flag, id]
            for args, expected in [([], graph), (['--no-flow'], without)]:
                result = subprocess.run(command + args, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, expected)
