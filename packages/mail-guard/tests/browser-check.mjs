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
      <div data-recipient-type="to"><span email="alex@example.com" name="Alex Reed">Alex Reed</span><input name="to"></div>
      <div data-recipient-type="cc"><span email="bea@example.com" name="Bea Vale">Bea Vale</span><input name="cc"></div>
      <div data-recipient-type="bcc"><span email="casey@example.com" name="Casey Wren">Casey Wren</span><input name="bcc"></div>
      <input name="subjectbox" value="Update">
      <div g_editable="true" contenteditable="true" role="textbox">Hi Alex, the update is ready.
        <div class="gmail_quote"><span email="old@example.com">Old sender</span><span class="aV3">old.txt</span></div>
      </div>
      <div data-attachment-name="update.txt">update.txt</div>
      <div class="dC"><div role="button" tabindex="0" class="T-I aoO" data-tooltip="Send">Send</div></div>
      <div role="button" data-tooltip="Schedule send" id="schedule">Schedule send</div>
    </div>
    <h2 class="hP">Update</h2>
    <div class="ip" id="reply" style="padding:24px;border:1px solid #ddd;width:600px">
      <div data-recipient-type="to"><span email="bea@example.com" name="Bea Vale">Bea Vale</span></div>
      <div g_editable="true" contenteditable="true" role="textbox">Hi Bea, the update is ready.</div>
      <div class="dC"><div role="button" tabindex="0" class="T-I aoO" aria-label="Send">Send</div></div>
    </div>`)}`);
  await evaluate("document.body.style.cssText='background:#fff;color:#1f2937;font:14px system-ui,sans-serif'");
  await evaluate(`document.head.appendChild(Object.assign(document.createElement('style'), {textContent:${JSON.stringify(css)}}));
    globalThis.requests=[]; globalThis.sent=0; globalThis.leaked=0;
    globalThis.chrome={runtime:{lastError:null,sendMessage(message,callback){requests.push({message,callback});}}};
    document.addEventListener('click', event => {if(event.target.matches('.aoO')&&!event.target.closest('[data-ignore-send]')) sent++;});
    document.addEventListener('mousedown', event => {if(event.target.matches('.aoO')) leaked++;});
    for (const type of ['keydown','keyup']) document.addEventListener(type, event => {
      const shortcut=event.key==='Enter'&&(event.ctrlKey||event.metaKey);
      const button=event.target.matches('.aoO')&&['Enter',' '].includes(event.key);
      if(shortcut||button) {
        leaked++;
        if(globalThis.activateByClick&&button&&type==='keydown'&&event.key==='Enter') {event.target.click();return;}
        if(!event.target.closest('[data-ignore-send]')&&
           ((type==='keydown'&&(shortcut||event.key==='Enter'))||(type==='keyup'&&event.key===' '))) sent++;
      }
    });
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
    await evaluate(`document.querySelector('#reply [g_editable]').dispatchEvent(new KeyboardEvent('keyup',{key:'Enter',bubbles:true,cancelable:true}));`);
  }
  assert.equal(await evaluate('sent'), 4);
  for (const target of ['#compose [name=subjectbox]', '#compose [name=to]', '#compose [name=cc]', '#compose [name=bcc]', '#compose', '#reply']) {
    for (const modifier of ['metaKey', 'ctrlKey']) {
      const before = await evaluate('sent');
      const leaks = await evaluate('leaked');
      await evaluate(`{
        const target=document.querySelector(${JSON.stringify(target)}); target.tabIndex=0; target.focus();
        target.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',${modifier}:true,bubbles:true,cancelable:true}));
        target.dispatchEvent(new KeyboardEvent('keyup',{key:'Enter',${modifier}:true,bubbles:true,cancelable:true}));
      }`);
      assert.equal(await evaluate('sent'), before, `${target} ${modifier} leaked a send`);
      assert.equal(await evaluate('leaked'), leaks, `${target} ${modifier} leaked a key event`);
      assert.equal(await evaluate('requests.length'), 1);
      await evaluate('requests.shift().callback({ok:true,agent:"ok",flags:[]});flush()');
      assert.equal(await evaluate('sent'), before + 1);
    }
  }
  for (const root of ['compose', 'reply']) {
    for (const key of ['Enter', ' ']) {
      const before = await evaluate('sent');
      const leaks = await evaluate('leaked');
      await evaluate(`{
        const button=document.querySelector('#${root} .aoO'); button.focus();
        for(const type of ['keydown','keyup']) button.dispatchEvent(new KeyboardEvent(type,{key:${JSON.stringify(key)},bubbles:true,cancelable:true}));
      }`);
      assert.equal(await evaluate('sent'), before, `focused Send ${key} leaked a send`);
      assert.equal(await evaluate('leaked'), leaks, `focused Send ${key} leaked a key event`);
      assert.equal(await evaluate('requests.length'), 1);
      await evaluate('requests.shift().callback({ok:true,agent:"ok",flags:[]});flush()');
      assert.equal(await evaluate('sent'), before + 1);
    }
  }
  const beforeMissingKeyup = await evaluate('sent');
  await evaluate(`globalThis.plainEnters=0;
    document.addEventListener('keydown',event=>{
      if(event.key==='Enter'&&!event.metaKey&&!event.ctrlKey&&event.target.matches('[g_editable]')) plainEnters++;
    });
    document.querySelector('#compose [g_editable]').dispatchEvent(new KeyboardEvent('keydown',{
      key:'Enter',code:'Enter',metaKey:true,bubbles:true,cancelable:true
    }));`);
  assert.equal(await evaluate('requests.length'), 1);
  await evaluate('requests.shift().callback({ok:false,agent:"error",flags:[]});flush()');
  await evaluate('document.querySelector("[data-mail-guard=edit]").click()');
  // macOS can omit Enter keyup while Cmd is held. A fresh keydown must not
  // inherit the previous gesture, even when focus has stayed in this compose.
  assert.equal(await evaluate(`document.querySelector('#compose [g_editable]').dispatchEvent(new KeyboardEvent('keydown',{
    key:'Enter',code:'Enter',bubbles:true,cancelable:true
  }))`), true, 'plain Enter after a missing Cmd+Enter keyup must reach Gmail');
  assert.equal(await evaluate('plainEnters'), 1);
  assert.equal(await evaluate('requests.length'), 0);
  for (let attempt = 0; attempt < 2; attempt++) {
    await evaluate(`document.querySelector('#compose [g_editable]').dispatchEvent(new KeyboardEvent('keydown',{
      key:'Enter',code:'Enter',metaKey:true,bubbles:true,cancelable:true
    }))`);
    assert.equal(await evaluate('requests.length'), 1, 'a new Cmd+Enter without the previous keyup must start a review');
    assert.equal(await evaluate(`document.querySelector('#compose [g_editable]').dispatchEvent(new KeyboardEvent('keydown',{
      key:'Enter',code:'Enter',metaKey:true,repeat:true,bubbles:true,cancelable:true
    }))`), false, 'a held-key repeat must still be swallowed');
    assert.equal(await evaluate('requests.length'), 1);
    await evaluate('requests.shift().callback({ok:false,agent:"error",flags:[]});flush()');
    await evaluate('document.querySelector("[data-mail-guard=edit]").click()');
  }
  assert.equal(await evaluate('sent'), beforeMissingKeyup);
  await evaluate(`document.querySelector('#compose [g_editable]').dispatchEvent(new KeyboardEvent('keyup',{
    key:'Enter',code:'Enter',bubbles:true,cancelable:true
  }))`);
  await evaluate(`{
    const target=document.querySelector('#compose [name=subjectbox]');
    target.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',metaKey:true,bubbles:true,cancelable:true}));
    requests.shift().callback({ok:false,agent:'error',flags:[]});
  }flush()`);
  await evaluate('document.querySelector("[data-mail-guard=edit]").click();window.dispatchEvent(new Event("blur"))');
  await evaluate(`{
    const target=document.querySelector('#compose [name=subjectbox]');
    target.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',metaKey:true,bubbles:true,cancelable:true}));
  }`);
  assert.equal(await evaluate('requests.length'), 1, 'missed keyup after blur must not leave the shortcut blocked');
  await evaluate('requests.shift().callback({ok:false,agent:"error",flags:[]});flush()');
  await evaluate('document.querySelector("[data-mail-guard=edit]").click();document.querySelector("#compose [name=subjectbox]").dispatchEvent(new KeyboardEvent("keyup",{key:"Enter",bubbles:true,cancelable:true}))');
  const sendsBeforeEdit = await evaluate('sent');
  await evaluate('sendClick("compose");document.querySelector("#compose [g_editable]").textContent="Changed";requests.shift().callback({ok:true,agent:"ok",flags:[]});flush()');
  assert.equal(await evaluate('sent'), sendsBeforeEdit);
  assert.equal(await evaluate('document.querySelector(".mail-guard-dialog").textContent.includes("changed")'), true);
  await evaluate('document.querySelector("[data-mail-guard=edit]").click();document.querySelector("#schedule").click();flush()');
  assert.equal(await evaluate('requests.length'), 0);
  await evaluate('document.querySelector("#compose [g_editable]").remove();sendClick("compose");flush()');
  assert.equal(await evaluate('document.querySelector(".mail-guard-dialog").textContent.includes("read this draft")'), true);
  assert.equal(await evaluate('sent'), sendsBeforeEdit);
  await evaluate('document.querySelector("[data-mail-guard=edit]").click()');
  await evaluate(`for (const id of ['ignored-auto','ignored-override','closed','rechecking','edited-body','edited-recipient','expired','edited-keyup']) {
    const root=document.querySelector('#reply').cloneNode(true); root.id=id;
    root.querySelector('.mail-guard-badge')?.remove(); root.dataset.ignoreSend='true';
    document.body.appendChild(root);
  }`);
  await evaluate('sendClick("ignored-auto");requests.shift().callback({ok:true,agent:"ok",flags:[]});flush()');
  await evaluate('sendClick("ignored-override");requests.shift().callback({ok:false,agent:"error",flags:[]});flush()');
  await evaluate('document.querySelector("[data-mail-guard=send]").click();sendClick("rechecking");requests.shift().callback({ok:true,agent:"ok",flags:[]});flush()');
  await evaluate('sendClick("rechecking");globalThis.pendingRecheck=requests.shift();sendClick("closed");requests.shift().callback({ok:true,agent:"ok",flags:[]});flush()');
  for (const id of ['edited-body','expired','edited-keyup']) {
    await evaluate(`sendClick('${id}');requests.shift().callback({ok:true,agent:'ok',flags:[]});flush()`);
  }
  await evaluate('sendClick("edited-recipient");requests.shift().callback({ok:false,agent:"error",flags:[]});flush()');
  await evaluate(`document.querySelector('[data-mail-guard=send]').click();
    document.querySelector('#edited-recipient [email]').setAttribute('email','casey@example.com')`);
  await evaluate('globalThis.closedRoot=document.querySelector("#closed");closedRoot.remove();new Promise(resolve=>setTimeout(resolve,3200))');
  const notice = "Gmail didn't accept the automatic send — press Send again";
  for (const id of ['ignored-auto','ignored-override']) {
    assert.equal(await evaluate(`document.querySelector('#${id} .mail-guard-badge').textContent`), notice);
  }
  assert.equal(await evaluate('closedRoot.querySelector(".mail-guard-badge").textContent'), 'Mail Guard active');
  assert.equal(await evaluate('document.querySelector("#rechecking .mail-guard-badge").textContent'), 'Mail Guard · Checking…');
  await evaluate('sendClick("rechecking")');
  assert.equal(await evaluate('requests.length'), 0, 'old replay timer must not bypass a pending review');
  await evaluate('pendingRecheck.callback({ok:false,agent:"error",flags:[]});flush()');
  await evaluate('document.querySelector("[data-mail-guard=edit]").click()');
  await evaluate('document.querySelector("#ignored-auto").scrollIntoView()');
  const recoveryScreenshot = await call('Page.captureScreenshot', {format: 'png'});
  const recoveryPath = join(tmpdir(), 'mail-guard-recovery.png');
  writeFileSync(recoveryPath, Buffer.from(recoveryScreenshot.data, 'base64'));
  const beforeRecovery = await evaluate('sent');
  await evaluate('document.querySelector("#ignored-auto").removeAttribute("data-ignore-send");sendClick("ignored-auto");flush()');
  assert.equal(await evaluate('sent'), beforeRecovery + 1);
  assert.equal(await evaluate('requests.length'), 0);
  await evaluate(`document.querySelector('#ignored-override').removeAttribute('data-ignore-send');
    globalThis.activateByClick=true;
    const button=document.querySelector('#ignored-override .aoO'); button.focus();
    for(const type of ['keydown','keyup']) button.dispatchEvent(new KeyboardEvent(type,{key:'Enter',bubbles:true,cancelable:true}));flush()`);
  await evaluate('globalThis.activateByClick=false');
  assert.equal(await evaluate('sent'), beforeRecovery + 2);
  assert.equal(await evaluate('requests.length'), 0);
  for (const id of ['ignored-auto','ignored-override']) {
    await evaluate(`sendClick('${id}')`);
    assert.equal(await evaluate('requests.length'), 1, 'manual bypass must be consumed');
    await evaluate('requests.shift().callback({ok:false,agent:"error",flags:[]});flush()');
    await evaluate('document.querySelector("[data-mail-guard=edit]").click()');
  }
  await evaluate(`document.querySelector('#edited-body [g_editable]').textContent="Here's a draft: Hi [Name], **TODO** see attached"`);
  for (const id of ['edited-body','edited-recipient','expired']) {
    const before = await evaluate('sent');
    if (id === 'expired') {
      // Advance the clock without a minute-long wait; the real expiry timer is
      // also covered by the unit test and must tolerate background throttling.
      await evaluate('globalThis.realNow=Date.now;Date.now=()=>realNow()+61000');
    }
    await evaluate(`document.querySelector('#${id}').removeAttribute('data-ignore-send');sendClick('${id}')`);
    assert.equal(await evaluate('sent'), before, `${id} must not send an unreviewed draft`);
    assert.equal(await evaluate('requests.length'), 1, `${id} must run a normal review`);
    if (id === 'edited-body') assert.match(await evaluate('requests[0].message.draft.text'), /TODO/);
    if (id === 'edited-recipient') assert.equal(await evaluate('requests[0].message.draft.to[0].email'), 'casey@example.com');
    if (id === 'expired') await evaluate('Date.now=realNow');
    await evaluate('requests.shift().callback({ok:false,agent:"error",flags:[]});flush()');
    await evaluate('document.querySelector("[data-mail-guard=edit]").click()');
  }
  const beforeRelease = await evaluate('sent');
  await evaluate(`{
    const root=document.querySelector('#edited-keyup'); root.removeAttribute('data-ignore-send');
    const button=root.querySelector('.aoO'); button.focus();
    button.dispatchEvent(new KeyboardEvent('keydown',{key:' ',bubbles:true,cancelable:true}));
    root.querySelector('[g_editable]').textContent='Hi [Name], TODO';
    button.dispatchEvent(new KeyboardEvent('keyup',{key:' ',bubbles:true,cancelable:true}));
  }`);
  assert.equal(await evaluate('sent'), beforeRelease, 'Space release must revalidate the recovery snapshot');
  assert.equal(await evaluate('requests.length'), 1);
  await evaluate('requests.shift().callback({ok:false,agent:"error",flags:[]});flush()');
  await evaluate('document.querySelector("[data-mail-guard=edit]").click()');
  console.log('Chrome DOM checks passed: capture, pending lock, clean send, flags/Edit, failure/Send anyway, both shortcuts, inline reply, changed draft, schedule exclusion, unreadable draft.');
  console.log('Screenshot: ' + screenshotPath);
  console.log('Compose-wide shortcuts, focused Send keys, and ignored replay recovery passed. Recovery screenshot: ' + recoveryPath);
  console.log('Recovery approval checks passed: unchanged draft, edited body, changed recipient before arming, and 60-second expiry.');
  console.log('Missing Cmd+Enter keyup checks passed: plain Enter reaches Gmail, a fresh Cmd+Enter starts review, and repeat=true stays blocked.');
} finally {
  socket?.close();
  chrome.kill('SIGTERM');
  await once(chrome, 'exit').catch(() => {});
  rmSync(profile, {recursive: true, force: true, maxRetries: 5, retryDelay: 100});
}
