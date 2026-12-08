import json
from pathlib import Path
import tempfile
import unittest
from browser import snapshot
from helpers import copy_fixture, mutate, sample_flow
from prd_twin.model import load_model
from prd_twin.view import render


COMPOSER = r'''
async function typeQuestion(text){setInput($('chat-question'),text);$('chat-question').dispatchEvent(new Event('input',{bubbles:true}));await settle();}
async function submit(text='Question'){await typeQuestion(text);$('chat-form').requestSubmit();await settle();}
function finishTransitions(){document.getAnimations().filter(a=>a.effect.getTiming().iterations!==Infinity).forEach(a=>a.finish());}
'''


class ChatTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.root=copy_fixture(Path(temp.name)/'repo')
        mutate(self.root,'requirements.yaml',lambda d:d['requirements'][0].update(flow=sample_flow()))

    def answer(self, requirement=None):
        return dict(summary='<img src=x onerror=alert(1)> Literal summary',requirement=requirement,
                    flow=[dict({k:v for k,v in step.items() if k!='paths'},core=step['kind']) for step in sample_flow()],
                    dropped=dict(steps=1))

    def test_model_picker_switches_icons_persists_and_sends_the_selected_agent(self):
        script=COMPOSER+'const answer='+json.dumps(self.answer())+';'+r'''
localStorage.removeItem('prd-twin-agent');
let sent;
window.fetch=async(url,init)=>{sent=JSON.parse(init.body);return {ok:true,json:async()=>answer};};
if(!$('chat-model-toggle'))return {missing:'model picker'};
const initial={name:$('chat-model-toggle').getAttribute('aria-label'),icon:document.querySelector('.chat-composer-row svg').getAttribute('data-agent')};
$('chat-model-toggle').click();await settle();
const menu={codexEnabled:document.querySelector('[data-agent-option=codex]').getAttribute('aria-disabled')==='false',reason:document.querySelector('[data-agent-option=codex]').getAttribute('aria-describedby'),open:!$('chat-model-menu').hidden,roles:[...$('chat-model-menu').querySelectorAll('button')].map(b=>b.getAttribute('role'))};
document.querySelector('[data-agent-option="codex"]').click();await settle();
const switched={name:$('chat-model-toggle').getAttribute('aria-label'),icon:document.querySelector('.chat-composer-row svg').getAttribute('data-agent'),stored:localStorage.getItem('prd-twin-agent'),closed:$('chat-model-menu').hidden};
await submit('A standalone question');
return {initial,menu,switched,sent};
'''
        config=dict(defaultAgent='claude',agents=[dict(id='claude',available=True),dict(id='codex',available=True)])
        result=snapshot(self.root,render(load_model(self.root),served=True,chat=config),script)
        self.assertNotIn('missing',result)
        self.assertIn('Claude',result['initial']['name']);self.assertEqual(result['initial']['icon'],'claude')
        self.assertEqual(result['menu'],dict(codexEnabled=True,reason=None,open=True,roles=['menuitemradio','menuitemradio']))
        self.assertIn('ChatGPT',result['switched']['name']);self.assertEqual(result['switched']['icon'],'codex')
        self.assertEqual(result['switched']['stored'],'codex');self.assertTrue(result['switched']['closed'])
        self.assertEqual(result['sent'],dict(question='A standalone question',agent='codex'))
        # A fresh document in the same fixture/profile keeps the valid choice.
        result=snapshot(self.root,render(load_model(self.root),served=True,chat=config),r'''return {name:$('chat-model-toggle').getAttribute('aria-label'),icon:document.querySelector('.chat-composer-row svg').getAttribute('data-agent')};''')
        self.assertIn('ChatGPT',result['name']);self.assertEqual(result['icon'],'codex')

    def test_unavailable_model_is_disabled_and_stale_preference_falls_back(self):
        script=r'''
if(!$('chat-model-toggle'))return {missing:'model picker'};
$('chat-model-toggle').click();await settle();
const codex=document.querySelector('[data-agent-option="codex"]');
document.activeElement.dispatchEvent(new KeyboardEvent('keydown',{key:'End',bubbles:true,cancelable:true}));await settle();
const reason=document.getElementById(codex.getAttribute('aria-describedby'));
const result={disabled:codex.getAttribute('aria-disabled'),focusable:!codex.disabled&&document.activeElement===codex,reason:reason?.textContent,visible:!!reason&&reason.getBoundingClientRect().height>0};
codex.click();await settle();result.name=$('chat-model-toggle').getAttribute('aria-label');result.open=!$('chat-model-menu').hidden;
localStorage.setItem('prd-twin-agent','codex');return result;
'''
        result=snapshot(self.root,render(load_model(self.root),served=True),script)
        self.assertNotIn('missing',result);self.assertEqual(result['disabled'],'true');self.assertTrue(result['focusable'])
        self.assertTrue(result['visible']);self.assertTrue(result['open'])
        self.assertEqual(result['reason'],'ChatGPT is not installed on PATH');self.assertIn('Claude',result['name'])
        result=snapshot(self.root,render(load_model(self.root),served=True),r'''return {name:$('chat-model-toggle').getAttribute('aria-label')};''')
        self.assertIn('Claude',result['name'])

    def test_enter_sends_shift_enter_and_composition_keep_editing(self):
        script=COMPOSER+'const answer='+json.dumps(self.answer())+';'+r'''
let calls=0,resolve;
window.fetch=()=>{calls++;return new Promise(done=>{resolve=()=>done({ok:true,json:async()=>answer});});};
const input=$('chat-question'),send=$('chat-send');
if(!send)return {missing:'round send button'};
const idle={disabled:send.disabled,rows:input.rows,placeholder:input.placeholder};
await typeQuestion('How does upload work?');
const colour=getComputedStyle(send).backgroundColor;
const shift=new KeyboardEvent('keydown',{key:'Enter',shiftKey:true,bubbles:true,cancelable:true});input.dispatchEvent(shift);await settle();
const shifted={prevented:shift.defaultPrevented,calls,value:input.value};
const composing=new KeyboardEvent('keydown',{key:'Enter',isComposing:true,bubbles:true,cancelable:true});input.dispatchEvent(composing);await settle();
const composed={prevented:composing.defaultPrevented,calls};
const enter=new KeyboardEvent('keydown',{key:'Enter',bubbles:true,cancelable:true});input.dispatchEvent(enter);await settle();
const working={prevented:enter.defaultPrevented,calls,disabled:$('chat-send').disabled,question:document.querySelector('.chat-bubble').textContent,status:document.querySelector('.chat-thinking').textContent};
await new Promise(done=>setTimeout(done,1100));const timer=document.querySelector('.chat-timer').textContent;
resolve();await settle();
return {idle,colour,shifted,composed,working,timer,answered:!!document.querySelector('.chat-answer')};
'''
        result=snapshot(self.root,render(load_model(self.root),served=True),script)
        self.assertNotIn('missing',result)
        self.assertEqual(result['idle'],dict(disabled=True,rows=1,placeholder='Ask how part of the product works…'))
        self.assertEqual(result['colour'],'rgb(217, 119, 87)')
        self.assertEqual(result['shifted'],dict(prevented=False,calls=0,value='How does upload work?'))
        self.assertEqual(result['composed'],dict(prevented=False,calls=0))
        self.assertTrue(result['working']['prevented']);self.assertEqual(result['working']['calls'],1)
        self.assertTrue(result['working']['disabled']);self.assertEqual(result['working']['question'],'How does upload work?')
        self.assertIn('Reading the twin…',result['working']['status'])
        self.assertRegex(result['timer'],r'^0:0[1-9]$');self.assertTrue(result['answered'])

    def test_placeholder_changes_after_first_answer_and_input_grows(self):
        script=COMPOSER+'const answer='+json.dumps(self.answer())+';'+r'''
window.fetch=async()=>({ok:true,json:async()=>answer});
const initial=$('chat-question').offsetHeight;
await typeQuestion('First line\nSecond line\nThird line');const multiline=$('chat-question').offsetHeight;
$('chat-form').requestSubmit();await settle();
const after={placeholder:$('chat-question').placeholder,value:$('chat-question').value,height:$('chat-question').offsetHeight};
await submit('An independent question');
return {initial,multiline,after,question:document.querySelector('.chat-bubble').textContent};
'''
        result=snapshot(self.root,render(load_model(self.root),served=True),script)
        self.assertGreater(result['multiline'],result['initial'])
        self.assertEqual(result['after'],dict(placeholder='Ask another question…',value='',height=result['initial']))
        self.assertEqual(result['question'],'An independent question')

    def test_typing_uses_the_composer_border_without_changing_button_focus(self):
        script=COMPOSER+r'''
const composer=$('chat-form'),input=$('chat-question'),idle=getComputedStyle(composer).borderTopColor;
input.focus();await typeQuestion('A question being typed');
const typing={outline:getComputedStyle(input).outlineStyle,border:getComputedStyle(composer).borderTopColor,focused:document.activeElement===input};
$('chat-send').focus();await settle();const button={outline:getComputedStyle($('chat-send')).outlineStyle,width:getComputedStyle($('chat-send')).outlineWidth};
$('search').focus();await settle();return {idle,typing,button,blurred:getComputedStyle(composer).borderTopColor};
'''
        result=snapshot(self.root,render(load_model(self.root),served=True),script)
        self.assertTrue(result['typing']['focused']);self.assertEqual(result['typing']['outline'],'none')
        self.assertNotEqual(result['typing']['border'],result['idle'])
        self.assertEqual(result['button'],dict(outline='solid',width='2px'))
        self.assertEqual(result['blurred'],result['idle'])

    def test_composer_is_one_row_and_keeps_actions_at_the_bottom_when_input_grows(self):
        script=COMPOSER+r'''
const form=$('chat-form'),input=$('chat-question'),picker=$('chat-model-toggle'),send=$('chat-send');
const row=input.closest('.chat-composer-row'),icon=row.querySelector('svg');
const idle={height:form.getBoundingClientRect().height,sameRow:row.contains(picker)&&row.contains(send),ordered:!!(picker.compareDocumentPosition(input)&Node.DOCUMENT_POSITION_FOLLOWING)&&!!(input.compareDocumentPosition(send)&Node.DOCUMENT_POSITION_FOLLOWING),border:getComputedStyle(picker).borderTopWidth,background:getComputedStyle(picker).backgroundColor,icons:picker.querySelectorAll('svg').length,text:picker.textContent.trim(),label:picker.getAttribute('aria-label')};
await typeQuestion('First line\nSecond line\nThird line\nFourth line');
const a=input.getBoundingClientRect(),b=picker.getBoundingClientRect(),c=send.getBoundingClientRect(),d=icon.getBoundingClientRect();
const growing={taller:form.getBoundingClientRect().height>idle.height,aligned:Math.abs(a.bottom-b.bottom)<1&&Math.abs(a.bottom-c.bottom)<1,iconAligned:Math.abs((d.top+d.bottom)/2-(c.top+c.bottom)/2)<1};
picker.click();await settle();const menu=$('chat-model-menu').getBoundingClientRect();
return {idle,growing,menuAbove:menu.bottom<=picker.getBoundingClientRect().top,menuOnscreen:menu.left>=0&&menu.right<=innerWidth};
'''
        for width in (500,600,1280):
            for agent,name in (('claude','Claude'),('codex','ChatGPT')):
                with self.subTest(width=width,agent=agent):
                    config=dict(defaultAgent=agent,agents=[dict(id='claude',available=True),dict(id='codex',available=True)])
                    result=snapshot(self.root,render(load_model(self.root),served=True,chat=config),script,width=width)
                    self.assertLessEqual(result['idle']['height'],66)
                    self.assertEqual({k:v for k,v in result['idle'].items() if k!='height'},dict(sameRow=True,ordered=True,border='0px',background='rgba(0, 0, 0, 0)',icons=1,text='',label='Model: '+name+' (change)'))
                    self.assertEqual(result['growing'],dict(taller=True,aligned=True,iconAligned=True))
                    self.assertTrue(result['menuAbove']);self.assertTrue(result['menuOnscreen'])

    def test_history_toggle_restores_answer_and_close_keeps_composer(self):
        script=COMPOSER+'const answer='+json.dumps(self.answer())+';'+r'''
window.fetch=async()=>({ok:true,json:async()=>answer});
const visibleHistory=()=>!!$('chat-history-toggle')&&$('chat-history-toggle').getBoundingClientRect().height>0;
const empty=!visibleHistory();
await submit('First question');const first=!visibleHistory();
await submit('Second question');
const toggle=$('chat-history-toggle'),before={text:toggle.getAttribute('aria-label')||toggle.textContent,expanded:toggle.getAttribute('aria-expanded'),hidden:$('chat-history').hidden,inHeader:!!toggle.closest('.chat-card-header'),outsideComposer:!$('chat-form').contains(toggle)};
toggle.focus();toggle.click();await settle();
const opened={expanded:$('chat-history-toggle').getAttribute('aria-expanded'),count:document.querySelectorAll('.chat-history-answer').length,visible:$('chat-history').getBoundingClientRect().height>0,focused:document.activeElement===$('chat-history-toggle')};
document.querySelector('.chat-history-answer').click();await settle();
const restored={question:document.querySelector('.chat-bubble').textContent,selected:twin.state().selected.id,hidden:$('chat-history').hidden};
$('chat-close').click();await settle();
const closed=!document.querySelector('.chat-answer-content,.chat-bubble'),focused=document.activeElement===$('chat-question'),afterClose=$('chat-history-toggle').getAttribute('aria-label');
$('chat-history-toggle').click();await settle();
return {empty,first,before,opened,restored,afterClose,closed,composer:!!$('chat-question'),focused,reopenedCount:document.querySelectorAll('.chat-history-answer').length};
'''
        result=snapshot(self.root,render(load_model(self.root),served=True),script)
        self.assertTrue(result['empty']);self.assertTrue(result['first'])
        self.assertIn('1 earlier answer',result['before']['text'])
        self.assertTrue(result['before']['inHeader']);self.assertTrue(result['before']['outsideComposer'])
        self.assertEqual(result['before']['expanded'],'false');self.assertTrue(result['before']['hidden'])
        self.assertEqual(result['opened'],dict(expanded='true',count=1,visible=True,focused=True))
        self.assertEqual(result['restored'],dict(question='First question',selected='answer-1',hidden=True))
        self.assertTrue(result['closed']);self.assertTrue(result['composer']);self.assertTrue(result['focused'])
        self.assertIn('2 earlier answers',result['afterClose']);self.assertEqual(result['reopenedCount'],2)

    def test_answer_actions_keep_requirement_flow_and_details_available(self):
        answer=self.answer('FR-1');answer['flow']=[]
        script=COMPOSER+'const answer='+json.dumps(answer)+';'+r'''
window.fetch=async()=>({ok:true,json:async()=>answer});await submit();
const actions=[...document.querySelectorAll('.chat-answer-content button')].map(button=>button.textContent);
const highlighted={tab:twin.state().activeTab,steps:twin.state().flow.length};
document.querySelector('.flow-step[data-position="1"]').click();await settle();const step=$('flow-status').textContent;
document.querySelector('.chat-open-requirement').click();await settle();const details={selected:twin.state().selected.id,tab:twin.state().activeTab};
document.querySelector('.chat-play').click();await settle();
return {actions,highlighted,step,details,whole:$('flow-status').textContent};
'''
        result=snapshot(self.root,render(load_model(self.root),served=True),script)
        self.assertEqual(result['actions'],['Play flow','Open requirement FR-1'])
        self.assertEqual(result['highlighted'],dict(tab='flow',steps=4))
        self.assertEqual(result['step'],'Step 2 of 4');self.assertEqual(result['details'],dict(selected='FR-1',tab='overview'))
        self.assertEqual(result['whole'],'Whole flow · 4 steps')

    def test_long_history_stays_above_multiline_composer_on_narrow_screens(self):
        script=COMPOSER+'const answer='+json.dumps(self.answer())+';'+r'''
window.fetch=async()=>({ok:true,json:async()=>answer});
for(let i=0;i<20;i++)await submit('A previous question '+i);
await typeQuestion('First line\nSecond line\nThird line\nFourth line');
$('chat-history-toggle').click();await settle();
const card=document.querySelector('.chat-card').getBoundingClientRect(),composer=$('chat-form').getBoundingClientRect(),scroll=document.querySelector('.chat-scroll');
return {width:innerWidth,separate:card.bottom<composer.top,onscreen:card.top>=0&&composer.bottom<=innerHeight,scrolls:scroll.scrollHeight>scroll.clientHeight,fade:scroll.classList.contains('fade-bottom')};
'''
        for width in (500,600):
            with self.subTest(width=width):
                result=snapshot(self.root,render(load_model(self.root),served=True),script,width=width)
                self.assertEqual(result,dict(width=width,separate=True,onscreen=True,scrolls=True,fade=True))

    def test_synthetic_answer_opens_player_survives_filters_and_keeps_history_literal(self):
        script=COMPOSER+'const answer='+json.dumps(self.answer())+';'+r'''
let calls=0;
window.fetch=async()=>{calls++;return {ok:true,json:async()=>answer};};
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
const history=$('chat-history-toggle').getAttribute('aria-label');
return {whole,synthetic,step,kept,cleared,history,calls,text:$('chat-panel').textContent,injected:!!$('chat-panel').querySelector('img,script')};
'''
        result=snapshot(self.root,render(load_model(self.root),served=True),script)
        self.assertEqual(result['whole'],'Whole flow · 4 steps');self.assertTrue(result['synthetic'])
        self.assertEqual(result['step'],'Step 2 of 4');self.assertEqual(result['kept'],'answer-1');self.assertTrue(result['cleared'])
        self.assertIn('1 earlier answer',result['history']);self.assertEqual(result['calls'],2)
        self.assertIn('<img src=x onerror=alert(1)> Literal summary',result['text'])
        self.assertIn('1 step',result['text']);self.assertNotIn('citation',result['text'])
        self.assertFalse(result['injected'])

    def test_chat_layout_leaves_flows_and_fit_button_uncovered(self):
        answer=self.answer('FR-1');answer['summary']='The upload passes through the declared flow. '*80
        script=COMPOSER+'const answer='+json.dumps(answer)+';'+r'''
window.fetch=async()=>({ok:true,json:async()=>answer});
setInput($('chat-question'),'Question');$('chat-question').dispatchEvent(new Event('input',{bubbles:true}));await settle();
$('chat-form').requestSubmit();await settle();finishTransitions();
const scroll=document.querySelector('.chat-scroll'),scrolls=scroll.scrollHeight>scroll.clientHeight&&scroll.classList.contains('fade-bottom');
const ids=['web.router','web.handler','data.blobs','data.jobs','worker.worker'];
twin.setPositions(Object.fromEntries(ids.map((id,i)=>[id,{x:[0,150,-100,200,300][i],y:i*200}])));
function fits(nodes){
  const s=twin.state(),bottom=$('chat-panel').getBoundingClientRect().top,left=$('sidebar').offsetWidth,right=innerWidth-$('details').offsetWidth;
  return nodes.every(n=>{const r=twin.radius(n.id)*s.scale,x=n.x*s.scale+s.tx,y=n.y*s.scale+s.ty;return x-r>=left&&x+r<=right&&y-r>=0&&y+r<=bottom;});
}
function reachable(){
  const button=$('fit'),r=button.getBoundingClientRect();
  return r.left>=0&&r.right<=$('details').getBoundingClientRect().left&&r.top>=0&&r.bottom<=obstructionTop()&&document.elementFromPoint((r.left+r.right)/2,(r.top+r.bottom)/2)===button;
}
$('flow-whole').click();await settle();const whole=fits(twin.state().nodes.filter(n=>ids.includes(n.id)));
$('fit').click();await settle();const all=fits(twin.state().nodes),tools=reachable(),scale=twin.state().scale;
document.querySelector('.flow-step[data-position="1"]').click();await settle();
function obstructionTop(){return Math.min($('chat-panel').getBoundingClientRect().top,$('chat-model-menu').hidden?innerHeight:$('chat-model-menu').getBoundingClientRect().top);}
function centered(){const s=twin.state(),a=s.nodes.find(n=>n.id==='web.handler'),b=s.nodes.find(n=>n.id==='data.blobs');return Math.abs((a.y+b.y)/2*s.scale+s.ty-obstructionTop()/2)<1;}
const step=centered(),sameZoom=twin.state().scale===scale;
$('chat-close').click();await settle();const collapsed={centered:centered(),tools:reachable()};
$('chat-model-toggle').dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowDown',bubbles:true,cancelable:true}));await settle();
const menu={centered:centered(),tools:reachable(),focused:document.activeElement.getAttribute('data-agent-option')==='claude'};
document.activeElement.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true,cancelable:true}));await settle();
const escaped={selected:!!twin.state().selected,closed:$('chat-model-menu').hidden,focused:document.activeElement===$('chat-model-toggle')};
$('chat-history-toggle').click();await settle();document.querySelector('.chat-history-answer').click();await settle();
document.querySelector('.flow-step[data-position="1"]').click();await settle();
const reopened={centered:centered(),tools:reachable()};
await typeQuestion('First line\nSecond line\nThird line\nFourth line');const expanded={centered:centered(),tools:reachable()};
return {whole,all,tools,step,sameZoom,scrolls,collapsed,menu,escaped,reopened,expanded};
'''
        for width in (1280,600):
            with self.subTest(width=width):
                result=snapshot(self.root,render(load_model(self.root),served=True),script,width=width)
                self.assertEqual(result,dict(whole=True,all=True,tools=True,step=True,sameZoom=True,scrolls=True,
                    collapsed=dict(centered=True,tools=True),menu=dict(centered=True,tools=True,focused=True),
                    escaped=dict(selected=True,closed=True,focused=True),reopened=dict(centered=True,tools=True),expanded=dict(centered=True,tools=True)))

    def test_requirement_hidden_by_kind_or_search_has_a_visible_history_notice(self):
        script=COMPOSER+'const answer='+json.dumps(self.answer('FR-1'))+';'+r'''
window.fetch=async()=>({ok:true,json:async()=>answer});
filter('nodes','Requirement',false);await settle();
setInput($('chat-question'),'Question');$('chat-question').dispatchEvent(new Event('input',{bubbles:true}));await settle();
$('chat-form').requestSubmit();await settle();
function notice(){const element=document.querySelector('.chat-flow-notice');return element&&!element.hidden&&getComputedStyle(element).display!=='none'?element.textContent:null;}
const kind={selected:twin.state().selected,notice:notice()};
filter('nodes','Requirement',true);await settle();const restored=notice();
document.querySelector('.chat-play').click();await settle();const replay=twin.state().selected.id;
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
        script=COMPOSER+'const answer='+json.dumps(self.answer('FR-1'))+';'+r'''
