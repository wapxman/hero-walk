#!/usr/bin/env python3
"""Своя статистика (stats.js, блок OWN → наш сервер abpartners.uz/tw/e.php) в настоящей странице. Сервер подставной: наружу ничего не уходит.
1) Обычная проверка (автоматика, без пометки): на наш сервер не уходит ничего.
2) ?stats=own: новая игра → волна пройдена → покупка → гибель; смотрим, что ушло и годится ли это приёмнику (server/stats/e.php).
3) ?stats=own, но игрок выключил «Аналитика»: не уходит ничего.
Сервер страниц поднимает сам (порт 8786). Запуск: python tools/own_stats_check.py     Код выхода 1 — если что-то не прошло."""
import sys, os, re, time, json, subprocess
sys.stdout.reconfigure(encoding='utf-8', line_buffering=True)
from playwright.sync_api import sync_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); PORT = 8786; BASE = 'http://127.0.0.1:%d/index.html' % PORT
bad = []
def chk(name, ok, extra=''):
    print(('  да   ' if ok else '  НЕТ  ') + name + (('  ' + str(extra)[:700]) if extra and not ok else ''))
    if not ok: bad.append(name)
PD = "dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }))"
GO = "for (const t of ['pointerdown', 'pointerup', 'click']) document.getElementById('pmGo').dispatchEvent(new PointerEvent(t, { bubbles: true }))"
KINDS = ('open', 'hb', 'prog', 'd', 'res', 'ad', 'biz', 'err')
def open_page(b, query, off=False):
    cx = b.new_context(viewport={'width': 1280, 'height': 600}); p = cx.new_page(); p.errs = []; p.own = []; p.other = []
    p.on('pageerror', lambda e: p.errs.append(str(e)[:300]))
    def own(route):
        rq = route.request; p.own.append({'method': rq.method, 'url': rq.url, 'type': rq.headers.get('content-type', ''), 'body': rq.post_data or ''})
        route.fulfill(status=204, headers={'Access-Control-Allow-Origin': '*'})
    def ga(route):
        p.other.append(route.request.url); route.abort()
    cx.route(re.compile(r'abpartners\.uz'), own)
    cx.route(re.compile(r'gameanalytics\.com'), ga)
    if off: cx.add_init_script("try { localStorage.setItem('hw_stats', '0'); } catch (e) {}")
    p.goto(BASE + '?' + query, timeout=120000)
    p.wait_for_function("typeof METRICS !== 'undefined' && typeof LEVEL !== 'undefined' && document.getElementById('mMain') !== null", timeout=120000); time.sleep(3)
    return cx, p
def play(p):
    """новая игра → герой → карта → мир 1: волна 1 пройдена, покупка, следующий бой — гибель"""
    p.evaluate("[...document.querySelectorAll('#mMain .btns .b')].find(b => (b.dataset.ru || b.textContent) === 'Новая игра')." + PD); p.wait_for_timeout(1000)
    p.evaluate("document.querySelector('#hSel .go').dispatchEvent(new PointerEvent('pointerdown'))")
    p.wait_for_function("PATHMAP.on && getComputedStyle(document.getElementById('pmGo')).display !== 'none'", timeout=30000); p.wait_for_timeout(1000)
    p.evaluate(GO); p.wait_for_function("SHOP.phase === 'fight' && enemies.length > 0", timeout=30000); p.wait_for_timeout(1000)
    t0 = time.time()
    while time.time() - t0 < 60 and p.evaluate("SHOP.phase") == 'fight':
        p.evaluate("for (const e of enemies.slice()) hurtEnemy(e, 1e9)"); p.wait_for_timeout(400)
    p.evaluate("(() => { SHOP.gold += 5000; const id = Object.keys(PARTS).sort((a, b) => PARTS[a].pr - PARTS[b].pr)[0]; window.__item = id; buyItem(id); })()")
    p.evaluate("if (PATHMAP.on) { " + GO + " } else SHOP.startWave()"); p.wait_for_timeout(1500)
    if p.evaluate("PATHMAP.on"): p.evaluate(GO)
    p.wait_for_function("SHOP.phase === 'fight' && enemies.length > 0", timeout=30000); p.wait_for_timeout(1500)
    p.evaluate("(() => { const e = enemies.find(x => x.hp > 0); window.__killer = e.type; e.x = P.x + 30; e.y = P.y; P.hp = 1; const u = updateEnemy; for (let i = 0; i < 400 && !(P.dead > 0); i++) { e.atkCd = 0; u(e, 0.05); } if (!(P.dead > 0)) hurtPlayer(1e9); })()")
    p.wait_for_timeout(1500)

