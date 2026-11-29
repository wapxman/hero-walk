#!/usr/bin/env python3
"""Боевой сервер онлайна по адресу, зашитому в игру (без ?server=): «Онлайн» → герой → «ДАЛЕЕ» → зал ожидания открылся,
сервер ответил списком (а не «Сервер недоступен»). Страницы отдаёт сам (порт 8776). Ничего на сервере не меняет: в очередь не встаёт.
Запуск: python tools/prod_lobby_check.py     Код выхода 1 — зал не открылся или сервер не ответил."""
import sys, os, time, subprocess
sys.stdout.reconfigure(encoding='utf-8', line_buffering=True)
from playwright.sync_api import sync_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); WEB = 8776
PD = "dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, cancelable: true }))"
ST = """(() => { const L = document.getElementById('tmLobby'), on = !!L && getComputedStyle(L).display !== 'none', q = s => L ? [...L.querySelectorAll(s)] : [];
  return { lobby: on, st: window.LOBBY ? LOBBY.st : '', btns: q('.bt').map(b => b.textContent), err: q('.err').map(b => b.textContent).join(), empty: q('.no').map(b => b.textContent).join(), rows: q('.rw').length }; })()"""
web = subprocess.Popen([sys.executable, '-m', 'http.server', str(WEB), '--bind', '127.0.0.1', '--directory', ROOT], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
ok = False
try:
    time.sleep(1.5)
    with sync_playwright() as pw:
        br = pw.chromium.launch(); cx = br.new_context(viewport={'width': 915, 'height': 412}); p = cx.new_page(); socks = []
        p.on('websocket', lambda w: socks.append(w.url))
        cx.add_init_script("if (!sessionStorage.getItem('__i')) { sessionStorage.setItem('__i', '1'); localStorage.clear(); localStorage.setItem('hw_lang', 'ru'); }")
        p.goto('http://127.0.0.1:%d/index.html' % WEB, timeout=120000)
        p.wait_for_function("document.getElementById('mMain') && getComputedStyle(document.getElementById('mMain')).display === 'block'", timeout=60000); time.sleep(1.2)
        p.evaluate("[...document.querySelectorAll('#mMain .btns .b')].find(b => (b.dataset.ru || b.textContent) === 'Онлайн')." + PD); time.sleep(0.8)
        p.evaluate("document.querySelector('#hSel .go')." + PD)
        t0 = time.time(); s = {}
        while time.time() - t0 < 20:
            s = p.evaluate(ST)
            if s['lobby'] and (s['err'] or s['empty'] or s['rows'] or s['st'] not in ('', 'wait', 'conn')): break
            time.sleep(0.4)
        time.sleep(1.5); s = p.evaluate(ST)
        print('адрес сервера:', socks); print('зал:', s)
        ok = s['lobby'] and not s['err'] and any('game.tashkent-reklama.uz' in u for u in socks)
        br.close()
finally:
    web.terminate()
print('ИТОГ:', 'зал открылся, боевой сервер ответил' if ok else 'НЕ ПРОШЛО')
sys.exit(0 if ok else 1)
