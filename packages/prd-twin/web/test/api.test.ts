import { expect, it } from 'vitest';
import { ask } from '../src/chat/api';
it('sends one same-origin JSON request with the URL token header',async()=>{
  const calls:{url:string;init:RequestInit}[]=[];
  const answer={summary:'Answer',requirement:null,flow:[],dropped:{steps:0}};
  const request=async(url:string,init:RequestInit)=>{calls.push({url,init});return {ok:true,json:async()=>answer} as Response;};
  const location={search:'?token=per-run-token'};
  expect(await ask('How?','codex',location,request)).toEqual(answer);
  expect(calls).toHaveLength(1);expect(calls[0].url).toBe('/api/ask');
  expect(calls[0].init.headers).toEqual({'Content-Type':'application/json','X-PRD-Twin-Token':'per-run-token'});
  expect(calls[0].init.body).toBe('{"question":"How?","agent":"codex"}');expect(location.search).toBe('?token=per-run-token');
});
it.each([[400,'question'],[403,'complete URL'],[409,'already answering'],[413,'large'],[502,'Agent'],[504,'timed out']])('maps %s to a useful message',async(status,part)=>{
  await expect(ask('Question','claude',{search:'?token=t'},async()=>({ok:false,status} as Response))).rejects.toThrow(String(part));
});
it('reports network errors and refuses a missing token before making a request',async()=>{
  let calls=0;
  const request=async()=>{calls++;throw new Error('socket');};
  await expect(ask('Question','claude',{search:''},request)).rejects.toThrow('complete URL');expect(calls).toBe(0);
  await expect(ask('Question','claude',{search:'?token=t'},request)).rejects.toThrow('local server');expect(calls).toBe(1);
});
it.each(['ChatGPT needs MCP isolation; not available yet.','Choose an available agent from the model picker.','Expected a JSON question.','<img src=x onerror=alert(1)>'])('preserves the server 400 reason: %s',async(error)=>{
  await expect(ask('Question','claude',{search:'?token=t'},async()=>({ok:false,status:400,json:async()=>({error})} as Response))).rejects.toThrow(error);
});
it.each([null,{}, {error:4}, {error:''}])('falls back when the 400 reason is missing or invalid: %j',async(body)=>{
  await expect(ask('Question','claude',{search:'?token=t'},async()=>({ok:false,status:400,json:async()=>body} as Response))).rejects.toThrow('1–2,000 characters');
});
