from pathlib import Path
import tempfile
import json
import unittest

from helpers import copy_example, large_example
from prd_twin.check import check
from prd_twin.graph import graph_data, project, select_nodes
from prd_twin.model import load_model, Edge


class ProjectionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = copy_example(Path(temp.name) / 'repo')
        self.model = load_model(self.root)

    def test_overview_lifts_components_drops_self_edges_and_keeps_only_core_infrastructure(self):
        overview = project(graph_data(self.model), overview=True)
        self.assertEqual(len(overview['nodes']), 9)
        self.assertEqual(len(overview['edges']), 10)
        self.assertTrue(all(n['core'] in {'Deployable', 'Queue', 'DataStore', 'External'} for n in overview['nodes']))
        self.assertTrue(all('parent' not in n for n in overview['nodes']))
        self.assertTrue(all(e['source'] != e['target'] for e in overview['edges']))
        self.assertIn(('extraction.worker', 'extraction.ocr'), {(e['source'], e['target']) for e in overview['edges']})

    def test_overview_aggregates_by_direction_with_distinct_kinds_and_total_count(self):
        self.model.edges += [
            Edge('api.documents-router', 'ingestion.blobs', 'reads', 'reads', 'test'),
            Edge('api.documents-service', 'ingestion.blobs', 'reads', 'reads', 'test'),
            Edge('ingestion.blobs', 'api.documents-service', 'reads', 'reads', 'test')]
        overview = project(graph_data(self.model), overview=True)
        edge = next(e for e in overview['edges'] if (e['source'], e['target']) == ('api.app', 'ingestion.blobs'))
        self.assertEqual(edge['kinds'], ['reads', 'writes'])
        self.assertEqual(edge['count'], 3)
        self.assertEqual(edge['kind'], 'reads, writes (3)')
        reverse = next(e for e in overview['edges'] if (e['source'], e['target']) == ('ingestion.blobs', 'api.app'))
        self.assertEqual(reverse['count'], 1)

    def test_filter_parents_are_context_only_and_do_not_add_edges(self):
        self.model.edges.append(Edge('api.app', 'ingestion.jobs', 'triggers', 'triggers', 'test'))
        data = graph_data(self.model)
        selected = select_nodes(self.model, requirement='F1')
        detail = project(data, selected)
        self.assertIn('api.app', {n['id'] for n in detail['nodes']})
        self.assertNotIn('triggers', {e['kind'] for e in detail['edges']})
        selected.add('api.app')
        self.assertIn('triggers', {e['kind'] for e in project(data, selected)['edges']})
        filtered_overview = project(data, select_nodes(self.model, requirement='F1'), overview=True, flow=False)
        self.assertEqual({n['id'] for n in filtered_overview['nodes']}, {'api.app', 'ingestion.jobs', 'ingestion.blobs'})
        self.assertEqual(len(filtered_overview['edges']), 2)
        self.assertEqual(project(data, set(), overview=True), {'nodes': [], 'edges': []})

    def test_hosted_queue_remains_a_queue_and_consumers_do_not_target_its_host(self):
        self.model.edges.append(Edge('ingestion.jobs', 'api.app', 'runs_in', 'runs_in', 'test'))
        overview = project(graph_data(self.model), overview=True)
        self.assertIn('ingestion.jobs', {node['id'] for node in overview['nodes']})
        consumes = [(edge['source'], edge['target']) for edge in overview['edges'] if 'consumes' in edge['kinds']]
        self.assertEqual(consumes, [('extraction.worker', 'ingestion.jobs')])

    def test_projection_contract_fixture_has_the_expected_detail_and_overview(self):
        fixture = json.loads((Path(__file__).parent / 'fixtures/projection.json').read_text())
        for level in ['detail', 'overview']:
            with self.subTest(level=level):
                result = project(fixture['data'], fixture['selected'], overview=level == 'overview')
                summary = {'nodes': sorted(node['id'] for node in result['nodes']),
                           'edges': sorted([edge['source'], edge['target'], edge['kind']] for edge in result['edges'])}
                self.assertEqual(summary, fixture['expected'][level])
                if level == 'overview':
                    self.assertTrue(all('parent' not in node for node in result['nodes']))

    def test_downstream_queue_flow_contract_and_no_flow(self):
        fixture = json.loads((Path(__file__).parent / 'fixtures/projection.json').read_text())
        for case in fixture['flow_cases']:
            for level in ['detail', 'overview']:
                for flow in [True, False]:
                    with self.subTest(case=case['name'], level=level, flow=flow):
                        result = project(case['data'], case['selected'], overview=level == 'overview', flow=flow)
                        summary = {'nodes': sorted(node['id'] for node in result['nodes']),
                                   'edges': sorted([e['source'], e['target'], e['kind']] for e in result['edges'])}
                        self.assertEqual(summary, case['expected' if flow else 'no_flow'][level])
            # A selected queue alone does not imply an enqueue from the slice.
            result = project(case['data'], ['q1'])
            self.assertEqual({n['id'] for n in result['nodes']}, {'q1', 'api'})

    def test_large_manifest_reduces_1027_nodes_and_4400_edges_to_a_small_overview(self):
        with tempfile.TemporaryDirectory() as temp:
            model = load_model(large_example(Path(temp) / 'large'))
            self.assertEqual(check(model), [])
            self.assertEqual((len(model.nodes), len(model.edges)), (1027, 4400))
            data = graph_data(model)
            self.assertEqual(len(project(data)['nodes']), 1027)
            self.assertEqual(len(project(data)['edges']), 3400)
            overview = project(data, overview=True)
            self.assertEqual((len(overview['nodes']), len(overview['edges'])), (27, 144))
            self.assertEqual(sum(e['count'] for e in overview['edges']), 2410)
