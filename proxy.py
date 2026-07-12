"""
proxy.py -- pure HTTP reverse proxy. ZERO scoring/detection logic. Forwards whatever it
receives on LISTEN_PORT to UPSTREAM_URL and returns the upstream response unmodified.

UPSTREAM_URL is a REQUIRED runtime env var (no default). LISTEN_PORT defaults to 8080.
Fails loud (502) if UPSTREAM_URL is unset or the upstream is unreachable.

Logging: connection lines only (method, path, status, latency-ms). Request/response BODIES
are never logged or persisted -- pass-through only.
"""
import os
import sys
import time
import urllib.request
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

UPSTREAM_URL = os.environ.get('UPSTREAM_URL')          # required, no default
LISTEN_PORT = int(os.environ.get('LISTEN_PORT', '8080'))
_HOP_BY_HOP = {'connection', 'keep-alive', 'proxy-authenticate', 'proxy-authorization',
               'te', 'trailers', 'transfer-encoding', 'upgrade', 'host', 'content-length'}


def _log(method, path, status, ms):
    # connection metadata only -- NEVER body content
    sys.stdout.write('[proxy] %s %s -> %s %dms\n' % (method, path, status, ms))
    sys.stdout.flush()


class _Proxy(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _forward(self, method):
        t0 = time.time()
        if not UPSTREAM_URL:
            self._fail(502, b'UPSTREAM_URL not set', method)
            return
        length = int(self.headers.get('Content-Length', 0) or 0)
        body = self.rfile.read(length) if length else None
        target = UPSTREAM_URL.rstrip('/') + self.path
        req = urllib.request.Request(target, data=body, method=method)
        for k, v in self.headers.items():
            if k.lower() not in _HOP_BY_HOP:
                req.add_header(k, v)
        try:
            with urllib.request.urlopen(req, timeout=15) as up:
                status = up.status
                data = up.read()
                self.send_response(status)
                for k, v in up.headers.items():
                    if k.lower() not in _HOP_BY_HOP:
                        self.send_header(k, v)
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)
        except urllib.error.HTTPError as e:
            data = e.read()
            self.send_response(e.code)
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            status = e.code
        except Exception:
            self._fail(502, b'upstream unreachable', method)
            return
        _log(method, self.path, status, int((time.time() - t0) * 1000))

    def _fail(self, code, msg, method):
        self.send_response(code)
        self.send_header('Content-Type', 'text/plain')
        self.send_header('Content-Length', str(len(msg)))
        self.end_headers()
        try:
            self.wfile.write(msg)
        except Exception:
            pass
        _log(method, getattr(self, 'path', '-'), code, 0)

    def do_GET(self):
        self._forward('GET')

    def do_POST(self):
        self._forward('POST')

    def do_PUT(self):
        self._forward('PUT')

    def do_DELETE(self):
        self._forward('DELETE')


def main():
    if not UPSTREAM_URL:
        sys.stdout.write('[proxy] FATAL: UPSTREAM_URL is required (unset)\n')
        sys.stdout.flush()
        # still bind so containers report 502 on requests -- but make the miswire loud
    srv = ThreadingHTTPServer(('0.0.0.0', LISTEN_PORT), _Proxy)
    sys.stdout.write('[proxy] listening on :%d -> upstream=%s\n' % (LISTEN_PORT, UPSTREAM_URL or '<unset>'))
    sys.stdout.flush()
    srv.serve_forever()


if __name__ == '__main__':
    main()
