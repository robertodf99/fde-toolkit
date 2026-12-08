"""Authenticated loopback-only view server. No CORS or static asset routes."""

import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import signal
import secrets
import subprocess
import threading
from urllib.parse import parse_qs, urlsplit

from .agent import AgentError, AgentTimeout, agent_availability, ensure_agent_supported, run_agent
from .view import render

CSP = "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; connect-src 'self'"
MAX_BODY = 16384


def make_server(model, agent, port=0, timeout=180, agent_model=None):
    ensure_agent_supported(agent)
    options = agent_availability()
    available = {option['id'] for option in options if option['available']}
    if agent not in available:
        raise ValueError('The selected agent is not installed on PATH.')
    token = secrets.token_urlsafe(32)
    page = render(model, served=True, chat=dict(defaultAgent=agent, agents=options)).encode('utf-8')
    busy = threading.Lock()

    class LocalServer(ThreadingHTTPServer):
        def __init__(self, address, handler):
            self.lifecycle = threading.Lock()
            self.closing = False
            self.process = None
            super().__init__(address, handler)

        def start_agent(self, *args, **kwargs):
            # Shutdown must wait for Popen's exec handshake and process-group registration.
            with self.lifecycle:
                if self.closing:
                    raise AgentError('Server is shutting down.')
                process = subprocess.Popen(*args, **kwargs)
                self.process = process
                return process

        def release_agent(self, process):
            with self.lifecycle:
                if self.process is process:
                    self.process = None

        def kill_agent(self):
            if self.process is not None:
                try:
                    os.killpg(self.process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass

        def cancel_agent(self):
            with self.lifecycle:
                self.closing = True
                self.kill_agent()

        def shutdown(self):
            self.cancel_agent()
            super().shutdown()

        def server_close(self):
            self.cancel_agent()
            super().server_close()

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(5)

        def log_message(self, *_):
            # Never log the token URL, question, or agent output.
            pass

        def reply(self, status, value, html=False):
            body = value if html else json.dumps(value, ensure_ascii=True).encode('utf-8')
            self.send_response(status)
            self.send_header('Content-Type', 'text/html; charset=utf-8' if html else 'application/json')
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Content-Security-Policy', CSP)
            self.end_headers()
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def send_error(self, code, message=None, explain=None):
            if code == 501:
                # Unsupported HTTP methods still pass through the Host and route guards.
                return self.missing()
            super().send_error(code, message, explain)

        def one_header(self, name):
            values = self.headers.get_all(name, [])
            return values[0] if len(values) == 1 else None

        def host_allowed(self):
            return self.one_header('Host') == self.server.host

        def token_allowed(self, value):
            return isinstance(value, str) and hmac.compare_digest(value.encode('utf-8'), token.encode('ascii'))

        def deny(self):
            self.reply(403, dict(error='Forbidden. Open the complete URL printed by prd-twin view --serve.'))

        def discard_get_body(self):
            # Drain only bounded, unambiguous bodies before sending the large HTML page.
            lengths = self.headers.get_all('Content-Length', [])
            if self.headers.get_all('Transfer-Encoding') or len(lengths) > 1:
                self.reply(400, dict(error='GET bodies require one Content-Length.'))
                return False
            if not lengths:
                return True
            length = lengths[0]
            if not length.isascii() or not length.isdigit():
                self.reply(400, dict(error='Invalid Content-Length.'))
                return False
            if len(length) > 8 or int(length) > MAX_BODY:
                self.reply(413, dict(error='Request body is too large (maximum 16 KB).'))
                return False
            try:
                if len(self.rfile.read(int(length))) != int(length):
                    raise ValueError('Incomplete body')
            except (OSError, ValueError):
                self.reply(400, dict(error='Incomplete request body.'))
                return False
            return True

        def do_GET(self):
            if not self.host_allowed():
                return self.deny()
            route = urlsplit(self.path)
            if route.path != '/':
                return self.reply(404, dict(error='Not found.'))
            tokens = parse_qs(route.query).get('token', [])
            if len(tokens) != 1 or not self.token_allowed(tokens[0]):
                return self.deny()
            if self.discard_get_body():
                self.reply(200, page, html=True)

        def do_POST(self):
            if not self.host_allowed():
                return self.deny()
            if self.path != '/api/ask':
                return self.reply(404, dict(error='Not found.'))
            content_type = self.one_header('Content-Type')
            if (self.one_header('Origin') != self.server.origin or not self.token_allowed(self.one_header('X-PRD-Twin-Token'))
                    or not content_type or content_type.split(';', 1)[0].strip().lower() != 'application/json'):
                return self.deny()
            length = self.one_header('Content-Length')
            if not length or not length.isascii() or not length.isdigit() or self.headers.get_all('Transfer-Encoding'):
                return self.reply(400, dict(error='A JSON body with Content-Length is required.'))
            if len(length) > 8 or int(length) > MAX_BODY:
                return self.reply(413, dict(error='Question body is too large (maximum 16 KB).'))
            try:
                raw = self.rfile.read(int(length))
                payload = json.loads(raw)
            except (ValueError, UnicodeError, OSError):
                return self.reply(400, dict(error='Expected a JSON question.'))
            if (not isinstance(payload, dict) or not {'question'} <= set(payload) <= {'question', 'agent'}
                    or not isinstance(payload['question'], str) or not payload['question'].strip()
                    or len(payload['question']) > 2000):
                return self.reply(400, dict(error='Enter a question of 1–2,000 characters.'))
            selected = payload.get('agent', self.server.agent)
            if not isinstance(selected, str) or selected not in available:
                reason = ('ChatGPT needs MCP isolation; not available yet.' if selected == 'codex'
                          else 'Choose an available agent from the model picker.')
                return self.reply(400, dict(error=reason))
            if not busy.acquire(blocking=False):
                return self.reply(409, dict(error='An agent is already answering. Wait and try again.'))
            try:
                answer = run_agent(model, selected, payload['question'].strip(), timeout, agent_model if selected == self.server.agent else None,
                                   start_process=self.server.start_agent, finish_process=self.server.release_agent)
                self.reply(200, answer)
            except AgentTimeout as error:
                self.reply(504, dict(error=str(error)))
            except AgentError as error:
                self.reply(502, dict(error=str(error)))
            finally:
                busy.release()

        def missing(self):
            if not self.host_allowed():
                return self.deny()
            self.reply(404, dict(error='Not found.'))

        do_OPTIONS = do_HEAD = do_PUT = do_DELETE = do_PATCH = do_TRACE = missing

    server = LocalServer(('127.0.0.1', port), Handler)
    server.agent = agent
    server.host = '127.0.0.1:' + str(server.server_port)
    server.origin = 'http://' + server.host
    return server, server.origin + '/?token=' + token
