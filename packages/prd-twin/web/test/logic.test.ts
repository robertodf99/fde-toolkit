import { describe, expect, it } from 'vitest';
import { filterGraph, radius, collisionRadius, dashPattern, flowEdge, flowFrame, visibleAreas, areaAnchors, flowsThrough, fitCamera, panCamera, truncate, overlaps } from '../src/graph/logic';
import type { TwinNode, Edge, FlowStep } from '../src/data';
const n = (id: string, extra = {}): TwinNode => ({ id, name: id, kind: 'Component', core: 'Component', domain: null, description: '', x: 0, y: 0, degree: 0, label: id, labelWidth: 0, ...extra });
const a = n('a', {technology: 'PostgreSQL'}), b = n('b'), c = n('c');
const edge: Edge = {source: a, target: b, kind: 'invoke', core: 'calls'};
const step: FlowStep = {from: 'a', to: 'b', kind: 'invoke', core: 'calls', label: 'Call'};
describe('graph logic parity', () => {
  it('filters case-insensitive name, id and technology; hidden nodes exert no links', () => {
    expect(filterGraph([a,b,c], [edge], new Set(), new Set(), 'PoStGrEsQl').nodes.map(n=>n.id)).toEqual(['a']);
    const result = filterGraph([a,b,c], [edge], new Set(), new Set(), '');
    expect(result.nodes.map(n=>n.degree)).toEqual([1,1,0]);
    expect([...result.neighbours.get('a')!]).toEqual(['a','b']);
    expect(filterGraph([a,b], [edge], new Set(['Component']), new Set(), '').edges).toEqual([]);
    expect(filterGraph([a,b], [edge], new Set(), new Set(['invoke']), '').edges).toEqual([]);
  });
  it('sizes visible degrees and leaves bounded label clearance', () => {
    expect(radius({...a, degree: 0}, 'degree', 0, 4)).toBe(4);
    expect(radius({...a, degree: 4}, 'degree', 0, 4)).toBe(21);
    expect(radius(a, 'uniform', 0, 4)).toBe(5);
    expect(collisionRadius({...a,labelWidth:400}, 5, 25)).toBe(100);
    expect(collisionRadius({...a,labelWidth:400}, 5, 100)).toBe(45);
    expect(dashPattern('part_of')).toEqual([1,3]);
    expect(dashPattern('realized_by')).toEqual([8,4]);
  });
  it('resolves flow by direction and core, not alias', () => {
    expect(flowEdge(step, [edge])).toBe(edge);
    expect(flowEdge({...step, from:'b',to:'a'}, [edge])).toBeUndefined();
    expect(flowEdge({...step, core:'writes'}, [edge])).toBeUndefined();
  });
  it('groups directions and kinds, resolves once and emphasises only drawn endpoints', () => {
    const reverse = {...edge, source:b,target:a,kind:'reads',core:'reads'};
    const steps = [step, {...step,from:'b',to:'a',kind:'reads',core:'reads'}, {...step,to:'missing'}];
    let count = 0;
    const f = flowFrame(steps, null, [edge, reverse], s => {count++; return flowEdge(s,[edge,reverse]);});
    expect(count).toBe(3);
    expect([...f.badges.values()].map(b=>b.positions)).toEqual([[1,2]]);
    expect([...f.nodeIds]).toEqual(['a','b']);
    const hidden = flowFrame(steps, 2, [edge,reverse]);
    expect(hidden.nodeIds.size).toBe(0);
    expect(hidden.earlier.size).toBe(2);
  });
  it('clouds require two members and anchors keep the original circle', () => {
    const areas = areaAnchors([{id:'one',name:'One',colour:'#ffffff'}], 25);
    expect(areas.get('one')!.y).toBe(-425);
    expect(visibleAreas([n('x',{area:'one'})], areas, true).size).toBe(0);
    expect(visibleAreas([n('x',{area:'one'}),n('y',{area:'one'})], areas, true).size).toBe(1);
    expect(visibleAreas([n('x',{area:'one'}),n('y',{area:'one'})], areas, false).size).toBe(0);
  });
  it('finds visible requirement flows with touching positions', () => {
    const r = n('FR-1',{core:'Requirement',flow:[step,{...step,from:'b',to:'c'}]});
    expect(flowsThrough(b,[a,b,r]).map(r=>r.positions)).toEqual([[0,1]]);
    expect(flowsThrough(r,[r])).toEqual([]);
  });
  it('fits inside docks, clamps zoom, pans without zooming, leaves empty flows still', () => {
    expect(fitCamera([], ()=>5,1280,900,232,330)).toBeNull();
    const camera=fitCamera([n('a',{x:-100}),n('b',{x:100})],()=>5,1280,900,232,330)!;
    expect(camera.scale).toBe(2);
    expect(camera.tx).toBe(591);
    expect(fitCamera([n('a',{x:-100000}),n('b',{x:100000})],()=>5,1280,900,232,330)!.scale).toBe(.08);
    expect(panCamera(a,n('b',{x:200}),.5,1280,900,232,330)).toEqual({scale:.5,tx:541,ty:450});
  });
  it('truncates labels and rejects only overlapping boxes', () => {
    expect(truncate('x'.repeat(37))).toBe('x'.repeat(35)+'…');
    expect(overlaps({left:0,right:10,top:0,bottom:10},{left:9,right:20,top:9,bottom:20})).toBe(true);
    expect(overlaps({left:0,right:10,top:0,bottom:10},{left:10,right:20,top:0,bottom:10})).toBe(false);
  });
});
it('fits and pans in the viewport above a bottom obstruction',()=>{
  const nodes=[n('a',{y:-500}),n('b',{y:500})];
  const camera=fitCamera(nodes,()=>5,1280,900,232,330,400)!;
  expect(camera.ty).toBe(250);
  expect(nodes.every(n=>n.y*camera.scale+camera.ty-5*camera.scale>=0&&n.y*camera.scale+camera.ty+5*camera.scale<=500)).toBe(true);
  expect(panCamera(a,n('b',{x:200}),.5,1280,900,232,330,400)).toEqual({scale:.5,tx:541,ty:250});
});
