import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import test from 'node:test';
import vm from 'node:vm';

const source = name => readFileSync(new URL(`../extension/${name}`, import.meta.url), 'utf8');
function core() {
  const context = vm.createContext({setTimeout, clearTimeout});
  vm.runInContext(source('core.js'), context);
  return context.MailGuard;
}
const clean = {ok: true, flags: [], agent: 'ok'};

test('response limits count Unicode code points like the Python helper', () => {
  const {validResponse} = core();
  const response = excerpt => ({ok: false, agent: 'ok', flags: [{
    rule: 'agent', message: 'A concrete defect.', excerpt,
  }]});
  assert.equal(validResponse(response('😀'.repeat(120))), true);
  assert.equal(validResponse(response('😀'.repeat(121))), false);
  assert.equal(validResponse({ok: false, agent: 'ok', flags: [{
    rule: '😀'.repeat(80), message: '😀'.repeat(500), excerpt: '😀',
  }]}), true);
});

test('auto-send requires a strictly valid clean response', () => {
  const {canSend} = core();
  assert.equal(canSend(clean), true);
  for (const result of [null, {}, {ok: true, flags: [], agent: 'disabled'},
    {ok: true, flags: [], agent: 'error'}, {ok: true, flags: [], agent: 'timeout'},
    {ok: false, flags: [], agent: 'ok'}, {ok: true, agent: 'ok'},
    {ok: true, flags: [{rule: 'placeholder', message: 'Replace', excerpt: 'TODO'}], agent: 'ok'},
    {...clean, extra: true}, {ok: 'true', flags: [], agent: 'ok'}]) {
    assert.equal(canSend(result), false, JSON.stringify(result));
  }
});

test('a compose has one pending check and a synchronous one-shot bypass', () => {
  const {SendGate} = core();
  const gate = new SendGate();
  const compose = {}, other = {};
  assert.equal(gate.begin(compose), true);
  assert.equal(gate.begin(compose), false);
  assert.equal(gate.begin(other), true);
  assert.equal(gate.isBypassed(compose), false);
  let sends = 0;
  gate.resend(compose, () => {
    for (const type of ['mousedown', 'mouseup', 'click']) {
      assert.equal(gate.isBypassed(compose), true, type);
      if (type === 'click') sends++;
    }
  });
  gate.resend(compose, () => sends++);
  assert.equal(sends, 1);
  assert.equal(gate.isBypassed(compose), false);
  assert.equal(gate.begin(compose), true);
  gate.finish(compose);
  assert.equal(gate.begin(compose), true);
});

test('bypass is cleared when re-send fails', () => {
  const {SendGate} = core();
  const gate = new SendGate(), compose = {};
  gate.begin(compose);
  assert.throws(() => gate.resend(compose, () => {throw Error('detached');}));
  assert.equal(gate.isBypassed(compose), false);
  assert.equal(gate.begin(compose), true);
});

test('manual recovery bypass permits one complete pointer gesture only', () => {
  const {SendGate} = core();
  const gate = new SendGate(), compose = {}, other = {};
  gate.armManual(compose);
  assert.equal(gate.allowManual(other, 'click'), false);
  for (const type of ['mousedown', 'mouseup', 'click']) assert.equal(gate.allowManual(compose, type), true);
  assert.equal(gate.allowManual(compose, 'click'), false);
  gate.begin(compose);
  gate.armManual(compose);
  assert.equal(gate.allowManual(compose, 'click'), false, 'a pending review cannot be bypassed');
});

test('manual keyboard recovery includes activation click and expires after release', async () => {
  const {SendGate} = core();
  const gate = new SendGate(), compose = {};
  gate.armManual(compose);
  assert.equal(gate.allowManual(compose, 'keydown'), true);
  assert.equal(gate.allowManual(compose, 'keyup'), true);
  assert.equal(gate.allowManual(compose, 'click'), true);
  assert.equal(gate.allowManual(compose, 'click'), false);
  gate.armManual(compose);
  assert.equal(gate.allowManual(compose, 'keydown'), true);
  assert.equal(gate.allowManual(compose, 'keyup'), true);
  await new Promise(resolve => setTimeout(resolve, 5));
  assert.equal(gate.allowManual(compose, 'keydown'), false);
});

test('normalisation makes snapshots stable and detects edits', () => {
  const {snapshot} = core();
  const draft = {subject: 'Update', text: 'Hi team,', html: '<div>Hi team,</div>',
    to: [{email: 'alex@example.com', name: 'Alex Reed'}], cc: [], bcc: [], attachments: []};
  assert.equal(snapshot(draft), snapshot({...draft}));
  assert.notEqual(snapshot(draft), snapshot({...draft, text: 'Changed'}));
  assert.notEqual(snapshot(draft), snapshot({...draft, to: [{email: 'bea@example.com', name: 'Bea Vale'}]}));
});

function worker() {
  let handler, callback, timer;
  const calls = [];
  const chrome = {runtime: {
    lastError: null,
    onMessage: {addListener(value) {handler = value;}},
    sendNativeMessage(...args) {calls.push(args.slice(0, 2)); callback = args[2];},
  }};
  const context = vm.createContext({chrome, importScripts() {}, MailGuard: core(),
    setTimeout(fn, delay) {assert.equal(delay, 15000); timer = fn; return 1;}, clearTimeout() {}});
  vm.runInContext(source('background.js'), context);
  return {chrome, calls, send(message, sender, reply) {return handler(message, sender, reply);},
    reply(value) {callback(value);}, timeout() {timer();}};
}

test('native worker accepts Gmail content messages and answers once on timeout', () => {
  const w = worker(), answers = [];
  assert.equal(w.send({type: 'mail-guard-review', draft: {}}, {url: 'https://mail.google.com/mail/u/0/'}, r => answers.push(r)), true);
  assert.equal(w.calls[0][0], 'com.fde_toolkit.mail_guard');
  w.timeout();
  w.reply(clean);
  assert.equal(answers.length, 1);
  assert.equal(answers[0].agent, 'timeout');
});

test('native worker handles missing/crashed helper and malformed answers', () => {
  for (const mode of ['missing', 'invalid', 'ok']) {
    const w = worker(), answers = [];
    w.send({type: 'mail-guard-review', draft: {}}, {url: 'https://mail.google.com/'}, r => answers.push(r));
    if (mode === 'missing') w.chrome.runtime.lastError = {message: 'not found'};
    w.reply(mode === 'invalid' ? {ok: true} : clean);
    assert.equal(answers.length, 1);
    assert.equal(core().canSend(answers[0]), mode === 'ok');
  }
  const w = worker();
  w.send({type: 'mail-guard-review'}, {url: 'https://example.com/'}, () => {});
  assert.equal(w.calls.length, 0);
});

test('manifest has a stable matching ID and only the required access', () => {
  const manifest = JSON.parse(source('manifest.json'));
  assert.equal(manifest.manifest_version, 3);
  assert.deepEqual(manifest.permissions, ['nativeMessaging']);
  assert.deepEqual(manifest.content_scripts[0].matches, ['https://mail.google.com/*']);
  const digest = createHash('sha256').update(Buffer.from(manifest.key, 'base64')).digest('hex').slice(0, 32);
  const id = [...digest].map(c => String.fromCharCode(97 + parseInt(c, 16))).join('');
  assert.equal(id, 'onllaodglemkdecahgpbojlpoppfoonb');
  assert.match(readFileSync(new URL('../install.sh', import.meta.url), 'utf8'), new RegExp(id));
});
