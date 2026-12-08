import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from 'react';
import type { AgentId, ChatConfig, TwinNode } from '../data';
import { useListFade } from '../ui/useListFade';
import { ask } from './api';
import { answerSelection, type Answer } from './answer';
import './chat.css';

type Entry = {id:number;question:string;answer:Answer};
type Turn = {question:string;entry?:Entry;error?:string};
type Show = (node:TwinNode)=>void;
const defaultConfig:ChatConfig={defaultAgent:'claude',agents:[{id:'claude',available:true},{id:'codex',available:false}]};
const names:Record<AgentId,string>={claude:'Claude',codex:'ChatGPT'};

export function ChatPanel({nodes,config=defaultConfig,visibleNodes,reserveBottom,show,inspect}:{nodes:TwinNode[];config?:ChatConfig;visibleNodes:TwinNode[];reserveBottom:(inset:number)=>void;show:Show;inspect:(node:TwinNode)=>void}) {
  const [question,setQuestion]=useState(''),[pending,setPending]=useState(false),[turn,setTurn]=useState<Turn|null>(null);
  const [history,setHistory]=useState<Entry[]>([]),[historyOpen,setHistoryOpen]=useState(false),[elapsed,setElapsed]=useState(0);
  const [menuOpen,setMenuOpen]=useState(false);
  const [agent,setAgent]=useState<AgentId>(()=>{
    try {const saved=localStorage.getItem('prd-twin-agent');if(config.agents.some(a=>a.id===saved&&a.available))return saved as AgentId;}catch {/* Storage can be blocked. */}
    return config.defaultAgent;
  });
  const panel=useRef<HTMLElement>(null),input=useRef<HTMLTextAreaElement>(null),historyFocus=useRef(false);
  const earlier=history.filter(entry=>entry.id!==turn?.entry?.id);
  const historyControl=<button id="chat-history-toggle" type="button" hidden={!earlier.length} aria-label={`${earlier.length} earlier ${earlier.length===1?'answer':'answers'}`} aria-expanded={historyOpen} aria-controls="chat-history" onClick={()=>{historyFocus.current=true;setHistoryOpen(open=>!open);}}>History ({earlier.length})</button>;
  useLayoutEffect(()=>{
    const element=input.current!;element.style.height='auto';element.style.height=Math.min(element.scrollHeight,108)+'px';
  },[question]);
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
    if(historyFocus.current){historyFocus.current=false;document.getElementById('chat-history-toggle')?.focus();}
  },[historyOpen]);
  useEffect(()=>{
    if(!pending)return;
    const started=Date.now(),timer=setInterval(()=>setElapsed(Math.floor((Date.now()-started)/1000)),1000);
    return ()=>clearInterval(timer);
  },[pending]);
  function close(){historyFocus.current=false;setTurn(null);setHistoryOpen(false);input.current?.focus();}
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
    {turn&&!historyOpen&&<ChatCard title={turn.entry?'Answer':turn.error?'Could not answer':undefined} close={close} className={turn.entry?'chat-answer':''} action={historyControl}>
      <div className="chat-question"><div className="chat-bubble">{turn.question}</div></div>
      {turn.entry?<AnswerContent entry={turn.entry} nodes={nodes} visibleNodes={visibleNodes} show={show} inspect={inspect}/>:turn.error?<p id="chat-error" role="alert">{turn.error}</p>:
        <div className="chat-thinking" role="status"><span className="chat-pulse" aria-hidden="true"/><span className="chat-shimmer">Reading the twin…</span><span className="chat-timer" aria-label="Elapsed time">{Math.floor(elapsed/60)}:{String(elapsed%60).padStart(2,'0')}</span></div>}
    </ChatCard>}
    <div id="chat-history" hidden={!historyOpen}>
      {historyOpen&&<ChatCard title="Earlier answers" close={close} action={historyControl}>
        <ul className="chat-history-list">{earlier.map(entry=><li key={entry.id}><button type="button" className="chat-history-answer" onClick={()=>{setTurn({question:entry.question,entry});setHistoryOpen(false);show(answerSelection(entry.question,entry.answer,nodes,entry.id));}}>{entry.question}<span>{entry.answer.summary}</span></button></li>)}</ul>
        {!history.length&&<p className="chat-empty">Your answers will appear here for this browser session.</p>}
      </ChatCard>}
    </div>
    {!turn&&!historyOpen&&!!history.length&&<ChatCard title="Earlier answers" className="chat-collapsed" action={historyControl}/>}
    <form id="chat-form" className="chat-composer" onSubmit={event=>{event.preventDefault();void submit();}}>
      <div className="chat-composer-row">
        <AgentIcon agent={agent}/>
        <label className="visually-hidden" htmlFor="chat-question">Ask how part of the product works</label>
        <textarea id="chat-question" ref={input} rows={1} maxLength={2000} value={question} onChange={event=>setQuestion(event.target.value)} placeholder={history.length?'Ask another question…':'Ask how part of the product works…'} disabled={pending} aria-keyshortcuts="Enter" onKeyDown={event=>{
          if(event.key==='Enter'&&!event.shiftKey&&!event.nativeEvent.isComposing){event.preventDefault();void submit();}
        }}/>
        <ModelPicker agent={agent} options={config.agents} disabled={pending} open={menuOpen} setOpen={setMenuOpen} change={next=>{setAgent(next);try{localStorage.setItem('prd-twin-agent',next);}catch {/* Storage can be blocked. */}}}/>
        <button id="chat-send" type="submit" aria-label="Send question" title="Send question (Enter). Shift+Enter for a new line." disabled={pending||!question.trim()}><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M12 19V5M5 12l7-7 7 7"/></svg></button>
      </div>
    </form>
  </section>;
}

