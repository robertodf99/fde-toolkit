"""Behavior checks for the filename-only skill reference helper."""

import copy
import json
from pathlib import Path
import random
import runpy
import subprocess
import sys
import unittest

HELPER = Path(__file__).resolve().parents[1] / 'skills/prd-twin-index/references/grouping.py'


class FlatPrefixTests(unittest.TestCase):
    def setUp(self):
        self.api = runpy.run_path(str(HELPER))

    def families(self):
        return {name: ['services/flat/{}-{:02}.py'.format(name, i) for i in range(count)]
                for name, count in [('alpha', 25), ('beta-report', 20), ('beta-sync', 5),
                                    ('gamma-x', 2), ('get-epsilon', 8), ('delta-blue', 15), ('delta-red', 30)]}

    def test_exact_base_and_recursive_extension_groups_and_leftovers(self):
        families = self.families()
        base = [path for name in ('alpha', 'beta-report', 'beta-sync', 'gamma-x', 'get-epsilon')
                for path in families[name]]
        extension = families['delta-blue'] + families['delta-red']
        self.assertEqual((len(base), len(extension)), (60, 45))
        expected = [
            dict(name='flat-alpha', prefix=['alpha'], count=25, paths=families['alpha']),
            dict(name='flat-beta', prefix=['beta'], count=25, paths=families['beta-report'] + families['beta-sync']),
            dict(name='flat-delta-blue', prefix=['delta', 'blue'], count=15, paths=families['delta-blue']),
            dict(name='flat-delta-red', prefix=['delta', 'red'], count=30, paths=families['delta-red']),
            dict(name='flat-epsilon', prefix=['epsilon'], count=8, paths=families['get-epsilon']),
        ]
        for paths, groups in ((base, expected[:2] + expected[4:]), (base + extension, expected)):
            result = self.api['group_flat_modules'](paths)
            self.assertEqual(result['groups'], groups)
            self.assertEqual(result['individuals'], families['gamma-x'])
            covered = [path for group in result['groups'] for path in group['paths']] + result['individuals']
            self.assertEqual(sorted(covered), sorted(paths))
            self.assertEqual(len(covered), len(set(covered)))
        shuffled = base + extension
        random.Random(7).shuffle(shuffled)
        self.assertEqual(self.api['group_flat_modules'](shuffled), self.api['group_flat_modules'](base + extension))
        self.assertEqual(self.api['group_flat_modules'](shuffled + shuffled[:3]),
                         self.api['group_flat_modules'](shuffled))
        result = subprocess.run([sys.executable, str(HELPER)], input=json.dumps({'paths': shuffled}),
                                text=True, capture_output=True, check=True)
        self.assertEqual(json.loads(result.stdout), self.api['group_flat_modules'](shuffled))

    def test_tokenization_and_generic_leading_tokens(self):
        tokens = self.api['filename_tokens']
        for path in ('flat/alphaReport.test.ts', 'flat/alpha_report_spec.py',
                     'flat/alpha.report.spec.ts', 'flat/alphaReportSpec.ts'):
            self.assertEqual(tokens(path), ('alpha', 'report'))
        self.assertEqual(tokens('flat/getHTTPReport.py'), ('http', 'report'))
        stop = 'index-main-utils-util-helpers-common-types-get-set-create-update-delete-list-handle-use'
        self.assertEqual(tokens('flat/' + stop + '-alphaReport.py'), ('alpha', 'report'))
        self.assertEqual(tokens('flat/' + stop + '.py'), ())

    def test_groups_split_until_a_qualifying_prefix_or_individual_remains(self):
        paths = ['flat/omega-batch-push-{:02}.py'.format(i) for i in range(25)]
        paths += ['flat/omega-batch-pull-{:02}.py'.format(i) for i in range(20)]
        result = self.api['group_flat_modules'](paths)
        self.assertEqual([(g['name'], g['count']) for g in result['groups']],
                         [('flat-omega-batch-pull', 20), ('flat-omega-batch-push', 25)])
        self.assertEqual(result['individuals'], [])
        numbered = ['flat/worker_{:02}.py'.format(i) for i in range(41)]
        self.assertEqual(self.api['group_flat_modules'](numbered), {'groups': [], 'individuals': numbered})
        self.assertEqual(self.api['group_flat_modules'](paths[:40]), {'groups': [], 'individuals': sorted(paths[:40])})

    def test_update_matches_existing_prefix_without_resplitting_at_41(self):
        paths = ['flat/alpha-{:02}.py'.format(i) for i in range(40)]
        paths += ['flat/beta-{:02}.py'.format(i) for i in range(3)]
        groups = self.api['group_flat_modules'](paths)['groups']
        before = copy.deepcopy(groups)
        name = self.api['matching_group']('flat/get-alpha-new.py', groups)
        self.assertEqual(name, 'flat-alpha')
        self.assertEqual(next(g['count'] for g in groups if g['name'] == name) + 1, 41)
        self.assertEqual(groups, before)
        self.assertIsNone(self.api['matching_group']('flat/gamma-new.py', groups))
        self.assertIsNone(self.api['matching_group']('other/alpha-new.py', groups))
        result = subprocess.run([sys.executable, str(HELPER)],
                                input=json.dumps({'path': 'flat/alpha-new.py', 'groups': groups}),
                                text=True, capture_output=True, check=True)
        self.assertEqual(json.loads(result.stdout), 'flat-alpha')

    def test_exact_minimum_and_maximum_group_sizes(self):
        paths = ['flat/alpha-{:02}.py'.format(i) for i in range(40)]
        paths += ['flat/beta-{:02}.py'.format(i) for i in range(3)]
        paths += ['flat/gamma-{:02}.py'.format(i) for i in range(2)]
        result = self.api['group_flat_modules'](paths)
        self.assertEqual([(group['name'], group['count']) for group in result['groups']],
                         [('flat-alpha', 40), ('flat-beta', 3)])
        self.assertEqual(result['individuals'], ['flat/gamma-00.py', 'flat/gamma-01.py'])

    def test_rejects_mixed_directories_and_reports_ambiguous_names(self):
        group = self.api['group_flat_modules']
        self.assertEqual(group([]), {'groups': [], 'individuals': []})
        with self.assertRaises(ValueError):
            group(['flat/alpha.py', 'other/alpha.py'])
        paths = ['alpha-{:02}.py'.format(i) for i in range(25)]
        paths += ['beta-{:02}.py'.format(i) for i in range(20)]
        with self.assertRaises(ValueError):
            group(paths)
        self.assertEqual([item['name'] for item in group(paths, directory='RootServices')['groups']],
                         ['root-services-alpha', 'root-services-beta'])
        groups = group(['flat/' + path for path in paths])['groups']
        with self.assertRaises(ValueError):
            self.api['matching_group']('flat/alpha-new.py', groups + [copy.deepcopy(groups[0])])
