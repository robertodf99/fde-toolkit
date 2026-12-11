/* Optional real DOM checks in a disposable Chrome profile; no Gmail account. */
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {readFileSync, mkdtempSync, rmSync, writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {once} from 'node:events';

const chromePath = process.env.MAIL_GUARD_CHROME;
if (!chromePath) throw Error('Set MAIL_GUARD_CHROME to Chrome stable (uses a disposable profile).');
const source = name => readFileSync(new URL(`../extension/${name}`, import.meta.url), 'utf8');
const core = source('core.js'), content = source('content.js'), css = source('dialog.css');
const profile = mkdtempSync(join(tmpdir(), 'mail-guard-chrome-'));
const chrome = spawn(chromePath, ['--headless=new', '--no-first-run', '--no-default-browser-check',
  '--disable-gpu', '--remote-debugging-port=0', `--user-data-dir=${profile}`, 'about:blank'], {stdio: ['ignore', 'ignore', 'pipe']});
let socket;
try {
  const endpoint = await new Promise((resolve, reject) => {
    let output = '';
    const timer = setTimeout(() => reject(Error('Chrome startup timed out')), 15000);
    chrome.stderr.on('data', data => {
      output += data;
      const match = output.match(/DevTools listening on (ws:\/\/[^\s]+)/);
      if (match) {clearTimeout(timer); resolve(match[1]);}
    });
    chrome.on('exit', () => {clearTimeout(timer); reject(Error('Chrome exited during startup'));});
  });
  const base = endpoint.replace('ws://', 'http://').replace(/\/devtools\/browser\/.*/, '');
  const pages = await (await fetch(base + '/json/list')).json();
  socket = new WebSocket(pages.find(page => page.type === 'page').webSocketDebuggerUrl);
  await once(socket, 'open');
  let serial = 0;
  const pending = new Map();
  socket.addEventListener('message', event => {
    const result = JSON.parse(event.data), task = pending.get(result.id);
    if (task) {pending.delete(result.id); result.error ? task.reject(result.error) : task.resolve(result.result);}
  });
  const call = (method, params = {}) => new Promise((resolve, reject) => {
    const id = ++serial; pending.set(id, {resolve, reject}); socket.send(JSON.stringify({id, method, params}));
  });
  const evaluate = async expression => {
    const result = await call('Runtime.evaluate', {expression, awaitPromise: true, returnByValue: true});
    if (result.exceptionDetails) throw Error(JSON.stringify(result.exceptionDetails));
    return result.result.value;
  };
  await evaluate(`document.body.innerHTML = ${JSON.stringify(`
    <h1>Mail Guard · local compose fixture</h1>
    <div role="dialog" id="compose" style="padding:24px;border:1px solid #ddd;width:600px">
      <div data-recipient-type="to"><span email="alex@example.com" name="Alex Reed">Alex Reed</span></div>
      <div data-recipient-type="cc"><span email="bea@example.com" name="Bea Vale">Bea Vale</span></div>
      <div data-recipient-type="bcc"><span email="casey@example.com" name="Casey Wren">Casey Wren</span></div>
      <input name="subjectbox" value="Update">
      <div g_editable="true" contenteditable="true" role="textbox">Hi Alex, the update is ready.
        <div class="gmail_quote"><span email="old@example.com">Old sender</span><span class="aV3">old.txt</span></div>
      </div>
      <div data-attachment-name="update.txt">update.txt</div>
      <div class="dC"><div role="button" class="T-I aoO" data-tooltip="Send">Send</div></div>
      <div role="button" data-tooltip="Schedule send" id="schedule">Schedule send</div>
    </div>
    <h2 class="hP">Update</h2>
    <div class="ip" id="reply" style="padding:24px;border:1px solid #ddd;width:600px">
      <div data-recipient-type="to"><span email="bea@example.com" name="Bea Vale">Bea Vale</span></div>
      <div g_editable="true" contenteditable="true" role="textbox">Hi Bea, the update is ready.</div>
      <div class="dC"><div role="button" class="T-I aoO" aria-label="Send">Send</div></div>
    </div>`)}`);
  await evaluate(`document.head.appendChild(Object.assign(document.createElement('style'), {textContent:${JSON.stringify(css)}}));
    globalThis.requests=[]; globalThis.sent=0; globalThis.leaked=0;
    globalThis.chrome={runtime:{lastError:null,sendMessage(message,callback){requests.push({message,callback});}}};
    document.addEventListener('click', event => {if(event.target.matches('.aoO')) sent++;});
    document.addEventListener('mousedown', event => {if(event.target.matches('.aoO')) leaked++;});
    document.addEventListener('keydown', event => {if(event.key==='Enter'&&(event.ctrlKey||event.metaKey)) {leaked++;sent++;}});
    globalThis.sendClick=id=>{for(const type of ['mousedown','mouseup','click']) document.querySelector('#'+id+' .aoO').dispatchEvent(new MouseEvent(type,{bubbles:true,cancelable:true}));};
    globalThis.flush=()=>new Promise(resolve=>setTimeout(resolve,30));`);
  await evaluate(core + '\n' + content);
  await evaluate('flush()');
  assert.equal(await evaluate('document.querySelectorAll(".mail-guard-badge").length'), 2);
  await evaluate('sendClick("compose");sendClick("compose")');
  assert.equal(await evaluate('sent'), 0);
  assert.equal(await evaluate('leaked'), 0);
  assert.equal(await evaluate('requests.length'), 1);
  assert.equal(await evaluate('requests[0].message.draft.to[0].email'), 'alex@example.com');
  assert.equal(await evaluate('requests[0].message.draft.to.length'), 1);
  assert.equal(await evaluate('requests[0].message.draft.cc[0].email'), 'bea@example.com');
  assert.equal(await evaluate('requests[0].message.draft.bcc[0].email'), 'casey@example.com');
  assert.equal(await evaluate('requests[0].message.draft.attachments.join(",")'), 'update.txt');
  await evaluate('requests.shift().callback({ok:true,agent:"ok",flags:[]});flush()');
  assert.equal(await evaluate('sent'), 1);
  assert.equal(await evaluate('leaked'), 1); // Only our deliberate replay mousedown.

  await evaluate('sendClick("compose");requests.shift().callback({ok:false,agent:"ok",flags:[{rule:"placeholder",message:"Replace the placeholder.",excerpt:"TODO"}]});flush()');
  assert.equal(await evaluate('document.querySelector(".mail-guard-dialog").textContent.includes("TODO")'), true);
  const screenshot = await call('Page.captureScreenshot', {format: 'png'});
  const screenshotPath = join(tmpdir(), 'mail-guard-dialog.png');
  writeFileSync(screenshotPath, Buffer.from(screenshot.data, 'base64'));
  await evaluate('document.querySelector("[data-mail-guard=edit]").click();flush()');
  assert.equal(await evaluate('sent'), 1);
  assert.equal(await evaluate('document.querySelector(".mail-guard-dialog")'), null);

  await evaluate('sendClick("reply");requests.shift().callback({ok:false,agent:"error",flags:[]});flush()');
  assert.equal(await evaluate('document.querySelector(".mail-guard-dialog").textContent.includes("unavailable")'), true);
  await evaluate('document.querySelector("[data-mail-guard=send]").click();flush()');
  assert.equal(await evaluate('sent'), 2);

  for (const modifier of ['metaKey', 'ctrlKey']) {
    await evaluate(`document.querySelector('#reply [g_editable]').dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',${modifier}:true,bubbles:true,cancelable:true}));`);
    assert.equal(await evaluate('sent'), modifier === 'metaKey' ? 2 : 3);
    assert.equal(await evaluate('requests.length'), 1);
    await evaluate('requests.shift().callback({ok:true,agent:"ok",flags:[]});flush()');
  }
  assert.equal(await evaluate('sent'), 4);
  await evaluate('sendClick("compose");document.querySelector("#compose [g_editable]").textContent="Changed";requests.shift().callback({ok:true,agent:"ok",flags:[]});flush()');
  assert.equal(await evaluate('sent'), 4);
  assert.equal(await evaluate('document.querySelector(".mail-guard-dialog").textContent.includes("changed")'), true);
  await evaluate('document.querySelector("[data-mail-guard=edit]").click();document.querySelector("#schedule").click();flush()');
  assert.equal(await evaluate('requests.length'), 0);
  await evaluate('document.querySelector("#compose [g_editable]").remove();sendClick("compose");flush()');
  assert.equal(await evaluate('document.querySelector(".mail-guard-dialog").textContent.includes("read this draft")'), true);
  assert.equal(await evaluate('sent'), 4);
  console.log('Chrome DOM checks passed: capture, pending lock, clean send, flags/Edit, failure/Send anyway, both shortcuts, inline reply, changed draft, schedule exclusion, unreadable draft.');
  console.log('Screenshot: ' + screenshotPath);
} finally {
  socket?.close();
  chrome.kill('SIGTERM');
  await once(chrome, 'exit').catch(() => {});
  rmSync(profile, {recursive: true, force: true, maxRetries: 5, retryDelay: 100});
}
