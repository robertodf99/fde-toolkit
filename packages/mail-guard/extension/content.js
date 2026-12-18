(() => {
  'use strict';
  // Gmail-specific selectors stay here so a DOM change has one repair point.
  const SELECTORS = {
    editor: '[g_editable="true"], [contenteditable="true"][role="textbox"]',
    compose: '[role="dialog"], .M9, .ip',
    send: ['.T-I.aoO', '[role="button"][data-tooltip^="Send"]',
      '[role="button"][aria-label^="Send"]', '.dC > [role="button"]:first-child'],
    schedule: '[aria-haspopup="true"], [data-tooltip*="Schedule"], [aria-label*="Schedule"]',
    subject: 'input[name="subjectbox"]',
    threadSubject: 'h2.hP',
    chip: '[email]',
    recipientRow: 'tr, [data-recipient-type], [data-name="to"], [data-name="cc"], [data-name="bcc"]',
    recipients: {
      to: '[name="to"], [data-recipient-type="to"], [data-name="to"]',
      cc: '[name="cc"], [data-recipient-type="cc"], [data-name="cc"]',
      bcc: '[name="bcc"], [data-recipient-type="bcc"], [data-name="bcc"]',
    },
    attachments: '[data-attachment-name], .aQH .aV3, .aQH [download]',
    uploading: '.aQH [role="progressbar"]',
  };
  const gate = new MailGuard.SendGate();
  const badges = new WeakMap();
  const keyboardSends = new Map();
  const sendAttempts = new WeakMap();

  function sendButton(root) {
    for (const selector of SELECTORS.send) {
      const button = [...root.querySelectorAll(selector)].find(el => !el.matches(SELECTORS.schedule));
      if (button) return button;
    }
    return null;
  }

  function composeFor(node, fallback = true) {
    const known = node.closest(SELECTORS.compose);
    if (known) return known;
    for (let parent = node.parentElement; parent && parent !== document.body; parent = parent.parentElement) {
      if (parent.querySelector(SELECTORS.editor) && sendButton(parent)) return parent;
    }
    return fallback ? node.parentElement : null;
  }

  function isSend(node) {
    const button = node.closest('[role="button"]');
    return button && !button.matches(SELECTORS.schedule) &&
      SELECTORS.send.some(selector => button.matches(selector)) ? button : null;
  }

  function readDraft(root) {
    const editor = root.querySelector(SELECTORS.editor);
    if (!editor || root.querySelector(SELECTORS.uploading)) throw Error('Unreadable draft');
    const draft = {
      subject: root.querySelector(SELECTORS.subject)?.value ?? document.querySelector(SELECTORS.threadSubject)?.innerText ?? '',
      text: editor.innerText, html: editor.innerHTML, to: [], cc: [], bcc: [], attachments: [],
    };
    const seen = new Set();
    const add = (kind, name, email) => {
      const key = kind + ':' + email.toLowerCase();
      if (email && !seen.has(key)) {seen.add(key); draft[kind].push({name, email});}
    };
    for (const chip of root.querySelectorAll(SELECTORS.chip)) {
      if (editor.contains(chip)) continue;
      const row = chip.closest(SELECTORS.recipientRow);
      const kind = ['bcc', 'cc', 'to'].find(key => row &&
        (row.matches(SELECTORS.recipients[key]) || row.querySelector(SELECTORS.recipients[key]))) ?? 'to';
      add(kind, chip.getAttribute('name') || chip.getAttribute('data-name') || chip.textContent.trim(), chip.getAttribute('email'));
    }
    for (const kind of ['to', 'cc', 'bcc']) {
      for (const field of root.querySelectorAll(SELECTORS.recipients[kind])) {
        if (editor.contains(field)) continue;
        for (const email of (field.value || '').match(/[A-Z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Z0-9.-]+\.[A-Z]{2,}/gi) || []) {
          add(kind, '', email);
        }
      }
    }
    // Unknown recipient markup must not become an automatic approval.
    if (!draft.to.length && !draft.cc.length && !draft.bcc.length) throw Error('Unreadable recipients');
    draft.attachments = [...new Set([...root.querySelectorAll(SELECTORS.attachments)]
      .filter(el => !editor.contains(el))
      .map(el => el.getAttribute('data-attachment-name') || el.getAttribute('download') || el.getAttribute('aria-label') || el.textContent.trim())
      .filter(Boolean))];
    return draft;
  }

  function badge(root, text) {
    let node = badges.get(root);
    if (!node?.isConnected) {
      node = document.createElement('span');
      node.className = 'mail-guard-badge';
      node.setAttribute('role', 'status');
      root.appendChild(node);
      badges.set(root, node);
    }
    if (node.textContent !== text) node.textContent = text;
  }

  function failure(rule, message, agent = 'error') {
    return {ok: false, agent, flags: [{rule, message, excerpt: ''}]};
  }

  function draftSnapshot(root) {
    try {return MailGuard.snapshot(readDraft(root));}
    catch {return null;}
  }

  function request(draft) {
    return new Promise(resolve => {
      let answered = false;
      const finish = result => {
        if (answered) return;
        answered = true; clearTimeout(timer);
        resolve(MailGuard.validResponse(result) ? result : failure('helper-error', 'The helper returned an invalid response.'));
      };
      // The content deadline also covers a worker that was stopped or reloaded.
      const timer = setTimeout(() => finish(failure('helper-timeout', 'The check did not finish within 15 seconds.', 'timeout')), 15000);
      try {
        chrome.runtime.sendMessage({type: 'mail-guard-review', draft}, result => {
          if (chrome.runtime.lastError) finish(failure('helper-unavailable', 'The helper is unavailable. Check the extension and helper installation.'));
          else finish(result);
        });
      } catch {
        finish(failure('helper-unavailable', 'The helper is unavailable. Reload Gmail after reloading the extension.'));
      }
    });
  }

  function resend(root) {
    const button = sendButton(root);
    if (!root.isConnected || !button) {
      showDialog(root, failure('send-unavailable', 'The Send button is unavailable. Choose Edit and try the draft again.'));
      return;
    }
    // Capture what was reviewed or explicitly confirmed, before Gmail's handlers
    // can change the DOM. Never capture a fresh approval from the delayed timer.
    const confirmedSnapshot = draftSnapshot(root);
    const replayed = gate.resend(root, () => {
      badge(root, 'Mail Guard active');
      for (const type of ['mousedown', 'mouseup', 'click']) {
        button.dispatchEvent(new MouseEvent(type, {bubbles: true, cancelable: true, view: window, button: 0}));
      }
    });
    if (replayed) {
      clearTimeout(sendAttempts.get(root));
      const timer = setTimeout(() => {
        if (sendAttempts.get(root) !== timer) return;
        sendAttempts.delete(root);
        if (root.isConnected && root.getClientRects().length &&
            root.querySelector(SELECTORS.editor) && sendButton(root)) {
          badge(root, "Gmail didn't accept the automatic send — press Send again");
          gate.armManual(root, confirmedSnapshot);
        }
      }, 3000);
      sendAttempts.set(root, timer);
    }
  }

  function showDialog(root, result) {
    badge(root, 'Mail Guard · review needed');
    const overlay = document.createElement('div');
    overlay.className = 'mail-guard-overlay';
    const panel = document.createElement('section');
    panel.className = 'mail-guard-dialog';
    panel.setAttribute('role', 'dialog');
    panel.setAttribute('aria-modal', 'true');
    panel.setAttribute('aria-label', 'Mail Guard review');
    const title = document.createElement('h2');
    title.textContent = 'Review before sending';
    panel.appendChild(title);
    const note = document.createElement('p');
    note.textContent = {
      ok: 'Mail Guard found the following flags. You decide whether to send.',
      timeout: 'The check timed out. Your email has not been sent.',
      error: 'The agent or helper is unavailable or returned an error. Your email has not been sent.',
      disabled: 'The agent check is disabled. Your email has not been sent.',
    }[result.agent];
    panel.appendChild(note);
    const list = document.createElement('ul');
    for (const flag of result.flags) {
      const item = document.createElement('li');
      const rule = document.createElement('strong');
      rule.textContent = flag.rule;
      const message = document.createElement('p');
      message.textContent = flag.message;
      const excerpt = document.createElement('blockquote');
      excerpt.textContent = flag.excerpt;
      item.append(rule, message, excerpt); list.appendChild(item);
    }
    panel.appendChild(list);
    const controls = document.createElement('div');
    controls.className = 'mail-guard-actions';
    const edit = document.createElement('button');
    edit.type = 'button'; edit.textContent = 'Edit'; edit.dataset.mailGuard = 'edit';
    const send = document.createElement('button');
    send.type = 'button'; send.textContent = 'Send anyway'; send.dataset.mailGuard = 'send';
    let decided = false;
    edit.addEventListener('click', () => {
      if (decided) return;
      decided = true; overlay.remove(); gate.finish(root);
      badge(root, 'Mail Guard active'); root.querySelector(SELECTORS.editor)?.focus();
    });
    send.addEventListener('click', () => {
      if (decided) return;
      decided = true; overlay.remove(); resend(root);
    });
    panel.addEventListener('keydown', event => {
      if (event.key === 'Escape') {event.preventDefault(); edit.click();}
      if (event.key === 'Tab') {
        event.preventDefault();
        (document.activeElement === edit ? send : edit).focus();
      }
    });
    controls.append(edit, send); panel.appendChild(controls); overlay.appendChild(panel);
    document.documentElement.appendChild(overlay); edit.focus();
  }

  async function review(root) {
    if (!root.isConnected) return;
    if (!gate.begin(root)) return;
    clearTimeout(sendAttempts.get(root));
    sendAttempts.delete(root);
    badge(root, 'Mail Guard · Checking…');
    let draft;
    try {draft = readDraft(root);}
    catch {showDialog(root, failure('draft-unreadable', "Couldn't read this draft or its recipients. Review it yourself before sending.")); return;}
    const result = await request(draft);
    try {
      if (MailGuard.snapshot(draft) !== MailGuard.snapshot(readDraft(root))) {
        showDialog(root, failure('draft-changed', 'The draft changed during the check. Review the current draft before sending.')); return;
      }
    } catch {showDialog(root, failure('draft-unreadable', "Couldn't read this draft after the check.")); return;}
    if (MailGuard.canSend(result)) resend(root);
    else showDialog(root, result);
  }

  for (const type of ['mousedown', 'mouseup', 'click']) {
    document.addEventListener(type, event => {
      if (!(event.target instanceof Element) || event.button !== 0) return;
      const button = isSend(event.target);
      if (!button) return;
      const root = composeFor(button);
      if (!root || gate.isBypassed(root)) return;
      if (gate.allowManual(root, type, draftSnapshot(root))) {
        if (type === 'click') {
          for (const held of keyboardSends.values()) {
            if (held.root === root && held.manual) held.completed = true;
          }
        }
        badge(root, 'Mail Guard active'); return;
      }
      event.preventDefault(); event.stopImmediatePropagation();
      if (type === 'click') void review(root);
    }, true);
  }
  for (const type of ['keydown', 'keyup']) {
    document.addEventListener(type, event => {
      const key = event.code || event.key;
      // macOS may omit Enter keyup while Cmd is held. Only a true repeat
      // belongs to the previous keydown; a fresh press replaces stale state.
      if (type === 'keydown' && !event.repeat) keyboardSends.delete(key);
      const held = keyboardSends.get(key);
      let root = held?.root;
      if (type === 'keyup') keyboardSends.delete(key);
      if (!root) {
        if (!(event.target instanceof Element)) return;
        const shortcut = event.key === 'Enter' && (event.metaKey || event.ctrlKey);
        const activateButton = ['Enter', ' ', 'Spacebar'].includes(event.key) && isSend(event.target);
        if (!shortcut && !activateButton) return;
        root = composeFor(event.target, false);
        if (!root || !sendButton(root)) return;
      }
      if (gate.isBypassed(root)) return;
      if (type === 'keydown' && event.repeat && held) {
        event.preventDefault(); event.stopImmediatePropagation(); return;
      }
      const manual = gate.allowManual(root, type, draftSnapshot(root));
      if (type === 'keydown') keyboardSends.set(key, {root, manual});
      if (manual) {
        badge(root, 'Mail Guard active'); return;
      }
      event.preventDefault(); event.stopImmediatePropagation();
      // Completed clicks need no second check on release. A recovery gesture
      // whose approval became invalid must return to the normal review flow.
      if (!held || (held.manual && !held.completed)) void review(root);
    }, true);
  }
  window.addEventListener('blur', () => keyboardSends.clear());

  const markComposes = () => {
    for (const editor of document.querySelectorAll(SELECTORS.editor)) {
      const root = composeFor(editor);
      if (root && sendButton(root) && !badges.get(root)?.isConnected) badge(root, 'Mail Guard active');
    }
  };
  new MutationObserver(markComposes).observe(document.documentElement, {subtree: true, childList: true});
  markComposes();
})();
