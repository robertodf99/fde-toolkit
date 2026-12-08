import http.client
import json
import os
from pathlib import Path
import signal
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit, parse_qs
from helpers import copy_fixture
from prd_twin.model import load_model
from prd_twin.serve import make_server


FAKE = r'''import json,os,sys,time,subprocess
mode=os.environ.get('FAKE_MODE','ok')
record=dict(argv=sys.argv[1:],cwd=os.getcwd(),stdin=sys.stdin.read(),pid=os.getpid())
if mode=='sleep':
    child=subprocess.Popen([sys.executable,'-c','import time; time.sleep(60)'])
    record['child']=child.pid
with open(os.environ['FAKE_LOG'],'w') as f:json.dump(record,f)
if mode=='sleep':time.sleep(60)
if mode=='exit':sys.exit(1)
answer=dict(summary='The router calls the handler.',requirement=None,flow=[dict(**{'from':'web.router','to':'web.handler'},kind='calls',label='Handle request')])
if mode=='bad':print('not JSON');sys.exit(0)
if '-o' in sys.argv:
    with open(sys.argv[sys.argv.index('-o')+1],'w') as f:json.dump(answer,f)
else:print(json.dumps(dict(result=json.dumps(answer)) if mode=='fallback' else dict(structured_output=answer)))
'''


class ServerTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.root=copy_fixture(Path(temp.name)/'repo');self.log=Path(temp.name)/'agent.json'
        binary=Path(temp.name)/'bin';binary.mkdir()
        for name in ('claude','codex'):
            path=binary/name;path.write_text('#!'+sys.executable+'\n'+FAKE);path.chmod(0o755)
        env=patch.dict(os.environ,PATH=str(binary)+os.pathsep+os.environ.get('PATH',''),FAKE_LOG=str(self.log),FAKE_MODE='ok')
        env.start();self.addCleanup(env.stop)
        self.server,self.url=make_server(load_model(self.root),'claude',0,.4)
        self.origin=self.url.split('/?')[0];parsed=urlsplit(self.url);self.port=parsed.port
        self.token=parse_qs(parsed.query)['token'][0]
        thread=threading.Thread(target=self.server.serve_forever,daemon=True);thread.start()
        self.addCleanup(self.server.server_close);self.addCleanup(self.server.shutdown)

    def request(self,method='POST',path='/api/ask',body=None,headers=None):
        connection=http.client.HTTPConnection('127.0.0.1',self.port,timeout=5)
        base={'Host':'127.0.0.1:'+str(self.port),'Origin':self.origin,'Content-Type':'application/json','X-PRD-Twin-Token':self.token}
        if headers:
            for k,v in headers.items():
                if v is None:base.pop(k,None)
                else:base[k]=v
        if body is None and method=='POST':body=json.dumps({'question':'How is an upload handled?'})
        connection.request(method,path,body=body,headers=base)
        response=connection.getresponse();data=response.read();result=(response.status,dict(response.getheaders()),data)
        connection.close();return result

    def test_loopback_token_page_and_security_headers(self):
        self.assertEqual(self.server.server_address[0],'127.0.0.1')
        self.assertGreater(self.port,0);self.assertGreaterEqual(len(self.token),40)
        status,headers,body=self.request('GET',urlsplit(self.url).path+'?'+urlsplit(self.url).query)
        self.assertEqual(status,200);self.assertIn(b'__prdTwin',body)
        self.assertEqual(headers['Referrer-Policy'],'no-referrer');self.assertEqual(headers['Cache-Control'],'no-store')
        self.assertEqual(headers['X-Content-Type-Options'],'nosniff');self.assertIn("connect-src 'self'",headers['Content-Security-Policy'])
        self.assertFalse(any(k.lower().startswith('access-control') for k in headers))
        for path in ('/','/?token=bad','/?token='+self.token+'&token='+self.token):
            self.assertEqual(self.request('GET',path)[0],403)
        self.assertFalse(self.log.exists())

    def test_get_helper_sends_no_request_body(self):
        observed=[]
        handler=self.server.RequestHandlerClass
        original=handler.do_GET
        def capture(request):
            observed.append(request.headers.get('Content-Length'))
            return original(request)
        with patch.object(handler,'do_GET',capture):
            status,_,_=self.request('GET',urlsplit(self.url).path+'?'+urlsplit(self.url).query)
        self.assertEqual(status,200)
        self.assertEqual(observed,[None])

    def test_get_drains_a_small_body_before_returning_the_page(self):
        import socket
        connection=http.client.HTTPConnection('127.0.0.1',self.port,timeout=5)
        self.addCleanup(connection.close)
        connection.putrequest('GET',urlsplit(self.url).path+'?'+urlsplit(self.url).query)
        connection.putheader('Content-Length','4');connection.endheaders();connection.send(b'ab')
        connection.sock.settimeout(.1)
        with self.assertRaises(socket.timeout):connection.sock.recv(1)
        connection.sock.settimeout(5);connection.send(b'cd')
        response=connection.getresponse();body=response.read()
        self.assertEqual(response.status,200)
        self.assertEqual(len(body),int(response.getheader('Content-Length')))
        self.assertIn(b'__prdTwin',body)
        self.assertFalse(self.log.exists())

    def test_get_rejects_oversized_or_ambiguous_body_framing(self):
        path=urlsplit(self.url).path+'?'+urlsplit(self.url).query
        self.assertEqual(self.request('GET',path,body=b'',headers={'Content-Length':'16385'})[0],413)
        for headers in ({'Content-Length':'invalid'},{'Transfer-Encoding':'chunked'}):
            self.assertEqual(self.request('GET',path,body=b'',headers=headers)[0],400)
        self.assertFalse(self.log.exists())

    def test_untrusted_requests_never_launch_agent(self):
        for headers in ({'X-PRD-Twin-Token':None},{'X-PRD-Twin-Token':'bad'},{'Host':'localhost:'+str(self.port)},
                        {'Host':'evil.test'},{'Origin':None},{'Origin':'https://evil.test'},
                        {'Origin':self.origin+'/'},{'Content-Type':'text/plain'},{'Content-Type':None}):
            with self.subTest(headers=headers):self.assertEqual(self.request(headers=headers)[0],403)
        self.assertFalse(self.log.exists())

    def test_only_exact_routes_exist_without_cors_preflight(self):
        for method,path in (('GET','/other'),('GET','/api/ask'),('POST','/'),('POST','/api/ask?x=1'),('OPTIONS','/api/ask'),('PUT','/api/ask'),('BOGUS','/api/ask')):
            self.assertEqual(self.request(method,path)[0],404,(method,path))
        self.assertEqual(self.request('BOGUS','/api/ask',headers={'Host':'evil.test'})[0],403)
        self.assertFalse(self.log.exists())

    def test_body_and_question_limits_and_malformed_requests(self):
        self.assertEqual(self.request(body='x'*16385)[0],413)
        for body in ('invalid','[]','{}','{"question":null}','{"question":true}',json.dumps({'question':' '*5}),json.dumps({'question':'x'*2001}),'{"question":"x","extra":1}'):
            with self.subTest(body=body[:40]):self.assertEqual(self.request(body=body)[0],400)
        self.assertFalse(self.log.exists())

    def test_valid_request_runs_one_agent_outside_the_repo_with_stdin_only(self):
        question='A question with $(shell) and --dangerously-flag'
        status,_,body=self.request(body=json.dumps({'question':question}))
        self.assertEqual(status,200,body)
        answer=json.loads(body);self.assertEqual(answer['flow'][0]['core'],'calls')
        self.assertEqual(answer['dropped'],dict(steps=0))
        self.assertEqual(set(answer),{'summary','requirement','flow','dropped'})
        record=json.loads(self.log.read_text());self.assertNotEqual(record['cwd'],str(self.root))
        self.assertTrue(Path(record['cwd']).name.startswith('prd-twin-agent-'))
        self.assertFalse(Path(record['cwd']).exists(),'The scratch working directory must be cleaned up')
        self.assertIn(question,record['stdin']);self.assertFalse(any(question in a for a in record['argv']))
        self.assertEqual(record['argv'][record['argv'].index('--tools')+1],'')

    def test_page_exposes_available_agents_and_default_without_offline_chat_config(self):
        from prd_twin.view import render
        status,_,body=self.request('GET',urlsplit(self.url).path+'?'+urlsplit(self.url).query)
        self.assertEqual(status,200)
        payload=json.loads(body.decode().split('<script id="twin-data" type="application/json">')[1].split('</script>')[0])
        self.assertEqual(payload['chat'],dict(defaultAgent='claude',agents=[dict(id='claude',available=True),dict(id='codex',available=True)]))
        self.assertNotIn('"defaultAgent"',render(load_model(self.root)))

    def test_explicit_available_agent_runs_and_unknown_or_unavailable_never_launches(self):
        for selected in ('unknown',None,[],1):
            with self.subTest(agent=selected):
                status,_,body=self.request(body=json.dumps(dict(question='Question',agent=selected)))
                self.assertEqual(status,400,body)
                self.assertFalse(self.log.exists())
        for selected,first_arg in (('claude','-p'),('codex','exec')):
            with self.subTest(agent=selected):
                question='A standalone question $(not-a-shell-command)'
                status,_,body=self.request(body=json.dumps(dict(question=question,agent=selected)))
                self.assertEqual(status,200,body)
                self.assertEqual(json.loads(body)['flow'][0]['core'],'calls')
                record=json.loads(self.log.read_text())
                self.assertEqual(record['argv'][0],first_arg)
                self.assertIn(question,record['stdin']);self.assertFalse(any(question in arg for arg in record['argv']))
                self.assertTrue(Path(record['cwd']).name.startswith('prd-twin-agent-'))
                self.assertFalse(Path(record['cwd']).exists())
                if selected=='codex':self.assertEqual(Path(record['argv'][record['argv'].index('-C')+1]).resolve(),Path(record['cwd']).resolve())

    def test_model_override_is_only_sent_to_its_default_agent(self):
        calls=[]
        def answer(_model,selected,_question,_timeout,agent_model,**_kwargs):
            calls.append((selected,agent_model))
            return dict(summary='A graph answer.',requirement=None,flow=[],dropped=dict(steps=0))
        server,url=make_server(load_model(self.root),'claude',0,10,agent_model='claude-model')
        self.addCleanup(server.server_close);self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        parsed=urlsplit(url)
        with patch('prd_twin.serve.run_agent',side_effect=answer):
            for selected in ('claude','codex'):
                connection=http.client.HTTPConnection('127.0.0.1',parsed.port,timeout=5)
                try:
                    connection.request('POST','/api/ask',json.dumps(dict(question='Question',agent=selected)),
                        {'Origin':'http://'+parsed.netloc,'Content-Type':'application/json','X-PRD-Twin-Token':parse_qs(parsed.query)['token'][0]})
                    response=connection.getresponse();body=response.read();self.assertEqual(response.status,200,body)
                finally:
                    connection.close()
        self.assertEqual(calls,[('claude','claude-model'),('codex',None)])

    def test_bad_exit_bad_json_and_result_fallback(self):
        for mode in ('exit','bad'):
            os.environ['FAKE_MODE']=mode;self.assertEqual(self.request()[0],502)
        os.environ['FAKE_MODE']='fallback';self.assertEqual(self.request()[0],200)
        self.assertEqual(self.request()[0],200,'Failure must release the busy lock')

    def test_installed_codex_can_be_the_startup_default(self):
        server,url=make_server(load_model(self.root),'codex')
        self.addCleanup(server.server_close)
        self.assertEqual(server.agent,'codex')
        self.assertTrue(url.startswith('http://127.0.0.1:'))
        self.assertFalse(self.log.exists())

    def test_missing_default_agent_is_refused_at_startup(self):
        with patch('shutil.which',return_value=None),self.assertRaisesRegex(ValueError,'not installed on PATH'):
            make_server(load_model(self.root),'claude')
        self.assertFalse(self.log.exists())

    def test_uninstalled_codex_is_unavailable_and_cannot_be_requested(self):
        with patch('shutil.which',side_effect=lambda name:'/fake/claude' if name=='claude' else None):
            server,url=make_server(load_model(self.root),'claude')
            self.addCleanup(server.server_close)
            with self.assertRaisesRegex(ValueError,'not installed on PATH'):
                make_server(load_model(self.root),'codex')
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        parsed=urlsplit(url)
        def request(method,path,body=None):
            connection=http.client.HTTPConnection('127.0.0.1',parsed.port,timeout=5)
            try:
                connection.request(method,path,body,{'Origin':'http://'+parsed.netloc,'Content-Type':'application/json','X-PRD-Twin-Token':parse_qs(parsed.query)['token'][0]})
                response=connection.getresponse();return response.status,response.read()
            finally:
                connection.close()
        status,body=request('GET',parsed.path+'?'+parsed.query)
        self.assertEqual(status,200)
        payload=json.loads(body.decode().split('<script id="twin-data" type="application/json">')[1].split('</script>')[0])
        self.assertEqual(payload['chat']['agents'],[dict(id='claude',available=True),dict(id='codex',available=False)])
        status,body=request('POST','/api/ask',json.dumps(dict(question='Question',agent='codex')))
        self.assertEqual(status,400,body);self.assertFalse(self.log.exists())

    def wait_for_agent(self):
        deadline=time.monotonic()+3
        while time.monotonic()<deadline:
            try:return json.loads(self.log.read_text())
            except (OSError,ValueError):time.sleep(.01)
        self.fail('Fake agent did not start')

    def test_server_close_kills_an_active_agent(self):
        os.environ['FAKE_MODE']='sleep';result=[]
        thread=threading.Thread(target=lambda:result.append(self.request()));thread.start()
        record=self.wait_for_agent()
        self.server.server_close()
        thread.join(.25)
        self.assertFalse(thread.is_alive(), 'Closing the server must cancel the agent immediately')
        for pid in (record['pid'],record['child']):
            with self.assertRaises(ProcessLookupError):os.kill(pid,0)

    def test_shutdown_kills_the_running_agent_process_group(self):
        os.environ['FAKE_MODE']='sleep'
        server,url=make_server(load_model(self.root),'claude',0,10)
        self.addCleanup(server.server_close);self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        parsed=urlsplit(url)
        def ask():
            connection=http.client.HTTPConnection('127.0.0.1',parsed.port,timeout=5)
            try:
                connection.request('POST','/api/ask',json.dumps({'question':'Question'}),
                    {'Origin':'http://'+parsed.netloc,'Content-Type':'application/json','X-PRD-Twin-Token':parse_qs(parsed.query)['token'][0]})
                connection.getresponse().read()
            except (OSError,http.client.HTTPException):
                pass
            finally:
                connection.close()
        request=threading.Thread(target=ask,daemon=True);request.start()
        record=self.wait_for_agent()
        server.shutdown();request.join(.25)
        self.assertFalse(request.is_alive(),'shutdown must cancel the agent before returning')
        for pid in (record['pid'],record['child']):
            with self.assertRaises(ProcessLookupError):os.kill(pid,0)

    def test_shutdown_refuses_new_launches_and_is_idempotent(self):
        import subprocess
        self.server.cancel_agent();self.server.cancel_agent()
        with patch('subprocess.Popen',wraps=subprocess.Popen) as launch:
            self.assertEqual(self.request()[0],502)
        launch.assert_not_called()
        self.assertFalse(self.log.exists())

    def test_busy_and_timeout_kill_entire_process_group(self):
        for selected,other in (('claude','codex'),('codex','claude')):
            with self.subTest(agent=selected):
                self.log.unlink(missing_ok=True)
                os.environ['FAKE_MODE']='sleep';result=[]
                body=json.dumps(dict(question='Question',agent=selected))
                thread=threading.Thread(target=lambda:result.append(self.request(body=body)));thread.start()
                record=self.wait_for_agent()
                self.assertEqual(self.request(body=json.dumps(dict(question='Question',agent=other)))[0],409)
                thread.join(5);self.assertFalse(thread.is_alive());self.assertEqual(result[0][0],504)
                for pid in (record['pid'],record['child']):
                    with self.assertRaises(ProcessLookupError):os.kill(pid,0)
                os.environ['FAKE_MODE']='ok';self.assertEqual(self.request(body=body)[0],200)
