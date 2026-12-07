from pathlib import Path
import re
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
        explicit = render(model, requirement='FR-1', flow=False)
        self.assertIn('DocumentService', explicit)
        self.assertNotIn('extraction_jobs', explicit)
        self.assertNotIn('Item blobs', explicit)
        module = render(model, module='M-3')
        self.assertIn('ExternalSyncService', module)
        self.assertNotIn('DocumentService', module)
        self.assertNotIn('extraction_jobs', module)
        with self.assertRaises(ValueError):
            render(model, requirement='missing')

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

    def test_requirement_and_module_slices_keep_direct_context_without_expanding_it(self):
        model = load_model(self.root)
        for requirement, labels in (
                ('FR-3', ['Conversion HTTP endpoint', 'Item extraction prompt', 'LLM provider', 'Item blobs']),
                ('FR-4', ['Item extraction prompt', 'LLM provider']),
                ('FR-5', ['External API', 'documents'])):
            with self.subTest(requirement=requirement):
                result = render(model, requirement=requirement)
                explicit = render(model, requirement=requirement, flow=False)
                for label in labels:
                    self.assertIn('"' + label + '"', result)
                    self.assertNotIn('"' + label + '"', explicit)
        module = render(model, module='M-3')
        self.assertIn('External API', module)
        self.assertIn('http_call', module)
        self.assertNotIn('DocumentService', module)

    def test_label_encoding_and_id_sanitizing_prevent_mermaid_injection(self):
        mutate(self.root, 'components/web.yaml', lambda d: d['nodes'][0].update(name='" ]\nend\nclick x "javascript:alert(1)" <script>'))
        result = render(load_model(self.root))
        self.assertNotIn('<script>', result)
        self.assertNotIn('\nclick ', result)
        self.assertIn('#34;', result)
        mutate(self.root, 'requirements.yaml', lambda d: d['requirements'][0].update(title="Upload: 'items' \"safe\" #\x01 done"))
        self.assertEqual(render(load_model(self.root), requirement='FR-1').split('---')[1],
                         '\ntitle: FR-1 · Upload items safe done (document)\n')
