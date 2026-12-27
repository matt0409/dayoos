"""End-to-end reliability checks for Dayo OS.

Run against a live server (the server must be running and its data directory must be empty
or already contain this account):

    DAYO_URL=http://127.0.0.1:3000 DAYO_USER=owner DAYO_PASS='correct horse battery' \
        python3 tests/e2e/reliability.py

Requires: pip install playwright && playwright install chromium
Every check asserts; the script exits non-zero on the first failing group and prints a summary.
"""
import asyncio, os, sys, time, json
from playwright.async_api import async_playwright

URL = os.environ.get('DAYO_URL', 'http://127.0.0.1:3000').rstrip('/') + '/'
USER = os.environ.get('DAYO_USER', 'owner')
PW = os.environ.get('DAYO_PASS', 'correct horse battery')
results = []

def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail and not ok else ''))

async def sign_in(pg):
    """Signs in, or creates the owner account on a fresh server. The mode comes from the server's account count."""
    await pg.goto(URL, wait_until='load')
    await pg.wait_for_selector('#login-submit', state='visible', timeout=20000)
    await pg.wait_for_timeout(300)
    accounts = await pg.evaluate("() => { try { return DAYO_BOOT.auth.accounts; } catch (e) { return -1; } }")
    if accounts < 0:
        accounts = 1  # unknown: assume an account exists and use sign-in
    want_register = accounts == 0
    registering = await pg.locator('#login-pass2').is_visible()
    if registering != want_register:
        await pg.click('#login-switch'); await pg.wait_for_timeout(200)
    await pg.fill('#login-user', USER); await pg.fill('#login-pass', PW)
    if want_register:
        await pg.fill('#login-pass2', PW)
    await pg.click('#login-submit')
    await pg.wait_for_function("() => typeof DAYO !== 'undefined' && DAYO.signedIn", timeout=20000)
    await pg.wait_for_timeout(1500)

