"""mock_upstream_standalone.py -- standalone mock upstream server for container-level testing.
Same canned-response behavior as test/harness.py's inline _Up class, but runs independently
on a fixed port so a Docker container can reach it. Serves the same canned JSON on every POST.
Run: python mock_upstream_standalone.py <port>
"""
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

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


if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 9099
    srv = HTTPServer(('0.0.0.0', port), _Up)
    print('[mock-upstream] listening on 0.0.0.0:%d' % port)
    srv.serve_forever()
