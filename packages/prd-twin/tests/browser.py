"""Headless Chrome integration harness; deliberately no Node dependency."""
from pathlib import Path
import shutil
import subprocess
import unittest
from html.parser import HTMLParser
import json


class ResultParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.active = False
        self.payload = ''

    def handle_starttag(self, tag, attrs):
        self.active = tag == 'script' and dict(attrs).get('id') == 'browser-result'

    def handle_endtag(self, tag):
        if tag == 'script':
            self.active = False

    def handle_data(self, text):
        if self.active:
            self.payload += text


def chrome_path():
    chrome = shutil.which('google-chrome') or shutil.which('chromium') or shutil.which('chromium-browser')
    mac = Path('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')
    if not chrome and mac.exists():
        chrome = str(mac)
    if not chrome:
        raise unittest.SkipTest('Chrome/Chromium is not installed')
    return chrome


def snapshot(root, html, action, width=1280):
    script = r"""
(async () => {
const settle = () => new Promise(resolve => setTimeout(resolve, 40));
let result;
try {
  for (let i=0; i<100 && !window.__prdTwin; i++) await settle();
  if (!window.__prdTwin) throw new Error('React app did not mount');
  const twin = window.__prdTwin, $ = id => document.getElementById(id);
  const setInput = (input,value) => Object.getOwnPropertyDescriptor(input instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype,'value').set.call(input,value);
  const filter = (category,name,checked) => {
    const row=[...document.querySelectorAll('#'+(category==='nodes'?'node-types':'edge-types')+' .toggle')].find(row=>row.querySelector('.name').textContent===name);
    const input=row.querySelector('input'); if(input.checked!==checked) input.click();
  };
  await new Promise(resolve=>setTimeout(resolve,1500));
  twin.setPositions(Object.fromEntries(twin.state().data.nodes.map(n=>[n.id,{x:n.x,y:n.y}])));
  result = await (async () => { __ACTION__ })();
} catch (error) { result = {error: error.stack || error.message}; }
const report = document.createElement('script');
report.id='browser-result'; report.type='application/json';
report.textContent=JSON.stringify(result).replace(/</g,'\\u003c');
document.body.append(report);
})();
""".replace('__ACTION__', action)
    path = root / 'browser.html'
    path.write_text(html.replace('</body>', '<script>' + script + '</script></body>'))
    result = subprocess.run([chrome_path(), '--headless', '--disable-gpu', '--no-first-run',
        '--disable-background-networking', '--window-size=' + str(width) + ',900',
        '--user-data-dir=' + str(root / 'chrome-profile'), '--virtual-time-budget=10000',
        '--dump-dom', path.as_uri()+'?token=browser-test-token'], capture_output=True, text=True, timeout=30)
    if result.returncode:
        raise AssertionError(result.stderr)
    parser = ResultParser()
    parser.feed(result.stdout)
    if not parser.payload:
        raise AssertionError('Chrome did not return a snapshot: ' + result.stderr[-1000:])
    data = json.loads(parser.payload)
    if isinstance(data, dict) and 'error' in data:
        raise AssertionError(data['error'])
    return data