srv = subprocess.Popen([sys.executable, '-m', 'http.server', str(PORT), '--bind', '127.0.0.1', '--directory', ROOT], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    time.sleep(1.5)
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        print('1. обычная проверка: наш сервер не трогаем')
        cx, p = open_page(b, 'src=telegram'); play(p); p.evaluate("METRICS.own.flush()"); p.wait_for_timeout(800)
        chk('отправка выключена, запросов на наш сервер нет', p.evaluate("!METRICS.own.on && METRICS.own.sent.length === 0") and not p.own, [len(p.own)])
        chk('ошибок в игре нет', not p.errs, p.errs[:3]); cx.close()

        print('2. ?stats=own: события уходят на наш сервер')
        cx, p = open_page(b, 'stats=own&src=Telegram'); play(p); p.evaluate("METRICS.own.flush()"); p.wait_for_timeout(1200)
        chk('запросы ушли, все — POST текстом (без предварительного запроса браузера)',
            len(p.own) > 0 and all(r['method'] == 'POST' and r['type'].startswith('text/plain') for r in p.own), [(r['method'], r['type']) for r in p.own][:5])
        packs = [json.loads(r['body']) for r in p.own if r['body']]; ev = [e for d in packs for e in d['e']]; d0 = packs[0] if packs else {}
        head = {k: d0.get(k) for k in ('u', 's', 'p', 'v', 'l', 'h', 'src')}
        chk('шапка: номер установки, запуск, площадка web, версия, язык, герой, метка telegram',
            bool(re.fullmatch(r'[a-z0-9]{12,32}', str(head['u']))) and bool(re.fullmatch(r'[a-z0-9]{4,16}', str(head['s']))) and head['p'] == 'web'
            and (head['v'] or 0) > 100 and head['l'] == 'ru' and head['h'] == 'Ganfaul' and head['src'] == 'telegram', head)
        chk('номер установки один во всех посылках и запомнен в игре', len({d['u'] for d in packs}) == 1 and p.evaluate("localStorage.getItem('hw_uid')") == d0.get('u'))
        chk('виды событий — только те, что знает приёмник; у каждого 7 полей; посылка меньше 64 КБ',
            all(len(e) == 7 and e[1] in KINDS and isinstance(e[0], int) and e[0] >= 0 for e in ev) and all(len(r['body']) < 60000 for r in p.own), [e for e in ev if len(e) != 7 or e[1] not in KINDS][:3])
        def has(*x): return any(tuple(e[1:1 + len(x)]) == x for e in ev)
        chk('запуск игры (open)', has('open'))
        chk('волна 1 мира 1: начата и пройдена', has('prog', 'Start', 'World01', 'Wave01') and has('prog', 'Complete', 'World01', 'Wave01'), [e for e in ev if e[1] == 'prog'])
        killer = p.evaluate("window.__killer"); item = p.evaluate("window.__item")
        fail = [e for e in ev if e[1] == 'prog' and e[2] == 'Fail']      # следующая волна после пройденной арены — четвёртая
        chk('гибель: место и кто убил — ' + str(killer), len(fail) == 1 and fail[0][3] == 'World01' and fail[0][5] == killer and has('d', 'Death', 'World01', fail[0][4], killer), [e for e in ev if e[2] in ('Fail', 'Death')])
        chk('покупка предмета ' + str(item), any(e[1] == 'res' and e[2] == 'Sink' and e[3] == 'Item' and e[4] == item and (e[6] or 0) > 0 for e in ev), [e for e in ev if e[1] == 'res'])
        chk('новая игра и язык', has('d', 'Game', 'New', 'Ganfaul') and has('d', 'Lang', 'ru'), [e for e in ev if e[1] == 'd'][:8])
        chk('в GameAnalytics при этом ничего не ушло, ошибок в игре нет', not p.other and not p.errs, [p.other[:2], p.errs[:3]])
        os.makedirs(os.path.join(ROOT, 'tests', 'stats'), exist_ok=True)
        json.dump(packs, open(os.path.join(ROOT, 'tests', 'stats', 'own_sample.json'), 'w', encoding='utf-8'), ensure_ascii=False)
        cx.close()

        print('3. ?stats=own, «Аналитика» выключена')
        cx, p = open_page(b, 'stats=own', off=True); play(p); p.evaluate("METRICS.own.flush()"); p.wait_for_timeout(800)
        chk('запросов на наш сервер нет', not p.own and p.evaluate("!METRICS.own.on"), [len(p.own)]); cx.close()
        b.close()
finally:
    srv.terminate()
print('\nИТОГ:', 'всё прошло' if not bad else 'НЕ ПРОШЛО: ' + '; '.join(bad))
sys.exit(1 if bad else 0)
