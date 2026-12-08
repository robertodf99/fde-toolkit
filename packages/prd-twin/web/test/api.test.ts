import { expect, it } from 'vitest';
import { ask } from '../src/chat/api';
it('sends one same-origin JSON request with the URL token header',async()=>{
  const calls:{url:string;init:RequestInit}[]=[];
  const request=async(url:string,init:RequestInit)=>{calls.push({url,init});return {ok:true,json:async()=>({summary:'Answer'})} as Response;};
  const location={search:'?token=per-run-token'};
  expect(await ask('How?',location,request)).toEqual({summary:'Answer'});
  expect(calls).toHaveLength(1);expect(calls[0].url).toBe('/api/ask');
  expect(calls[0].init.headers).toEqual({'Content-Type':'application/json','X-PRD-Twin-Token':'per-run-token'});
  expect(calls[0].init.body).toBe('{"question":"How?"}');expect(location.search).toBe('?token=per-run-token');
});
it.each([[400,'question'],[403,'complete URL'],[409,'already answering'],[413,'large'],[502,'Agent'],[504,'timed out']])('maps %s to a useful message',async(status,part)=>{
  await expect(ask('Question',{search:'?token=t'},async()=>({ok:false,status} as Response))).rejects.toThrow(String(part));
});
it('reports network errors and refuses a missing token before making a request',async()=>{
  let calls=0;
  const request=async()=>{calls++;throw new Error('socket');};
  await expect(ask('Question',{search:''},request)).rejects.toThrow('complete URL');expect(calls).toBe(0);
  await expect(ask('Question',{search:'?token=t'},request)).rejects.toThrow('local server');expect(calls).toBe(1);
});
