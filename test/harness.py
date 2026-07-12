"""harness.py -- process-level proxy tests: byte-identical passthrough + fail-loud + no-body-logs.
(Container build/run is verified separately; see report for the Docker-daemon note.)"""
import json, os, sys, subprocess, threading, time, urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROXY = os.path.join(ROOT, 'proxy.py')

CANNED = b'{"pass": true, "score": 0.8, "message": "ok", "nonce": "abc123"}'


class _Up(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        n = int(self.headers.get('Content-Length', 0) or 0)
        self.rfile.read(n)
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(CANNED)))
        self.end_headers()
        self.wfile.write(CANNED)


def _free_port():
    import socket
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close(); return p


def main():
    fails = []

    # mock upstream
    up = HTTPServer(('127.0.0.1', 0), _Up)
    up_port = up.server_address[1]
    threading.Thread(target=up.serve_forever, daemon=True).start()

    # V2: proxy with UPSTREAM_URL set -> byte-identical passthrough
    pport = _free_port()
    env = dict(os.environ, UPSTREAM_URL='http://127.0.0.1:%d' % up_port, LISTEN_PORT=str(pport))
    proc = subprocess.Popen([sys.executable, PROXY], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    time.sleep(1.0)
    body = b'{"task":"x"}'
    req = urllib.request.Request('http://127.0.0.1:%d/detect' % pport, data=body,
                                 headers={'Content-Type': 'application/json'}, method='POST')
    got = urllib.request.urlopen(req, timeout=5).read()
    print('V2 passthrough byte-identical:', 'PASS' if got == CANNED else 'FAIL')
    if got != CANNED:
        fails.append('passthrough')
    proc.terminate()
    try:
        logs = proc.stdout.read().decode('utf-8', 'replace')
    except Exception:
        logs = ''

    # V5: no body content in logs (neither request body 'task' nor response 'nonce')
    body_leak = ('task' in logs) or ('nonce' in logs) or ('abc123' in logs)
    print('V5 no body content in logs:', 'PASS' if not body_leak else 'FAIL')
    if body_leak:
        fails.append('log-body-leak')
    print('     proxy log sample:', logs.strip().splitlines()[-1] if logs.strip() else '(none)')

    # V3: UPSTREAM_URL unset -> fail loud (502)
    pport2 = _free_port()
    env2 = dict(os.environ, LISTEN_PORT=str(pport2))
    env2.pop('UPSTREAM_URL', None)
    proc2 = subprocess.Popen([sys.executable, PROXY], env=env2, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    time.sleep(1.0)
    code = None
    try:
        urllib.request.urlopen('http://127.0.0.1:%d/x' % pport2, data=b'{}', timeout=5)
    except urllib.error.HTTPError as e:
        code = e.code
    except Exception as e:
        code = 'err:%s' % e
    print('V3 unset UPSTREAM_URL -> 502:', 'PASS' if code == 502 else ('FAIL (%s)' % code))
    if code != 502:
        fails.append('fail-loud')
    proc2.terminate()
    up.shutdown()

    print('SIDECAR PROC TEST:', 'ALL PASS' if not fails else ('FAIL -> ' + ','.join(fails)))
    sys.exit(0 if not fails else 1)


if __name__ == '__main__':
    import urllib.error
    main()
