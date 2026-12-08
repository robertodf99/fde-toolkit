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
  if(agent==='claude')return <svg className="chat-agent-icon chat-agent-claude" data-agent={agent} viewBox="0 0 100 100" fill="currentColor" aria-hidden="true"><path d="m19.6 66.5 19.7-11 .3-1-.3-.5h-1l-3.3-.2-11.2-.3L14 53l-9.5-.5-2.4-.5L0 49l.2-1.5 2-1.3 2.9.2 6.3.5 9.5.6 6.9.4L38 49.1h1.6l.2-.7-.5-.4-.4-.4L29 41l-10.6-7-5.6-4.1-3-2-1.5-2-.6-4.2 2.7-3 3.7.3.9.2 3.7 2.9 8 6.1L37 36l1.5 1.2.6-.4.1-.3-.7-1.1L33 25l-6-10.4-2.7-4.3-.7-2.6c-.3-1-.4-2-.4-3l3-4.2L28 0l4.2.6L33.8 2l2.6 6 4.1 9.3L47 29.9l2 3.8 1 3.4.3 1h.7v-.5l.5-7.2 1-8.7 1-11.2.3-3.2 1.6-3.8 3-2L61 2.6l2 2.9-.3 1.8-1.1 7.7L59 27.1l-1.5 8.2h.9l1-1.1 4.1-5.4 6.9-8.6 3-3.5L77 13l2.3-1.8h4.3l3.1 4.7-1.4 4.9-4.4 5.6-3.7 4.7-5.3 7.1-3.2 5.7.3.4h.7l12-2.6 6.4-1.1 7.6-1.3 3.5 1.6.4 1.6-1.4 3.4-8.2 2-9.6 2-14.3 3.3-.2.1.2.3 6.4.6 2.8.2h6.8l12.6 1 3.3 2 1.9 2.7-.3 2-5.1 2.6-6.8-1.6-16-3.8-5.4-1.3h-.8v.4l4.6 4.5 8.3 7.5L89 80.1l.5 2.4-1.3 2-1.4-.2-9.2-7-3.6-3-8-6.8h-.5v.7l1.8 2.7 9.8 14.7.5 4.5-.7 1.4-2.6 1-2.7-.6-5.8-8-6-9-4.7-8.2-.5.4-2.9 30.2-1.3 1.5-3 1.2-2.5-2-1.4-3 1.4-6.2 1.6-8 1.3-6.4 1.2-7.9.7-2.6v-.2H49L43 72l-9 12.3-7.2 7.6-1.7.7-3-1.5.3-2.8L24 86l10-12.8 6-7.9 4-4.6-.1-.5h-.3L17.2 77.4l-4.7.6-2-2 .2-3 1-1 8-5.5Z"/></svg>;
  return <svg className={'chat-agent-icon chat-agent-'+agent} data-agent={agent} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.5} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    {[0,60,120,180,240,300].map(angle=><path key={angle} transform={`rotate(${angle} 12 12)`} d="M12 12 8.5 10V6.5a3.5 3.5 0 0 1 7 0V10L12 12Z"/>)}
  </svg>;
}
