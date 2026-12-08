import { forceSimulation, forceLink, forceManyBody, forceCollide, forceX, forceY, type ForceLink, type ForceX, type ForceY } from 'd3-force';
import type { Payload, TwinNode, Edge } from '../data';
import { areaAnchors, collisionRadius, fitCamera, flowEdge, labelFont, panCamera, radius, visibleAreas } from './logic';
import { draw, type DrawState } from './draw';

export class GraphEngine {
  readonly ctx: CanvasRenderingContext2D;
  readonly byId: Map<string,TwinNode>;
  readonly allEdges: Edge[];
  readonly state: DrawState;
  private controller = new AbortController();
  private frameId = 0;
  private ticksLeft = 0;
  private bottomInset = 0;
  initialFit = true;
  private pointer: {id:number; x:number; y:number; tx:number; ty:number; node:TwinNode|null; moved:boolean} | null = null;
  private simulation = forceSimulation<TwinNode>([]).stop().alphaDecay(.028).velocityDecay(.35)
    .force('link',forceLink<TwinNode,Edge>([]).id(n=>n.id).distance(100).strength(.25))
    .force('charge',forceManyBody<TwinNode>().strength(-180).distanceMax(650))
    .force('collide',forceCollide<TwinNode>().radius(n=>this.collision(n)))
    .force('x',forceX<TwinNode>(0).strength(.018)).force('y',forceY<TwinNode>(0).strength(.018));
  constructor(readonly canvas: HTMLCanvasElement, data:Payload, onSelect:(n:TwinNode|null)=>void) {
    this.ctx=canvas.getContext('2d')!;
    this.byId=new Map(data.nodes.map(n=>[n.id,n]));
    this.allEdges=data.edges.flatMap(e=>{
      const source=this.byId.get(e.source),target=this.byId.get(e.target);
      return source&&target?[{...e,source,target}]:[];
    });
    const areas=areaAnchors(data.areas,data.nodes.length);
    for (const area of areas.values()) {
      const sprite=document.createElement('canvas');sprite.width=sprite.height=128;
      const ctx=sprite.getContext('2d')!, gradient=ctx.createRadialGradient(64,64,0,64,64,64);
      gradient.addColorStop(0,area.colour);gradient.addColorStop(1,area.colour+'00');
      ctx.fillStyle=gradient;ctx.fillRect(0,0,128,128);area.sprite=sprite;
    }
    this.state={data,nodes:[],edges:[],neighbours:new Map(),areas,showClouds:areas.size>0,selected:null,hovered:null,
      flow:[],flowPosition:null,query:'',sizing:'degree',degreeMin:0,degreeMax:0,labelMode:'auto',showArrows:false,
      scale:1,tx:0,ty:0,width:0,height:0,dpr:devicePixelRatio};
    const options={signal:this.controller.signal};
    canvas.addEventListener('pointerdown',event=>{
      if(event.button!==0)return;
      const node=this.hit(event);
      this.pointer={id:event.pointerId,x:event.clientX,y:event.clientY,tx:this.state.tx,ty:this.state.ty,node,moved:false};
      if(node){node.fx=node.x;node.fy=node.y;}
      canvas.setPointerCapture(event.pointerId);
    },options);
    canvas.addEventListener('pointermove',event=>{
      const p=this.pointer,s=this.state;
      if(p&&p.id===event.pointerId){
        const dx=event.clientX-p.x,dy=event.clientY-p.y;if(Math.hypot(dx,dy)>3)p.moved=true;
        if(p.node){const point=this.point(event);p.node.fx=point.x;p.node.fy=point.y;this.reheat(.3,100);}
        else{s.tx=p.tx+dx;s.ty=p.ty+dy;this.schedule();}
        canvas.style.cursor='grabbing';
      } else {
        const n=this.hit(event);if(s.hovered!==n){s.hovered=n;this.schedule();}
        canvas.style.cursor=n?'pointer':'grab';
      }
    },options);
    const release=(event:PointerEvent)=>{
      const p=this.pointer;if(!p||p.id!==event.pointerId)return;
      if(p.node){p.node.fx=null;p.node.fy=null;}
      if(!p.moved&&event.type==='pointerup')onSelect(p.node);
      this.pointer=null;canvas.style.cursor='grab';this.schedule();
    };
    for(const name of ['pointerup','pointercancel','lostpointercapture'] as const)canvas.addEventListener(name,release,options);
    canvas.addEventListener('pointerleave',()=>{if(!this.pointer){this.state.hovered=null;this.schedule();}},options);
    canvas.addEventListener('wheel',event=>{
      event.preventDefault();this.initialFit=false;
      const p=this.point(event),s=this.state,next=Math.max(.08,Math.min(5,s.scale*Math.exp(-event.deltaY*.001)));
      s.tx=event.clientX-p.x*next;s.ty=event.clientY-p.y*next;s.scale=next;this.schedule();
    },{...options,passive:false});
    document.addEventListener('pointerdown',()=>{this.initialFit=false;},{...options,once:true});
    document.addEventListener('keydown',()=>{this.initialFit=false;},options);
    window.addEventListener('resize',()=>this.resize(),options);
    this.resize();
  }
  radius(n:TwinNode) {return radius(n,this.state.sizing,this.state.degreeMin,this.state.degreeMax);}
  private collision(n:TwinNode){return collisionRadius(n,this.radius(n),this.state.nodes.length);}
  private point(e: {clientX:number;clientY:number}){const s=this.state;return {x:(e.clientX-s.tx)/s.scale,y:(e.clientY-s.ty)/s.scale};}
  private hit(e:PointerEvent){
    const p=this.point(e);let found:TwinNode|null=null,distance=Infinity;
    for(const n of this.state.nodes){const d=Math.hypot(n.x-p.x,n.y-p.y);if(d<this.radius(n)+6/this.state.scale&&d<distance){found=n;distance=d;}}
    return found;
  }
  setView(partial:Partial<DrawState>){
    const s=this.state,rebuild=partial.nodes!==undefined&&partial.nodes!==s.nodes,resize=partial.sizing!==undefined&&partial.sizing!==s.sizing;
    const clouds=partial.showClouds!==undefined&&partial.showClouds!==s.showClouds;
    Object.assign(s,partial);
    if(rebuild||resize){
      s.degreeMin=s.nodes.length?Math.min(...s.nodes.map(n=>n.degree)):0;s.degreeMax=Math.max(0,...s.nodes.map(n=>n.degree));
      for(const n of s.nodes){this.ctx.font=labelFont(this.radius(n));n.labelWidth=this.ctx.measureText(n.label).width;}
      const link=this.simulation.force<ForceLink<TwinNode,Edge>>('link')!;
      link.links([]);this.simulation.nodes(s.nodes);link.links(s.edges);
      this.simulation.force('collide',forceCollide<TwinNode>().radius(n=>this.collision(n)));
      s.hovered=null;
    }
    if(rebuild||clouds){
      const x=this.simulation.force<ForceX<TwinNode>>('x')!,y=this.simulation.force<ForceY<TwinNode>>('y')!;
      x.x(n=>s.showClouds&&s.areas.has(n.area||'')?s.areas.get(n.area!)!.x:0).strength(n=>s.showClouds&&s.areas.has(n.area||'')?.06:.018);
      y.y(n=>s.showClouds&&s.areas.has(n.area||'')?s.areas.get(n.area!)!.y:0).strength(n=>s.showClouds&&s.areas.has(n.area||'')?.06:.018);
    }
    if(rebuild||clouds)this.reheat();else if(resize)this.reheat(.4,100);else this.schedule();
  }
  setBottomInset(inset:number){
    const next=Math.max(0,inset);
    if(this.bottomInset===next)return;
    this.bottomInset=next;
    if(this.state.flow.length)this.play();
  }
  warmup(){this.simulation.tick(20);this.fit();}
  reheat(alpha=.8,ticks=240){this.simulation.alpha(alpha);this.ticksLeft=ticks;this.schedule();}
  schedule(){if(!this.frameId)this.frameId=requestAnimationFrame(()=>this.frame());}
  private frame(){
    this.frameId=0;const start=performance.now();
    for(let i=0;i<3&&this.ticksLeft>0&&this.simulation.alpha()>.002;i++){
      this.simulation.tick();this.ticksLeft--;if(performance.now()-start>8)break;
    }
    if(this.ticksLeft>0&&this.simulation.alpha()>.002)this.schedule();
    else if(this.initialFit){this.initialFit=false;this.fit();}
    this.draw();
  }
  draw(){draw(this.ctx,this.state);}
  private docks(){
    const side=document.getElementById('sidebar')!,detail=document.getElementById('details')!;
    return {side:side.hidden||side.classList.contains('dock-closed')?0:side.offsetWidth,detail:this.state.selected?detail.offsetWidth:0};
  }
  fit(nodes=this.state.nodes){const s=this.state,d=this.docks(),camera=fitCamera(nodes,n=>this.radius(n),s.width,s.height,d.side,d.detail,this.bottomInset);if(camera){Object.assign(s,camera);this.schedule();}}
  play(){
    const s=this.state;if(!s.flow.length)return;this.initialFit=false;
    if(s.flowPosition===null){const steps=s.flow.filter(step=>flowEdge(step,s.edges));this.fit(s.nodes.filter(n=>steps.some(step=>step.from===n.id||step.to===n.id)));}
    else{const step=s.flow[s.flowPosition];if(!flowEdge(step,s.edges))return;const d=this.docks();Object.assign(s,panCamera(this.byId.get(step.from)!,this.byId.get(step.to)!,s.scale,s.width,s.height,d.side,d.detail,this.bottomInset));this.schedule();}
  }
  visibleAreas(){return visibleAreas(this.state.nodes,this.state.areas,this.state.showClouds);}
  private resize(){const s=this.state,w=innerWidth,h=innerHeight;s.tx+=(w-s.width)/2;s.ty+=(h-s.height)/2;s.width=w;s.height=h;s.dpr=devicePixelRatio;this.canvas.width=Math.round(w*s.dpr);this.canvas.height=Math.round(h*s.dpr);this.schedule();}
  dispose(){this.controller.abort();cancelAnimationFrame(this.frameId);this.simulation.stop();}
}
