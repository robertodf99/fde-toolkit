import { useState } from 'react';
import type { Edge, Payload, TwinNode } from '../data';
import { flowEdge, flowsThrough } from '../graph/logic';
import { useDock } from './useDock';
import { useListFade } from './useListFade';
export function Inspector({node,nodes,edges,data,tab,position,activate,jump,close,openFlow}:{node:TwinNode|null;nodes:TwinNode[];edges:Edge[];data:Payload;tab:string;position:number|null;activate:(s:string)=>void;jump:(n:number|null)=>void;close:()=>void;openFlow:(n:TwinNode,p:number)=>void}) {
  const ref=useDock<HTMLElement>(!!node);
  const rows=node?flowsThrough(node,nodes):[];
  const sections=[['overview','Overview']];
  if(node?.flow?.length&&node.core==='Requirement')sections.push(['flow','Flow']);else if(rows.length)sections.push(['flows','Flows']);
  const current=sections.some(s=>s[0]===tab)?tab:'overview';
  return <aside id="details" aria-label="Node details" ref={ref} data-node-id={node?.id}>
    <div id="detail-header"><button id="close-details" aria-label="Close details" onClick={close}>✕</button><div id="detail-identity">{node&&<div className="node-title"><span className="dot" aria-hidden="true" style={{backgroundColor:data.colours[node.core]||'#9a9aa3'}}/><h2>{node.name}</h2></div>}</div></div>
    <div id="detail-content">{node&&<>
      <div className="tabs" role="tablist" aria-label="Node details">{sections.map(([name,label],i)=><button type="button" key={name} id={'tab-'+name} role="tab" aria-controls={'panel-'+name} aria-selected={current===name} tabIndex={current===name?0:-1} onClick={()=>activate(name)} onKeyDown={e=>{
        let next=i;
        if(e.key==='ArrowRight')next=(i+1)%sections.length;else if(e.key==='ArrowLeft')next=(i+sections.length-1)%sections.length;else if(e.key==='Home')next=0;else if(e.key==='End')next=sections.length-1;else return;
        e.preventDefault();activate(sections[next][0]);document.getElementById('tab-'+sections[next][0])!.focus();
      }}>{label}</button>)}</div>
      {sections.map(([name])=><div key={name} id={'panel-'+name} role="tabpanel" aria-labelledby={'tab-'+name} tabIndex={0} hidden={current!==name}>
        {name==='overview'?<>{node.description&&<p className="description">{node.description}</p>}<table><tbody>{[['Kind',node.core],...(node.technology?[['Technology',node.technology]]:[]),...(node.domain!==null?[['Domain',node.domain]]:[])].map(([label,value])=><tr key={label}><th scope="row">{label}</th><td>{value}</td></tr>)}</tbody></table></>:
        name==='flow'?<FlowPanel flow={node.flow!} edges={edges} position={position} jump={jump}/>:<FlowsPanel key={node.id} rows={rows} openFlow={openFlow}/>}
      </div>)}
    </>}</div>
  </aside>;
}
function FlowPanel({flow,edges,position,jump}:{flow:NonNullable<TwinNode['flow']>;edges:Edge[];position:number|null;jump:(n:number|null)=>void}) {
  const ref=useListFade();
  return <><div className="flow-controls"><button type="button" id="flow-back" disabled={position===null||position===0} onClick={()=>jump(Math.max(0,(position??0)-1))}>Back</button><button type="button" id="flow-whole" aria-pressed={position===null} onClick={()=>jump(null)}>Whole flow</button><button type="button" id="flow-next" disabled={position===flow.length-1} onClick={()=>jump(position===null?0:Math.min(flow.length-1,position+1))}>Next</button></div>
    <span id="flow-status" role="status">{position===null?`Whole flow · ${flow.length} steps`:`Step ${position+1} of ${flow.length}`}</span>
    <div className="flow-list" ref={ref} tabIndex={0} role="region" aria-label="Flow steps">{flow.map((s,i)=>{const visible=!!flowEdge(s,edges);return <button key={i} type="button" className={'flow-step'+(visible?'':' flow-hidden')} data-position={i} aria-current={position===i?'step':undefined} title={visible?'':'Hidden by filters'} onClick={()=>jump(i)}>{i+1}<span className="flow-label">{s.label}</span><span className="flow-route">{s.from} → {s.to} · {s.kind}</span></button>;})}</div>
  </>;
}
function FlowsPanel({rows,openFlow}:{rows:ReturnType<typeof flowsThrough>;openFlow:(n:TwinNode,p:number)=>void}) {
  const [expanded,setExpanded]=useState(false),ref=useListFade();
  return <><div className="flow-list" ref={ref} tabIndex={0} role="region" aria-label="Flows through this node">{rows.map(({requirement:r,positions},i)=><button key={r.id} type="button" className="flow-link" data-requirement-id={r.id} hidden={!expanded&&i>=5} onClick={()=>openFlow(r,positions[0])}>{r.id} · {r.name}<span className="flow-positions">{positions.length===1?'Step ':'Steps '}{positions.map(p=>p+1).join(', ')}</span></button>)}</div>{rows.length>5&&<button type="button" id="flows-more" aria-expanded={expanded} onClick={()=>setExpanded(!expanded)}>{expanded?'Show less':`Show more (${rows.length-5})`}</button>}</>;
}
