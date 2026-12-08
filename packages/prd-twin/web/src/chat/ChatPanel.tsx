import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from 'react';
import type { AgentId, ChatConfig, TwinNode } from '../data';
import { useListFade } from '../ui/useListFade';
import { ask } from './api';
import { answerSelection, type Answer } from './answer';
import './chat.css';

type Entry = {id:number;question:string;answer:Answer};
type Turn = {question:string;entry?:Entry;error?:string};
type Show = (node:TwinNode,position?:number|null)=>void;
const defaultConfig:ChatConfig={defaultAgent:'claude',agents:[{id:'claude',available:true},{id:'codex',available:false}]};
const names:Record<AgentId,string>={claude:'Claude',codex:'ChatGPT'};

export function ChatPanel({nodes,colours,config=defaultConfig,visibleNodes,reserveBottom,show,inspect}:{nodes:TwinNode[];colours:Record<string,string>;config?:ChatConfig;visibleNodes:TwinNode[];reserveBottom:(inset:number)=>void;show:Show;inspect:(node:TwinNode)=>void}) {
  const [question,setQuestion]=useState(''),[pending,setPending]=useState(false),[turn,setTurn]=useState<Turn|null>(null);
  const [history,setHistory]=useState<Entry[]>([]),[historyOpen,setHistoryOpen]=useState(false),[elapsed,setElapsed]=useState(0);
  const [menuOpen,setMenuOpen]=useState(false);
  const [agent,setAgent]=useState<AgentId>(()=>{
    try {const saved=localStorage.getItem('prd-twin-agent');if(config.agents.some(a=>a.id===saved&&a.available))return saved as AgentId;}catch {/* Storage can be blocked. */}
    return config.defaultAgent;
  });
  const panel=useRef<HTMLElement>(null),input=useRef<HTMLTextAreaElement>(null);
  const earlier=history.filter(entry=>entry.id!==turn?.entry?.id);
  useLayoutEffect(()=>{
    const update=()=>{
      const menu=panel.current!.querySelector<HTMLElement>('#chat-model-menu')!;
      const top=Math.min(panel.current!.getBoundingClientRect().top,menu.hidden?innerHeight:menu.getBoundingClientRect().top);
      reserveBottom(Math.ceil(Math.max(0,innerHeight-top)));
    };
    const observer=new ResizeObserver(update);observer.observe(panel.current!);
    window.addEventListener('resize',update);update();
    return ()=>{observer.disconnect();window.removeEventListener('resize',update);};
  },[reserveBottom,turn,historyOpen,question,menuOpen]);
  useLayoutEffect(()=>{
    const element=input.current!;element.style.height='auto';element.style.height=Math.min(element.scrollHeight,108)+'px';
  },[question]);
  useEffect(()=>{
    if(!pending)return;
    const started=Date.now(),timer=setInterval(()=>setElapsed(Math.floor((Date.now()-started)/1000)),1000);
    return ()=>clearInterval(timer);
  },[pending]);
  function close(){setTurn(null);setHistoryOpen(false);input.current?.focus();}
  async function submit(){
    const text=question.trim();if(pending||!text)return;
    setPending(true);setElapsed(0);setTurn({question:text});setHistoryOpen(false);setQuestion('');
    try {
      const answer=await ask(text,agent),entry={id:history.length+1,question:text,answer};
      setHistory(old=>[...old,entry]);setTurn({question:text,entry});
      show(answerSelection(text,answer,nodes,entry.id));
    } catch(error){setTurn({question:text,error:error instanceof Error?error.message:'Could not answer. Try again.'});}
    finally{setPending(false);}
  }
  return <section id="chat-panel" aria-label="Flow chat" ref={panel}>
    {turn&&!historyOpen&&<ChatCard title={turn.entry?'Answer':turn.error?'Could not answer':undefined} close={close} className={turn.entry?'chat-answer':''}>
      <div className="chat-question"><div className="chat-bubble">{turn.question}</div></div>
      {turn.entry?<AnswerContent entry={turn.entry} nodes={nodes} colours={colours} visibleNodes={visibleNodes} show={show} inspect={inspect}/>:turn.error?<p id="chat-error" role="alert">{turn.error}</p>:
        <div className="chat-thinking" role="status"><span className="chat-pulse" aria-hidden="true"/><span className="chat-shimmer">Reading the twin…</span><span className="chat-timer" aria-label="Elapsed time">{Math.floor(elapsed/60)}:{String(elapsed%60).padStart(2,'0')}</span></div>}
    </ChatCard>}
    <div id="chat-history" hidden={!historyOpen}>
      {historyOpen&&<ChatCard title="Earlier answers" close={close}>
        <ul className="chat-history-list">{earlier.map(entry=><li key={entry.id}><button type="button" className="chat-history-answer" onClick={()=>{setTurn({question:entry.question,entry});setHistoryOpen(false);show(answerSelection(entry.question,entry.answer,nodes,entry.id));}}>{entry.question}<span>{entry.answer.summary}</span></button></li>)}</ul>
        {!history.length&&<p className="chat-empty">Your answers will appear here for this browser session.</p>}
      </ChatCard>}
    </div>
    <form id="chat-form" className="chat-composer" onSubmit={event=>{event.preventDefault();void submit();}}>
      <div className="chat-composer-row">
        <AgentIcon agent={agent}/>
        <label className="visually-hidden" htmlFor="chat-question">Ask how part of the product works</label>
        <textarea id="chat-question" ref={input} rows={1} maxLength={2000} value={question} onChange={event=>setQuestion(event.target.value)} placeholder={history.length?'Ask another question…':'Ask how part of the product works…'} disabled={pending} aria-keyshortcuts="Enter" onKeyDown={event=>{
          if(event.key==='Enter'&&!event.shiftKey&&!event.nativeEvent.isComposing){event.preventDefault();void submit();}
        }}/>
        <button id="chat-send" type="submit" aria-label="Send question" title="Send question (Enter). Shift+Enter for a new line." disabled={pending||!question.trim()}><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M12 19V5M5 12l7-7 7 7"/></svg></button>
      </div>
      <div className="chat-composer-tools">
        <button id="chat-history-toggle" className="chat-chip" type="button" hidden={!earlier.length} aria-expanded={historyOpen} aria-controls="chat-history" onClick={()=>setHistoryOpen(!historyOpen)}><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true"><path d="M3 12a9 9 0 1 0 3-6.7L3 8M3 3v5h5M12 7v5l3 2"/></svg>{earlier.length} earlier {earlier.length===1?'answer':'answers'}</button>
        <ModelPicker agent={agent} options={config.agents} disabled={pending} open={menuOpen} setOpen={setMenuOpen} change={next=>{setAgent(next);try{localStorage.setItem('prd-twin-agent',next);}catch {/* Storage can be blocked. */}}}/>
      </div>
    </form>
  </section>;
}

