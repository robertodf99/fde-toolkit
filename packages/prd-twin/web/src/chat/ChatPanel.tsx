import { useState } from 'react';
import type { TwinNode } from '../data';
import { ask } from './api';
import { answerSelection, type Answer } from './answer';
import './chat.css';
export function ChatPanel({nodes,show}:{nodes:TwinNode[];show:(n:TwinNode)=>void}) {
  const [open,setOpen]=useState(false),[question,setQuestion]=useState(''),[pending,setPending]=useState(false),[error,setError]=useState('');
  const [history,setHistory]=useState<{id:number;question:string;answer:Answer}[]>([]);
  async function submit(){
    const text=question.trim();if(pending||!text)return;
    setPending(true);setError('');
    try {
      const answer=await ask(text),id=history.length+1;
      setHistory(old=>[...old,{id,question:text,answer}]);setQuestion('');
      show(answerSelection(text,answer,nodes,id));
    } catch(error){setError(error instanceof Error?error.message:'Could not answer. Try again.');}
    finally{setPending(false);}
  }
  return <section id="chat-panel" aria-label="Flow chat">
    <button id="chat-toggle" type="button" aria-expanded={open} aria-controls="chat-body" onClick={()=>setOpen(!open)}>Flow chat <span aria-hidden="true">{open?'▾':'▴'}</span></button>
    <div id="chat-body" hidden={!open}>
      <div id="chat-history" aria-label="Previous answers">{history.map(({id,question:q,answer})=><article className="chat-answer" key={id}>
        <h3>{q}</h3><p>{answer.summary}</p>
        {answer.citations.length>0&&<ul className="chat-citations" aria-label="Code citations">{answer.citations.map((c,i)=><li key={i}><code>{c.path}{c.line!==null?':'+c.line:''}</code></li>)}</ul>}
        {!!(answer.dropped.steps||answer.dropped.citations)&&<p className="chat-dropped">Dropped {answer.dropped.steps} step(s) and {answer.dropped.citations} citation(s) outside the twin or repository.</p>}
        {!!answer.flow.length&&<button type="button" onClick={()=>show(answerSelection(q,answer,nodes,id))}>Show flow</button>}
      </article>)}</div>
      <form id="chat-form" onSubmit={event=>{event.preventDefault();void submit();}}>
        <label htmlFor="chat-question">Ask how part of the product works</label>
        <textarea id="chat-question" rows={2} maxLength={2000} value={question} onChange={event=>setQuestion(event.target.value)} placeholder="How is an upload processed?" disabled={pending}/>
        <div className="chat-actions"><span role="status">{pending?'Reading the twin and code…':''}</span><button type="submit" disabled={pending||!question.trim()}>Ask</button></div>
      </form>
      {error&&<p id="chat-error" role="alert">{error}</p>}
    </div>
  </section>;
}
