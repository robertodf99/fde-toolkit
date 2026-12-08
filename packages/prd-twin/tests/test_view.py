from html.parser import HTMLParser
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from helpers import copy_fixture, mutate, sample_flow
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
  description: panel.querySelector('p.description')?.textContent ?? null,
  tabs: tabs.map(tab => ({text: tab.textContent, selected: tab.getAttribute('aria-selected'),
    disabled: tab.disabled, linked: !!panel.querySelector('#' + tab.getAttribute('aria-controls'))})),
  active: active?.id,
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

    def test_inspector_identity_without_area_membership(self):
        self.add_areas()
        card = self.card_snapshot('data.jobs')
        self.assertFalse(card['breadcrumb'])
        self.assertEqual(card['name'], 'extraction_jobs')
        self.assertEqual(card['id'], 'data.jobs')
        self.assertFalse(card['idLine'])
        self.assertEqual(card['fields']['Kind'], 'Queue')
        self.assertEqual(card['fields']['Domain'], 'data')
        self.assertEqual(card['description'], 'Database table used as a durable job queue.')
        self.assertNotIn('Areas', card['fields'])
        card = self.card_snapshot('web.handler')
        self.assertNotIn('Areas', card['fields'])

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

    def test_inspector_omits_areas_for_all_nodes_while_canvas_clouds_remain(self):
        self.add_areas()
        def change(data):
            data['requirements'][1]['area'] = 'billing'
            data['requirements'][2]['realized_by'].append('web.handler')
        mutate(self.root, 'requirements.yaml', change)
        card = self.card_snapshot('web.handler', """
extra.cards = data.nodes.map(node => {
  select(node);
  return {id: node.id, fields: [...$('details').querySelectorAll('th')].map(e => e.textContent),
    areaRows: $('details').querySelectorAll('.area-row, .area-track, .area-bar, .area-label, .area-name, .area-count').length};
});
select(byId.get('web.handler'));
extra.clouds = visibleAreas().size;
extra.legend = $('area-legend').textContent;
extra.cloudsEnabled = $('clouds').checked;
""")
        self.assertEqual(len(card['extra']['cards']), len(load_model(self.root).nodes) + 9)
        for node in card['extra']['cards']:
            with self.subTest(node=node['id']):
                self.assertNotIn('Areas', node['fields'])
                self.assertEqual(node['areaRows'], 0)
        self.assertGreater(card['extra']['clouds'], 0)
        self.assertIn('Item intake', card['extra']['legend'])
        self.assertIn('Billing', card['extra']['legend'])
        self.assertTrue(card['extra']['cloudsEnabled'])
        html = render(load_model(self.root))
        for dead in ('.area-row', '.area-track', '.area-bar', '.area-label', '.area-name', '.area-count',
                     'floats between clouds'):
            self.assertNotIn(dead, html)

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
                self.assertNotIn('Areas', card['fields'])
                self.assertTrue(card['description'])

    def test_two_tab_keyboard_navigation_wraps_and_supports_home_end(self):
        self.add_flow()
        card = self.card_snapshot('FR-1', """
$('tab-overview').focus(); extra.focuses = [];
for (const key of ['ArrowRight', 'ArrowRight', 'ArrowLeft', 'Home', 'End', 'ArrowLeft']) {
  document.activeElement.dispatchEvent(new KeyboardEvent('keydown', {key, bubbles: true}));
  extra.focuses.push(document.activeElement.id);
}
""")
        self.assertEqual(card['extra']['focuses'], ['tab-flow', 'tab-overview', 'tab-flow',
                                                    'tab-overview', 'tab-flow', 'tab-overview'])
        self.assertEqual(card['active'], 'panel-overview')

    def test_tab_keyboard_search_shortcut_and_close(self):
        self.add_flow()
        card = self.card_snapshot('FR-1', """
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
select(byId.get('FR-1'));
""")
        self.assertEqual(card['extra'], dict(focus='tab-flow', search='search',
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
extra.contrast = [...document.querySelectorAll('summary, .filter-count, #details th')]
  .map(el => (luminance(getComputedStyle(el).color) + .05) / (background + .05));
""")
        self.assertTrue(card['extra']['contrast'])
        self.assertGreaterEqual(min(card['extra']['contrast']), 4.5)

    def test_hostile_card_text_is_literal(self):
        self.add_areas()
        text = '</script><img src=x onerror=alert(1)>'
        mutate(self.root, 'requirements.yaml', lambda d: d['areas'][0].update(name=text))
        mutate(self.root, 'components/web.yaml', lambda d: d['nodes'][1].update(name=text, description=text))
        card = self.card_snapshot('web.router')
        self.assertEqual(card['name'], text)
        self.assertEqual(card['description'], text)
        self.assertNotIn('Areas', card['fields'])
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

    def add_flow(self):
        mutate(self.root, 'requirements.yaml', lambda d: d['requirements'][0].update(flow=sample_flow()))

    def add_many_flows(self):
        self.add_flow()
        def change(data):
            first = data['requirements'][0]
            data['requirements'].extend(dict(first, id='FR-' + str(i + 4),
                title='Flow example ' + str(i)) for i in range(2, 9))
        mutate(self.root, 'requirements.yaml', change)

    def test_flow_payload_preserves_order_core_labels_and_omits_paths(self):
        self.add_flow()
        payload = graph_payload(load_model(self.root))
        nodes = {n['id']: n for n in payload['nodes']}
        self.assertEqual(nodes['FR-1']['flow'], [
            {k: v for k, v in dict(step, core=step['kind']).items() if k != 'paths'}
            for step in sample_flow()])
        self.assertFalse(any('flow' in n for n in payload['nodes'] if n['id'] != 'FR-1'))

    def test_requirements_and_nodes_in_flows_get_their_respective_tabs(self):
        self.add_flow()
        card = self.card_snapshot('FR-1', """
extra.cards = data.nodes.map(node => {
  select(node);
  return {id: node.id, tabs: [...$('details').querySelectorAll('[role=tab]')].map(tab => tab.textContent),
    active: activeTab, panels: $('details').querySelectorAll('[role=tabpanel]').length};
});
select(byId.get('FR-1'));
""")
        self.assertEqual(len(card['extra']['cards']), len(graph_payload(load_model(self.root))['nodes']))
        for node in card['extra']['cards']:
            with self.subTest(node=node['id']):
                involved = ['web.router', 'web.handler', 'data.blobs', 'data.jobs', 'worker.worker']
                labels = (['Overview', 'Flow'] if node['id'] == 'FR-1' else
                          ['Overview', 'Flows'] if node['id'] in involved else ['Overview'])
                self.assertEqual(node['tabs'], labels)
                self.assertEqual(node['panels'], len(labels))
                self.assertEqual(node['active'], 'overview')
        html = render(load_model(self.root))
        for dead in ('tab-relations', 'appendRelations', 'nodeRelations', '.relation-group', '.relation-id'):
            self.assertFalse(dead in html, dead + ' should be removed')

    def test_node_flows_show_five_expand_collapse_and_open_first_touching_step(self):
        self.add_many_flows()
        title = '<img src=x onerror=alert(1)> Upload'
        mutate(self.root, 'requirements.yaml', lambda d: d['requirements'][0].update(title=title))
        card = self.card_snapshot('data.jobs', """
$('tab-flows').click();
function rows() { return [...document.querySelectorAll('.flow-link:not([hidden])')].map(row => row.textContent); }
extra.initial = rows(); extra.more = $('flows-more').textContent;
$('flows-more').click(); extra.expanded = rows().length; extra.less = $('flows-more').textContent;
$('flows-more').click(); extra.collapsed = rows().length;
document.querySelector('.flow-link').click();
extra.destination = {id: selected.id, tab: activeTab, position: flowPosition};
""")
        extra = card['extra']
        self.assertEqual(len(extra['initial']), 5)
        self.assertIn('FR-1', extra['initial'][0])
        self.assertIn(title, extra['initial'][0])
        self.assertIn('Steps 3, 4', extra['initial'][0])
        self.assertEqual(extra['more'], 'Show more (3)')
        self.assertEqual(extra['expanded'], 8)
        self.assertEqual(extra['less'], 'Show less')
        self.assertEqual(extra['collapsed'], 5)
        self.assertEqual(extra['destination'], dict(id='FR-1', tab='flow', position=2))
        self.assertFalse(card['injected'])

    def test_node_flows_only_list_visible_requirements_and_keep_step_filters(self):
        self.add_flow()
        card = self.card_snapshot('data.jobs', """
hidden.edges.add('enqueues'); rebuild();
$('tab-flows').click();
extra.listed = document.querySelectorAll('.flow-link').length;
const before = [tx, ty, scale];
document.querySelector('.flow-link').click();
extra.destination = {id: selected.id, tab: activeTab, position: flowPosition};
extra.noPan = JSON.stringify(before) === JSON.stringify([tx, ty, scale]);
extra.muted = document.querySelector('.flow-step[aria-current=step]').classList.contains('flow-hidden');
select(byId.get('data.jobs')); hidden.nodes.add('Requirement'); rebuild();
extra.hiddenTabs = [...document.querySelectorAll('[role=tab]')].map(tab => tab.textContent);
hidden.nodes.clear(); rebuild(); extra.restored = !!$('tab-flows');
$('search').value = 'extraction_jobs'; $('search').dispatchEvent(new Event('input'));
extra.searchTabs = [...document.querySelectorAll('[role=tab]')].map(tab => tab.textContent);
""")
        self.assertEqual(card['extra'], dict(listed=1, destination=dict(id='FR-1', tab='flow', position=2),
            noPan=True, muted=True, hiddenTabs=['Overview'], restored=True, searchTabs=['Overview']))

    def test_flow_lists_fade_only_overflowing_sides_and_keep_player_controls_pinned(self):
        self.add_many_flows()
        card = self.card_snapshot('FR-1', """
$('details').style.height = '360px';
$('tab-flow').click();
function fades(list) {
  return {top: list.classList.contains('fade-top'), bottom: list.classList.contains('fade-bottom'),
    masked: getComputedStyle(list).maskImage !== 'none'};
}
function scroll(list, y) { list.scrollTop = y; list.dispatchEvent(new Event('scroll')); return fades(list); }
const steps = $('panel-flow').querySelector('.flow-list');
extra.top = scroll(steps, 0);
const pinned = [document.querySelector('.flow-controls'), $('flow-status')];
const before = pinned.map(el => el.getBoundingClientRect().top);
extra.middle = scroll(steps, (steps.scrollHeight - steps.clientHeight) / 2);
extra.pinned = pinned.every((el, i) => el.getBoundingClientRect().top === before[i] && !steps.contains(el));
extra.bottom = scroll(steps, steps.scrollHeight);
select(byId.get('data.jobs')); $('tab-flows').click(); $('flows-more').click();
const flows = $('panel-flows').querySelector('.flow-list');
extra.flows = scroll(flows, (flows.scrollHeight - flows.clientHeight) / 2);
$('details').style.height = '2000px';
extra.fits = scroll(flows, 0);
""")
        self.assertEqual(card['extra'], dict(top=dict(top=False, bottom=True, masked=True),
            middle=dict(top=True, bottom=True, masked=True), pinned=True,
            bottom=dict(top=True, bottom=False, masked=True),
            flows=dict(top=True, bottom=True, masked=True), fits=dict(top=False, bottom=False, masked=False)))

    def test_flow_player_navigation_draws_highlights_and_pans_without_zooming(self):
        self.add_flow()
        card = self.card_snapshot('FR-1', r"""
$('tab-flow').click();
document.querySelector('.flow-step[data-position="0"]').click();
function state() {
  const strokes = [], labels = [];
  const stroke = ctx.stroke.bind(ctx), fillText = ctx.fillText.bind(ctx);
  ctx.stroke = () => { strokes.push({colour: ctx.strokeStyle, width: ctx.lineWidth, alpha: ctx.globalAlpha}); stroke(); };
  ctx.fillText = (...args) => { labels.push(String(args[0])); fillText(...args); };
  draw(); ctx.stroke = stroke; ctx.fillText = fillText;
  const a = byId.get(selected.flow[flowPosition].from), b = byId.get(selected.flow[flowPosition].to);
  const left = $('sidebar').offsetWidth, right = innerWidth - $('details').offsetWidth;
  return {position: flowPosition, current: document.querySelector('.flow-step[aria-current=step]')?.dataset.position,
    back: $('flow-back').disabled, next: $('flow-next').disabled,
    bright: nodes.filter(emphasis).map(n => n.id).sort(),
    activeEdges: strokes.filter(s => s.colour === '#ffffff' && s.alpha === 1).length,
    numbered: labels.includes(String(flowPosition + 1)), scale,
    centered: Math.abs((a.x + b.x) / 2 * scale + tx - (left + right) / 2) < 1};
}
extra.first = state();
$('flow-next').click(); extra.next = state();
$('flow-back').click(); extra.back = state();
document.querySelector('.flow-step[data-position="3"]').click(); extra.last = state();
""")
        first, next_step, back, last = [card['extra'][key] for key in ('first', 'next', 'back', 'last')]
        for state, position, bright in [(first, 0, ['web.handler', 'web.router']),
                                       (next_step, 1, ['data.blobs', 'web.handler']),
                                       (back, 0, ['web.handler', 'web.router']),
                                       (last, 3, ['data.jobs', 'worker.worker'])]:
            self.assertEqual(state['position'], position)
            self.assertEqual(state['current'], str(position))
            self.assertEqual(state['bright'], bright)
            self.assertEqual(state['activeEdges'], 1)
            self.assertTrue(state['numbered'])
            self.assertTrue(state['centered'])
            self.assertEqual(state['scale'], first['scale'])
        self.assertTrue(first['back'])
        self.assertFalse(first['next'])
        self.assertFalse(last['back'])
        self.assertTrue(last['next'])

    def test_flow_exit_on_overview_escape_close_and_other_selection(self):
        self.add_flow()
        card = self.card_snapshot('FR-1', """
extra.exits = [];
for (const exit of [() => $('tab-overview').click(),
                    () => document.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape'})),
                    () => $('close-details').click(), () => select(byId.get('web.handler'))]) {
  select(byId.get('FR-1')); $('tab-flow').click();
  document.querySelector('.flow-step[data-position="0"]').click(); exit();
  extra.exits.push(activeFlowStep() === null);
}
extra.neighbours = nodes.filter(emphasis).map(n => n.id).sort();
""")
        self.assertEqual(card['extra']['exits'], [True] * 4)
        self.assertEqual(card['extra']['neighbours'], ['FR-1', 'FR-2', 'data.blobs', 'data.jobs',
                                                      'data.store', 'web.api', 'web.handler', 'web.router'])

    def test_hidden_flow_steps_are_muted_do_not_pan_and_restore_after_filters(self):
        self.add_flow()
        card = self.card_snapshot('FR-1', """
$('tab-flow').click();
hidden.nodes.add('Queue'); rebuild();
extra.hidden = document.querySelector('.flow-step[data-position="3"]').classList.contains('flow-hidden');
const before = [tx, ty, scale];
document.querySelector('.flow-step[data-position="3"]').click();
extra.unchanged = JSON.stringify(before) === JSON.stringify([tx, ty, scale]);
extra.position = flowPosition;
hidden.nodes.delete('Queue'); rebuild();
extra.restored = !document.querySelector('.flow-step[data-position="3"]').classList.contains('flow-hidden');
extra.kept = flowPosition;
hidden.edges.add('consumes'); rebuild();
extra.edgeHidden = document.querySelector('.flow-step[data-position="3"]').classList.contains('flow-hidden');
""")
        self.assertEqual(card['extra'], dict(hidden=True, unchanged=True, position=3,
                                             restored=True, kept=3, edgeHidden=True))
        self.assertEqual(card['active'], 'panel-flow')

    def test_flow_labels_and_requirement_names_are_literal_text(self):
        self.add_flow()
        text = '</script><img src=x onerror=alert(1)>'
        mutate(self.root, 'requirements.yaml', lambda d: d['requirements'][0].update(title=text))
        mutate(self.root, 'requirements.yaml', lambda d: d['requirements'][0]['flow'][0].update(label=text))
        card = self.card_snapshot('FR-1', "$('tab-flow').click();")
        self.assertIn(text, card['text'])
        self.assertFalse(card['injected'])

    def test_filter_counts_still_update_without_relations_tab(self):
        card = self.card_snapshot('web.router', """
const row = [...document.querySelectorAll('#edge-types .toggle')].find(e => e.querySelector('.name').textContent === 'realized_by');
extra.before = row.querySelector('.filter-count').textContent;
row.click();
extra.after = row.querySelector('.filter-count').textContent;
extra.checked = row.querySelector('input').checked;
""")
        self.assertEqual(card['extra'], dict(before='8', after='hidden', checked=False))

    def test_flow_pan_uses_available_space_when_controls_are_collapsed_or_narrow(self):
        self.add_flow()
        for width, action in [(1280, "$('collapse').click();"), (600, '')]:
            with self.subTest(width=width):
                card = self.card_snapshot('FR-1', action + """
$('tab-flow').click();
document.querySelector('.flow-step[data-position="0"]').click();
const step = selected.flow[flowPosition], a = byId.get(step.from), b = byId.get(step.to);
extra.centered = Math.abs((a.x + b.x) / 2 * scale + tx - (innerWidth - $('details').offsetWidth) / 2) < 1;
""", width=width)
                self.assertTrue(card['extra']['centered'])

    def test_whole_flow_is_default_and_draws_every_step_and_involved_node(self):
        self.add_flow()
        card = self.card_snapshot('FR-1', """
$('tab-flow').click();
const strokes = [], labels = [];
const stroke = ctx.stroke.bind(ctx), fillText = ctx.fillText.bind(ctx);
ctx.stroke = () => { strokes.push({colour: ctx.strokeStyle, alpha: ctx.globalAlpha}); stroke(); };
ctx.fillText = (...args) => { labels.push(String(args[0])); fillText(...args); };
draw(); ctx.stroke = stroke; ctx.fillText = fillText;
extra.edges = strokes.filter(s => s.colour === '#ffffff' && s.alpha === 1).length;
extra.numbers = labels.filter(label => /^[1-4]$/.test(label));
extra.bright = nodes.filter(emphasis).map(n => n.id).sort();
extra.selectedRows = document.querySelectorAll('.flow-step[aria-current=step]').length;
extra.whole = $('flow-whole').getAttribute('aria-pressed');
""")
        self.assertEqual(card['extra'], dict(edges=4, numbers=['1', '2', '3', '4'],
            bright=['data.blobs', 'data.jobs', 'web.handler', 'web.router', 'worker.worker'],
            selectedRows=0, whole='true'))

    def test_whole_flow_switches_to_steps_and_back_and_reopens_as_whole(self):
        self.add_flow()
        card = self.card_snapshot('FR-1', """
$('tab-flow').click();
function mode() {
  return {current: document.querySelector('.flow-step[aria-current=step]')?.dataset.position ?? null,
    whole: $('flow-whole').getAttribute('aria-pressed'), status: $('flow-status').textContent};
}
extra.start = mode();
$('flow-next').click(); extra.first = mode();
$('flow-back').click(); extra.back = mode();
$('flow-next').click(); extra.second = mode();
$('flow-whole').click(); extra.all = mode();
document.querySelector('.flow-step[data-position="3"]').click(); extra.jump = mode();
$('tab-overview').click(); $('tab-flow').click(); extra.reopened = mode();
""")
        whole = dict(current=None, whole='true', status='Whole flow · 4 steps')
        first = dict(current='0', whole='false', status='Step 1 of 4')
        self.assertEqual(card['extra'], dict(start=whole, first=first, back=first,
            second=dict(current='1', whole='false', status='Step 2 of 4'), all=whole,
            jump=dict(current='3', whole='false', status='Step 4 of 4'), reopened=whole))

    def test_whole_flow_fits_nodes_inside_final_docks_and_restores_fit_from_step(self):
        self.add_flow()
        for width, action in [(1280, ''), (1280, "$('collapse').click();"), (600, '')]:
            with self.subTest(width=width, action=action):
                card = self.card_snapshot('FR-1', action + """
// Spread the flow across both axes so centering alone cannot pass this check.
const involved = ['web.router', 'web.handler', 'data.blobs', 'data.jobs', 'worker.worker'];
involved.forEach((id, i) => { byId.get(id).x = i * 500; byId.get(id).y = i % 2 * 1200; });
$('tab-flow').click();
function fits() {
  const side = $('sidebar');
  const left = side.classList.contains('dock-closed') ? 0 : side.offsetWidth;
  const right = innerWidth - $('details').offsetWidth;
  return involved.every(id => {
    const n = byId.get(id), r = radius(n) * scale, x = n.x * scale + tx, y = n.y * scale + ty;
    return x - r >= left && x + r <= right && y - r >= 0 && y + r <= innerHeight;
  });
}
extra.initialFit = fits();
document.querySelector('.flow-step[data-position="0"]').click();
scale = 4; tx = ty = 0;
$('flow-whole').click(); extra.returnFit = fits();
""", width=width)
                self.assertEqual(card['extra'], dict(initialFit=True, returnFit=True))

    def test_whole_flow_skips_hidden_step_edges_and_numbers(self):
        self.add_flow()
        card = self.card_snapshot('FR-1', """
$('tab-flow').click();
hidden.nodes.add('Queue'); rebuild();
const labels = [], strokes = [];
const stroke = ctx.stroke.bind(ctx), fillText = ctx.fillText.bind(ctx);
ctx.stroke = () => { strokes.push({colour: ctx.strokeStyle, alpha: ctx.globalAlpha}); stroke(); };
ctx.fillText = (...args) => { labels.push(String(args[0])); fillText(...args); };
draw(); ctx.stroke = stroke; ctx.fillText = fillText;
extra.numbers = labels.filter(label => /^[1-4]$/.test(label));
extra.edges = strokes.filter(s => s.colour === '#ffffff' && s.alpha === 1).length;
extra.muted = [...document.querySelectorAll('.flow-step.flow-hidden')].map(row => row.dataset.position);
extra.selectedRows = document.querySelectorAll('.flow-step[aria-current=step]').length;
""")
        self.assertEqual(card['extra'], dict(numbers=['1', '2'], edges=2, muted=['2', '3'], selectedRows=0))

    def test_whole_flow_keeps_each_step_number_when_steps_share_an_edge(self):
        flow = sample_flow()
        flow[1] = dict(flow[0], label='Checks the upload')
        mutate(self.root, 'requirements.yaml', lambda d: d['requirements'][0].update(flow=flow))
        card = self.card_snapshot('FR-1', """
$('tab-flow').click();
const labels = [], fillText = ctx.fillText.bind(ctx);
ctx.fillText = (...args) => { labels.push(String(args[0])); fillText(...args); };
draw(); ctx.fillText = fillText;
extra.numbers = labels.filter(label => /^[1-4](, [1-4])*$/.test(label));
""")
        self.assertEqual(card['extra']['numbers'], ['1, 2', '3', '4'])

    def test_flow_groups_badges_for_different_edges_on_the_same_node_pair(self):
        for opposite in (False, True):
            with self.subTest(opposite=opposite):
                first = dict(sample_flow()[0] if opposite else sample_flow()[1])
                second = dict(first, label='Checks the result')
                if opposite:
                    second.update({'from': first['to'], 'to': first['from']})
                else:
                    second['kind'] = 'reads'
                mutate(self.root, 'components/web.yaml', lambda d: d['relations'].append(
                    {key: second[key] for key in ('from', 'to', 'kind')}))
                mutate(self.root, 'requirements.yaml', lambda d: d['requirements'][0].update(
                    flow=[first, second]))
                card = self.card_snapshot('FR-1', """
$('tab-flow').click();
const first = selected.flow[0];
byId.get(first.from).x = 0; byId.get(first.from).y = 0;
byId.get(first.to).x = 200; byId.get(first.to).y = 0;
function badges() {
  const labels = [], tips = [];
  let tip;
  const fillText = ctx.fillText.bind(ctx), moveTo = ctx.moveTo.bind(ctx), closePath = ctx.closePath.bind(ctx);
  ctx.fillText = (...args) => { if (/^[1-2](, [1-2])*$/.test(args[0])) labels.push(String(args[0])); fillText(...args); };
  ctx.moveTo = (x, y) => { tip = x; moveTo(x, y); };
  ctx.closePath = () => { if (ctx.fillStyle === '#ffffff' && ctx.globalAlpha === 1) tips.push(tip > 100); closePath(); };
  draw(); ctx.fillText = fillText; ctx.moveTo = moveTo; ctx.closePath = closePath;
  return {labels, tips};
}
extra.whole = badges();
document.querySelector('.flow-step[data-position="1"]').click(); extra.step = badges();
""")
                self.assertEqual(card['extra'], dict(
                    whole=dict(labels=['1, 2'], tips=[True, not opposite]),
                    step=dict(labels=['2'], tips=[not opposite])))

    def test_flow_arrows_follow_drawn_edges_and_scale_with_target_nodes(self):
        self.add_flow()
        card = self.card_snapshot('FR-1', """
$('tab-flow').click();
function arrows() {
  const triangles = [];
  let path = [], closed = false;
  const original = Object.fromEntries(['beginPath', 'moveTo', 'lineTo', 'closePath', 'fill'].map(name => [name, ctx[name].bind(ctx)]));
  ctx.beginPath = () => { path = []; closed = false; original.beginPath(); };
  ctx.moveTo = (x, y) => { path.push([x, y]); original.moveTo(x, y); };
  ctx.lineTo = (x, y) => { path.push([x, y]); original.lineTo(x, y); };
  ctx.closePath = () => { closed = true; original.closePath(); };
  ctx.fill = (...args) => {
    if (closed && path.length === 3 && ctx.fillStyle === '#ffffff' && ctx.globalAlpha === 1) triangles.push(path);
    original.fill(...args);
  };
  draw(); Object.assign(ctx, original);
  return triangles;
}
extra.toggle = $('arrows').checked;
extra.whole = arrows().length;
document.querySelector('.flow-step[data-position="3"]').click();
const a = byId.get('worker.worker'), b = byId.get('data.jobs');
a.x = 0; a.y = 0; b.x = 200; b.y = 0; scale = 1;
const triangle = arrows()[0];
extra.step = arrows().length;
extra.pointsToTarget = triangle[0][0] > triangle[1][0] && triangle[0][0] > triangle[2][0];
extra.outsideTarget = triangle.every(([x, y]) => Math.hypot(x - b.x, y - b.y) > radius(b));
extra.size = Math.hypot(triangle[1][0] - triangle[0][0], triangle[1][1] - triangle[0][1]);
extra.radius = radius(b);
hidden.edges.add('consumes'); rebuild(); extra.edgeHidden = arrows().length;
hidden.edges.delete('consumes'); rebuild(); extra.restored = arrows().length;
hidden.nodes.add('Queue'); rebuild(); extra.nodeHidden = arrows().length;
$('flow-whole').click(); extra.filteredWhole = arrows().length;
hidden.nodes.clear(); rebuild();
$('tab-overview').click(); extra.overview = arrows().length;
""")
        extra = card['extra']
        self.assertEqual({key: extra[key] for key in ('toggle', 'whole', 'step', 'pointsToTarget',
            'outsideTarget', 'edgeHidden', 'restored', 'nodeHidden', 'filteredWhole', 'overview')},
            dict(toggle=False, whole=4, step=1, pointsToTarget=True, outsideTarget=True,
                 edgeHidden=0, restored=1, nodeHidden=0, filteredWhole=2, overview=0))
        self.assertGreaterEqual(extra['size'], extra['radius'] * .6)

    def test_flow_badge_clears_arrowheads_on_short_edges_at_minimum_zoom(self):
        self.add_flow()
        card = self.card_snapshot('FR-1', """
$('tab-flow').click(); document.querySelector('.flow-step[data-position="0"]').click();
const a = byId.get('web.router'), b = byId.get('web.handler');
a.x = 0; a.y = 0; b.x = 100; b.y = 0; scale = .08;
let path = [], badge;
const triangles = [];
const original = Object.fromEntries(['beginPath', 'moveTo', 'lineTo', 'closePath', 'arc'].map(name => [name, ctx[name].bind(ctx)]));
ctx.beginPath = () => { path = []; original.beginPath(); };
ctx.moveTo = (x, y) => { path.push([x, y]); original.moveTo(x, y); };
ctx.lineTo = (x, y) => { path.push([x, y]); original.lineTo(x, y); };
ctx.closePath = () => { if (ctx.fillStyle === '#ffffff' && ctx.globalAlpha === 1) triangles.push(path); original.closePath(); };
ctx.arc = (x, y, r, ...args) => { if (ctx.fillStyle === '#141418') badge = {x, y, r}; original.arc(x, y, r, ...args); };
draw(); Object.assign(ctx, original);
extra.triangles = triangles.length;
extra.clear = triangles.every(points => badge.y - badge.r > Math.max(...points.map(p => p[1])) ||
  badge.y + badge.r < Math.min(...points.map(p => p[1])));
""")
        self.assertEqual(card['extra'], dict(triangles=1, clear=True))

    def test_whole_flow_emphasis_and_fit_only_use_drawn_steps(self):
        self.add_flow()
        card = self.card_snapshot('FR-1', """
$('tab-flow').click();
byId.get('data.blobs').x = -10000;
byId.get('worker.worker').x = 10000;
const fitNodes = ['web.router', 'web.handler', 'data.jobs'];
fitNodes.forEach((id, i) => { byId.get(id).x = i * 100; byId.get(id).y = i % 2 * 100; });
for (const kind of ['writes', 'consumes']) {
  [...$('edge-types').querySelectorAll('.toggle')]
    .find(row => row.querySelector('.name').textContent === kind).click();
}
$('flow-whole').click(); draw();
extra.bright = nodes.filter(emphasis).map(n => n.id).sort();
extra.view = [tx, ty, scale];
fit(fitNodes.map(id => byId.get(id)));
extra.expectedView = [tx, ty, scale];
for (const checkbox of $('edge-types').querySelectorAll('input:checked')) checkbox.click();
const before = [tx, ty, scale];
$('flow-whole').click(); draw();
extra.none = nodes.filter(emphasis).length;
extra.noCameraMove = JSON.stringify(before) === JSON.stringify([tx, ty, scale]);
""")
        self.assertEqual(card['extra']['bright'], ['data.jobs', 'web.handler', 'web.router'])
        self.assertEqual(card['extra']['view'], card['extra']['expectedView'])
        self.assertEqual(card['extra']['none'], 0)
        self.assertTrue(card['extra']['noCameraMove'])

    def test_whole_flow_fit_respects_the_wheel_minimum_zoom(self):
        self.add_flow()
        card = self.card_snapshot('FR-1', """
const involved = ['web.router', 'web.handler', 'data.blobs', 'data.jobs', 'worker.worker'];
involved.forEach((id, i) => { byId.get(id).x = i * 5000; byId.get(id).y = i % 2 * 12000; });
$('tab-flow').click();
extra.scale = scale;
canvas.dispatchEvent(new WheelEvent('wheel', {deltaY: 0, clientX: 640, clientY: 450, cancelable: true}));
extra.afterWheel = scale;
""")
        self.assertEqual(card['extra']['scale'], .08)
        self.assertEqual(card['extra']['afterWheel'], card['extra']['scale'])

    def test_whole_flow_resolves_each_step_once_per_draw_even_with_many_edges(self):
        self.add_flow()
        card = self.card_snapshot('FR-1', """
$('tab-flow').click();
for (let i = 0; i < 250; i++) {
  edges.push({source: byId.get('web.api'), target: byId.get('data.store'), kind: 'calls', core: 'calls'});
}
const original = flowEdge;
let lookups = 0;
flowEdge = step => { lookups++; return original(step); };
draw(); extra.drawLookups = lookups;
extra.bright = nodes.filter(emphasis).map(n => n.id).sort();
extra.afterEmphasis = lookups;
flowEdge = original;
""")
        self.assertEqual(card['extra']['drawLookups'], len(sample_flow()))
        self.assertEqual(card['extra']['afterEmphasis'], card['extra']['drawLookups'])
        self.assertEqual(card['extra']['bright'],
                         ['data.blobs', 'data.jobs', 'web.handler', 'web.router', 'worker.worker'])

    def test_step_emphasis_only_lights_endpoints_of_a_drawn_edge(self):
        self.add_flow()
        card = self.card_snapshot('FR-1', """
$('tab-flow').click();
document.querySelector('.flow-step[data-position="3"]').click();
function bright() { draw(); return nodes.filter(emphasis).map(n => n.id).sort(); }
const filter = [...$('edge-types').querySelectorAll('.toggle')]
  .find(row => row.querySelector('.name').textContent === 'consumes');
extra.visible = bright();
filter.click(); extra.edgeHidden = bright();
filter.click(); extra.edgeRestored = bright();
const queueFilter = [...$('node-types').querySelectorAll('.toggle')]
  .find(row => row.querySelector('.name').textContent === 'Queue');
queueFilter.click(); extra.nodeHidden = bright();
queueFilter.click(); extra.nodeRestored = bright();
$('flow-whole').click(); extra.whole = bright();
""")
        endpoints = ['data.jobs', 'worker.worker']
        self.assertEqual(card['extra'], dict(visible=endpoints, edgeHidden=[], edgeRestored=endpoints,
            nodeHidden=[], nodeRestored=endpoints,
            whole=['data.blobs', 'data.jobs', 'web.handler', 'web.router', 'worker.worker']))
