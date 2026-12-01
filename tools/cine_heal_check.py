#!/usr/bin/env python3
"""Ролики (cine.js, v128): один живой ролик за раз, без заготовок на iPhone, самолечение «звук есть — картинки нет», язык ролика.
Баг App Store 1.0.127 (iPhone 13): пролог шёл со звуком и чёрным экраном; при английском языке ролик мира шёл по-русски.
1) Запуск как на iPhone (?cineios=1): заготовок нет вовсе, живой <video> всегда один, пролог идёт с картинкой.
2) Обычный запуск: заготовка пролога не создаётся, пока играет лого студии; живых роликов не больше двух (один играет + одна заготовка — никогда).
3) Самолечение: первому <video> кадры «не приходят» — ролик пересоздаётся и идёт дальше с того же места; двум подряд — второй раз из памяти (blob);
   всем — после двух попыток ролик не зависает и закрывается кнопкой.
4) Язык: английский файл один раз не загрузился — повтор, идёт английский; не грузится совсем — русский; не грузится и русский — ролик закрывается.
Сервер страниц поднимает сам (порт 8777). Запуск: python tools/cine_heal_check.py     Код выхода 1 — если что-то не прошло."""
import sys, os, re, time, subprocess
sys.stdout.reconfigure(encoding='utf-8', line_buffering=True)
from playwright.sync_api import sync_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); PORT = 8777; BASE = 'http://127.0.0.1:%d/index.html' % PORT
bad = []
def chk(name, ok, extra=''):
    print(('  да   ' if ok else '  НЕТ  ') + name + (('  ' + str(extra)[:600]) if extra and not ok else ''))
    if not ok: bad.append(name)
# наблюдатель: сколько живых роликов, была ли заготовка во время показа; noFrames — скольким первым <video> «не приходят» кадры
WATCH = """
window.__w = { maxLive: 0, preWhilePlaying: 0, preSeen: [], created: 0 };
window.__noFrames = %d;
(() => {
  const P = HTMLVideoElement.prototype, orig = P.requestVideoFrameCallback;
  if (orig) P.requestVideoFrameCallback = function (cb) {
    if (!/intro[.]mp4|^blob:/.test(this.__url || this.src || '')) return orig.call(this, cb);      // подменяем только пролог
    if (this.__n == null) this.__n = window.__w.created++;
    if (this.__n < window.__noFrames) return 0;      // этому ролику кадры «не приходят»
    return orig.call(this, cb);
  };
  setInterval(() => {
    if (typeof CINE === 'undefined') return;
    const w = window.__w, live = CINE.live, pre = CINE.pre, playing = [...document.querySelectorAll('#cine video')].some(v => !v.paused && !v.ended && v.currentTime > 0);
    if (live > w.maxLive) w.maxLive = live;
    if (playing && pre.length) w.preWhilePlaying++;
    for (const k of pre) if (!w.preSeen.includes(k)) w.preSeen.push(k);
  }, 100);
})();
try { localStorage.setItem('hw_lang', '%s'); } catch (e) {}
"""
VID = """(() => { const v = document.querySelector('#cine video'); if (!v) return null;
  let q = 0; try { q = v.getVideoPlaybackQuality().totalVideoFrames; } catch (e) {}
  return { src: v.currentSrc || v.src, url: v.__url, muted: v.muted, t: +v.currentTime.toFixed(2), paused: v.paused, w: v.videoWidth, frames: q, shown: v.classList.contains('on'), n: document.querySelectorAll('video').length }; })()"""
ERRS = "METRICS.log.filter(e => e[0] === 'err').map(e => e[1])"
def page(b, query, no_frames=0, lang='ru'):
    cx = b.new_context(viewport={'width': 1280, 'height': 600}); p = cx.new_page(); p.errs = []
    p.on('pageerror', lambda e: p.errs.append(str(e)[:300]))
    cx.add_init_script(WATCH % (no_frames, lang))
    p.goto(BASE + '?cine=1&' + query, timeout=120000)
    return cx, p
def wait_video(p, name, sec=40):
    p.wait_for_function("(() => { const v = document.querySelector('#cine video'); return !!v && (v.__url || '').includes('%s') && v.currentTime > 0.3; })()" % name, timeout=sec * 1000)
