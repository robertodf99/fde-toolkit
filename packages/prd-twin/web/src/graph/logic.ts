import type { Area, Edge, FlowStep, TwinNode } from '../data';
export type Camera = {scale: number; tx: number; ty: number};
export type Box = {left: number; right: number; top: number; bottom: number};
export const truncate = (name: string) => name.length > 36 ? name.slice(0,35) + '…' : name;
export const overlaps = (a: Box, b: Box) => a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top;
export function filterGraph(allNodes: TwinNode[], allEdges: Edge[], hiddenNodes: Set<string>, hiddenEdges: Set<string>, text: string) {
  const query = text.trim().toLocaleLowerCase();
  const nodes = allNodes.filter(n => !hiddenNodes.has(n.core) && `${n.name} ${n.id} ${n.technology || ''}`.toLocaleLowerCase().includes(query));
  const visible = new Set(nodes.map(n => n.id));
  const edges = allEdges.filter(e => !hiddenEdges.has(e.kind) && visible.has(e.source.id) && visible.has(e.target.id));
  const neighbours = new Map(nodes.map(n => [n.id, new Set([n.id])]));
  nodes.forEach(n => { n.degree = 0; });
  edges.forEach(e => { e.source.degree++; e.target.degree++; neighbours.get(e.source.id)!.add(e.target.id); neighbours.get(e.target.id)!.add(e.source.id); });
  return {nodes, edges, neighbours};
}
export function radius(n: TwinNode, sizing: string, min: number, max: number) {
  return sizing === 'uniform' ? 5 : 4 + (max > min ? 17 * Math.sqrt(Math.max(0, (n.degree-min)/(max-min))) : 0);
}
export const labelSize = (r: number) => 9 + r * .26;
export const labelFont = (r: number, zoom = 1) => `${r >= 18 ? '600' : '400'} ${labelSize(r)/Math.sqrt(zoom)}px -apple-system, BlinkMacSystemFont, sans-serif`;
export const collisionRadius = (n: TwinNode, r: number, count: number) => Math.max(r+10, Math.min(count < 100 ? 100 : 45, n.labelWidth/2+8));
export const dashPattern = (core: string) => core === 'realized_by' ? [8,4] : core === 'part_of' ? [1,3] : [];
export const flowEdge = (step: FlowStep, edges: Edge[]) => edges.find(e => e.source.id === step.from && e.target.id === step.to && e.core === step.core);
export function flowFrame(flow: FlowStep[], position: number | null, edges: Edge[], resolve = (s: FlowStep) => flowEdge(s,edges)) {
  const active = new Set<Edge>(), earlier = new Set<Edge>(), nodeIds = new Set<string>();
  const badges = new Map<string,{edge: Edge; positions: number[]}>();
  flow.forEach((s,i) => {
    if (position !== null && i > position) return;
    const e = resolve(s); if (!e) return;
    if (position !== null && i < position) { earlier.add(e); return; }
    active.add(e); nodeIds.add(e.source.id); nodeIds.add(e.target.id);
    const pair = JSON.stringify([s.from,s.to].sort());
    if (!badges.has(pair)) badges.set(pair,{edge:e,positions:[]});
    badges.get(pair)!.positions.push(i+1);
  });
  return {active, earlier, nodeIds, badges};
}
export function areaAnchors(input: Omit<Area,'x'|'y'>[], count: number): Map<string,Area> {
  const distance = Math.max(250,85*Math.sqrt(count));
  return new Map(input.map((a,i)=> { const angle = i*Math.PI*2/input.length-Math.PI/2; return [a.id,{...a,x:Math.cos(angle)*distance,y:Math.sin(angle)*distance}]; }));
}
export function visibleAreas(nodes: TwinNode[], areas: Map<string,Area>, show: boolean) {
  const groups = new Map<string,{area:Area; members:TwinNode[]; x:number; y:number}>();
  if (!show) return groups;
  for (const n of nodes) {
    if (!n.area || !areas.has(n.area)) continue;
    if (!groups.has(n.area)) groups.set(n.area,{area:areas.get(n.area)!,members:[],x:0,y:0});
    const group=groups.get(n.area)!; group.members.push(n); group.x+=n.x;group.y+=n.y;
  }
  for (const [id,g] of groups) { if (g.members.length<2) groups.delete(id); else {g.x/=g.members.length;g.y/=g.members.length;} }
  return groups;
}
export function flowsThrough(node: TwinNode, nodes: TwinNode[]) {
  if (node.core === 'Requirement') return [];
  return nodes.filter(n=>!n.synthetic && n.flow?.length).map(requirement=>({requirement,positions:requirement.flow!.flatMap((s,i)=>s.from===node.id||s.to===node.id?[i]:[])})).filter(r=>r.positions.length);
}
export function fitCamera(nodes: TwinNode[], radius: (n:TwinNode)=>number, width:number,height:number, side:number,detail:number,bottom=0): Camera|null {
  if (!nodes.length) return null;
  let minX=Infinity,minY=Infinity,maxX=-Infinity,maxY=-Infinity;
  for (const n of nodes) {const r=radius(n);minX=Math.min(minX,n.x-r);minY=Math.min(minY,n.y-r);maxX=Math.max(maxX,n.x+r);maxY=Math.max(maxY,n.y+r);}
  const left=side?side+30:40, right=detail?width-detail-30:width-40, available=Math.max(100,right-left);
  const scale=Math.max(.08,Math.min(2,available/(maxX-minX+100),(height-bottom-160)/(maxY-minY+100)));
  return {scale,tx:left+available/2-(minX+maxX)/2*scale,ty:(height-bottom)/2-(minY+maxY)/2*scale};
}
export function panCamera(a:TwinNode,b:TwinNode,scale:number,width:number,height:number,side:number,detail:number,bottom=0): Camera {
  return {scale,tx:(side+width-detail)/2-(a.x+b.x)/2*scale,ty:(height-bottom)/2-(a.y+b.y)/2*scale};
}
