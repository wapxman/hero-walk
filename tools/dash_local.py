#!/usr/bin/env python3
"""Дешборд статистики на этом ПК: http://127.0.0.1:8781/
Зачем: хостинг abpartners.uz не пускает наш домашний адрес, и https://abpartners.uz/tw/dash/ из дома не открывается.
Этот скрипт показывает ту же страницу (server/stats/dash.html), а данные берёт с сервера через ssh web2game.
    python tools/dash_local.py [порт]        код доступа берётся из Desktop/night_19_11/tw_dash.json, вводить не нужно
Остановить — Ctrl+C."""
import sys, os, re, json, subprocess, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = next((int(a) for a in sys.argv[1:] if a.isdigit()), 8781)
KEY = json.load(open(os.path.join(os.path.expanduser('~'), 'Desktop', 'night_19_11', 'tw_dash.json'), encoding='utf-8'))['key']

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def out(self, code, ctype, body):
        self.send_response(code); self.send_header('Content-Type', ctype); self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        path, _, q = self.path.partition('?')
        if path in ('/', '/index.html'):
            page = open(os.path.join(ROOT, 'server', 'stats', 'dash.html'), encoding='utf-8').read()
            assert "let key = '';" in page
            return self.out(200, 'text/html; charset=utf-8', page.replace("let key = '';", "let key = 'local';", 1).encode('utf-8'))      # код подставляет сам скрипт
        if path == '/api.php':
            if not re.fullmatch(r'[A-Za-z0-9=&_]*', q): return self.out(400, 'text/plain', b'bad query')
            cmd = "curl -s -m 20 -H 'X-Key: %s' 'https://abpartners.uz/tw/dash/api.php?%s'" % (KEY, q)
            try: r = subprocess.run(['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=25', 'web2game', cmd], capture_output=True, timeout=60)
            except Exception as e: return self.out(502, 'text/plain', str(e).encode())
            return self.out(200 if r.stdout.startswith(b'{') else 502, 'application/json; charset=utf-8', r.stdout or b'{}')
        self.out(404, 'text/plain', b'not found')

if __name__ == '__main__':
    assert re.fullmatch(r'[A-Za-z0-9_\-]+', KEY)
    url = 'http://127.0.0.1:%d/' % PORT
    print('Дешборд TEN WORLDS:', url, '(Ctrl+C — остановить)')
    if '--no-open' not in sys.argv: webbrowser.open(url)
    ThreadingHTTPServer(('127.0.0.1', PORT), H).serve_forever()
