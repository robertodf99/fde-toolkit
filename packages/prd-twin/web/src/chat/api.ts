import type { Answer } from './answer';
import type { AgentId } from '../data';
const messages:Record<number,string>={
  400:'Enter a question of 1–2,000 characters.',
  403:'Access denied. Reopen the complete URL printed by prd-twin view --serve.',
  409:'An agent is already answering. Wait and try again.',
  413:'The question body is too large.',
  502:'Agent could not answer. Check its login and selected model in your terminal, then try again.',
  504:'Agent timed out. Try a narrower question or increase --timeout.',
};
type Request=(url:string,init:RequestInit)=>Promise<Response>;
export async function ask(question:string,agent:AgentId,location:{search:string}=window.location,request:Request=fetch):Promise<Answer> {
  const token=new URLSearchParams(location.search).get('token');
  if(!token)throw new Error(messages[403]);
  let response:Response;
  try {response=await request('/api/ask',{method:'POST',headers:{'Content-Type':'application/json','X-PRD-Twin-Token':token},body:JSON.stringify({question,agent}),credentials:'omit',cache:'no-store',redirect:'error'});}
  catch {throw new Error('Cannot reach the local server. Check that prd-twin view --serve is still running.');}
  if(!response.ok){
    let message=messages[response.status]||'The local server could not answer. Try again.';
    if(response.status===400){
      try {const body=await response.json();if(typeof body?.error==='string'&&body.error.trim())message=body.error;}
      catch {/* Use the fallback for an unreadable error response. */}
    }
    throw new Error(message);
  }
  try {return await response.json() as Answer;}
  catch {throw new Error('The local server returned an invalid answer. Try again.');}
}
