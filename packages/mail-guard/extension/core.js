/* Pure decisions and per-compose state, shared with the dependency-free tests. */
globalThis.MailGuard = (() => {
  function validResponse(result) {
    if (!result || typeof result !== 'object' || Array.isArray(result) ||
        Object.keys(result).sort().join(',') !== 'agent,flags,ok' || typeof result.ok !== 'boolean' ||
        !['ok', 'error', 'timeout', 'disabled'].includes(result.agent) ||
        !Array.isArray(result.flags) || result.flags.length > 20) return false;
    return result.flags.every(flag => flag && typeof flag === 'object' &&
      Object.keys(flag).sort().join(',') === 'excerpt,message,rule' &&
      ['rule', 'message', 'excerpt'].every(key => typeof flag[key] === 'string') &&
      [...flag.rule].length > 0 && [...flag.rule].length <= 80 && [...flag.message].length > 0 &&
      [...flag.message].length <= 500 && [...flag.excerpt].length <= 120);
  }
  function canSend(result) {
    return validResponse(result) && result.ok === true && result.agent === 'ok' && result.flags.length === 0;
  }
  function snapshot(draft) {
    return JSON.stringify(['subject', 'text', 'html', 'to', 'cc', 'bcc', 'attachments'].map(key => draft[key]));
  }
  class SendGate {
    #pending = new WeakSet();
    #bypass = new WeakSet();
    #manual = new WeakSet();
    begin(root) {
      if (this.#pending.has(root)) return false;
      this.#manual.delete(root);
      this.#pending.add(root);
      return true;
    }
    finish(root) { this.#pending.delete(root); }
    isBypassed(root) { return this.#bypass.has(root); }
    armManual(root) {
      if (!this.#pending.has(root)) this.#manual.add(root);
    }
    allowManual(root, type) {
      if (!this.#manual.has(root)) return false;
      if (type === 'click') this.#manual.delete(root);
      // Allow the native activation click associated with this key release.
      else if (type === 'keyup') setTimeout(() => this.#manual.delete(root), 0);
      return true;
    }
    resend(root, dispatch) {
      if (!this.#pending.has(root)) return false;
      this.#pending.delete(root);
      this.#bypass.add(root);
      const safeguard = setTimeout(() => this.#bypass.delete(root), 2000);
      try { dispatch(); return true; }
      finally { this.#bypass.delete(root); clearTimeout(safeguard); }
    }
  }
  return {validResponse, canSend, snapshot, SendGate};
})();
