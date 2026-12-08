import type { FlowStep, TwinNode } from '../data';
export interface Answer {
  summary:string; requirement:string|null; flow:FlowStep[];
  citations:{path:string;line:number|null}[]; dropped:{steps:number;citations:number};
}
export function answerSelection(question:string,answer:Answer,nodes:TwinNode[],id:number):TwinNode {
  const requirement=nodes.find(n=>n.id===answer.requirement&&n.core==='Requirement'&&n.flow?.length);
  return requirement||{id:'answer-'+id,name:question,kind:'Requirement',core:'Requirement',domain:null,
    description:answer.summary,flow:answer.flow,synthetic:true,x:0,y:0,degree:0,label:question,labelWidth:0};
}