def menu(p, sec=40):
    p.wait_for_function("document.getElementById('mMain') && getComputedStyle(document.getElementById('mMain')).display !== 'none' && !CINE.on", timeout=sec * 1000)

srv = subprocess.Popen([sys.executable, os.path.join(ROOT, 'tools', 'serve.py'), str(PORT)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    time.sleep(1.5)
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--autoplay-policy=no-user-gesture-required'])

        print('1. запуск как на iPhone: без заготовок, один ролик')
        cx, p = page(b, 'cineios=1')
        wait_video(p, 'logo_paladium'); s0 = p.evaluate(VID)
        wait_video(p, 'intro.mp4', 60); time.sleep(2.5); s1 = p.evaluate(VID); w = p.evaluate("window.__w")
        chk('лого студии и пролог идут с картинкой', s0 and s0['frames'] > 0 and s1 and s1['frames'] > 0 and s1['shown'] and s1['w'] > 0, [s0, s1])
        chk('заготовок не было ни одной, живой <video> всегда один', p.evaluate("CINE.ios") and not w['preSeen'] and w['maxLive'] == 1 and s1['n'] == 1, w)
        p.evaluate("CINE.skip()"); menu(p); time.sleep(1.0)
        chk('после пролога — меню; живых роликов не осталось; ошибок нет', p.evaluate("CINE.live") == 0 and p.evaluate("document.querySelectorAll('video').length") == 0 and not p.errs, [p.evaluate("CINE.live"), p.errs[:3]])
        # ролик мира из «Истории» и сразу второй — старый освобождён
        p.evaluate("CINE.replay('world_01.mp4')"); wait_video(p, 'world_01'); time.sleep(1.5); s2 = p.evaluate(VID); p.evaluate("CINE.skip()"); time.sleep(1.2)
        p.evaluate("CINE.replay('finale.mp4')"); wait_video(p, 'finale'); time.sleep(1.5); s3 = p.evaluate(VID); w = p.evaluate("window.__w"); p.evaluate("CINE.skip()"); time.sleep(1.2)
        chk('два ролика подряд: оба с картинкой, одновременно живёт один', s2['frames'] > 0 and s3['frames'] > 0 and w['maxLive'] == 1 and p.evaluate("CINE.live") == 0, [s2, s3, w])
        cx.close()

        print('2. обычный запуск (сайт, Android)')
        cx, p = page(b, 'x=1')
        wait_video(p, 'intro.mp4', 60); time.sleep(2.5); s1 = p.evaluate(VID); w = p.evaluate("window.__w")
        chk('пролог идёт с картинкой', s1 and s1['frames'] > 0 and s1['shown'], s1)
        chk('пока играл ролик, заготовок не создавалось; живых роликов не больше двух', w['preWhilePlaying'] == 0 and w['maxLive'] <= 2, w)
        p.evaluate("CINE.skip()"); menu(p); time.sleep(1.0)
        chk('после пролога — меню, живых роликов не осталось, ошибок нет', p.evaluate("CINE.live") == 0 and not p.errs, [p.evaluate("CINE.live"), p.errs[:3]]); cx.close()

        print('3. самолечение: звук идёт, а кадров нет')
        for nf, want in ((1, 'заново'), (2, 'из памяти')):
            cx, p = page(b, 'cineios=1', no_frames=nf)
            wait_video(p, 'intro.mp4', 70)
            p.wait_for_function("%s.filter(m => /heal%d intro/.test(m)).length > 0" % (ERRS, nf), timeout=30000); time.sleep(3.0)
            s = p.evaluate(VID); errs = p.evaluate(ERRS); w = p.evaluate("window.__w")
            chk('кадров нет у %d ролика(ов) пролога → пересоздан %s, идёт дальше с того же места, с картинкой' % (nf, want),
                s and s['frames'] > 0 and s['t'] > 1.2 and not s['paused'] and (s['src'].startswith('blob:') if nf == 2 else 'intro.mp4' in s['src']) and w['maxLive'] == 1, [s, errs, w])
            p.evaluate("CINE.skip()"); menu(p); chk('  после этого меню, роликов не осталось, ошибок в игре нет', p.evaluate("CINE.live") == 0 and not p.errs, p.errs[:3]); cx.close()
        cx, p = page(b, 'cineios=1', no_frames=99)
        wait_video(p, 'intro.mp4', 70); p.wait_for_function("%s.some(m => /nopic intro/.test(m))" % ERRS, timeout=40000); time.sleep(1.5)
        s = p.evaluate(VID); n_heal = p.evaluate("%s.filter(m => /heal\\d intro/.test(m)).length" % ERRS)
        chk('кадров нет совсем: две попытки и всё — ролик идёт дальше (звук), не зависает', n_heal == 2 and s and not s['paused'] and s['t'] > 1.2, [n_heal, s])
        p.evaluate("CINE.skip()"); menu(p); chk('  закрывается кнопкой, дальше меню', True); cx.close()

        print('4. язык ролика')
        def lang_case(mode):
            cx, p = page(b, 'cineios=1&lang=en', lang='en'); hits = {'en': 0, 'ru': 0}
            def en(route):
                hits['en'] += 1
                if mode == 'once' and hits['en'] > 1: route.continue_()
                else: route.abort()
            def ru(route):
                hits['ru'] += 1
                if mode == 'all': route.abort()
                else: route.continue_()
            cx.route(re.compile(r'/cine_en/world_01\.mp4'), en); cx.route(re.compile(r'/cine/world_01\.mp4'), ru)
            wait_video(p, 'intro.mp4', 70); s_intro = p.evaluate(VID); p.evaluate("CINE.skip()"); menu(p); time.sleep(0.8)
            p.evaluate("CINE.replay('world_01.mp4')")
            if mode == 'all':
                p.wait_for_function("!CINE.on", timeout=40000); s = None
            else:
                wait_video(p, 'world_01', 40); time.sleep(1.5); s = p.evaluate(VID)
            errs = p.evaluate(ERRS); pe = list(p.errs)
            if s: p.evaluate("CINE.skip()"); time.sleep(1.0)
            live = p.evaluate("CINE.live"); cx.close()
            return s_intro, s, errs, hits, live, pe
        si, s, errs, hits, live, pe = lang_case('none0') if False else (None, None, None, None, None, None)
        cx, p = page(b, 'cineios=1&lang=en', lang='en'); wait_video(p, 'intro.mp4', 70); si = p.evaluate(VID); p.evaluate("CINE.skip()"); menu(p); time.sleep(0.8)
        p.evaluate("CINE.replay('world_01.mp4')"); wait_video(p, 'world_01', 40); time.sleep(1.2); s = p.evaluate(VID); p.evaluate("CINE.skip()"); cx.close()
        chk('английский язык: пролог и ролик мира 1 — английские файлы (cine_en)', '/cine_en/intro.mp4' in si['src'] and '/cine_en/world_01.mp4' in s['src'] and s['frames'] > 0, [si, s])
        si, s, errs, hits, live, pe = lang_case('once')
        chk('английский файл один раз не загрузился → повтор, идёт АНГЛИЙСКИЙ ролик (не русский)', s and '/cine_en/world_01.mp4' in s['src'] and s['frames'] > 0 and not s.get('muted') and hits['ru'] == 0 and any('retry world_01' in m for m in errs), [s, errs, hits])
        si, s, errs, hits, live, pe = lang_case('never')
        chk('английский файл не грузится совсем → русский ролик, с картинкой', s and '/cine/world_01.mp4' in s['src'] and s['frames'] > 0 and any('en->ru world_01' in m for m in errs) and live == 0, [s, errs, hits, live])
        si, s, errs, hits, live, pe = lang_case('all')
        chk('не грузится ни английский, ни русский → ролик закрывается сам, игра идёт дальше', any('fail world_01' in m for m in errs) and live == 0 and not pe, [errs, live, pe])
        b.close()
finally:
    srv.terminate()
print('\nИТОГ:', 'все проверки прошли' if not bad else 'НЕ ПРОШЛО: ' + '; '.join(bad))
sys.exit(1 if bad else 0)
