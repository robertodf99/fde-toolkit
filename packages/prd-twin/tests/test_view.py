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
        self.assertEqual(nodes['web.handler'].get('area_counts'), {'intake': 2})
        self.assertEqual(nodes['worker.processing'].get('area_counts'), {'intake': 3})
        self.assertEqual(nodes['web.router'].get('area_counts'), {'intake': 1})
        for id in ('data.jobs', 'data.store', 'data.blobs', 'worker.prompt', 'worker.model', 'sync.job'):
            self.assertEqual(nodes[id].get('area_counts'), {})
            self.assertNotIn('area', nodes[id])
        self.assertNotIn('area_counts', nodes['FR-1'])

    def test_area_counts_keep_shared_node_counts_without_assigning_a_cloud(self):
        self.add_areas()
        def change(data):
            data['requirements'][1]['area'] = 'billing'
            data['requirements'][2]['realized_by'].append('web.handler')
        mutate(self.root, 'requirements.yaml', change)
        nodes = {n['id']: n for n in graph_payload(load_model(self.root))['nodes']}
        self.assertEqual(nodes['web.handler'].get('area_counts'), {'intake': 2, 'billing': 1})
        self.assertNotIn('area', nodes['web.handler'])
        self.assertEqual(nodes['worker.processing'].get('area_counts'), {'intake': 2, 'billing': 1})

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
        self.assertNotIn('area', nodes['worker.processing'])
        self.assertNotIn('area', nodes['web.handler'])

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
                self.assertNotIn('area', nodes['worker.processing'])
                self.assertNotIn('area', nodes['web.handler'])
                self.assertEqual(nodes['web.handler']['area_counts'], {'intake': 1, 'billing': 1})

    def test_areas_do_not_change_sqlite_bytes(self):
        model = load_model(self.root)
        before_db = build(model).read_bytes()
        self.add_areas()
        model = load_model(self.root)
        self.assertEqual(build(model).read_bytes(), before_db)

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

    def card_snapshot(self, node_id, action='', width=1280):
        chrome = (shutil.which('google-chrome') or shutil.which('chromium')
                  or shutil.which('chromium-browser'))
        mac_chrome = Path('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')
        if not chrome and mac_chrome.is_file():
            chrome = str(mac_chrome)
        if not chrome:
            self.skipTest('Headless Chrome/Chromium is not installed')
        script = r"""
let snapshot;
try {
select(byId.get(__NODE_ID__));
let extra = {};
__ACTION__
const panel = $('details');
const tabs = [...panel.querySelectorAll('[role=tab]')];
const active = panel.querySelector('[role=tabpanel]:not([hidden])');
snapshot = {
  text: panel.textContent,
  breadcrumb: panel.querySelector('.breadcrumb') !== null,
  name: panel.querySelector('h2')?.textContent,
  id: panel.dataset.nodeId,
  idLine: panel.querySelector('.node-id') !== null,
  fields: Object.fromEntries([...panel.querySelectorAll('tr')].map(row =>
    [row.querySelector('th').textContent, row.querySelector('td').textContent])),
  rows: [...panel.querySelectorAll('.area-row')].map(row => ({
    name: row.querySelector('.area-name').textContent,
    count: row.querySelector('.area-count').textContent,
    width: row.querySelector('.area-bar').style.width,
  })),
  description: panel.querySelector('p.description')?.textContent ?? null,
  tabs: tabs.map(tab => ({text: tab.textContent, selected: tab.getAttribute('aria-selected'),
    disabled: tab.disabled, linked: !!panel.querySelector('#' + tab.getAttribute('aria-controls'))})),
  active: active?.id,
  relations: [...(active?.querySelectorAll('.relation') || [])].map(row => ({
    id: row.dataset.nodeId, text: row.textContent, label: row.getAttribute('aria-label'),
    title: row.title, disambiguator: row.querySelector('.relation-id')?.textContent ?? null,
  })),
  injected: !!panel.querySelector('img,script'),
  extra,
};
} catch (error) { snapshot = {error: error.message}; }
const report = document.createElement('script');
report.id = 'card-result'; report.type = 'application/json';
report.textContent = JSON.stringify(snapshot).replace(/</g, '\\u003c');
document.body.append(report);
""".replace('__NODE_ID__', json.dumps(node_id)).replace('__ACTION__', action)
        path = self.root / 'card.html'
        path.write_text(render(load_model(self.root)).replace(
            '</body>', '<script>' + script + '</script></body>'))
        result = subprocess.run([chrome, '--headless', '--disable-gpu', '--no-first-run',
                                 '--disable-background-networking', '--window-size=' + str(width) + ',900',
                                 '--user-data-dir=' + str(self.root / 'chrome-profile'),
                                 '--dump-dom', path.as_uri()],
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        parser = PayloadParser('card-result')
        parser.feed(result.stdout)
        self.assertTrue(parser.payload, 'Browser did not return a card snapshot')
        snapshot = json.loads(parser.payload)
        self.assertNotIn('error', snapshot, snapshot)
        return snapshot

    def test_inspector_identity_and_only_member_areas(self):
        self.add_areas()
        card = self.card_snapshot('data.jobs')
        self.assertFalse(card['breadcrumb'])
        self.assertEqual(card['name'], 'extraction_jobs')
        self.assertEqual(card['id'], 'data.jobs')
        self.assertFalse(card['idLine'])
        self.assertEqual(card['fields']['Kind'], 'Queue')
        self.assertEqual(card['fields']['Domain'], 'data')
        self.assertEqual(card['description'], 'Database table used as a durable job queue.')
        self.assertEqual(card['rows'], [])
        card = self.card_snapshot('web.handler')
        self.assertEqual(card['rows'], [dict(name='Item intake', count='2', width='100%')])

    def test_technology_is_shown_next_to_kind_and_searchable(self):
        mutate(self.root, 'components/data.yaml',
               lambda d: d['nodes'][1].update(technology='PostgreSQL'))
        card = self.card_snapshot('data.store', """
extra.fieldOrder = [...$('details').querySelectorAll('th')].map(e => e.textContent);
extra.results = {};
for (const query of ['pOsTgReSqL', 'extraction_jobs', 'data.jobs', 'no-such-technology', '']) {
  $('search').value = query; $('search').dispatchEvent(new Event('input'));
  extra.results[query] = nodes.map(n => n.id);
}
select(byId.get('data.store'));
""")
        self.assertEqual(card['fields']['Technology'], 'PostgreSQL')
        self.assertEqual(card['extra']['fieldOrder'][:3], ['Kind', 'Technology', 'Domain'])
        self.assertEqual(card['extra']['results']['pOsTgReSqL'], ['data.store'])
        self.assertEqual(card['extra']['results']['extraction_jobs'], ['data.jobs'])
        self.assertEqual(card['extra']['results']['data.jobs'], ['data.jobs'])
        self.assertEqual(card['extra']['results']['no-such-technology'], [])
        self.assertEqual(len(card['extra']['results']['']), 25)
        self.assertNotIn('Technology', self.card_snapshot('data.jobs')['fields'])

    def test_technology_renders_hostile_text_literally(self):
        text = '</script><img src=x onerror=alert(1)>'
        mutate(self.root, 'components/data.yaml',
               lambda d: d['nodes'][1].update(technology=text))
        card = self.card_snapshot('data.store')
        self.assertEqual(card['fields']['Technology'], text)
        self.assertFalse(card['injected'])

    def test_shared_and_unassigned_area_rows(self):
        self.add_areas()
        def change(data):
            data['requirements'][1]['area'] = 'billing'
            data['requirements'][2]['realized_by'].append('web.handler')
        mutate(self.root, 'requirements.yaml', change)
        card = self.card_snapshot('web.handler')
        self.assertEqual(card['rows'], [
            dict(name='Item intake', count='2', width='100%'),
            dict(name='Billing', count='1', width='50%')])
        card = self.card_snapshot('web.api')
        self.assertEqual(card['rows'], [])
        self.assertIn('not linked to any area', card['fields']['Areas'])
        self.assertIn('floats between clouds', card['fields']['Areas'])

    def test_all_node_kinds_and_no_declared_areas(self):
        card = self.card_snapshot('web.api')
        self.assertEqual(card['fields']['Domain'], 'web')
        self.assertNotIn('Areas', card['fields'])
        self.add_areas()
        for node_id, core in [('PRD-1', 'Document'), ('M-1', 'Module'), ('FR-1', 'Requirement')]:
            with self.subTest(core=core):
                card = self.card_snapshot(node_id)
                self.assertFalse(card['breadcrumb'])
                self.assertEqual(card['fields']['Kind'], core)
                self.assertNotIn('Domain', card['fields'])
                self.assertEqual(card['rows'], [dict(name='Item intake', count='1', width='100%')])
                self.assertTrue(card['description'])

    def test_tabs_relations_direction_and_click_select(self):
        card = self.card_snapshot('web.router', """
$('tab-relations').click();
extra.groups = [...document.querySelectorAll('#panel-relations .relation-heading')].map(e => e.textContent);
""")
        self.assertEqual([tab['text'] for tab in card['tabs']], ['Overview', 'Relations 3'])
        self.assertTrue(all(tab['linked'] for tab in card['tabs']))
        self.assertEqual(card['active'], 'panel-relations')
        self.assertEqual(card['tabs'][1]['selected'], 'true')
        self.assertEqual(card['extra']['groups'], ['Calls 1', 'Realized by 1', 'Runs in 1'])
        self.assertEqual({row['id'] for row in card['relations']}, {'web.handler', 'web.api', 'FR-1'})
        self.assertTrue(any(row['text'].startswith('←') and row['id'] == 'FR-1' for row in card['relations']))
        card = self.card_snapshot('web.router', """
$('tab-relations').click();
document.querySelector('#panel-relations [data-node-id="web.handler"]').click();
""")
        self.assertEqual(card['id'], 'web.handler')
        self.assertEqual(card['name'], 'DocumentService')
        self.assertEqual(card['active'], 'panel-overview')

    def test_two_tabs_for_every_node_kind(self):
        for node, count in [('web.router', 3), ('PRD-1', 3), ('M-1', 3), ('FR-1', 3)]:
            with self.subTest(node=node):
                card = self.card_snapshot(node, """
$('tab-relations').click();
extra.panels = $('detail-content').querySelectorAll('[role=tabpanel]').length;
""")
                self.assertEqual([tab['text'] for tab in card['tabs']], ['Overview', 'Relations ' + str(count)])
                self.assertTrue(all(tab['linked'] for tab in card['tabs']))
                self.assertEqual(card['extra']['panels'], 2)
                self.assertEqual(len(card['relations']), count)

    def test_relations_navigate_between_requirements_and_architecture(self):
        for source, target in [('web.handler', 'FR-1'), ('FR-1', 'web.router')]:
            with self.subTest(source=source):
                card = self.card_snapshot(source, """
$('tab-relations').click();
$('panel-relations').querySelector('[data-node-id="__TARGET__"]').click();
""".replace('__TARGET__', target))
                self.assertEqual(card['id'], target)
                self.assertEqual(card['active'], 'panel-overview')

    def test_filters_update_navigation_counts_and_disabled_tabs(self):
        card = self.card_snapshot('web.router', """
$('tab-relations').click();
const row = [...document.querySelectorAll('#edge-types .toggle')].find(e => e.querySelector('.name').textContent === 'realized_by');
extra.before = row.querySelector('.filter-count').textContent;
row.click();
extra.after = row.querySelector('.filter-count').textContent;
extra.checked = row.querySelector('input').checked;
""")
        self.assertEqual(card['extra'], dict(before='8', after='hidden', checked=False))
        self.assertEqual(card['tabs'][1]['text'], 'Relations 2')
        self.assertFalse(card['tabs'][1]['disabled'])
        self.assertEqual(card['active'], 'panel-relations')
        card = self.card_snapshot('web.router', """
const row = [...document.querySelectorAll('#node-types .toggle')].find(e => e.querySelector('.name').textContent === 'Requirement');
row.click();
$('tab-relations').click();
""")
        self.assertEqual({row['id'] for row in card['relations']}, {'web.api', 'web.handler'})
        card = self.card_snapshot('web.router', """
$('search').value = 'web.'; $('search').dispatchEvent(new Event('input'));
$('tab-relations').click();
""")
        self.assertEqual(len(card['relations']), 2)

    def test_two_tab_keyboard_navigation_wraps_and_supports_home_end(self):
        card = self.card_snapshot('web.router', """
$('tab-overview').focus(); extra.focuses = [];
for (const key of ['ArrowRight', 'ArrowRight', 'ArrowLeft', 'Home', 'End', 'ArrowLeft']) {
  document.activeElement.dispatchEvent(new KeyboardEvent('keydown', {key, bubbles: true}));
  extra.focuses.push(document.activeElement.id);
}
""")
        self.assertEqual(card['extra']['focuses'], ['tab-relations', 'tab-overview', 'tab-relations',
                                                    'tab-overview', 'tab-relations', 'tab-overview'])
        self.assertEqual(card['active'], 'panel-overview')

    def test_hiding_all_edges_disables_relations_and_returns_to_overview(self):
        card = self.card_snapshot('web.router', """
$('tab-relations').click();
for (const checkbox of $('edge-types').querySelectorAll('input')) checkbox.click();
""")
        self.assertEqual([tab['text'] for tab in card['tabs']], ['Overview', 'Relations 0'])
        self.assertTrue(card['tabs'][1]['disabled'])
        self.assertEqual(card['active'], 'panel-overview')

    def test_tab_keyboard_search_shortcut_and_close(self):
        card = self.card_snapshot('web.router', """
$('tab-overview').focus();
$('tab-overview').dispatchEvent(new KeyboardEvent('keydown', {key: 'ArrowRight', bubbles: true}));
extra.focus = document.activeElement.id;
document.dispatchEvent(new KeyboardEvent('keydown', {key: '/', bubbles: true, cancelable: true}));
extra.search = document.activeElement.id;
$('close-details').click();
extra.visibleDuringClose = !$('details').hidden;
select(null);
$('details').dispatchEvent(new TransitionEvent('transitionend', {propertyName: 'transform'}));
extra.closedAfterTransition = $('details').hidden;
select(byId.get('web.router'));
""")
        self.assertEqual(card['extra'], dict(focus='tab-relations', search='search',
                                              visibleDuringClose=True, closedAfterTransition=True))

    def test_search_shortcut_reopens_collapsed_controls(self):
        card = self.card_snapshot('web.router', """
$('collapse').click();
document.dispatchEvent(new KeyboardEvent('keydown', {key: '/', bubbles: true, cancelable: true}));
extra.focus = document.activeElement.id;
extra.visible = !$('sidebar').hidden && getComputedStyle($('sidebar')).display !== 'none';
""")
        self.assertEqual(card['extra'], dict(focus='search', visible=True))

    def test_docked_panels_fit_and_narrow_layout(self):
        action = """
document.getAnimations().forEach(animation => animation.finish());
fit();
const side = $('sidebar').getBoundingClientRect(), detail = $('details').getBoundingClientRect();
extra.viewport = {width: innerWidth, height: innerHeight};
extra.dock = {left: side.left, top: side.top, height: side.height, right: detail.right, detailTop: detail.top, detailHeight: detail.height};
extra.flat = [$('sidebar'), $('details')].every(e => getComputedStyle(e).borderRadius === '0px' && getComputedStyle(e).boxShadow === 'none');
extra.fits = nodes.every(n => n.x * scale + tx >= side.right && n.x * scale + tx <= detail.left);
"""
        card = self.card_snapshot('web.router', action)
        self.assertEqual(card['extra']['dock'], dict(left=0, top=0, height=card['extra']['viewport']['height'], right=1280, detailTop=0, detailHeight=card['extra']['viewport']['height']))
        self.assertTrue(card['extra']['flat'])
        self.assertTrue(card['extra']['fits'])
        card = self.card_snapshot('web.router', """
extra.width = document.documentElement.scrollWidth;
extra.sideHidden = getComputedStyle($('sidebar')).display === 'none';
extra.detailWidth = $('details').getBoundingClientRect().width;
""", width=600)
        self.assertEqual(card['extra']['width'], 600)
        self.assertTrue(card['extra']['sideHidden'])
        self.assertLess(card['extra']['detailWidth'], 600)

    def test_repeated_relation_and_realization_names_show_ids(self):
        def rename(data):
            for node in data['nodes']:
                node['name'] = 'Shared name'
        mutate(self.root, 'components/web.yaml', rename)
        for node, tab, expected in [('web.router', 'relations', {'web.api', 'web.handler'}),
                                    ('FR-1', 'relations', {'web.router', 'web.handler'})]:
            with self.subTest(tab=tab):
                card = self.card_snapshot(node, "$('tab-" + tab + "').click();")
                duplicates = [row for row in card['relations'] if row['disambiguator']]
                self.assertEqual({row['id'] for row in duplicates}, expected)
                for row in duplicates:
                    self.assertEqual(row['disambiguator'], row['id'])
                    self.assertEqual(row['title'], row['id'])
                    self.assertIn(row['id'], row['label'])

    def test_repeated_neighbor_name_disambiguates_both_directions(self):
        mutate(self.root, 'components/web.yaml', lambda data: data['relations'].append(
            {'from': 'web.handler', 'to': 'web.router', 'kind': 'calls'}))
        card = self.card_snapshot('web.router', "$('tab-relations').click();")
        repeated = [row for row in card['relations'] if row['id'] == 'web.handler']
        self.assertEqual(len(repeated), 2)
        self.assertTrue(all(row['disambiguator'] == 'web.handler' for row in repeated))

    def test_area_names_stay_above_full_width_bars_with_aligned_counts(self):
        self.add_areas()
        name = 'UC01 · Onboarding and supplier approval across all operating companies'
        mutate(self.root, 'requirements.yaml', lambda d: d['areas'][0].update(name=name))
        card = self.card_snapshot('web.handler', """
const row = document.querySelector('.area-row'), name = row.querySelector('.area-name');
const label = row.querySelector('.area-label').getBoundingClientRect();
const track = row.querySelector('.area-track').getBoundingClientRect();
const count = row.querySelector('.area-count').getBoundingClientRect();
extra.title = name.title;
extra.ellipsized = name.scrollWidth > name.clientWidth && getComputedStyle(name).textOverflow === 'ellipsis';
extra.barBelow = track.top >= label.bottom;
extra.fullWidth = Math.abs(track.width - label.width) < 1;
extra.countAligned = Math.abs(count.right - label.right) < 1;
""")
        self.assertEqual(card['extra'], dict(title=name, ellipsized=True, barBelow=True,
                                             fullWidth=True, countAligned=True))
        self.assertEqual(card['rows'], [dict(name=name, count='2', width='100%')])

    def test_search_shortcut_from_checkbox_and_select_preserves_text_entry(self):
        card = self.card_snapshot('web.router', """
extra.focuses = [];
for (const control of [document.querySelector('#node-types input'), $('labels')]) {
  control.focus();
  control.dispatchEvent(new KeyboardEvent('keydown', {key: '/', bubbles: true, cancelable: true}));
  extra.focuses.push(document.activeElement.id);
}
$('search').focus();
const textKey = new KeyboardEvent('keydown', {key: '/', bubbles: true, cancelable: true});
$('search').dispatchEvent(textKey); extra.textPrevented = textKey.defaultPrevented;
""")
        self.assertEqual(card['extra'], dict(focuses=['search', 'search'], textPrevented=False))

    def test_fit_button_remains_horizontal_and_inside_narrow_viewport(self):
        for width in (600, 900):
            with self.subTest(width=width):
                card = self.card_snapshot('web.router', """
const button = $('fit'), bounds = button.getBoundingClientRect();
extra.horizontal = getComputedStyle(button).writingMode === 'horizontal-tb' && bounds.width > bounds.height;
extra.onScreen = bounds.left >= 0 && bounds.right <= innerWidth && bounds.bottom <= innerHeight;
""", width=width)
                self.assertEqual(card['extra'], dict(horizontal=True, onScreen=True))

    def test_large_graph_footer_formats_numbers_and_fits_one_line(self):
        def add_requirements(data):
            data['requirements'].extend(dict(id='inferred-' + str(i), title='Synthetic capability ' + str(i),
                                             description='Synthetic test requirement.', source='inferred',
                                             paths=['apps/api'], realized_by=['web.router'])
                                         for i in range(1000))
        mutate(self.root, 'requirements.yaml', add_requirements)
        card = self.card_snapshot('web.router', """
const footer = $('counts');
extra.text = footer.textContent;
extra.oneLine = getComputedStyle(footer).whiteSpace === 'nowrap' && footer.scrollWidth <= footer.clientWidth;
""")
        self.assertEqual(card['extra'], dict(text='1,025/1,025 nodes · 1,037/1,037 edges', oneLine=True))

    def test_muted_inspector_and_sidebar_text_meets_contrast(self):
        card = self.card_snapshot('web.api', r"""
function luminance(rgb) {
  return rgb.match(/\d+/g).slice(0, 3).map(Number).map(c => {
    c /= 255; return c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4;
  }).reduce((total, c, i) => total + c * [.2126, .7152, .0722][i], 0);
}
const background = luminance(getComputedStyle($('details')).backgroundColor);
extra.contrast = [...document.querySelectorAll('summary, .filter-count, #details th, .tab-count')]
  .map(el => (luminance(getComputedStyle(el).color) + .05) / (background + .05));
""")
        self.assertTrue(card['extra']['contrast'])
        self.assertGreaterEqual(min(card['extra']['contrast']), 4.5)

    def test_self_relation_is_marked_and_preserves_current_tab(self):
        card = self.card_snapshot('data.jobs', """
$('tab-relations').click();
const self = $('panel-relations').querySelector('[data-node-id="data.jobs"]');
extra.self = self.querySelector('.self-label')?.textContent;
self.click();
""")
        self.assertEqual(card['extra'], dict(self=' (self)'))
        self.assertEqual(card['id'], 'data.jobs')
        self.assertEqual(card['active'], 'panel-relations')

    def test_hostile_card_and_relation_text_is_literal(self):
        self.add_areas()
        text = '</script><img src=x onerror=alert(1)>'
        mutate(self.root, 'requirements.yaml', lambda d: d['areas'][0].update(name=text))
        mutate(self.root, 'components/web.yaml', lambda d: d['nodes'][1].update(name=text, description=text))
        card = self.card_snapshot('web.router')
        self.assertEqual(card['name'], text)
        self.assertEqual(card['description'], text)
        self.assertEqual(card['rows'][0]['name'], text)
        self.assertFalse(card['injected'])
        card = self.card_snapshot('FR-1', "$('tab-relations').click();")
        self.assertTrue(any(text in row['text'] for row in card['relations']))
        self.assertFalse(card['injected'])
        mutate(self.root, 'components/web.yaml', lambda d: d['nodes'][1].update(description=''))
        self.assertIsNone(self.card_snapshot('web.router')['description'])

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
