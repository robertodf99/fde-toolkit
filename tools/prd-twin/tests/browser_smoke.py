"""Optional real-browser regression: uv run --with playwright python tests/browser_smoke.py."""

import argparse
import json
from pathlib import Path
import tempfile
import time

from playwright.sync_api import sync_playwright

from helpers import copy_example, large_example
from prd_twin.graph import graph_data, project, select_nodes
from prd_twin.model import load_model, Edge, Requirement
from prd_twin.view import render


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--screenshots', type=Path)
    parser.add_argument('--channel', default='chrome', help='Installed browser channel (default: chrome)')
    args = parser.parse_args()
    if args.screenshots:
        args.screenshots.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temp, sync_playwright() as playwright:
        root = Path(temp)
        browser = playwright.chromium.launch(channel=args.channel, headless=True)
        page = browser.new_page(viewport={'width': 1600, 'height': 1050})
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))

        def screenshot(filename):
            # Let the canvas finish repainting after a synchronous layout/fit.
            page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
            page.screenshot(path=str(args.screenshots / filename), full_page=True)

        def parity(model, requirement=None, module=None, overview=False, flow=True):
            expected = project(graph_data(model), select_nodes(model, requirement, module), overview, flow)
            actual = page.evaluate("""() => ({nodes: cy.nodes().map(n => n.id()).sort(),
                edges: cy.edges().map(e => [e.data('source'), e.data('target'), e.data('kind')]).sort()})""")
            assert actual['nodes'] == sorted(n['id'] for n in expected['nodes'])
            assert actual['edges'] == sorted([e['source'], e['target'], e['kind']] for e in expected['edges'])
            assert page.evaluate("cy.nodes().every(n => Number.isFinite(n.position('x')) && Number.isFinite(n.position('y')))")
            assert page.evaluate("""() => {
                const box = cy.nodes().renderedBoundingBox(), pan = cy.pan();
                return [box.x1, box.y1, box.x2, box.y2, pan.x, pan.y, cy.zoom()].every(Number.isFinite)
                  && box.w > 0 && box.h > 0 && box.x2 > 0 && box.y2 > 0
                  && box.x1 < cy.width() && box.y1 < cy.height();
            }"""), 'Graph is outside the viewport or has invalid rendered bounds'
            if overview:
                assert page.locator('#status').inner_text().startswith(str(len(expected['nodes'])) + ' nodes · ')
                assert page.evaluate("""cy.edges().every(edge => {
                    const source = edge.source().position(), target = edge.target().position(), middle = edge.midpoint();
                    return Math.abs((target.x - source.x) * (middle.y - source.y)
                      - (target.y - source.y) * (middle.x - source.x)) > 1;
                })"""), 'Overview edges must be curved; routing may cross intermediate nodes'
                boxes = page.evaluate("cy.nodes().map(n => n.renderedBoundingBox({includeLabels: false}))")
                assert not any(a['x1'] < b['x2'] and b['x1'] < a['x2'] and a['y1'] < b['y2'] and b['y1'] < a['y2']
                               for i, a in enumerate(boxes) for b in boxes[i + 1:]), 'Overview nodes overlap'

        for name, model in [('example', load_model(copy_example(root / 'example'))),
                            ('large', load_model(large_example(root / 'large')))]:
            html = root / (name + '.html')
            html.write_text(render(model))
            start = time.monotonic()
            page.goto(html.as_uri(), timeout=20000)
            page.wait_for_function("typeof cy !== 'undefined' && cy && cy.nodes().length > 0")
            assert page.get_by_label('Downstream flow', exact=True).count() == 1
            assert page.get_by_label('Downstream flow', exact=True).is_checked()
            default = 'overview' if name == 'large' else 'detail'
            assert page.get_by_label('Level', exact=True).input_value() == default
            parity(model, overview=default == 'overview')
            page.get_by_label('Level', exact=True).select_option('overview')
            parity(model, overview=True)
            if args.screenshots:
                filename = 'view-overview.png' if name == 'large' else 'view.png'
                screenshot(filename)
            page.get_by_label('Level', exact=True).select_option('detail')
            parity(model)
            # Filtering always switches from Overview to Detail.
            page.get_by_label('Level', exact=True).select_option('overview')
            page.get_by_label('Requirement', exact=True).select_option('F1')
            assert page.get_by_label('Level', exact=True).input_value() == 'detail'
            parity(model, requirement='F1')
            if args.screenshots and name == 'example':
                screenshot('view-flow.png')
            page.get_by_label('Downstream flow', exact=True).uncheck()
            parity(model, requirement='F1', flow=False)
            page.get_by_label('Downstream flow', exact=True).check()
            parity(model, requirement='F1')
            page.get_by_label('Level', exact=True).select_option('overview')
            parity(model, requirement='F1', overview=True)
            page.get_by_label('Downstream flow', exact=True).uncheck()
            parity(model, requirement='F1', overview=True, flow=False)
            page.get_by_label('Downstream flow', exact=True).check()
            page.get_by_label('Module', exact=True).select_option('M1')
            assert page.get_by_label('Level', exact=True).input_value() == 'detail'
            parity(model, module='M1')
            page.get_by_label('Downstream flow', exact=True).uncheck()
            page.get_by_role('button', name='Reset filters').click()
            assert page.get_by_label('Downstream flow', exact=True).is_checked()
            assert page.get_by_label('Level', exact=True).input_value() == default
            parity(model, overview=default == 'overview')
            assert time.monotonic() - start < 20, 'Layout/interactions exceeded the smoke budget'
            print(f'{name}: defaults, levels, filters, parity and finite positions passed in {time.monotonic() - start:.2f}s')

        # A context-only parent must not introduce this extra edge in filtered HTML.
        model = load_model(root / 'example')
        model.edges.append(Edge('api.app', 'ingestion.jobs', 'triggers', 'triggers', 'test'))
        html.write_text(render(model))
        page.goto(html.as_uri())
        page.get_by_label('Requirement', exact=True).select_option('F1')
        parity(model, requirement='F1')
        model.requirements.append(Requirement('EMPTY', 'M1', 'No realization yet', 'Implementation is still pending.', [], 'test'))
        html.write_text(render(model))
        page.goto(html.as_uri())
        page.get_by_label('Requirement', exact=True).select_option('EMPTY')
        assert 'Implementation is still pending.' in page.locator('#detail-description').inner_text()
        assert 'No realizing components are declared for this selection.' in page.locator('#detail-description').inner_text()
        page.get_by_label('Level', exact=True).select_option('overview')
        assert page.locator('#status').inner_text() == '0 nodes · 0 connections'
        assert 'Implementation is still pending.' in page.locator('#detail-description').inner_text()
        assert 'No infrastructure nodes are visible for this selection.' in page.locator('#detail-description').inner_text()
        model.requirements.append(Requirement('PROMPT', 'M1', 'Prompt-only requirement', 'Prompt-only change.', ['extraction.prompt'], 'test'))
        html.write_text(render(model))
        page.goto(html.as_uri())
        page.get_by_label('Requirement', exact=True).select_option('PROMPT')
        assert page.evaluate('cy.nodes().length') == 1
        assert page.locator('#detail-description').inner_text() == 'Prompt-only change.'
        page.get_by_label('Level', exact=True).select_option('overview')
        assert page.evaluate('cy.nodes().length') == 0
        assert 'Prompt-only change.' in page.locator('#detail-description').inner_text()
        assert 'No infrastructure nodes are visible for this selection.' in page.locator('#detail-description').inner_text()
        if args.screenshots:
            screenshot('view-empty.png')
        model.requirements.extend([
            Requirement('UI', 'M1', 'Invoice editor', '', [], 'test', scope='ui'),
            Requirement('GAP', 'M1', 'Missing integration', '', [], 'test', scope='gap'),
            Requirement('OLD', 'M1', 'Previous design', '', ['api.documents-router'], 'test', scope='superseded')])
        html.write_text(render(model))
        page.goto(html.as_uri())
        for id, scope in [('UI', 'ui'), ('GAP', 'gap'), ('OLD', 'superseded'), ('F1', 'architecture')]:
            page.get_by_label('Requirement', exact=True).select_option(id)
            assert 'Scope: ' + scope in page.locator('#detail-kind').inner_text()
        page.evaluate("cy.getElementById('api.documents-router').emit('tap')")
        assert 'Scope: superseded' in page.locator('#requirements').inner_text()
        if args.screenshots:
            screenshot('view-scope.png')
        # Same hand-checked fixture as the CI-safe Python contract test.
        fixture = json.loads((Path(__file__).parent / 'fixtures/projection.json').read_text())
        for case in [fixture] + fixture['flow_cases']:
            for level in ['detail', 'overview']:
                for flow in [True, False]:
                    actual = page.evaluate("""({fixture, level, flow}) => {
                        twin.nodes = fixture.data.nodes; twin.edges = fixture.data.edges;
                        byId.clear(); twin.nodes.forEach(node => byId.set(node.id, node));
                        const result = projectGraph(new Set(fixture.selected), level === 'overview', flow);
                        return {nodes: result.nodes.map(node => node.id).sort(),
                            edges: result.edges.map(edge => [edge.source, edge.target, edge.kind]).sort()};
                    }""", {'fixture': case, 'level': level, 'flow': flow})
                    expected = case['expected'] if flow else case.get('no_flow', case['expected'])
                    assert actual == expected[level], (case.get('name', 'base'), level, flow)
        print('Shared projection contract fixture passed in JavaScript.')
        assert not errors, errors
        browser.close()


if __name__ == '__main__':
    main()