window.fetch=async()=>({ok:true,json:async()=>answer});
await submit();const selected=twin.state().selected.id;
const messages=[];
for(const status of [409,504,403]){window.fetch=async()=>({ok:false,status});await submit();messages.push($('chat-error').textContent);}
const rect=$('chat-panel').getBoundingClientRect();
return {selected,messages,width:rect.width,left:rect.left,history:$('chat-history-toggle').getAttribute('aria-label'),token:location.search,card:!!$('chat-error').closest('.chat-card')};
'''
        result=snapshot(self.root,render(load_model(self.root),served=True),script,width=600)
        self.assertEqual(result['selected'],'FR-1');self.assertIn('1 earlier answer',result['history']);self.assertTrue(result['card'])
        for message,part in zip(result['messages'],('already answering','timed out','complete URL')):self.assertIn(part,message)
        self.assertEqual(result['width'],600);self.assertEqual(result['left'],0)
        self.assertIn('token=',result['token'])

    def test_server_400_reason_is_visible_as_literal_text(self):
        script=COMPOSER+r'''
window.fetch=async()=>({ok:false,status:400,json:async()=>({error:'<img src=x onerror=alert(1)> Choose an available agent.'})});
await submit();return {text:$('chat-error').textContent,injected:!!$('chat-error').querySelector('img,script')};
'''
        result=snapshot(self.root,render(load_model(self.root),served=True),script)
        self.assertEqual(result,dict(text='<img src=x onerror=alert(1)> Choose an available agent.',injected=False))
