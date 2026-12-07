from pathlib import Path
import tempfile
import unittest

from helpers import copy_fixture, mutate
from prd_twin.graph import graph_data, project, select_nodes
from prd_twin.model import load_model, Edge


class ProjectionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = copy_fixture(Path(temp.name) / 'repo')
        self.model = load_model(self.root)

    def test_overview_lifts_components_and_aggregates_directed_edges(self):
        self.model.edges += [
            Edge('web.router', 'data.blobs', 'reads', 'reads', 'test'),
            Edge('web.handler', 'data.blobs', 'reads', 'reads', 'test'),
            Edge('data.blobs', 'web.handler', 'reads', 'reads', 'test')]
        overview = project(graph_data(self.model), overview=True)
        self.assertTrue(all(n['core'] in {'Deployable', 'Queue', 'DataStore', 'External'} for n in overview['nodes']))
        self.assertTrue(all('parent' not in n for n in overview['nodes']))
        self.assertTrue(all(e['source'] != e['target'] for e in overview['edges']))
        edges = {(e['source'], e['target']): e for e in overview['edges']}
        self.assertIn(('worker.worker', 'worker.converter'), edges)
        self.assertEqual(edges['web.api', 'data.blobs']['kinds'], ['reads', 'writes'])
        self.assertEqual(edges['web.api', 'data.blobs']['count'], 3)
        self.assertEqual(edges['web.api', 'data.blobs']['kind'], 'reads, writes (3)')
        self.assertEqual(edges['data.blobs', 'web.api']['count'], 1)

    def test_requirement_starts_with_logic_and_keeps_queue_flow_as_context(self):
        selected = select_nodes(self.model, requirement='FR-1')
        self.assertEqual(selected, {'web.router', 'web.handler'})
        data = graph_data(self.model)
        nodes = {node['id']: node for node in data['nodes']}
        self.assertEqual(nodes['data.jobs']['requirements'], [])
        self.assertEqual(nodes['data.store']['requirements'], [])
        explicit = project(data, selected, flow=False)
        self.assertEqual({node['id'] for node in explicit['nodes']},
                         {'web.router', 'web.handler', 'web.api'})
        flow = project(data, selected)
        self.assertIn('data.jobs', {node['id'] for node in flow['nodes']})
        self.assertTrue(any(edge['source'] == 'web.handler' and edge['target'] == 'data.jobs'
                            and edge['core'] == 'enqueues' for edge in flow['edges']))

    def test_containment_replaces_only_the_chosen_valid_runs_in_edge(self):
        self.model.edges += [
            Edge('web.router', 'worker.worker', 'runs_in', 'runs_in', 'test'),
            Edge('web.handler', 'data.jobs', 'runs_in', 'runs_in', 'test'),
            Edge('web.api', 'web.router', 'calls', 'calls', 'test')]
        data = graph_data(self.model)
        router = next(n for n in data['nodes'] if n['id'] == 'web.router')
        self.assertEqual(router['parent'], 'web.api')
        deployments = [(e['source'], e['target']) for e in data['edges'] if e['core'] == 'runs_in']
        self.assertEqual(deployments, [('web.router', 'worker.worker'), ('web.handler', 'data.jobs')])
        detail = project(data, {'web.router'}, flow=False)
        self.assertEqual({n['id'] for n in detail['nodes']}, {'web.router', 'web.api'})
        self.assertEqual(detail['edges'], [])

    def test_context_is_one_hop_from_realizers_and_never_starts_flow(self):
        self.model.edges += [
            Edge('worker.processing', 'data.jobs', 'reads', 'reads', 'test'),
            Edge('worker.processing', 'sync.service', 'calls', 'calls', 'test'),
            Edge('worker.processing', 'web.api', 'calls', 'calls', 'test'),
            Edge('worker.converter-api', 'sync.external-api', 'http_call', 'calls', 'test'),
            Edge('worker.converter-api', 'data.jobs', 'enqueues', 'enqueues', 'test'),
            Edge('data.jobs', 'data.jobs', 'enqueues', 'enqueues', 'test'),
            Edge('sync.service', 'data.jobs', 'consumes', 'consumes', 'test'),
            Edge('data.store', 'sync.external-api', 'calls', 'calls', 'test')]
        data = graph_data(self.model)
        selected = select_nodes(self.model, requirement='FR-3')
        self.assertEqual(selected, {'worker.processing'})
        detail = project(data, selected)
        self.assertEqual({node['id'] for node in detail['nodes']}, {
            'worker.processing', 'worker.worker', 'worker.converter-api', 'worker.converter',
            'worker.prompt', 'worker.model', 'data.blobs', 'data.store', 'data.jobs'})
        self.assertTrue(any(edge['source'] == 'worker.processing'
                            and edge['target'] == 'worker.converter-api'
                            and edge['core'] == 'calls' for edge in detail['edges']))
        self.assertEqual({node['id'] for node in project(data, selected, overview=True)['nodes']},
                         {'worker.worker', 'worker.converter', 'worker.model',
                          'data.blobs', 'data.store', 'data.jobs'})
        self.assertEqual({node['id'] for node in project(data, selected, flow=False)['nodes']},
                         {'worker.processing', 'worker.worker'})

    def test_realizing_entrypoint_gets_direct_resource_context_without_realization(self):
        self.model.edges.append(Edge('web.router', 'sync.external-api', 'http_call', 'calls', 'test'))
        data = graph_data(self.model)
        selected = select_nodes(self.model, requirement='FR-1')
        nodes = {node['id']: node for node in project(data, selected)['nodes']}
        self.assertIn('sync.external-api', nodes)
        self.assertEqual(nodes['sync.external-api']['requirements'], [])
        self.assertNotIn('sync.external-api', selected)

    def test_downstream_queue_flow_follows_multiple_hops_and_stops_at_cycles(self):
        def change(data):
            data['nodes'].append({'id': 'worker.followup', 'kind': 'table_queue', 'name': 'Follow-up queue', 'description': ''})
            data['relations'].extend([
                {'from': 'worker.worker', 'to': 'worker.followup', 'kind': 'enqueues'},
                {'from': 'sync.service', 'to': 'worker.followup', 'kind': 'consumes'},
                {'from': 'sync.service', 'to': 'data.jobs', 'kind': 'enqueues'}])
        mutate(self.root, 'components/worker.yaml', change)
        model = load_model(self.root)
        data = graph_data(model)
        selected = select_nodes(model, requirement='FR-1')
        for overview in (False, True):
            with self.subTest(overview=overview):
                result = project(data, selected, overview=overview)
                ids = {n['id'] for n in result['nodes']}
                self.assertIn('worker.worker', ids)
                self.assertIn('worker.followup', ids)
                self.assertIn('sync.job' if overview else 'sync.service', ids)
                self.assertNotIn('sync.external-api', ids)  # Calls do not expand the slice.
                without = project(data, selected, overview=overview, flow=False)
                self.assertNotIn('worker.worker', {n['id'] for n in without['nodes']})
                producer = 'web.api' if overview else 'web.handler'
                self.assertTrue(any(e['source'] == producer and e['target'] == 'data.jobs'
                                    for e in result['edges']))
        queue_only = project(data, {'data.jobs'})
        self.assertEqual({n['id'] for n in queue_only['nodes']}, {'data.jobs'})
