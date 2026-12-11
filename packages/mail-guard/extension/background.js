/* Each review starts a fresh native host. No draft storage or logging. */
importScripts('core.js');
chrome.runtime.onMessage.addListener((message, sender, reply) => {
  if (message?.type !== 'mail-guard-review' || !sender.url?.startsWith('https://mail.google.com/')) return false;
  let answered = false;
  const finish = result => {
    if (answered) return;
    answered = true;
    clearTimeout(timer);
    reply(result);
  };
  const failure = (agent, message) => ({ok: false, agent, flags: [
    {rule: 'helper-unavailable', message, excerpt: ''},
  ]});
  const timer = setTimeout(() => finish(failure('timeout', 'The helper did not answer within 15 seconds.')), 15000);
  try {
    chrome.runtime.sendNativeMessage('com.fde_toolkit.mail_guard', message.draft, result => {
      if (chrome.runtime.lastError) {
        finish(failure('error', 'The local helper is unavailable or stopped. Check its installation.'));
      } else if (!MailGuard.validResponse(result)) {
        finish(failure('error', 'The local helper returned an invalid response.'));
      } else {
        finish(result);
      }
    });
  } catch {
    finish(failure('error', 'The local helper could not be started.'));
  }
  return true;
});