function ChatCard({title,close,className='',children}:{title?:string;close:()=>void;className?:string;children:ReactNode}) {
  const scroll=useListFade();
  return <article className={'chat-card '+className} aria-label={title||'Answer in progress'}>
    <div className="chat-card-header"><span>{title}</span><button id="chat-close" type="button" aria-label="Close chat card" onClick={close}>✕</button></div>
    <div className="chat-scroll" ref={scroll} role="region" tabIndex={0} aria-label={title||'Answer in progress'}>{children}</div>
  </article>;
}

function AnswerContent({entry,nodes,colours,visibleNodes,show,inspect}:{entry:Entry;nodes:TwinNode[];colours:Record<string,string>;visibleNodes:TwinNode[];show:Show;inspect:(node:TwinNode)=>void}) {
  const {id,question,answer}=entry,selection=answerSelection(question,answer,nodes,id);
  const hidden=!selection.synthetic&&!visibleNodes.includes(selection),flow=selection.flow||[];
  const requirement=nodes.find(n=>n.id===answer.requirement&&n.core==='Requirement');
  return <div className="chat-answer-content">
    <p className="chat-summary">{answer.summary}</p>
    {hidden&&<p className="chat-flow-notice" role="status">This flow is hidden by filters. Clear search or show Requirement nodes to view it.</p>}
    {!!flow.length&&<div className="chat-steps" aria-label="Answer flow steps">{flow.map((step,i)=>{
      const source=nodes.find(n=>n.id===step.from),target=nodes.find(n=>n.id===step.to),route=(source?.name||step.from)+' → '+(target?.name||step.to);
      return <button type="button" key={i} className="chat-step" data-position={i} aria-label={`Step ${i+1}: ${route}. ${step.label}`} title={route} onClick={()=>show(selection,i)}><span className="chat-number">{i+1}</span><StepEndpoint node={source} id={step.from} colours={colours}/><span aria-hidden="true">→</span><StepEndpoint node={target} id={step.to} colours={colours}/></button>;
    })}</div>}
    <div className="chat-answer-actions">
      {!!flow.length&&<button type="button" className="chat-play" onClick={()=>show(selection)}>Play flow</button>}
      {requirement&&<button type="button" className="chat-open-requirement" onClick={()=>inspect(requirement)}>Open requirement {requirement.id}</button>}
    </div>
    {!!answer.dropped.steps&&<p className="chat-dropped">{answer.dropped.steps} step(s) outside the twin were left out.</p>}
  </div>;
}

