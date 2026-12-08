import type { Payload } from '../data';
import { FilterRows } from './FilterRows';
import { useDock } from './useDock';
export interface Controls {query:string;sizing:string;labelMode:string;showArrows:boolean;showClouds:boolean;hiddenNodes:Set<string>;hiddenEdges:Set<string>}
export function Sidebar({data,controls:c,change,open,setOpen,nodeCount,edgeCount}:{data:Payload;controls:Controls;change:(c:Partial<Controls>)=>void;open:boolean;setOpen:(v:boolean)=>void;nodeCount:number;edgeCount:number}) {
  const ref=useDock<HTMLElement>(open), show=useDock<HTMLButtonElement>(!open,'opacity');
  const relationCore=new Map(data.edges.map(e=>[e.kind,e.core]));
  function toggle(category:'hiddenNodes'|'hiddenEdges',value:string){const next=new Set(c[category]);if(next.has(value))next.delete(value);else next.add(value);change({[category]:next});}
  return <>
    <aside id="sidebar" aria-label="Graph controls" ref={ref}>
      <header><h1 id="profile">{data.profile}</h1><button id="collapse" aria-label="Collapse sidebar" onClick={()=>setOpen(false)}>‹</button>
        <div className="search-field"><label className="visually-hidden" htmlFor="search">Search nodes</label><input id="search" type="search" placeholder="Search nodes" autoComplete="off" aria-keyshortcuts="/" value={c.query} onChange={e=>change({query:e.target.value})}/><kbd aria-hidden="true">/</kbd></div>
        <div id="matches" role="status">{c.query.trim()?nodeCount.toLocaleString('en')+' matching nodes':''}</div>
      </header>
      <div id="controls">
        <details open><summary>Edges<span id="edge-total" className="section-count">{data.edges.length.toLocaleString('en')}</span></summary><div id="edge-types" className="options"><FilterRows values={[...relationCore.keys()]} hidden={c.hiddenEdges} toggle={v=>toggle('hiddenEdges',v)} colour={v=>data.edgeColours[relationCore.get(v)!]} coreFor={v=>relationCore.get(v)!} counts={v=>data.edges.filter(e=>e.kind===v).length}/></div><div className="legend-note">Dashed/dotted: PRD structure and traceability</div></details>
        <details open><summary>Nodes<span id="node-total" className="section-count">{data.nodes.length.toLocaleString('en')}</span></summary><div id="node-types" className="options"><FilterRows values={[...new Set(data.nodes.map(n=>n.core))]} hidden={c.hiddenNodes} toggle={v=>toggle('hiddenNodes',v)} colour={v=>data.colours[v]} counts={v=>data.nodes.filter(n=>n.core===v).length}/></div></details>
        <details id="areas-section" open hidden={!data.areas.length}><summary>Areas<span id="area-total" className="section-count">{data.areas.length.toLocaleString('en')}</span></summary><div className="options"><label className="setting" htmlFor="clouds">Show clouds<input id="clouds" type="checkbox" checked={c.showClouds} onChange={e=>change({showClouds:e.target.checked})}/></label><div id="area-legend">{data.areas.map(a=><div className="area-legend" key={a.id}><span className="dot" style={{backgroundColor:a.colour}}/><span>{a.name}</span></div>)}</div></div></details>
        <details open><summary>Sizing</summary><div className="options"><label className="setting" htmlFor="sizing">Node size<select id="sizing" value={c.sizing} onChange={e=>change({sizing:e.target.value})}><option value="degree">Degree</option><option value="uniform">Uniform</option></select></label></div></details>
        <details open><summary>Display</summary><div className="options"><label className="setting" htmlFor="labels">Labels<select id="labels" value={c.labelMode} onChange={e=>change({labelMode:e.target.value})}><option value="auto">Auto</option><option value="always">Always</option><option value="off">Off</option></select></label><label className="setting" htmlFor="arrows">Arrows<input id="arrows" type="checkbox" checked={c.showArrows} onChange={e=>change({showArrows:e.target.checked})}/></label></div></details>
      </div>
      <footer id="counts" role="status">{nodeCount.toLocaleString('en')}/{data.nodes.length.toLocaleString('en')} nodes · {edgeCount.toLocaleString('en')}/{data.edges.length.toLocaleString('en')} edges</footer>
    </aside>
    <button id="show-sidebar" aria-label="Expand sidebar" ref={show} onClick={()=>setOpen(true)}>☰ Graph controls</button>
  </>;
}
