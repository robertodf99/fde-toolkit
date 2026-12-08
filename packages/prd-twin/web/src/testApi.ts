import type { TwinNode } from './data';
import type { GraphEngine } from './graph/engine';
import type { Camera } from './graph/logic';
export function exposeTestApi(engine:GraphEngine, select:(n:TwinNode|null)=>void, activeTab:string) {
  Object.assign(engine.state,{activeTab});
  const api={
    select:(id:string|null)=>select(id?engine.byId.get(id)||null:null),
    state:()=>engine.state as typeof engine.state & {activeTab:string},
    setPositions:(positions:Record<string,{x:number;y:number}>)=>{
      engine.initialFit=false;
      for(const [id,p] of Object.entries(positions)){const n=engine.byId.get(id);if(n)Object.assign(n,p,{fx:p.x,fy:p.y});}
      engine.schedule();
    },
    setCamera:(camera:Partial<Camera>)=>{engine.initialFit=false;Object.assign(engine.state,camera);engine.schedule();},
    draw:()=>engine.draw(),fit:(ids?:string[])=>engine.fit(ids?.flatMap(id=>engine.byId.has(id)?[engine.byId.get(id)!]:[])),
    radius:(id:string)=>engine.radius(engine.byId.get(id)!),visibleAreas:()=>engine.visibleAreas(),ctx:engine.ctx,
  };
  window.__prdTwin=api;
  return api;
}
declare global {interface Window {__prdTwin:ReturnType<typeof exposeTestApi>}}
