import { expect, it } from 'vitest';
import { answerSelection, type Answer } from '../src/chat/answer';
import type { TwinNode } from '../src/data';
const flow=[{from:'a',to:'b',kind:'calls',core:'calls',label:'Calls',paths:[]}];
const answer:Answer={summary:'A summary',requirement:null,flow,citations:[],dropped:{steps:0,citations:0}};
it('uses a real requirement only when it has a declared flow',()=>{
  const node:TwinNode={id:'FR-1',name:'Flow',kind:'Requirement',core:'Requirement',domain:null,description:'',x:0,y:0,degree:0,label:'Flow',labelWidth:0,flow};
  expect(answerSelection('Question',{...answer,requirement:'FR-1'},[node],1)).toBe(node);
  expect(answerSelection('Question',{...answer,requirement:'FR-1'},[{...node,flow:undefined}],2).synthetic).toBe(true);
});
it('creates an independent synthetic flow without adding it to the twin',()=>{
  const nodes:TwinNode[]=[];const selection=answerSelection('<script>Question</script>',answer,nodes,3);
  expect(selection.id).toBe('answer-3');expect(selection.name).toBe('<script>Question</script>');
  expect(selection.description).toBe('A summary');expect(selection.flow).toEqual(flow);
  expect(selection.synthetic).toBe(true);expect(nodes).toEqual([]);
});
