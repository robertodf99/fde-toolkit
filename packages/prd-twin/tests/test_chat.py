import json
from pathlib import Path
import tempfile
import unittest
from browser import snapshot
from helpers import copy_fixture, mutate, sample_flow
from prd_twin.model import load_model
from prd_twin.view import render


class ChatTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.root=copy_fixture(Path(temp.name)/'repo')
        mutate(self.root,'requirements.yaml',lambda d:d['requirements'][0].update(flow=sample_flow()))

    def answer(self, requirement=None):
        return dict(summary='<img src=x onerror=alert(1)> Literal summary',requirement=requirement,
                    flow=[dict(step,core=step['kind']) for step in sample_flow()],
                    citations=[dict(path='<img src=x> literal.py',line=2)],dropped=dict(steps=1,citations=2))

    def test_synthetic_answer_opens_player_survives_filters_and_keeps_history_literal(self):
        script='const answer='+json.dumps(self.answer())+';'+r'''
let calls=0;
window.fetch=async()=>{calls++;return {ok:true,json:async()=>answer};};
$('chat-toggle').click(); await settle();
setInput($('chat-question'),'How does upload work?');$('chat-question').dispatchEvent(new Event('input',{bubbles:true}));await settle();
$('chat-form').requestSubmit();await settle();
const whole=$('flow-status').textContent;
const synthetic=twin.state().selected.synthetic;
document.querySelector('.flow-step[data-position="1"]').click();await settle();
const step=$('flow-status').textContent;
filter('nodes','Queue',false);await settle();
const kept=twin.state().selected.id;
document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape'}));await settle();
const cleared=twin.state().selected===null;
setInput($('chat-question'),'Another question');$('chat-question').dispatchEvent(new Event('input',{bubbles:true}));await settle();
$('chat-form').requestSubmit();await settle();
const history=document.querySelectorAll('.chat-answer').length;
return {whole,synthetic,step,kept,cleared,history,calls,text:$('chat-panel').textContent,injected:!!$('chat-panel').querySelector('img,script')};
'''
        result=snapshot(self.root,render(load_model(self.root),served=True),script)
        self.assertEqual(result['whole'],'Whole flow · 4 steps');self.assertTrue(result['synthetic'])
        self.assertEqual(result['step'],'Step 2 of 4');self.assertEqual(result['kept'],'answer-1');self.assertTrue(result['cleared'])
        self.assertEqual(result['history'],2);self.assertEqual(result['calls'],2)
        self.assertIn('<img src=x onerror=alert(1)> Literal summary',result['text'])
        self.assertIn('<img src=x> literal.py:2',result['text']);self.assertIn('1 step',result['text']);self.assertIn('2 citation',result['text'])
        self.assertFalse(result['injected'])

    def test_chat_layout_leaves_flows_and_fit_button_uncovered(self):
        answer=self.answer('FR-1');answer['summary']='The upload passes through the declared flow. '*80
        script='const answer='+json.dumps(answer)+';'+r'''
window.fetch=async()=>({ok:true,json:async()=>answer});
$('chat-toggle').click();await settle();
setInput($('chat-question'),'Question');$('chat-question').dispatchEvent(new Event('input',{bubbles:true}));await settle();
$('chat-form').requestSubmit();await settle();document.getAnimations().forEach(animation=>animation.finish());
const ids=['web.router','web.handler','data.blobs','data.jobs','worker.worker'];
twin.setPositions(Object.fromEntries(ids.map((id,i)=>[id,{x:[0,150,-100,200,300][i],y:i*200}])));
function fits(nodes){
  const s=twin.state(),bottom=$('chat-panel').getBoundingClientRect().top,left=$('sidebar').offsetWidth,right=innerWidth-$('details').offsetWidth;
  return nodes.every(n=>{const r=twin.radius(n.id)*s.scale,x=n.x*s.scale+s.tx,y=n.y*s.scale+s.ty;return x-r>=left&&x+r<=right&&y-r>=0&&y+r<=bottom;});
}
function reachable(){
  const button=$('fit'),r=button.getBoundingClientRect(),panel=$('chat-panel').getBoundingClientRect();
  return r.left>=0&&r.right<=$('details').getBoundingClientRect().left&&r.top>=0&&r.bottom<=panel.top&&document.elementFromPoint((r.left+r.right)/2,(r.top+r.bottom)/2)===button;
}
$('flow-whole').click();await settle();const whole=fits(twin.state().nodes.filter(n=>ids.includes(n.id)));
$('fit').click();await settle();const all=fits(twin.state().nodes),tools=reachable(),scale=twin.state().scale;
document.querySelector('.flow-step[data-position="1"]').click();await settle();
function centered(){const s=twin.state(),a=s.nodes.find(n=>n.id==='web.handler'),b=s.nodes.find(n=>n.id==='data.blobs');return Math.abs((a.y+b.y)/2*s.scale+s.ty-$('chat-panel').getBoundingClientRect().top/2)<1;}
const step=centered(),sameZoom=twin.state().scale===scale;
$('chat-toggle').click();await settle();const collapsed={centered:centered(),tools:reachable()};
$('chat-toggle').click();await settle();const reopened={centered:centered(),tools:reachable()};
return {whole,all,tools,step,sameZoom,collapsed,reopened};
'''
        for width in (1280,600):
            with self.subTest(width=width):
                result=snapshot(self.root,render(load_model(self.root),served=True),script,width=width)
                self.assertEqual(result,dict(whole=True,all=True,tools=True,step=True,sameZoom=True,
                    collapsed=dict(centered=True,tools=True),reopened=dict(centered=True,tools=True)))

    def test_requirement_hidden_by_kind_or_search_has_a_visible_history_notice(self):
        script='const answer='+json.dumps(self.answer('FR-1'))+';'+r'''
window.fetch=async()=>({ok:true,json:async()=>answer});
$('chat-toggle').click();await settle();filter('nodes','Requirement',false);await settle();
setInput($('chat-question'),'Question');$('chat-question').dispatchEvent(new Event('input',{bubbles:true}));await settle();
$('chat-form').requestSubmit();await settle();
function notice(){const element=document.querySelector('.chat-flow-notice');return element&&!element.hidden&&getComputedStyle(element).display!=='none'?element.textContent:null;}
const kind={selected:twin.state().selected,notice:notice()};
filter('nodes','Requirement',true);await settle();const restored=notice();
document.querySelector('.chat-answer button').click();await settle();const replay=twin.state().selected.id;
setInput($('search'),'extraction_jobs');$('search').dispatchEvent(new Event('input',{bubbles:true}));await settle();
const search={selected:twin.state().selected,notice:notice()};
setInput($('search'),'');$('search').dispatchEvent(new Event('input',{bubbles:true}));await settle();
return {kind,restored,replay,search,cleared:notice()};
'''
        result=snapshot(self.root,render(load_model(self.root),served=True),script)
        for cause in ('kind','search'):
            self.assertIsNone(result[cause]['selected'])
            self.assertIn('hidden by filters',result[cause]['notice'] or '')
        self.assertIsNone(result['restored']);self.assertIsNone(result['cleared'])
        self.assertEqual(result['replay'],'FR-1')

    def test_requirement_shortcut_errors_and_narrow_full_width_panel(self):
        script='const answer='+json.dumps(self.answer('FR-1'))+';'+r'''
window.fetch=async()=>({ok:true,json:async()=>answer});
$('chat-toggle').click();await settle();
async function submit(){setInput($('chat-question'),'Question');$('chat-question').dispatchEvent(new Event('input',{bubbles:true}));await settle();$('chat-form').requestSubmit();await settle();}
await submit();const selected=twin.state().selected.id;
const messages=[];
for(const status of [409,504,403]){window.fetch=async()=>({ok:false,status});await submit();messages.push($('chat-error').textContent);}
const rect=$('chat-panel').getBoundingClientRect();
return {selected,messages,width:rect.width,left:rect.left,history:document.querySelectorAll('.chat-answer').length,token:location.search};
'''
        result=snapshot(self.root,render(load_model(self.root),served=True),script,width=600)
        self.assertEqual(result['selected'],'FR-1');self.assertEqual(result['history'],1)
        for message,part in zip(result['messages'],('already answering','timed out','complete URL')):self.assertIn(part,message)
        self.assertEqual(result['width'],600);self.assertEqual(result['left'],0)
        self.assertIn('token=',result['token'])