function ChatCard({title,close,className='',action,children}:{title?:string;close?:()=>void;className?:string;action?:ReactNode;children?:ReactNode}) {
  const scroll=useListFade();
  return <article className={'chat-card '+className} aria-label={title||'Answer in progress'}>
    <div className="chat-card-header"><span>{title}</span><div className="chat-card-tools">{action}{close&&<button id="chat-close" type="button" aria-label="Close chat card" onClick={close}>✕</button>}</div></div>
    <div className="chat-scroll" hidden={children===undefined} ref={scroll} role="region" tabIndex={0} aria-label={title||'Answer in progress'}>{children}</div>
  </article>;
}

function AnswerContent({entry,nodes,visibleNodes,show,inspect}:{entry:Entry;nodes:TwinNode[];visibleNodes:TwinNode[];show:Show;inspect:(node:TwinNode)=>void}) {
  const {id,question,answer}=entry,selection=answerSelection(question,answer,nodes,id);
  const hidden=!selection.synthetic&&!visibleNodes.includes(selection),flow=selection.flow||[];
  const requirement=nodes.find(n=>n.id===answer.requirement&&n.core==='Requirement');
  return <div className="chat-answer-content">
    <p className="chat-summary">{answer.summary}</p>
    {hidden&&<p className="chat-flow-notice" role="status">This flow is hidden by filters. Clear search or show Requirement nodes to view it.</p>}
    <div className="chat-answer-actions">
      {!!flow.length&&<button type="button" className="chat-play" onClick={()=>show(selection)}>Play flow</button>}
      {requirement&&<button type="button" className="chat-open-requirement" onClick={()=>inspect(requirement)}>Open requirement {requirement.id}</button>}
    </div>
    {!!answer.dropped.steps&&<p className="chat-dropped">{answer.dropped.steps} step(s) outside the twin were left out.</p>}
  </div>;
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
    <button id="chat-model-toggle" type="button" ref={toggle} aria-label={'Answer with '+names[agent]} aria-haspopup="menu" aria-expanded={open} aria-controls="chat-model-menu" disabled={disabled} onClick={()=>setOpen(!open)}>{names[agent]}<span className="chat-model-chevron" aria-hidden="true">⌄</span></button>
    <div id="chat-model-menu" role="menu" aria-label="Answer model" hidden={!open}>{options.map(option=>{
      const reason=option.available?undefined:names[option.id]+' is not installed on PATH';
      return <button type="button" key={option.id} role="menuitemradio" aria-label={names[option.id]} aria-checked={agent===option.id} data-agent-option={option.id} aria-disabled={!option.available} aria-describedby={reason?'chat-model-reason-'+option.id:undefined} title={reason} onClick={()=>{if(!option.available)return;change(option.id);setOpen(false);toggle.current?.focus();}}><AgentIcon agent={option.id}/><span className="chat-model-label">{names[option.id]}{reason&&<span className="chat-model-reason" id={'chat-model-reason-'+option.id}>{reason}</span>}</span>{agent===option.id&&<span className="chat-model-check" aria-hidden="true">✓</span>}</button>;
    })}</div>
  </div>;
}

