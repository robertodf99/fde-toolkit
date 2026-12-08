import { useLayoutEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import type { Edge, Payload, TwinNode } from '../data';
import { filterGraph, flowsThrough } from '../graph/logic';
import { GraphEngine } from '../graph/engine';
import { exposeTestApi } from '../testApi';
import { Inspector } from './Inspector';
import { Sidebar, type Controls } from './Sidebar';
import { Tools } from './Tools';

export function App({data,chat}:{data:Payload;chat?:(show:(n:TwinNode,p?:number|null)=>void,visibleNodes:TwinNode[],reserveBottom:(inset:number)=>void,inspect:(n:TwinNode)=>void)=>ReactNode}) {
  const canvas=useRef<HTMLCanvasElement>(null),engine=useRef<GraphEngine|null>(null),warmed=useRef(false);
  const [controls,setControls]=useState<Controls>({query:'',sizing:'degree',labelMode:'auto',showArrows:false,showClouds:!!data.areas.length,hiddenNodes:new Set(),hiddenEdges:new Set()});
  const [selected,setSelected]=useState<TwinNode|null>(null),[tab,setTab]=useState('overview'),[position,setPosition]=useState<number|null>(null),[sidebar,setSidebar]=useState(true),[pan,setPan]=useState(0),[focusSearch,setFocusSearch]=useState(0),[bottomInset,setBottomInset]=useState(0);
  const byId=useMemo(()=>new Map(data.nodes.map(n=>[n.id,n])),[data]);
  const allEdges=useMemo(()=>data.edges.flatMap(e=>{const source=byId.get(e.source),target=byId.get(e.target);return source&&target?[{...e,source,target} as Edge]:[];}),[data,byId]);
  const graph=useMemo(()=>filterGraph(data.nodes,allEdges,controls.hiddenNodes,controls.hiddenEdges,controls.query),[data,allEdges,controls.hiddenNodes,controls.hiddenEdges,controls.query]);
  const selection=selected&&(selected.synthetic||graph.nodes.includes(selected))?selected:null;
  const activeTab=tab==='flow'&&selection?.flow?.length?'flow':tab==='flows'&&selection&&flowsThrough(selection,graph.nodes).length?'flows':'overview';
  function select(n:TwinNode|null){setSelected(n);setTab('overview');setPosition(null);}
  const selectRef=useRef(select);selectRef.current=select;
  function activate(name:string){if(name==='flow'&&activeTab!=='flow')setPosition(null);setTab(name);if(name==='flow')setPan(p=>p+1);}
  function jump(p:number|null){setPosition(p);setPan(n=>n+1);}
  function openFlow(n:TwinNode,p:number|null=null){setSelected(n);setTab(n.flow?.length?'flow':'overview');setPosition(p);setPan(v=>v+1);}
  useLayoutEffect(()=>{
    const e=new GraphEngine(canvas.current!,data,n=>selectRef.current(n));engine.current=e;
    document.title=data.profile+' · PRD Twin';
    return ()=>{e.dispose();engine.current=null;};
  },[data]);
  useLayoutEffect(()=>{
    const e=engine.current!;
    document.body.classList.toggle('inspecting',!!selection);
    e.setView({...graph,...controls,selected:selection,flow:activeTab==='flow'?selection?.flow||[]:[],flowPosition:position});
    e.setBottomInset(bottomInset);
    exposeTestApi(e,select,activeTab);
    if(!warmed.current){e.warmup();warmed.current=true;}
    if(selected&&!selection){setSelected(null);setTab('overview');setPosition(null);}
  });
  useLayoutEffect(()=>{if(pan)engine.current!.play();},[pan]);
  useLayoutEffect(()=>{if(focusSearch)document.getElementById('search')?.focus();},[focusSearch]);
  useLayoutEffect(()=>{
    const key=(event:KeyboardEvent)=>{
      const target=event.target;
      const text=target instanceof HTMLElement&&(target.isContentEditable||target instanceof HTMLTextAreaElement||(target instanceof HTMLInputElement&&!['checkbox','radio','button','submit','reset','range','color','file','image','hidden'].includes(target.type)));
      if(event.key==='/'&&!event.ctrlKey&&!event.metaKey&&!event.altKey&&!text){event.preventDefault();if(matchMedia('(max-width: 700px)').matches)select(null);setSidebar(true);setFocusSearch(n=>n+1);}
      if(event.key==='Escape'){select(null);engine.current!.state.hovered=null;engine.current!.schedule();}
    };
    document.addEventListener('keydown',key);return ()=>document.removeEventListener('keydown',key);
  },[]);
  return <>
    <canvas id="graph" ref={canvas} aria-label="Knowledge graph. Drag nodes to move them, drag the background to pan, scroll to zoom, and click a node for details."/>
    <Sidebar data={data} controls={controls} change={c=>{if(c.query!==undefined)engine.current!.initialFit=false;setControls(old=>({...old,...c}));}} open={sidebar} setOpen={setSidebar} nodeCount={graph.nodes.length} edgeCount={graph.edges.length}/>
    <Inspector data={data} node={selection} nodes={graph.nodes} edges={graph.edges} tab={activeTab} position={position} activate={activate} jump={jump} close={()=>select(null)} openFlow={(n,p)=>openFlow(n,p)}/>
    <div id="empty" hidden={graph.nodes.length!==0}>No visible nodes</div>
    <Tools fit={()=>engine.current!.fit()} bottomInset={bottomInset}/>
    {chat?.(openFlow,graph.nodes,setBottomInset,n=>select(n))}
  </>;
}
