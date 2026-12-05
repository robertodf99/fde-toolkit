from html.parser import HTMLParser
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from helpers import copy_fixture, mutate
from prd_twin.model import load_model
from prd_twin.view import render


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

    def test_hostile_text_round_trips_as_data_without_creating_script_elements(self):
        text = '</script><script>window.injected=true</script><img src=x onerror=alert(1)>'
        mutate(self.root, 'components/web.yaml', lambda d: d['nodes'][0].update(description=text, name=text))
        mutate(self.root, 'profile.yaml', lambda d: d.update(name=text))
        html = render(load_model(self.root))
        parser = PayloadParser()
        parser.feed(html)
        data = json.loads(parser.payload)
        self.assertEqual(data['profile'], text)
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

    def test_view_cli_writes_default_ignored_html(self):
        command = [sys.executable, '-m', 'prd_twin.cli', 'view', '--root', str(self.root)]
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        path = self.root / '.prd-twin/build/twin.html'
        self.assertEqual(result.stdout.strip(), str(path))
        self.assertTrue(path.is_file())
        self.assertEqual((path.parent / '.gitignore').read_text().strip(), '*')
