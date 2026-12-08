import { expect, it } from 'vitest';
import { draw, type DrawState } from '../src/graph/draw';
import type { TwinNode, Edge } from '../src/data';
const n=(id:string,x:number):TwinNode=>({id,name:id,kind:'Component',core:'Component',domain:null,description:'',x,y:0,degree:1,label:id,labelWidth:10});
function fixture() {
  const nodes=[n('a',0),n('b',200),n('c',400),n('d',600),n('e',800)];
  const edges:Edge[]=nodes.slice(0,4).map((a,i)=>({source:a,target:nodes[i+1],core:'calls',kind:'calls'}));
  const records:{op:string;args:unknown[];alpha:number;fill:string;stroke:string;lineWidth:number}[]=[];
  const ctx=new Proxy({globalAlpha:1,fillStyle:'',strokeStyle:'',lineWidth:1,measureText:(text:string)=>({width:text.length*8,actualBoundingBoxLeft:0,actualBoundingBoxRight:10,actualBoundingBoxAscent:10,actualBoundingBoxDescent:2})}, {
    get(target,key) {if(key in target)return target[key as keyof typeof target];return (...args:unknown[])=>records.push({op:String(key),args,alpha:target.globalAlpha,fill:target.fillStyle,stroke:target.strokeStyle,lineWidth:target.lineWidth});},
    set(target,key,value){ Reflect.set(target,key,value);return true;}
  }) as unknown as CanvasRenderingContext2D;
  const state:DrawState={nodes,edges,areas:new Map(),showClouds:false,selected:null,hovered:null,neighbours:new Map(),flow:edges.map(e=>({from:e.source.id,to:e.target.id,core:e.core,kind:e.kind,label:'Call'})),flowPosition:null,query:'',scale:1,tx:0,ty:0,width:1280,height:900,dpr:1,sizing:'uniform',degreeMin:1,degreeMax:1,labelMode:'off',showArrows:false,data:{profile:'Test',nodes,edges:[],areas:[],colours:{Component:'#f00'},edgeColours:{calls:'#aaa'}}};
  return {state,ctx,records};
}
it('draws every whole-flow edge white with ordered badges and directional arrows',()=>{
  const {state,ctx,records}=fixture();draw(ctx,state);
  expect(records.filter(r=>r.op==='stroke'&&r.stroke==='#ffffff')).toHaveLength(4);
  expect(records.filter(r=>r.op==='fillText').map(r=>r.args[0])).toEqual(['1','2','3','4']);
  const tip=records.find(r=>r.op==='moveTo'&&r.args[0]===193)!;
  expect(tip).toBeDefined();
  const sides=records.filter(r=>r.op==='lineTo'&&Number(r.args[0])<193&&Number(r.args[0])>180);
  expect(sides).toHaveLength(2);
  expect(Math.abs(Number(sides[0].args[1]))).toBeGreaterThan(3);
});
it('groups badge positions across opposite directions and relation kinds',()=>{
  const {state,ctx,records}=fixture();
  state.edges.push({...state.edges[0],source:state.nodes[1],target:state.nodes[0],kind:'reads',core:'reads'});
  state.flow=[state.flow[0],{...state.flow[0],from:'b',to:'a',kind:'reads',core:'reads'}];
  draw(ctx,state);expect(records.filter(r=>r.op==='fillText').map(r=>r.args[0])).toEqual(['1, 2']);
});
it('dims earlier steps, skips hidden edges and obeys the arrow toggle outside a flow',()=>{
  const {state,ctx,records}=fixture();state.flowPosition=1;state.edges=state.edges.slice(0,1);draw(ctx,state);
  expect(records.filter(r=>r.op==='stroke')[0].alpha).toBe(.25);
  expect(records.filter(r=>r.op==='fillText')).toHaveLength(0);
  expect(records.filter(r=>r.op==='arc'&&r.args[2]===5).every(r=>r.alpha===.12)).toBe(true);
  records.length=0;state.flow=[];draw(ctx,state);expect(records.filter(r=>r.op==='closePath')).toHaveLength(0);
  records.length=0;state.showArrows=true;draw(ctx,state);expect(records.filter(r=>r.op==='closePath')).toHaveLength(1);
});
it('moves short-edge badges clear of arrowheads at minimum zoom',()=>{
  const {state,ctx,records}=fixture();state.nodes[1].x=20;state.scale=.08;state.flow=state.flow.slice(0,1);draw(ctx,state);
  const badge=records.find(r=>r.op==='fillText')!;
  expect(Number(badge.args[2])).toBeGreaterThan(150);
});
it('resolves each flow step once per draw even with many unrelated edges',()=>{
  const {state,ctx}=fixture();
  for(let i=0;i<250;i++)state.edges.push({source:state.nodes[0],target:state.nodes[4],kind:'reads',core:'reads'});
  const find=state.edges.find.bind(state.edges);let lookups=0;
  state.edges.find=((...args:Parameters<typeof find>)=>{lookups++;return find(...args);}) as typeof find;
  draw(ctx,state);expect(lookups).toBe(4);
});
it('scales highlighted arrowheads with large target nodes',()=>{
  const {state,ctx,records}=fixture();state.sizing='degree';state.degreeMin=0;state.degreeMax=4;state.nodes[1].degree=4;
  draw(ctx,state);
  const tipIndex=records.findIndex(r=>r.op==='moveTo'&&r.args[0]===177);
  expect(tipIndex).toBeGreaterThan(-1);
  const tip=records[tipIndex].args,side=records[tipIndex+1].args;
  expect(Math.hypot(Number(side[0])-Number(tip[0]),Number(side[1])-Number(tip[1]))).toBeGreaterThanOrEqual(21*.6);
});
it('prioritizes selected labels, suppresses overlaps, and skips off-screen labels',()=>{
  const {state,ctx,records}=fixture();state.flow=[];state.labelMode='always';state.selected=state.nodes[1];state.hovered=state.nodes[2];
  state.nodes.forEach(n=>{n.x=100;n.y=100;});
  draw(ctx,state);expect(records.filter(r=>r.op==='fillText').map(r=>r.args[0])).toEqual(['b']);
  records.length=0;state.nodes.forEach(n=>{n.x=-10000;});draw(ctx,state);
  expect(records.filter(r=>r.op==='fillText')).toHaveLength(0);
});