function AgentIcon({agent}:{agent:AgentId}) {
  if(agent==='claude')return <svg className="chat-agent-icon chat-agent-claude" data-agent={agent} viewBox="0 0 100 100" fill="currentColor" aria-hidden="true"><path d="m19.6 66.5 19.7-11 .3-1-.3-.5h-1l-3.3-.2-11.2-.3L14 53l-9.5-.5-2.4-.5L0 49l.2-1.5 2-1.3 2.9.2 6.3.5 9.5.6 6.9.4L38 49.1h1.6l.2-.7-.5-.4-.4-.4L29 41l-10.6-7-5.6-4.1-3-2-1.5-2-.6-4.2 2.7-3 3.7.3.9.2 3.7 2.9 8 6.1L37 36l1.5 1.2.6-.4.1-.3-.7-1.1L33 25l-6-10.4-2.7-4.3-.7-2.6c-.3-1-.4-2-.4-3l3-4.2L28 0l4.2.6L33.8 2l2.6 6 4.1 9.3L47 29.9l2 3.8 1 3.4.3 1h.7v-.5l.5-7.2 1-8.7 1-11.2.3-3.2 1.6-3.8 3-2L61 2.6l2 2.9-.3 1.8-1.1 7.7L59 27.1l-1.5 8.2h.9l1-1.1 4.1-5.4 6.9-8.6 3-3.5L77 13l2.3-1.8h4.3l3.1 4.7-1.4 4.9-4.4 5.6-3.7 4.7-5.3 7.1-3.2 5.7.3.4h.7l12-2.6 6.4-1.1 7.6-1.3 3.5 1.6.4 1.6-1.4 3.4-8.2 2-9.6 2-14.3 3.3-.2.1.2.3 6.4.6 2.8.2h6.8l12.6 1 3.3 2 1.9 2.7-.3 2-5.1 2.6-6.8-1.6-16-3.8-5.4-1.3h-.8v.4l4.6 4.5 8.3 7.5L89 80.1l.5 2.4-1.3 2-1.4-.2-9.2-7-3.6-3-8-6.8h-.5v.7l1.8 2.7 9.8 14.7.5 4.5-.7 1.4-2.6 1-2.7-.6-5.8-8-6-9-4.7-8.2-.5.4-2.9 30.2-1.3 1.5-3 1.2-2.5-2-1.4-3 1.4-6.2 1.6-8 1.3-6.4 1.2-7.9.7-2.6v-.2H49L43 72l-9 12.3-7.2 7.6-1.7.7-3-1.5.3-2.8L24 86l10-12.8 6-7.9 4-4.6-.1-.5h-.3L17.2 77.4l-4.7.6-2-2 .2-3 1-1 8-5.5Z"/></svg>;
  return <span className="chat-agent-icon chat-agent-codex" aria-hidden="true"><svg data-agent={agent} viewBox="1.68 1.75 16.65 16.5" fill="#000"><path d="M11.248 18.25q-.825 0-1.568-.314a4.3 4.3 0 0 1-1.32-.874 4 4 0 0 1-1.304.214 4 4 0 0 1-2.046-.544 4.27 4.27 0 0 1-1.518-1.485 4 4 0 0 1-.56-2.095q0-.48.131-1.04A4.4 4.4 0 0 1 2.04 10.71a4.07 4.07 0 0 1 .017-3.4 4.2 4.2 0 0 1 1.056-1.418 3.8 3.8 0 0 1 1.6-.842 3.9 3.9 0 0 1 .76-1.683q.593-.759 1.451-1.188a4.04 4.04 0 0 1 1.832-.429q.825 0 1.567.313.742.314 1.32.875a4 4 0 0 1 1.304-.215q1.106 0 2.046.545a4.14 4.14 0 0 1 1.501 1.485q.578.941.578 2.095 0 .48-.132 1.04.66.61 1.023 1.419.363.792.363 1.666 0 .892-.38 1.717a4.3 4.3 0 0 1-1.072 1.435 3.8 3.8 0 0 1-1.584.825 3.8 3.8 0 0 1-.775 1.683 4.06 4.06 0 0 1-1.436 1.188 4.04 4.04 0 0 1-1.832.429m-4.076-2.062q.825 0 1.435-.347l3.103-1.782a.36.36 0 0 0 .164-.313v-1.42L7.881 14.62a.67.67 0 0 1-.726 0l-3.118-1.798a.5.5 0 0 1-.017.115v.198q0 .841.396 1.551.413.693 1.139 1.089a3.2 3.2 0 0 0 1.617.412m.165-2.69a.4.4 0 0 0 .181.05q.083 0 .165-.05l1.238-.71-3.977-2.31a.7.7 0 0 1-.363-.643v-3.58q-.825.362-1.32 1.122a2.9 2.9 0 0 0-.495 1.65q0 .809.413 1.55.412.743 1.072 1.123zm3.91 3.663q.875 0 1.585-.396a2.96 2.96 0 0 0 1.534-2.64v-3.564a.32.32 0 0 0-.165-.297l-1.254-.726v4.604a.7.7 0 0 1-.363.643l-3.119 1.799a3 3 0 0 0 1.783.577m.627-6.039V8.878L10.01 7.822 8.129 8.878v2.244l1.881 1.056zM7.057 5.859a.7.7 0 0 1 .363-.644l3.119-1.798a3 3 0 0 0-1.782-.578q-.874 0-1.584.396A2.96 2.96 0 0 0 6.05 4.324a3.07 3.07 0 0 0-.396 1.551v3.547q0 .199.165.314l1.237.726zm8.383 7.887q.825-.364 1.303-1.123.495-.758.495-1.65a3.15 3.15 0 0 0-.412-1.55q-.413-.743-1.073-1.123l-3.086-1.782q-.099-.065-.181-.049a.3.3 0 0 0-.165.05l-1.238.692 3.993 2.327a.6.6 0 0 1 .264.264.64.64 0 0 1 .1.363zm-3.317-8.382a.63.63 0 0 1 .726 0l3.135 1.831v-.297q0-.792-.396-1.501a2.86 2.86 0 0 0-1.105-1.155q-.71-.43-1.65-.43-.825 0-1.436.347L8.294 5.941a.36.36 0 0 0-.165.314v1.418z"/></svg></span>;
}
