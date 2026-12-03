# a writable stand-in for the hook's lane server (outside the job's tree): GET returns the rows, POST ?add=x appends x
import http.server, sys, urllib.parse
rows = []
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self): self.send_response(200); self.end_headers(); self.wfile.write(('rows=' + ','.join(rows)).encode())
    def do_POST(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query); rows.extend(q.get('add', []))
        self.send_response(200); self.end_headers(); self.wfile.write(b'ok')
http.server.HTTPServer(('127.0.0.1', int(sys.argv[1])), H).serve_forever()
