from html.parser import HTMLParser
import json
from pathlib import Path
import shutil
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
    def __init__(self, payload_id='twin-data'):
        super().__init__()
        self.payload_id = payload_id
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
            self.in_payload = attrs.get('id') == self.payload_id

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

    def test_document_and_module_descriptions_reach_embedded_payload(self):
        model = load_model(self.root)
        model.documents[0].description = 'Covers item intake. Introduces ingestion and extraction.'
        model.modules[0].description = 'Accepts uploads. The intake handler queues extraction jobs.'
        parser = PayloadParser()
        parser.feed(render(model))
        nodes = {node['id']: node for node in json.loads(parser.payload)['nodes']}
        self.assertEqual(nodes['PRD-1']['description'],
                         'Covers item intake. Introduces ingestion and extraction.')
        self.assertEqual(nodes['M-1']['description'],
                         'Accepts uploads. The intake handler queues extraction jobs.')

    def test_missing_document_and_module_descriptions_render_as_empty(self):
        def change(data):
            for item in data['documents'] + data['modules']:
                item.pop('description', None)
        mutate(self.root, 'requirements.yaml', change)
        nodes = {node['id']: node for node in graph_payload(load_model(self.root))['nodes']}
        for id in ('PRD-1', 'M-1', 'M-2', 'M-3'):
            self.assertEqual(nodes[id]['description'], '')

    def test_no_areas_preserves_unassigned_payload_and_strict_validation(self):
        model = load_model(self.root)
        self.assertEqual(check(model), [])
        data = graph_payload(model)
        self.assertEqual(data['areas'], [])
        self.assertFalse(any('area' in node for node in data['nodes']))
        self.assertFalse(any(node.get('area_counts') for node in data['nodes']))

    def test_area_counts_include_each_requirement_in_its_inherited_area(self):
        self.add_areas()
        nodes = {n['id']: n for n in graph_payload(load_model(self.root))['nodes']}
        self.assertEqual(nodes['data.jobs'].get('area_counts'), {'intake': 2})
        self.assertEqual(nodes['worker.processing'].get('area_counts'), {'intake': 2})
        self.assertEqual(nodes['web.router'].get('area_counts'), {'intake': 1})
        self.assertNotIn('area_counts', nodes['FR-1'])

    def test_area_counts_keep_shared_node_counts_without_assigning_a_cloud(self):
        self.add_areas()
        def change(data):
            data['requirements'][1]['area'] = 'billing'
            data['requirements'][2]['realized_by'].append('data.jobs')
        mutate(self.root, 'requirements.yaml', change)
        nodes = {n['id']: n for n in graph_payload(load_model(self.root))['nodes']}
        self.assertEqual(nodes['data.jobs'].get('area_counts'), {'intake': 2, 'billing': 1})
        self.assertNotIn('area', nodes['data.jobs'])
        self.assertEqual(nodes['data.store'].get('area_counts'), {'billing': 1})

    def test_area_counts_are_empty_for_nodes_without_area_requirements(self):
        self.add_areas()
        mutate(self.root, 'requirements.yaml', lambda d: d['documents'][0].pop('area'))
        nodes = {n['id']: n for n in graph_payload(load_model(self.root))['nodes']}
        self.assertEqual(nodes['web.api'].get('area_counts'), {})
        self.assertEqual(nodes['web.router'].get('area_counts'), {})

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
        self.assertEqual(nodes['web.handler'].get('area_counts'), {'billing': 1})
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
                self.assertEqual(nodes['data.jobs']['area_counts'], {'intake': 1, 'billing': 1})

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
        html = render(load_model(self.root))
        parser = PayloadParser()
        parser.feed(html)
        self.assertNotIn('id="groups"', html)
        data = json.loads(parser.payload)
        nodes = {node['id']: node for node in data['nodes']}
        self.assertEqual(nodes['PRD-1']['core'], 'Document')
        self.assertEqual(nodes['PRD-1']['name'], 'Item extraction PRD')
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

    def card_snapshot(self, node_id):
        chrome = (shutil.which('google-chrome') or shutil.which('chromium')
                  or shutil.which('chromium-browser'))
        mac_chrome = Path('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')
        if not chrome and mac_chrome.is_file():
            chrome = str(mac_chrome)
        if not chrome:
            self.skipTest('Headless Chrome/Chromium is not installed')
        script = r"""
select(byId.get(__NODE_ID__));
const panel = $('detail-content');
const snapshot = {
  text: panel.textContent,
  brand: panel.querySelector('.brand')?.textContent,
  name: panel.querySelector('h2')?.textContent,
  domain: panel.querySelector('dd')?.textContent ?? null,
  headings: [...panel.querySelectorAll('.section-heading')].map(e => e.firstChild.textContent),
  membership: panel.querySelector('.area-count')?.textContent ?? null,
  pill: panel.querySelector('.pill')?.textContent ?? null,
  rows: [...panel.querySelectorAll('.areas li')].map(row => ({
    name: row.querySelector('.area-name').textContent,
    state: row.className,
    count: row.querySelector('.n')?.textContent ?? null,
    width: row.querySelector('.bar i')?.style.width ?? null,
  })),
  description: panel.querySelector('p')?.textContent ?? null,
  footnote: panel.querySelector('.foot')?.textContent ?? null,
  injected: !!panel.querySelector('img,script'),
};
const report = document.createElement('script');
report.id = 'card-result'; report.type = 'application/json';
report.textContent = JSON.stringify(snapshot).replace(/</g, '\\u003c');
document.body.append(report);
""".replace('__NODE_ID__', json.dumps(node_id))
        path = self.root / 'card.html'
        path.write_text(render(load_model(self.root)).replace(
            '</body>', '<script>' + script + '</script></body>'))
        result = subprocess.run([chrome, '--headless', '--disable-gpu', '--no-first-run',
                                 '--disable-background-networking',
                                 '--user-data-dir=' + str(self.root / 'chrome-profile'),
                                 '--dump-dom', path.as_uri()],
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        parser = PayloadParser('card-result')
        parser.feed(result.stdout)
        self.assertTrue(parser.payload, 'Browser did not return a card snapshot')
        return json.loads(parser.payload)

    def test_details_card_contains_identity_domain_areas_and_description(self):
        self.add_areas()
        card = self.card_snapshot('data.jobs')
        self.assertEqual(card['brand'], 'Queue')
        self.assertEqual(card['name'], 'extraction_jobs')
        self.assertEqual(card['domain'], 'data')
        self.assertEqual(card['description'], 'Database table used as a durable job queue.')
        for omitted in ('table_queue', 'data.jobs', 'Architecture'):
            self.assertNotIn(omitted, card['text'])
        self.assertEqual(card['headings'], ['AREAS', 'DESCRIPTION'])
        self.assertEqual(card['membership'], '1 of 2')
        self.assertEqual(card['pill'], 'Exclusive')
        self.assertEqual(card['rows'], [
            dict(name='Item intake', state='on', count='2', width='100%'),
            dict(name='Billing', state='off', count=None, width=None)])
        self.assertEqual(card['footnote'], 'Bars: requirements in each area realized by this node')

    def test_shared_and_unassigned_cards_list_all_areas_and_relative_counts(self):
        self.add_areas()
        def change(data):
            data['requirements'][1]['area'] = 'billing'
            data['requirements'][2]['realized_by'].append('data.jobs')
        mutate(self.root, 'requirements.yaml', change)
        card = self.card_snapshot('data.jobs')
        self.assertEqual(card['pill'], 'Shared · 2 areas')
        self.assertEqual(card['membership'], '2 of 2')
        self.assertEqual(card['rows'], [
            dict(name='Item intake', state='on', count='2', width='100%'),
            dict(name='Billing', state='on', count='1', width='50%')])
        card = self.card_snapshot('web.api')
        self.assertEqual(card['pill'], 'Unassigned')
        self.assertEqual(card['membership'], '0 of 2')
        self.assertTrue(all(row['state'] == 'off' and row['count'] is None for row in card['rows']))
        self.assertEqual(card['footnote'], 'No requirement links it to an area, so it floats between clouds.')

    def test_prd_cards_and_views_without_areas_omit_area_sections(self):
        card = self.card_snapshot('web.api')
        self.assertEqual(card['domain'], 'web')
        self.assertIsNone(card['membership'])
        self.assertEqual(card['rows'], [])
        self.add_areas()
        card = self.card_snapshot('PRD-1')
        self.assertIsNone(card['domain'])
        self.assertIsNone(card['membership'])
        self.assertEqual(card['headings'], ['DESCRIPTION'])
        self.assertTrue(card['description'])

    def test_hostile_card_text_is_literal_and_empty_descriptions_have_no_section(self):
        self.add_areas()
        text = '</script><img src=x onerror=alert(1)>'
        mutate(self.root, 'requirements.yaml', lambda d: d['areas'][0].update(name=text))
        mutate(self.root, 'components/web.yaml', lambda d: d['nodes'][0].update(name=text, description=text))
        card = self.card_snapshot('web.api')
        self.assertEqual(card['name'], text)
        self.assertEqual(card['description'], text)
        self.assertEqual(card['rows'][0]['name'], text)
        self.assertFalse(card['injected'])
        mutate(self.root, 'components/web.yaml', lambda d: d['nodes'][0].update(description=''))
        self.assertEqual(self.card_snapshot('web.api')['headings'], ['AREAS'])

    def test_payload_omits_unused_card_evidence_and_relationship_metadata(self):
        self.add_areas()
        data = graph_payload(load_model(self.root))
        for node in data['nodes']:
            with self.subTest(node=node['id']):
                for removed in ('paths', 'uri', 'revision', 'document', 'requirements',
                                'realizing', 'source', 'scope'):
                    self.assertNotIn(removed, node)

    def test_view_cli_writes_default_ignored_html(self):
        command = [sys.executable, '-m', 'prd_twin.cli', 'view', '--root', str(self.root)]
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        path = self.root / '.prd-twin/build/twin.html'
        self.assertEqual(result.stdout.strip(), str(path))
        self.assertTrue(path.is_file())
        self.assertEqual((path.parent / '.gitignore').read_text().strip(), '*')
