from html.parser import HTMLParser
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from helpers import copy_example, mutate
from prd_twin.model import load_model
from prd_twin.view import render


class PayloadParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_payload = False
        self.payload = ''
        self.scripts = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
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
        self.root = copy_example(Path(temp.name) / 'repo')

    def test_inlines_graph_with_core_styles_deployments_and_prd_filters(self):
        html = render(load_model(self.root))
        parser = PayloadParser()
        parser.feed(html)
        data = json.loads(parser.payload)
        self.assertEqual(len(data['nodes']), 16)
        router = next(n for n in data['nodes'] if n['id'] == 'api.documents-router')
        self.assertEqual(router['parent'], 'api.app')
        self.assertEqual(router['requirements'], ['F1'])
        self.assertEqual(router['core'], 'Entrypoint')
        self.assertEqual(len(data['modules']), 3)
        self.assertEqual(len(data['requirements']), 5)
        self.assertIn('Queue', data['styles'])
        external = [s for s in parser.scripts if 'src' in s]
        self.assertEqual(len(external), 1)
        self.assertEqual(external[0]['src'], 'https://cdn.jsdelivr.net/npm/cytoscape@3.30.4/dist/cytoscape.min.js')
        self.assertTrue(external[0]['integrity'].startswith('sha384-'))
        self.assertEqual(external[0]['crossorigin'], 'anonymous')

    def test_unfiltered_default_changes_only_above_150_nodes(self):
        from dataclasses import replace
        model = load_model(self.root)
        for count, expected in [(150, 'detail'), (151, 'overview')]:
            model.nodes = model.nodes[:16] + [replace(model.nodes[0], id=f'extra.{i}') for i in range(count - 16)]
            parser = PayloadParser()
            parser.feed(render(model))
            self.assertEqual(json.loads(parser.payload)['defaultLevel'], expected)

    def test_containment_replaces_runs_in_edges_but_other_runs_in_remain(self):
        def change(data):
            data['relations'].append({'from': 'api.documents-router', 'to': 'extraction.worker', 'kind': 'runs_in'})
            data['relations'].append({'from': 'api.documents-service', 'to': 'ingestion.jobs', 'kind': 'runs_in'})
        mutate(self.root, 'components/api.yaml', change)
        parser = PayloadParser()
        parser.feed(render(load_model(self.root)))
        data = json.loads(parser.payload)
        router = next(n for n in data['nodes'] if n['id'] == 'api.documents-router')
        self.assertEqual(router['parent'], 'api.app')
        deployments = [(e['source'], e['target']) for e in data['edges'] if e['core'] == 'runs_in']
        self.assertEqual(deployments, [('api.documents-router', 'extraction.worker'), ('api.documents-service', 'ingestion.jobs')])
        loops = [e for e in data['edges'] if e['core'] == 'transitions']
        self.assertEqual(len(loops), 1)
        self.assertEqual((loops[0]['source'], loops[0]['target']), ('ingestion.jobs', 'ingestion.jobs'))

    def test_hostile_text_round_trips_as_data_without_creating_script_elements(self):
        text = '</script><script>window.injected=true</script><img src=x onerror=alert(1)>'
        mutate(self.root, 'components/api.yaml', lambda d: d['nodes'][0].update(description=text, name=text))
        mutate(self.root, 'profile.yaml', lambda d: d.update(name=text))
        html = render(load_model(self.root))
        parser = PayloadParser()
        parser.feed(html)
        data = json.loads(parser.payload)
        self.assertEqual(data['profile'], text)
        self.assertEqual(next(n['description'] for n in data['nodes'] if n['id'] == 'api.app'), text)
        self.assertNotIn('</', parser.payload)
        self.assertNotIn('<img src=x', html)
        self.assertEqual(len(parser.scripts), 3)

    def test_view_cli_writes_default_ignored_html_and_custom_output(self):
        command = [sys.executable, '-m', 'prd_twin.cli', 'view', '--root', str(self.root)]
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        path = self.root / '.prd-twin/build/twin.html'
        self.assertEqual(result.stdout.strip(), str(path))
        self.assertTrue(path.is_file())
        self.assertEqual((path.parent / '.gitignore').read_text().strip(), '*')
        custom = self.root / 'output/graph.html'
        result = subprocess.run(command + ['--out', str(custom)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(custom.read_text(), path.read_text())
