"""The site's pages, in a real browser: every address, Back and Forward, the scan's wording, tabs by keyboard, and the phone bar.
Needs Playwright (pip install playwright) and Chrome. The API is a stand-in inside this test; nothing leaves the computer.
Run: python3 tests/test-routes.py [path to Chrome]"""
import asyncio, functools, http.server, os, re, shutil, sys, threading
from playwright.async_api import async_playwright

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
CHROME = sys.argv[1] if len(sys.argv) > 1 else next((p for p in map(shutil.which, ('google-chrome', 'chromium', 'chrome')) if p), None)
SID = 'ns_' + '0123456789abcdef01234567'
bad, n = [], 0


def ok(c, m):
    global n
    n += 1
    print(('ok   ' if c else 'FAIL ') + m)
    if not c: bad.append(m)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


def T(ar, en): return {'ar': ar, 'en': en}


def scan(**k):
    r = {'query': {'input': 'dijla', 'kind': 'name', 'latin': ['dijla'], 'ai': False}, 'sites': [], 'pages': [], 'whatsapp': False, 'site': None, 'copycats': [],
         'instagram': None, 'registry': None, 'problems': [], 'counts': {'danger': 0, 'warn': 0, 'info': 0}, 'limits': [], 'took': 900}
    r.update(k)
    return {'id': SID, 'query': 'dijla', 'status': 'done', 'log': [{'t': 0, 'ar': 'قريت الاسم', 'en': 'Read the name', 'kind': 'step'}], 'report': r}


MINE = {'platform': 'tiktok', 'handle': 'dijla', 'how': 'given', 'title': ''}
OTHER = {'platform': 'tiktok', 'handle': 'dijla.x', 'how': 'other', 'title': ''}
SHOWN = "['home','check','help','app','team','legal','vpage'].filter(i=>{const x=document.getElementById(i);return x.offsetParent!==null||x.offsetHeight>0}).join()"