function StepEndpoint({node,id,colours}:{node?:TwinNode;id:string;colours:Record<string,string>}) {
  return <span className="chat-endpoint"><span className="chat-dot" aria-hidden="true" style={{backgroundColor:colours[node?.core||'']||'#9a9aa3'}}/><span className="chat-node-name">{node?.name||id}</span></span>;
}

function ModelPicker({agent,options,disabled,open,setOpen,change}:{agent:AgentId;options:ChatConfig['agents'];disabled:boolean;open:boolean;setOpen:(open:boolean)=>void;change:(agent:AgentId)=>void}) {
  const picker=useRef<HTMLDivElement>(null),toggle=useRef<HTMLButtonElement>(null);
  useEffect(()=>{
    if(!open)return;
    picker.current?.querySelector<HTMLButtonElement>('[role="menuitemradio"]')?.focus();
    const outside=(event:PointerEvent)=>{if(!picker.current?.contains(event.target as Node))setOpen(false);};
    document.addEventListener('pointerdown',outside);return ()=>document.removeEventListener('pointerdown',outside);
  },[open,setOpen]);
  return <div className="chat-model-picker" ref={picker} onBlur={event=>{if(!event.currentTarget.contains(event.relatedTarget))setOpen(false);}} onKeyDown={event=>{
    if(event.key==='Escape'&&open){event.preventDefault();event.stopPropagation();setOpen(false);toggle.current?.focus();}
    if(['ArrowDown','ArrowUp','Home','End'].includes(event.key)){
      event.preventDefault();if(!open){setOpen(true);return;}
      const buttons=[...picker.current!.querySelectorAll<HTMLButtonElement>('[role="menuitemradio"]')],index=buttons.indexOf(document.activeElement as HTMLButtonElement);
      const next=event.key==='Home'?0:event.key==='End'?buttons.length-1:(index+(event.key==='ArrowDown'?1:-1)+buttons.length)%buttons.length;
      buttons[next]?.focus();
    }
  }}>
    <button id="chat-model-toggle" className="chat-chip" type="button" ref={toggle} aria-label={'Answer with '+names[agent]} aria-haspopup="menu" aria-expanded={open} aria-controls="chat-model-menu" disabled={disabled} onClick={()=>setOpen(!open)}><AgentIcon agent={agent}/>{names[agent]}<span aria-hidden="true">⌄</span></button>
    <div id="chat-model-menu" role="menu" aria-label="Answer model" hidden={!open}>{options.map(option=>{
      const reason=option.available?undefined:option.id==='codex'?'ChatGPT needs MCP isolation; not available yet':'Claude is not installed on PATH';
      return <button type="button" key={option.id} role="menuitemradio" aria-label={names[option.id]} aria-checked={agent===option.id} data-agent-option={option.id} aria-disabled={!option.available} aria-describedby={reason?'chat-model-reason-'+option.id:undefined} title={reason} onClick={()=>{if(!option.available)return;change(option.id);setOpen(false);toggle.current?.focus();}}><AgentIcon agent={option.id}/><span className="chat-model-label">{names[option.id]}{reason&&<span className="chat-model-reason" id={'chat-model-reason-'+option.id}>{reason}</span>}</span>{agent===option.id&&<span className="chat-model-check" aria-hidden="true">✓</span>}</button>;
    })}</div>
  </div>;
}

function AgentIcon({agent}:{agent:AgentId}) {
  return <svg className={'chat-agent-icon chat-agent-'+agent} data-agent={agent} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={agent==='claude'?2.2:1.5} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    {agent==='claude'?<path d="M12 3v18M3 12h18M5.6 5.6l12.8 12.8M18.4 5.6L5.6 18.4"/>:[0,60,120,180,240,300].map(angle=><path key={angle} transform={`rotate(${angle} 12 12)`} d="M12 12 8.5 10V6.5a3.5 3.5 0 0 1 7 0V10L12 12Z"/>)}
  </svg>;
}
