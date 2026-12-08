import json
from pathlib import Path
import tempfile
import unittest
from browser import snapshot
from helpers import copy_fixture, mutate, sample_flow
from prd_twin.model import load_model
from prd_twin.view import render


class FrontendTimingTests(unittest.TestCase):
    def test_async_react_selection_flow_filter_and_escape(self):
        with tempfile.TemporaryDirectory() as directory:
            root = copy_fixture(Path(directory) / 'repo')
            mutate(root, 'requirements.yaml', lambda d: d['requirements'][0].update(flow=sample_flow()))
            result = snapshot(root, render(load_model(root)), """
twin.select('FR-1'); await settle();
$('tab-flow').click(); await settle();
document.querySelector('.flow-step[data-position="1"]').click(); await settle();
const step=$('flow-status').textContent;
const filter=[...document.querySelectorAll('#node-types .toggle')].find(row=>row.querySelector('.name').textContent==='Queue');
filter.click(); await settle();
const kept=$('flow-status').textContent;
document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape'})); await settle();
return {step,kept,selected:twin.state().selected};
""")
            self.assertEqual(result, dict(step='Step 2 of 4', kept='Step 2 of 4', selected=None))
