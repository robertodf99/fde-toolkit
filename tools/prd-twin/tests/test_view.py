from html.parser import HTMLParser
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from helpers import copy_fixture, mutate
from prd_twin.check import check
from prd_twin.index import build
from prd_twin.mermaid import render as mermaid
from prd_twin.model import load_model
from prd_twin.view import graph_payload, render


class PayloadParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_payload = False
        self.payload = ''
        self.scripts = []
        self.images = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'img':
            self.images.append(attrs)
        if tag == 'script':
            self.scripts.append(attrs)
            self.in_payload = attrs.get('id') == 'twin-data'

    def handle_endtag(self, tag):
        if tag == 'script':
            self.in_payload = False

    def handle_data(self, data):
        if self.in_payload:
            self.payload += data


class ViewTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = copy_fixture(Path(temp.name) / 'repo')

    def add_areas(self):
        def change(data):
            data['areas'] = [{'id': 'intake', 'name': 'Item intake'}, {'id': 'billing', 'name': 'Billing'}]
            data['documents'][0]['area'] = 'intake'
        mutate(self.root, 'requirements.yaml', change)

    def test_no_areas_preserves_unassigned_payload_and_strict_validation(self):
        model = load_model(self.root)
        self.assertEqual(check(model), [])
        data = graph_payload(model)
        self.assertEqual(data['areas'], [])
        self.assertFalse(any('area' in node for node in data['nodes']))

    def test_document_membership_propagates_through_modules_and_requirements_to_realizations(self):
        self.add_areas()
        data = graph_payload(load_model(self.root))
        nodes = {n['id']: n for n in data['nodes']}
        for id in ('PRD-1', 'M-1', 'M-2', 'M-3', 'FR-1', 'FR-5', 'web.router', 'sync.service'):
            self.assertEqual(nodes[id]['area'], 'intake', id)
        self.assertNotIn('area', nodes['web.api'])
        self.assertEqual([(a['id'], a['name']) for a in data['areas']], [('intake', 'Item intake'), ('billing', 'Billing')])
        self.assertNotEqual(data['areas'][0]['colour'], data['areas'][1]['colour'])

    def test_requirement_override_leaves_shared_nodes_outside_every_area(self):
        self.add_areas()
        mutate(self.root, 'requirements.yaml', lambda d: d['requirements'][1].update(area='billing'))
        nodes = {n['id']: n for n in graph_payload(load_model(self.root))['nodes']}
        self.assertEqual(nodes['M-1']['area'], 'intake')
        self.assertEqual(nodes['FR-2']['area'], 'billing')
        self.assertEqual(nodes['data.store']['area'], 'billing')
        self.assertNotIn('area', nodes['data.jobs'])

    def test_inferred_capability_and_unassigned_realizations(self):
        self.add_areas()
        def change(data):
            data['documents'][0].pop('area')
            data['requirements'].append(dict(id='cap.billing', title='Billing', description='',
                                             source='inferred', paths=['apps/api'], area='billing',
                                             realized_by=['web.handler']))
        mutate(self.root, 'requirements.yaml', change)
        model = load_model(self.root)
        self.assertEqual(check(model), [])
        nodes = {n['id']: n for n in graph_payload(model)['nodes']}
        self.assertEqual(nodes['cap.billing']['area'], 'billing')
        self.assertEqual(nodes['web.handler']['area'], 'billing')
        for id in ('PRD-1', 'M-1', 'FR-1', 'web.router'):
            self.assertNotIn('area', nodes[id])

    def test_all_requirement_scopes_count_toward_membership_and_shared_nodes(self):
        self.add_areas()
        for scope in ('architecture', 'ui', 'superseded', 'gap'):
            with self.subTest(scope=scope):
                mutate(self.root, 'requirements.yaml', lambda d: d['requirements'][1].update(area='billing', scope=scope))
                nodes = {n['id']: n for n in graph_payload(load_model(self.root))['nodes']}
                self.assertEqual(nodes['data.store']['area'], 'billing')
                self.assertNotIn('area', nodes['data.jobs'])

    def test_areas_do_not_change_sqlite_bytes_or_mermaid(self):
        model = load_model(self.root)
        before_db = build(model).read_bytes()
        before_mermaid = mermaid(model)
        self.add_areas()
        model = load_model(self.root)
        self.assertEqual(build(model).read_bytes(), before_db)
        self.assertEqual(mermaid(model), before_mermaid)

    def test_hostile_text_round_trips_as_data_without_creating_script_elements(self):
        text = '</script><script>window.injected=true</script><img src=x onerror=alert(1)>'
        mutate(self.root, 'components/web.yaml', lambda d: d['nodes'][0].update(description=text, name=text))
        mutate(self.root, 'profile.yaml', lambda d: d.update(name=text))
        mutate(self.root, 'requirements.yaml', lambda d: d.update(areas=[{'id': 'intake', 'name': text}]))
        html = render(load_model(self.root))
        parser = PayloadParser()
        parser.feed(html)
        data = json.loads(parser.payload)
        self.assertEqual(data['profile'], text)
        self.assertEqual(data['areas'][0]['name'], text)
        self.assertEqual(next(n['description'] for n in data['nodes'] if n['id'] == 'web.api'), text)
        self.assertNotIn('</', parser.payload)
        self.assertNotIn('<img src=x', html)
        self.assertFalse(parser.images)
        self.assertEqual(len(parser.scripts), 3)

    def test_graph_includes_prd_nodes_and_derived_links_offline(self):
        parser = PayloadParser()
        parser.feed(render(load_model(self.root)))
        data = json.loads(parser.payload)
        nodes = {node['id']: node for node in data['nodes']}
        self.assertEqual(nodes['PRD-1']['core'], 'Document')
        self.assertEqual(nodes['PRD-1']['paths'], ['docs/prd.md'])
        self.assertEqual(nodes['M-1']['core'], 'Module')
        self.assertEqual(nodes['FR-1']['core'], 'Requirement')
        self.assertEqual(nodes['web.api']['domain'], 'web')
        edges = {(e['source'], e['target'], e['core']) for e in data['edges']}
        self.assertIn(('FR-1', 'web.router', 'realized_by'), edges)
        self.assertIn(('FR-1', 'M-1', 'part_of'), edges)
        self.assertIn(('M-1', 'PRD-1', 'part_of'), edges)
        self.assertIn(('web.router', 'web.api', 'runs_in'), edges)
        self.assertFalse(any('src' in script for script in parser.scripts))

    def test_prd_membership_is_distinct_from_an_architecture_domain_named_prd(self):
        mutate(self.root, 'components/web.yaml', lambda d: d.update(domain='PRD'))
        parser = PayloadParser()
        parser.feed(render(load_model(self.root)))
        nodes = {node['id']: node for node in json.loads(parser.payload)['nodes']}
        self.assertEqual(nodes['web.api']['domain'], 'PRD')
        self.assertIsNone(nodes['PRD-1']['domain'])
        self.assertIsNone(nodes['M-1']['domain'])
        self.assertIsNone(nodes['FR-1']['domain'])

    def test_details_card_shows_readable_relationships_without_ids_or_paths(self):
        template = (Path(__file__).parents[1] / 'src/prd_twin/templates/view.html').read_text()
        card = template.split('function select(node) {', 1)[1].split('\nfunction point(', 1)[0]
        for kept in ('node.core', 'element(\'h2\', node.name)', 'node.kind + \' · \'',
                     "'PRD'", "'Area: '", 'node.description', 'node.source', 'node.scope'):
            self.assertIn(kept, card)
        for removed in ('node.id', 'node.paths', 'Linked requirements', 'Realizing nodes',
                        "element('h3', 'Document')", 'doc.uri', 'doc.revision',
                        "element('button'", "element('a'", "addEventListener('click'"):
            self.assertNotIn(removed, card)
        self.assertIn('for (const edge of allEdges)', card)
        self.assertIn("relationshipLabels[edge.kind]?.[0]", card)
        self.assertIn("relationshipLabels[edge.kind]?.[1]", card)
        self.assertIn("calls: ['Calls', 'Called by']", card)
        self.assertIn("enqueues: ['Enqueues', 'Enqueued by']", card)
        self.assertIn("consumes: ['Consumes', 'Consumed by']", card)
        self.assertIn("reads: ['Reads', 'Read by']", card)
        self.assertIn("writes: ['Writes', 'Written by']", card)
        self.assertIn("runs_in: ['Runs in', 'Hosts']", card)
        self.assertIn("triggers: ['Triggers', 'Triggered by']", card)
        self.assertIn("transitions: ['Transitions to', 'Transitions from']", card)
        self.assertIn("realized_by: ['Realized by', 'Realizes']", card)
        self.assertIn("part_of: ['Part of', 'Contains']", card)
        self.assertIn("values.slice(0, 5)", card)
        self.assertIn("'and ' + (values.length - 5) + ' more'", card)

    def test_view_cli_writes_default_ignored_html(self):
        command = [sys.executable, '-m', 'prd_twin.cli', 'view', '--root', str(self.root)]
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        path = self.root / '.prd-twin/build/twin.html'
        self.assertEqual(result.stdout.strip(), str(path))
        self.assertTrue(path.is_file())
        self.assertEqual((path.parent / '.gitignore').read_text().strip(), '*')