async def window_consistent(pg):
    return await pg.evaluate("() => document.querySelectorAll('.window').length === WM.wins.size")

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        ctx = await browser.new_context(viewport={'width': 1280, 'height': 800})
        pg = await ctx.new_page()
        page_errors = []
        pg.on('pageerror', lambda e: page_errors.append(str(e)[:200]))

        # 1. Load and sign in
        t0 = time.time()
        await pg.goto(URL, wait_until='load')
        await pg.wait_for_selector('#login-submit', state='visible', timeout=20000)
        first_screen = time.time() - t0
        check('login screen appears within 5 s', first_screen < 5, f'{first_screen:.1f}s')
        await sign_in(pg)
        check('signed in', await pg.evaluate("() => DAYO.signedIn"))

        # 2. Every registered app opens with content, and the registry matches the screen
        apps = await pg.evaluate("() => Object.keys(APPS)")
        bad = []
        for a in apps:
            r = await pg.evaluate(f"""() => {{ try {{ const w = openApp('{a}'); const c = w.el.querySelector('.content');
                const ok = c && c.children.length > 0; WM.close(w.id); return {{ok, exc: null}}; }} catch (e) {{ return {{ok: false, exc: String(e)}}; }} }}""")
            await pg.wait_for_timeout(250)
            if not r['ok']: bad.append(f"{a}: {r['exc'] or 'empty'}")
        check(f'all {len(apps)} apps open with content', not bad, '; '.join(bad))
        await pg.wait_for_timeout(300)
        check('no page errors while opening every app', not page_errors, '; '.join(page_errors[:3]))

        # 3. Crash containment: a render that throws must not leave a broken window
        await pg.evaluate("() => { window.__origCalc = APPS.calculator.render; APPS.calculator.render = () => { throw new Error('e2e-boom'); }; }")
        await pg.evaluate("() => { try { openApp('calculator'); } catch (e) { window.__thrown = String(e); } }")
        await pg.wait_for_timeout(300)
        crash = await pg.evaluate("() => ({panel: !!document.querySelector('.window .app-crash'), consistent: document.querySelectorAll('.window').length === WM.wins.size})")
        check('crashing app shows a recovery panel', crash['panel'])
        check('crashing app leaves no inconsistent window', crash['consistent'])
        await pg.evaluate("() => APPS.calculator.render = window.__origCalc")
        await pg.click('.window .app-crash [data-crash-restart]')
        await pg.wait_for_timeout(400)
        restarted = await pg.evaluate("() => !document.querySelector('.window .app-crash') && document.querySelector('.window .content').children.length > 0")
        check('restart button recovers the app', restarted)
        await pg.evaluate("() => [...WM.wins.keys()].forEach(id => WM.close(id))")

        # 4. The crash reaches the server record for this account
        await pg.wait_for_timeout(4500)
        found = await pg.evaluate("""async () => { const r = await DAYO.api('GET', '/api/diagnostics/errors'); return r.client.some(e => /e2e-boom/.test(e.message)); }""")
        check('crash report is stored on the server for this account', found)

        # 5. Server error response is shown as a clear message, not raw data
        await pg.route('**/api/data/dayo_e2e_probe', lambda route: route.fulfill(status=500, content_type='application/json', body='{"error":"server_error","message":"Something went wrong. Try again."}') if route.request.method == 'PUT' else route.continue_())
        msg = await pg.evaluate("""async () => { try { await DAYO.api('PUT', '/api/data/dayo_e2e_probe', {value: '{}'}); return 'no error'; } catch (e) { return e.status + ' | ' + e.message; } }""")
        check('server 500 gives a clear message', msg.startswith('500 | ') and 'Something went wrong' in msg, msg)
        await pg.unroute('**/api/data/dayo_e2e_probe')

        # 6. Offline edit survives a connection loss and a reload, without further typing
        tag = 'e2e-' + str(int(time.time()))
        await pg.evaluate("() => openApp('notes')"); await pg.wait_for_timeout(700)
        ta = pg.locator('.window textarea, .window [contenteditable=true]').first
        await ta.click(); await pg.keyboard.type(tag + '-online '); await pg.wait_for_timeout(1200)
        await ctx.set_offline(True)
        await ta.click(); await pg.keyboard.press('End'); await pg.keyboard.type(tag + '-offline'); await pg.wait_for_timeout(1500)
        await ctx.set_offline(False)
        await pg.wait_for_timeout(5000)
        await pg.reload(wait_until='load')
        await pg.wait_for_function("() => typeof DAYO !== 'undefined'", timeout=20000); await pg.wait_for_timeout(1200)
        if not await pg.evaluate("() => DAYO.signedIn"):
            await sign_in(pg)
        await pg.evaluate("() => openApp('notes')"); await pg.wait_for_timeout(800)
        body = await pg.locator('.window textarea, .window [contenteditable=true]').first.evaluate("e => e.value ?? e.innerText")
        check('offline edit is kept after reconnect and reload', (tag + '-offline') in body)

        # 7. Window operations keep the registry consistent
        ok_ops = await pg.evaluate("""async () => { const w = openApp('clock'); const wait = ms => new Promise(r => setTimeout(r, ms));
            const until = async (fn) => { for (let i = 0; i < 40; i++) { if (fn()) return true; await wait(50); } return false; };
            WM.toggleMax(w.id); const maxed = await until(() => w.el.getBoundingClientRect().width >= innerWidth - 2);
            WM.toggleMax(w.id); await until(() => w.el.getBoundingClientRect().width < innerWidth - 2);
            WM.minimize(w.id); const hidden = await until(() => getComputedStyle(w.el).display === 'none');
            WM.focus(w.id); const back = await until(() => getComputedStyle(w.el).display !== 'none');
            WM.close(w.id); const gone = await until(() => !WM.wins.has(w.id) && !document.querySelector('[data-id="' + w.id + '"]'));
            return {maxed, hidden, back, gone}; }""")
        check('maximize, minimize, restore and close work', all(ok_ops.values()), json.dumps(ok_ops))

        # 8. Memory: repeated open/close must not grow the heap
        cdp = await ctx.new_cdp_session(pg)
        await cdp.send('HeapProfiler.collectGarbage')
        h0 = (await cdp.send('Runtime.getHeapUsage'))['usedSize']
        for _ in range(4):
            await pg.evaluate("() => ['files','notes','write','tables','browser','monitor','diagnostics','settings'].forEach(a => { const w = openApp(a); WM.close(w.id); })")
            await pg.wait_for_timeout(250)
        await pg.wait_for_timeout(400)
        await cdp.send('HeapProfiler.collectGarbage')
        h1 = (await cdp.send('Runtime.getHeapUsage'))['usedSize']
        delta_mb = (h1 - h0) / 1048576
        check('no heap growth after 32 open/close cycles (limit 4 MB)', delta_mb < 4, f'{delta_mb:.1f} MB')

        # 9. Diagnostics shows real results, and its verdict agrees with the checks
        await pg.evaluate("() => openApp('diagnostics')"); await pg.wait_for_timeout(2500)
        diag = await pg.evaluate("() => document.querySelector('.window [data-dg=out]').innerText")
        check('diagnostics shows a server check', 'Dayo OS server' in diag and 'Passed' in diag)
        check('diagnostics lists the registry check', 'Window registry' in diag)
        verdict = await pg.evaluate("() => { const v = document.querySelector('.window .dg-verdict'); return v ? v.innerText : ''; }")
        failed_rows = diag.count('\tFailed\t')
        check('diagnostics verdict agrees with the failed checks', (failed_rows > 0) == ('failed' in verdict), f'{failed_rows} failed rows, verdict: {verdict}')
        if 'Not available' in diag:
            check('diagnostics says when checks are not available', 'not available here' in verdict, verdict)
        else:
            check('diagnostics verdict has no unavailable note when all checks ran', 'not available here' not in verdict, verdict)
        await pg.evaluate("() => [...WM.wins.keys()].forEach(id => WM.close(id))")

        # 10. Responsive layout at small sizes
        for vw, vh in [(800, 600), (390, 844)]:
            c2 = await browser.new_context(viewport={'width': vw, 'height': vh}); p2 = await c2.new_page()
            await sign_in(p2)
            ov = await p2.evaluate("() => document.documentElement.scrollWidth <= innerWidth")
            await p2.evaluate("() => openApp('settings')"); await p2.wait_for_timeout(400)
            inside = await p2.evaluate("() => { const r = document.querySelector('.window').getBoundingClientRect(); return r.right <= innerWidth + 1 && r.left >= -1 && r.bottom <= innerHeight + 1; }")
            check(f'no horizontal overflow at {vw}x{vh}', ov)
            check(f'settings window fits {vw}x{vh}', inside)
            await c2.close()

        # 11. Accessibility basics on the signed-in desktop
        a11y = await pg.evaluate("""() => {
          const vis = e => !!(e.offsetWidth || e.offsetHeight);
          const btn = [...document.querySelectorAll('button')].filter(b => vis(b) && !(b.innerText||'').trim() && !b.getAttribute('aria-label') && !b.getAttribute('title'));
          const inp = [...document.querySelectorAll('input,select,textarea')].filter(i => vis(i) && i.type !== 'hidden' && !i.labels?.length && !i.getAttribute('aria-label') && !i.getAttribute('placeholder'));
          return {btn: btn.length, inp: inp.length, lang: document.documentElement.lang || '', title: document.title};
        }""")
        check('every visible button has a name', a11y['btn'] == 0, f"{a11y['btn']} unnamed")
        check('every visible input has a label', a11y['inp'] == 0, f"{a11y['inp']} unlabelled")
        check('document declares a language and a title', bool(a11y['lang']) and bool(a11y['title']), json.dumps(a11y))

        # 12. Load weight
        size = await pg.evaluate("async () => (await fetch('/', {cache:'no-store'})).headers.get('content-length') || (await (await fetch('/', {cache:'no-store'})).text()).length")
        check('app page under 1 MB', int(size) < 1024 * 1024, f'{size} bytes')
        check('no page errors in the whole run', not page_errors, '; '.join(page_errors[:3]))
        await browser.close()

    failed = [r for r in results if not r[1]]
    print(f'\n{len(results) - len(failed)} passed, {len(failed)} failed')
    sys.exit(1 if failed else 0)

asyncio.run(main())