async def main():
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f'http://localhost:{srv.server_port}/'
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME)

        async def page(path='', w=1440, h=900, result=None, leak=False, delay=0, init=None, on=None, apis=None, sent=None):
            # on: a browser with a graphics chip (a drawn one), where things move by a clock the test turns
            c = await (on or b).new_context(viewport={'width': w, 'height': h}, reduced_motion='no-preference' if on else 'reduce')
            pg = await c.new_page()
            pg.errs = []
            pg.on('pageerror', lambda e: pg.errs.append(str(e)))

            async def serve(r):
                u = r.request.url
                if u.startswith(base): return await r.continue_()
                if ':3100/' not in u: return await r.abort()
                h = {'access-control-allow-origin': base[:-1], 'access-control-allow-credentials': 'true', 'access-control-allow-headers': 'content-type', 'access-control-allow-methods': 'GET, POST, PATCH, DELETE'}
                if r.request.method == 'OPTIONS': return await r.fulfill(status=204, headers=h)
                q = u.split(':3100')[1].split('?')[0]
                if apis is not None and r.request.method != 'GET': sent.append(r.request.method + ' ' + q)
                if apis and q in apis: return await r.fulfill(status=200 if apis[q] != 'broken' else 500, json=apis[q] if apis[q] != 'broken' else {'error': 'server'}, headers=h)
                if apis: return await r.fulfill(status=404, json={'error': 'not_found'}, headers=h)
                if u.endswith('/api/checkup'): return await r.fulfill(json={'leak': leak, 'ai': False}, headers=h)
                if u.endswith('/api/namescan'):
                    await asyncio.sleep(delay)
                    return await r.fulfill(json={'id': SID}, headers=h)
                if '/api/namescan/' in u: return await r.fulfill(json=result or scan(pages=[MINE]), headers=h)
                return await r.fulfill(status=401, json={'error': 'signed_out'}, headers=h)
            await pg.route('**/*', serve)
            if init: await pg.add_init_script(init)
            if on: await pg.clock.install()
            await pg.goto(base + path)
            await pg.wait_for_timeout(350)
            return pg

        async def at(pg, want, m):
            v = await pg.evaluate(SHOWN)
            ok(v == want, f'{m}' + ('' if v == want else f': shows {v}, not {want}'))

        async def visible(pg, sel): return await pg.locator(sel).first.is_visible()

        # every address
        pg = await page()
        for a, want, el in [('check', 'check', '#pane-name'), ('check-name', 'check', '#pane-name'), ('check-dom', 'check', '#pane-dom'), ('check-msg', 'check', '#pane-msg'), ('check-dev', 'check', '#pt-dev'),
                            ('check-copy', 'check', '#pt-copy'), ('help', 'help', '#hp-stolen'), ('help-fake', 'help', '#hp-fake'), ('help-track', 'help', '#hp-track'), ('pagetest', 'check', '#pt-dev'),
                            ('tech', 'home', '#show-tech'), ('tools', 'home', '#tools'), ('pricing', 'home', '#pricing'), ('faq', 'home', '#faq'), ('about', 'legal', '#doc-about'), ('privacy', 'legal', '#doc-privacy'),
                            ('terms', 'legal', '#doc-terms'), ('team', 'team', '#tm-gate'), ('console', 'app', '#pane-gate'), ('devices', 'app', '#pane-gate'), ('nothing-here', 'home', '#hero-scan')]:
            await pg.goto('about:blank')
            await pg.goto(base + '#' + a)
            await pg.wait_for_timeout(200)
            v = await pg.evaluate(SHOWN)
            ok(v == want and await visible(pg, el), f'#{a} opens {el}' + ('' if v == want else f' (shows {v})'))
        ok(not pg.errs, 'no page errors ' + str(pg.errs or ''))

        # an old browser without Object.hasOwn
        pg = await page('#check', init='delete Object.hasOwn')
        await at(pg, 'check', 'an older browser still opens #check')
        ok(not pg.errs, 'and throws nothing ' + str(pg.errs or ''))

        # Back and Forward around a scan
        pg = await page()
        await pg.click('.bar-nav [data-nav=check]')
        await pg.wait_for_timeout(200)
        ok(await pg.evaluate("document.activeElement.matches('#check h1')&&scrollY===0"), 'a menu link starts at the top, with the focus on the title')
        await pg.fill('#ns-q', 'dijla')
        await pg.press('#ns-q', 'Enter')
        await pg.wait_for_timeout(500)
        ok('scan=' + SID in pg.url, 'a scan on the checks page gets its address')
        await pg.go_back()
        await pg.wait_for_timeout(250)
        await at(pg, 'home', 'Back after a scan goes home')
        await pg.go_forward()
        await pg.wait_for_timeout(250)
        await at(pg, 'check', 'Forward returns to the report')

        pg = await page(delay=.6)
        await pg.fill('#hero-q', 'dijla')
        await pg.press('#hero-q', 'Enter')
        await pg.click('.bar-nav [data-nav=help]')
        await pg.wait_for_timeout(1000)
        await at(pg, 'help', 'leaving while a scan starts stays on help')
        ok(pg.url.endswith('#help'), 'and the address still says help')
        await pg.go_back()
        await pg.wait_for_timeout(250)
        await at(pg, 'home', 'Back from there goes home')

        # the same check twice from the menu, after picking another tool
        pg = await page('#check')
        await pg.click('[data-tool=msg]')
        await pg.click('.bar-nav [data-nav=help]')
        await pg.wait_for_timeout(150)
        await pg.go_back()
        await pg.wait_for_timeout(200)
        ok(await visible(pg, '#pane-msg'), 'Back returns to the check that was open')

        # the scan's result under the hero
        async def hero(**k):
            pg = await page(**k)
            await pg.fill('#hero-q', 'dijla')
            await pg.press('#hero-q', 'Enter')
            await pg.wait_for_timeout(600)
            t = await pg.inner_text('#hero-live')
            await pg.click('#hero-live [data-hl=report]') if await visible(pg, '#hero-live [data-hl=report]') else None
            await pg.wait_for_timeout(300)
            return pg, t, await pg.inner_text('#ns-result .verdict'), await pg.get_attribute('#ns-result', 'data-level')
        pg, t, r, lv = await hero()
        ok('ما لقينا شي خطير' in t and 'null' not in t and lv == 'clear', 'own page found, nothing wrong: says so')
        await pg.go_back()
        await pg.wait_for_timeout(200)
        spot = "document.querySelector('.hero').getBoundingClientRect().top"
        y = await pg.evaluate(spot)
        ok(await pg.evaluate("(r=>r.top>=0&&r.top<innerHeight*.8)(document.querySelector('#hero-live').getBoundingClientRect())"), 'Back from the report goes to the answer on the banner')
        # pressed in the page: a click from outside would scroll to the bar's own place first
        await pg.evaluate("document.querySelector('.bar [data-lang-toggle]').click()")
        await pg.wait_for_timeout(400)
        ok(abs(await pg.evaluate(spot) - y) < 4, 'switching the language keeps the visitor at the same place')
        ok('Nothing serious' in await pg.inner_text('#hero-live'), 'the result is still there after Back and a language switch')
        ok(await visible(pg, '.bar .logo'), 'the logo is in the bar on the home page too')
        await pg.click('.bar-nav [data-nav=check]')
        await pg.wait_for_timeout(200)
        await pg.click('.bar .logo')
        await pg.wait_for_timeout(200)
        ok('scan=' not in pg.url, 'the logo goes to a clean home address')
        for name, res in (('nothing found', scan()), ('only accounts that are not confirmed', scan(pages=[OTHER])), ('only look-alikes', scan(copycats=[{'name': 'dijlla', 'platforms': [{'platform': 'tiktok', 'found': ['dijlla']}]}])),
                          ('platforms not asked', scan(limits=['platforms_off']))):
            pg, t, r, lv = await hero(result=res)
            ok('ما لقينا شي خطير' not in t + r and '✓' not in r and lv == 'idle', name + ': neither the hero nor the report calls it good news')
        ok('المنصات' in t, 'and the hero says the platforms were not asked')
        pg, t, r, lv = await hero(result={'id': SID, 'query': 'dijla', 'status': 'failed', 'log': [], 'report': None})
        ok('انقطع' in t, 'a scan that was cut off says so in the hero')

        # the leak check is closed while the server has it off
        pg = await page('#check-leak')
        ok(await visible(pg, '#pane-name') and not await visible(pg, '#pt-leak'), 'leak check off: opens the first check instead')
        pg = await page('#check-leak', leak=True)
        ok(await visible(pg, '#pt-leak'), 'leak check on: opens it')

        # titles
        pg = await page('#check')
        await pg.goto(base + '#privacy')
        await pg.wait_for_timeout(150)
        ok('الخصوصية' in await pg.title(), 'the privacy page has its own title: ' + await pg.title())
        await pg.goto(base + '#team')
        await pg.wait_for_timeout(150)
        ok('الفريق' in await pg.title(), 'the team page has its own title: ' + await pg.title())

        # tabs by keyboard, with names
        pg = await page('#check')
        await pg.focus('[data-tool=name]')
        await pg.keyboard.press('ArrowDown')
        ok(await visible(pg, '#pane-dom') and await pg.evaluate('document.activeElement.dataset.tool') == 'dom', 'arrow keys move between the checks')
        ok(await pg.evaluate("[...document.querySelectorAll('[role=tabpanel]')].every(x=>document.getElementById(x.getAttribute('aria-labelledby')))"), 'every tab panel is named by its tab')
        ok(await pg.evaluate("[...document.querySelectorAll('[role=tablist]')].every(l=>[...l.querySelectorAll('a')].length===0)"), 'tab lists hold only tabs')
        ok(await pg.evaluate("[...document.querySelectorAll('#site [aria-label]')].filter(x=>x.offsetParent&&!x.matches('[data-lang-toggle]')&&/^[A-Za-z ]+$/.test(x.getAttribute('aria-label'))&&x.getAttribute('aria-label')!=='Armor').map(x=>x.getAttribute('aria-label')).join()") == '', 'names read aloud are Arabic on the Arabic page')

        # the banner stays simple, and works without a graphics chip
        pg = await page(init="HTMLCanvasElement.prototype.getContext=(g=>function(k,...a){return k==='webgl2'?null:g.call(this,k,...a)})(HTMLCanvasElement.prototype.getContext)")
        ok(await pg.evaluate("document.querySelectorAll('.hero h2,.hero input,.hero button,.hero a:not([hidden]),.hero p').length") == 3, 'the banner holds one line, one box and one button')
        ok(await visible(pg, '#hero-a svg') and await pg.evaluate("getComputedStyle(document.querySelector('#hero-a svg')).visibility") == 'visible' and not pg.errs, 'without WebGL the plain logo stands on the banner')

        # the home page opens with the film; the banner comes later, right before the questions
        pg = await page()
        a = await pg.evaluate("[...document.querySelectorAll('#home>section')].map(x=>x.id||x.className.split(' ').pop())")
        ok(a == ['story', 'trust', 'doors-sec', 'how', 'tools', 'pricing', 'hero', 'faq', 'closing'], 'the film is first and the banner stands above the questions: ' + ' '.join(a))
        ok(await pg.evaluate("(h=>h.length===1&&h[0].closest('#story')!==null)([...document.querySelectorAll('#home h1')])"), 'the film holds the title of the page, for screen readers and search')
        ok(await pg.evaluate("document.querySelector('#stage').getBoundingClientRect().top-document.querySelector('.bar').getBoundingClientRect().bottom") < 2, 'the film starts right under the bar, with no line of words between them')
        for w, h in ((1366, 660), (1440, 900), (390, 664), (390, 780)):
            pg = await page(w=w, h=h)
            d = await pg.evaluate("(k=>(getComputedStyle(k).display==='none'?innerHeight:k.getBoundingClientRect().top)-document.querySelector('#stage').getBoundingClientRect().bottom)(document.querySelector('.dock'))")
            ok(0 <= d < 130, f'{w} by {h}: the whole film is on the first screen ({d:.0f} px to spare)')

        # the banner's story: one object after another, a black moment that the lock ends, and only the lock while the visitor uses the box
        g = await p.chromium.launch(executable_path=CHROME, args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
        pg = await page(on=g)
        for i in range(14): await pg.clock.run_for(500)
        ok(await pg.evaluate("document.querySelector('.hero').dataset.act") in (None, 'lock'), 'the story waits until the visitor gets there')

        async def down(pg):
            await pg.evaluate("document.querySelector('.hero').scrollIntoView({block:'end',behavior:'instant'})")
            for i in range(3):
                await pg.wait_for_timeout(120)
                await pg.clock.run_for(40)
        await down(pg)
        ok(await pg.evaluate("((w,h)=>w.width<innerWidth*.3&&w.left>innerWidth/2&&w.top>h.top+h.height*.75)(document.querySelector('#hero-word').getBoundingClientRect(),document.querySelector('.hero').getBoundingClientRect())"), 'the name is small, at the bottom on the right')
        seen, words, black, dim = [], {}, False, "[...document.querySelectorAll('.hero h2,#hero-word,.hs-row')].filter(x=>x.classList.contains('on-dark')).length"
        for i in range(56):
            await pg.clock.run_for(400)
            a, t, d = await pg.evaluate(f"[document.querySelector('.hero').dataset.act,document.querySelector('.hero-tag.on b')?.textContent||'',{dim}]")
            if not seen or seen[-1] != a: seen.append(a)
            words.setdefault(a, set()).add(t)
            black = black or (a == 'robot' and d == 3)
            if len(seen) == 8: break
        ok(seen == ['lock', 'phone', 'laptop', 'shield', 'server', 'robot', 'lock', 'phone'], 'the banner shows what is guarded, one after another: ' + ' '.join(map(str, seen)))
        ok(words.get('laptop', set()) >= {'نفحص أجهزتك'} and words.get('shield', set()) >= {'نكشف الرسايل المزيفة'} and words.get('lock', set()) >= {'انصدّ الهجوم'}, 'each has its own line of words')
        ok(black, 'the words turn light while the banner is black')
        ok(await pg.evaluate(dim) == 0, 'and dark again when the lime is back')
        await pg.focus('#hero-q')
        for i in range(12): await pg.clock.run_for(500)
        ok(await pg.evaluate("document.querySelector('.hero').dataset.act+document.querySelectorAll('.hero-tag.on').length") == 'lock0', 'while the box is in use the lock stands still, with nothing to read')
        await pg.evaluate('document.activeElement.blur()')
        for i in range(7): await pg.clock.run_for(500)
        ok(await pg.evaluate("document.querySelector('.hero').dataset.act") == 'phone' and not pg.errs, 'then the story goes on ' + str(pg.errs or ''))
        for w, h in ((1366, 660), (1440, 900), (390, 780)):
            pg = await page(w=w, h=h, on=g)
            d = await pg.evaluate("(k=>(getComputedStyle(k).display==='none'?innerHeight:innerHeight-k.offsetHeight)-document.querySelector('.bar').offsetHeight-document.querySelector('.hero').offsetHeight)(document.querySelector('.dock'))")
            ok(d >= -2, f'{w} by {h}: the whole banner fits on one screen ({d:.0f} px to spare)')
        await g.close()

        # the section about who answers was removed; what it promised is still said in the questions, where its old address now leads
        pg = await page('#people')
        await pg.wait_for_timeout(400)
        await at(pg, 'home', 'the old address of the removed section still opens the home page')
        ok(await pg.evaluate("!document.getElementById('people')&&Math.abs(document.getElementById('faq').getBoundingClientRect().top)<innerHeight/2"), 'and lands on the questions')
        ok(await pg.evaluate("(t=>/764 7634/.test(t)&&/كلمة سر صفحتي؟\\s*لا\\. ما نطلبها ولا نخزنها/.test(t)&&/مقرها العراق/.test(t)&&/مجاني/.test(t))(document.getElementById('faq').textContent)"), 'the questions say who we are, how to reach us, that it is free and that no password is asked for')

        # the names under the banner: two lines, both ways, every logo file there; still when less motion is asked for
        c = await b.new_context(viewport={'width': 1280, 'height': 800})
        pg = await c.new_page()
        pg.errs, gone = [], []
        pg.on('pageerror', lambda e: pg.errs.append(str(e)))
        pg.on('response', lambda r: gone.append(r.url) if '/assets/' in r.url and r.status >= 400 else None)
        await pg.route('**/*', lambda r: r.continue_() if r.request.url.startswith(base) else r.abort())
        await pg.goto(base + '#trust')
        await pg.wait_for_timeout(700)
        at_x = "[...document.querySelectorAll('.belt')].map(b=>new DOMMatrix(getComputedStyle(b.querySelector('.nm-track')).transform).e)"
        a = await pg.evaluate(at_x)
        await pg.wait_for_timeout(600)
        z = await pg.evaluate(at_x)
        ok(z[0] < a[0] and z[1] > a[1], 'the two lines of names move opposite ways')
        ok(await pg.evaluate("[...document.querySelectorAll('.nm-track')].every(t=>[...t.children].every(c=>c.getContext('2d').getImageData(0,0,c.width,c.height).data.some(v=>v>200)))"), 'every logo is drawn')
        ok(not gone and not pg.errs, 'every logo loads ' + str(gone or pg.errs or ''))
        ok('FreeZone' in await pg.text_content('#belts-names') and 'Hikvision' in await pg.text_content('#belts-names'), 'the names are there for a screen reader')
        pg = await page('#trust')
        a = await pg.evaluate("[...document.querySelectorAll('.nm-track canvas')].filter(x=>{const r=x.getBoundingClientRect();return r.left<0||r.right>innerWidth}).length")
        ok(a == 0, 'with less motion the names stand still, all in view')

        # the film: plays by itself, stops on a click, says it is a simulation, and shows one still picture with less motion
        c = await b.new_context(viewport={'width': 1280, 'height': 800})
        pg = await c.new_page()
        pg.errs = []
        pg.on('pageerror', lambda e: pg.errs.append(str(e)))
        await pg.route('**/*', lambda r: r.continue_() if r.request.url.startswith(base) else r.abort())
        await pg.goto(base + '#story')
        await pg.wait_for_timeout(900)
        now = "document.querySelector('.fm-world').getAnimations()[0].currentTime"
        a = await pg.evaluate(now)
        await pg.wait_for_timeout(500)
        z = await pg.evaluate(now)
        ok(z - a > 250, 'the film plays by itself')
        ok(len({round(x / 60) for x in await pg.evaluate("document.querySelector('#stage').getAnimations({subtree:true}).map(x=>x.currentTime)")}) == 1, 'everything in it runs on one clock')
        await pg.click('#stage')
        a = await pg.evaluate(now)
        await pg.wait_for_timeout(300)
        ok(await pg.evaluate(now) == a, 'a click stops it')
        await pg.focus('#stage-stop')
        await pg.keyboard.press('Enter')
        await pg.wait_for_timeout(300)
        ok(await pg.evaluate(now) > a, 'the keyboard starts it again')
        ok('محاكاة' in await pg.inner_text('.fm-note') and not await pg.query_selector_all('.steps button') and not pg.errs, 'it says it is a simulation, and has no step buttons ' + str(pg.errs or ''))
        ok(await pg.evaluate("document.querySelector('#story').compareDocumentPosition(document.querySelector('.doors-sec'))&4"), 'the three cards come after the film')
        pg = await page('#story')
        a = await pg.evaluate(now)
        await pg.wait_for_timeout(300)
        ok(await pg.evaluate(now) == a and await visible(pg, '.fm-took'), 'with less motion one picture stands still, showing how both sides end')

        # the leak watch: while it is off the console says so, takes no email, and still lets the owner remove the ones saved before
        async def owner(watch, tab='#console', en=False):
            sent = []
            pg = await page(tab, sent=sent, apis={
                '/api/leakwatch': watch, '/api/checkup': {'leak': False, 'ai': False}, '/api/tripwires': {'tripwires': []},
                '/api/overview': {'business': {'name': 'Dijla', 'phone': '+9647800000000', 'plan': 'free', 'planUntil': None, 'limits': {'sites': 1, 'tripwires': 3, 'watchEmails': 1}}, 'score': 40, 'parts': {'site': None, 'hygiene': 40}, 'next': None,
                                  'checklist': [], 'alerts': [], 'counts': {'sites': 0, 'verified': 0, 'tripwires': 0, 'access': 1, 'stale': 1, 'unread': 0}},
                '/api/sites': {'sites': [], 'deepscan': 'off'},
                '/api/registry': {'entries': [], 'link': None, 'copycats': [{'kind': 'handle', 'platform': 'tiktok', 'value': 'dijla.x', 'real': 'dijla', 'seen': 2, 'lastAt': 1}]},
                '/api/access': {'platforms': {'instagram': {'name': T('انستغرام', 'Instagram'), 'steps': [T('افتح الإعدادات', 'Open the settings')], 'url': 'https://example.com'}},
                                'people': [{'id': 'p1', 'person': 'Ali', 'role': 'editor', 'platform': 'instagram', 'asset': '@dijla', 'status': 'active', 'stale': True, 'confirmedAt': 1}]}})
            await pg.wait_for_timeout(500)
            if en:
                await pg.evaluate("document.querySelector('.bar [data-lang-toggle]').click()")
                await pg.wait_for_timeout(200)
            return pg, sent
        LW = "(p=>({shown:!p.hidden,note:p.querySelector('.lw-note').textContent,form:!document.querySelector('#lw-form').hidden,count:document.querySelector('#lw-count').textContent,rows:document.querySelectorAll('#lw-list .row').length,text:p.innerText}))(document.querySelector('#lw-panel'))"
        pg, sent = await owner(None)
        v = await pg.evaluate(LW)
        ok(await visible(pg, '#ov-score,#pane-console') and not pg.errs, 'the stand-in owner is signed in ' + str(pg.errs[:2]))
        ok(v['shown'] and 'متوقفة مؤقتاً' in v['note'] and not v['form'], 'leak watch off: the console says it is paused and asks for no email')
        ok('أسبوع' not in v['text'], 'leak watch off: no word about a weekly check')
        await pg.evaluate("document.querySelector('.bar [data-lang-toggle]').click()")
        await pg.wait_for_timeout(200)
        v = await pg.evaluate(LW)
        ok('temporarily unavailable' in v['note'] and 'other checks keep working' in v['note'] and 'two-step' in v['note'] and 'week' not in v['text'], 'leak watch off: the same in English, with what to do until it is back')
        pg, sent = await owner({'watching': False, 'limit': 0, 'emails': [{'id': 'lw1', 'email': 'a@b.iq', 'total': 0, 'withPasswords': 0, 'level': 'pending', 'checkedAt': None}]})
        v = await pg.evaluate(LW)
        ok(v['rows'] == 1 and not v['form'] and 'متوقفة مؤقتاً' in v['note'] and 'بانتظار' not in v['text'] and '/' not in v['count'], 'leak watch off with an email saved: it is listed, not shown as waiting for a check')
        await pg.evaluate("document.querySelector('[data-lw-act=remove]').click()")
        await pg.wait_for_timeout(300)
        ok(sent == ['DELETE /api/leakwatch/lw1'], 'leak watch off: a saved email can still be removed ' + str(sent))
        pg, sent = await owner({'watching': True, 'limit': 5, 'emails': []})
        v = await pg.evaluate(LW)
        ok(v['shown'] and v['form'] and v['count'] == '0 / 5' and 'متوقفة' not in v['text'], 'leak watch on: the form is back by itself')
        pg, sent = await owner('broken')
        ok(not (await pg.evaluate(LW))['shown'], 'when the server gives no answer about the leak watch, the console claims nothing')

        # taking a page or a person off is done by the platform or the owner; Armor gives the steps and follows up
        pg, sent = await owner(None)
        ok('خطوات' in await pg.evaluate("document.querySelector('[data-acc=steps]').textContent"), 'the access list offers steps, not a removal')
        await pg.evaluate("document.querySelector('[data-acc=steps]').click()")
        ok('فالإزالة تسويها إنت' in await pg.evaluate("document.querySelector('#ac-list').textContent"), 'and says that the owner does the removal')
        for en in (False, True):
            pg, sent = await owner(None, '#registry', en)
            await pg.evaluate("document.querySelector('[data-cc=takedown]').click()")
            v = await pg.evaluate("document.querySelector('dialog[open]').innerText")
            title = await pg.evaluate("document.querySelector('dialog[open] .pic-h b').textContent")
            v = v.replace('\u2066', '').replace('\u2069', '')
            ok(('Report @dijla.x on TikTok' in v and 'made and carried out by TikTok' in v) if en else ('الإبلاغ عن @dijla.x' in v and 'بيد' in v and 'شيل @' not in v), 'the report kit says who removes the page, in ' + ('English' if en else 'Arabic'))
            ok('\u2066@dijla.x\u2069' in title, 'the account name keeps its @ in front, in ' + ('English' if en else 'Arabic'))
            ok(not re.search('prepares your evidence|يجهّز دليلك|follows? the report|يتابع', v), 'in the console the kit promises only what is in it: no evidence prepared, no follow-up, in ' + ('English' if en else 'Arabic'))
        # the example console teaches the same thing: the owner removes the person, Armor records it
        for en in (False, True):
            pg = await page('#console')
            if en: await pg.evaluate("document.querySelector('.bar [data-lang-toggle]').click()")
            await pg.evaluate("document.querySelector('#gate-demo').click()")
            await pg.wait_for_timeout(300)
            before = await pg.evaluate("document.querySelector('#ac-list').textContent")
            await pg.evaluate("document.querySelectorAll('#ac-list [data-p]')[1].click()")
            after = await pg.evaluate("document.querySelector('#ac-list').textContent+document.querySelector('#al-list').textContent")
            ok(('Mark as removed' in before and 'Marked as removed' in after) if en else ('شلته، سجّلها' in before and 'مسجّل إن وصول وكالة الإعلانات السابقة انشال' in after), 'example console: removing a person is recorded, in ' + ('English' if en else 'Arabic'))
            ok(not re.search('Revoke access|Access revoked|Restore access|اقطع الوصول|الوصول مقطوع|انقطع وصول|رجّع الوصول', before + after), 'example console: no tap cuts a person off, in ' + ('English' if en else 'Arabic'))

        # a phone: the way to a check is always in reach, and the bar covers nothing that has the focus
        pg = await page(w=390, h=664)
        ok(await visible(pg, '.dock [data-dock=check]'), 'a phone has the way to the checks on the first screen')
        for a in ('#help-stolen', '#check-msg', '#help-fake', ''):
            pg = await page(a, w=390, h=780)
            hid = []
            for i in range(45):
                await pg.keyboard.press('Tab')
                x = await pg.evaluate("(()=>{const a=document.activeElement,r=a.getBoundingClientRect(),d=document.querySelector('.dock').getBoundingClientRect();return a.closest('.dock')||!r.height?'':r.top>=d.top-4?(a.id||a.textContent||a.tagName).trim().slice(0,20):''})()")
                if x: hid.append(x)
            ok(not hid, f'{a or "home"}: the bar hides nothing that has the focus {hid[:4] or ""}')
        await b.close()
    srv.shutdown()
    print(f'{n-len(bad)} passed, {len(bad)} failed')
    sys.exit(1 if bad else 0)


asyncio.run(main())
