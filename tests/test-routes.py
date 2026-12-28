"""The site's pages, in a real browser: every address, Back and Forward, the scan's wording, tabs by keyboard, and the phone bar.
Needs Playwright (pip install playwright) and Chrome. The API is a stand-in inside this test; nothing leaves the computer.
Run: python3 tests/test-routes.py [path to Chrome]"""
import asyncio, functools, http.server, os, re, shutil, sys, threading, time
from urllib.parse import parse_qs, urlparse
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
SHOWN = "['home','check','help','deals','app','team','legal','vpage'].filter(i=>{const x=document.getElementById(i);return x.offsetParent!==null||x.offsetHeight>0}).join()"


async def main():
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f'http://localhost:{srv.server_port}/'
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME)

        opened = []   # only the last three pages stay open: sixty of them at once slow the browser until pages stop loading

        async def page(path='', w=1440, h=900, result=None, leak=False, delay=0, init=None, on=None, apis=None, sent=None):
            # on: a browser with a graphics chip (a drawn one), where things move by a clock the test turns
            c = await (on or b).new_context(viewport={'width': w, 'height': h}, reduced_motion='no-preference' if on else 'reduce')
            opened.append(c)
            while len(opened) > 3: await opened.pop(0).close()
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
                if callable(apis):
                    code, j = apis(r.request.method, q, {} if 'picture' in q or not r.request.post_data else r.request.post_data_json)
                    return await r.fulfill(status=code, json=j, headers=h)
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
        for a, want, el in [('check', 'check', '#pane-name'), ('check-name', 'check', '#pane-name'), ('check-dom', 'check', '#pane-dom'), ('check-msg', 'check', '#pane-name'), ('check-dev', 'check', '#pt-dev'),
                            ('check-copy', 'check', '#pt-copy'), ('help', 'help', '#hp-stolen'), ('help-fake', 'help', '#hp-fake'), ('help-track', 'help', '#hp-track'), ('pagetest', 'check', '#pt-dev'),
                            ('tech', 'home', '#show-tech'), ('tools', 'home', '#tools'), ('plans', 'home', '#plans'), ('pricing', 'home', '#plans'), ('faq', 'home', '#faq'), ('about', 'legal', '#doc-about'), ('privacy', 'legal', '#doc-privacy'),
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
        await pg.click('[data-tool=copy]')
        await pg.click('.bar-nav [data-nav=help]')
        await pg.wait_for_timeout(150)
        await pg.go_back()
        await pg.wait_for_timeout(200)
        ok(await visible(pg, '#pt-copy'), 'Back returns to the check that was open')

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

        # a scan from the banner after coming by a link in the menu: Back still finds the answer
        pg = await page('#plans')
        await pg.fill('#hero-q', 'dijla')
        await pg.press('#hero-q', 'Enter')
        await pg.wait_for_timeout(500)
        await pg.click('#hero-live [data-hl=report]')
        await pg.wait_for_timeout(300)
        await pg.go_back()
        await pg.wait_for_timeout(300)
        y = await pg.evaluate("document.querySelector('#hero-live').getBoundingClientRect().top")
        ok(0 <= y < 720, f'Back finds the answer after coming by a menu link too ({y:.0f})')
        # a scan that could not start leaves nothing behind: the logo goes to the top
        pg = await page()
        await pg.route('**/api/namescan', lambda q: q.fulfill(status=429, json={'error': 'rate_limited'}, headers={'access-control-allow-origin': base[:-1], 'access-control-allow-credentials': 'true', 'access-control-allow-headers': 'content-type'}))
        await pg.fill('#hero-q', 'dijla')
        await pg.press('#hero-q', 'Enter')
        await pg.wait_for_timeout(400)
        await pg.click('.bar-nav [data-nav=check]')
        await pg.wait_for_timeout(200)
        await pg.click('.bar .logo')
        await pg.wait_for_timeout(300)
        ok(await pg.evaluate('scrollY') == 0, 'after a scan that failed the logo goes to the top')
        # what has the focus can be seen: the ring is never the colour it stands on
        await pg.keyboard.press('Tab')
        ring = await pg.evaluate('''(()=>{const bg=x=>{for(;x;x=x.parentElement){const c=getComputedStyle(x).backgroundColor;if(!/^rgba\\(.*, 0\\)$|transparent/.test(c))return c}return ''},out=[];for(const b of document.querySelectorAll('#home .btn,.bar .btn,.site-foot .btn')){if(!b.offsetParent)continue;b.focus({preventScroll:true});/* the ring of a photo card stands around the card */const at=b.closest('.path')||b,c=getComputedStyle(at),p=bg(at.parentElement);const lime='rgb(196, 255, 0)',ink='rgb(0, 0, 0)';if(c.outlineStyle==='none'||c.outlineColor===p||(c.outlineColor===lime&&p!==ink))out.push(b.textContent+' '+c.outlineColor+' on '+p)}return out})()''')
        ok(not ring, 'the ring around a button in use stands out from its ground ' + str(ring or ''))
        for w in (824, 860, 921, 985, 1100):
            pg = await page(w=w)
            await pg.evaluate("document.querySelector('.bar [data-lang-toggle]').click()")
            ok(await pg.evaluate("(b=>b.offsetHeight<52&&b.getBoundingClientRect().right<=innerWidth-8&&document.documentElement.scrollWidth<=innerWidth&&document.querySelector('.bar').offsetHeight<76)(document.querySelector('.bar .btn'))"), f'"Get started" stays whole and on one line at {w}')

        # the home page opens with the film; the banner comes later, right before the questions
        pg = await page()
        a = await pg.evaluate("[...document.querySelectorAll('#home>section')].map(x=>x.id||x.className.split(' ').pop())")
        ok(a == ['story', 'trust', 'paths', 'how', 'tools', 'plans', 'hero', 'faq', 'doors', 'closing'], 'the film is first, the three ways in are under the names, and the three cards are under the questions: ' + ' '.join(a))
        ok(await pg.evaluate("(h=>h.length===1&&h[0].closest('#story')!==null)([...document.querySelectorAll('#home h1')])"), 'the film holds the title of the page, for screen readers and search')
        ok(await pg.evaluate("document.querySelector('#stage').getBoundingClientRect().top-document.querySelector('.bar').getBoundingClientRect().bottom") < 2, 'the film starts right under the bar, with no line of words between them')
        # the film stands on pictures: rendered phones, and a real page as it is on their screens
        pg = await page()
        look = '''(()=>{const u=x=>getComputedStyle(x).backgroundImage.split('/').pop().replace(/["')]+$/,''),inside=[...document.querySelectorAll('.fm-ph')].every(p=>{const a=p.querySelector('.fm-dev').getBoundingClientRect(),b=p.querySelector('.fm-scr').getBoundingClientRect();return b.left>a.left&&b.right<a.right&&b.top>a.top&&b.bottom<a.bottom&&b.height>a.height*.75});
          return[[...document.querySelectorAll('.fm-ph.bad .fm-dev,.fm-ph.good .fm-dev')].map(u),[...document.querySelectorAll('.fm-prof,.fm-took')].map(u),inside,document.querySelector('.fm-ph.bad').getBoundingClientRect().left<document.querySelector('.fm-ph.good').getBoundingClientRect().left]})()'''
        a = await pg.evaluate(look)
        await pg.evaluate("document.querySelector('.bar [data-lang-toggle]').click()")
        b2 = await pg.evaluate(look)
        ok(a[0] == ['phone-r.webp', 'phone-l.webp'] and b2[0] == ['phone-l.webp', 'phone-r.webp'] and not a[3] and b2[3], 'the phones are pictures turned to each other, in both languages ' + str(a[0] + b2[0]))
        ok(set(a[1]) == {'page.webp'} and len(a[1]) == 3 and a[2] and b2[2], 'the real page is on their screens, and the screens lie on the phones')
        ok(await pg.evaluate("Promise.all(['page','wall','phone-l','phone-r'].map(n=>new Promise(r=>{const i=new Image;i.onload=()=>r(i.width);i.onerror=()=>r(0);i.src='/assets/film/'+n+'.webp'}))).then(x=>x.every(Boolean))"), 'every picture of the film is there')

        # what Armor says in the film is what its checks say, and the owner is the one who removes the app
        ok(await pg.evaluate("document.querySelector('.f1').textContent.includes('Danger. Do not tap and do not reply.')&&/Android/.test(document.querySelector('.f2').textContent)&&!document.querySelector('.fm-msg.arm .fm-del')"), 'the film says what the checks say')
        # switching the language on another page does not break the film
        pg = await page('#check')
        await pg.evaluate("document.querySelector('.bar [data-lang-toggle]').click()")
        await pg.wait_for_timeout(150)
        await pg.evaluate("location.hash=''")
        await pg.wait_for_timeout(400)
        h = await pg.evaluate("[document.querySelector('.fm-ph.bad .fm-scr').getBoundingClientRect().height/document.querySelector('#stage').offsetHeight,document.querySelector('#stage').classList.contains('slim')]")
        ok(h[0] > .5 and not h[1], f'the film has its size after a language switch on another page ({h[0]:.0%} of its height)')
        # at the seam of the loop both phones are out of the picture
        for w, h in ((1440, 900), (390, 780)):
            pg = await page(w=w, h=h)
            d = await pg.evaluate("(()=>{const A=document.querySelector('#stage').getAnimations({subtree:true}),T=A[0].effect.getTiming().duration,b=document.querySelector('#stage').getBoundingClientRect().bottom;return[0,T-1].map(t=>{A.forEach(a=>{a.pause();a.currentTime=t});return Math.min(...[...document.querySelectorAll('.fm-ph .fm-dev,.fm-tag')].map(x=>x.getBoundingClientRect().top))-b})})()")
            ok(min(d) >= -30, f'{w} by {h}: the film begins and ends with an empty stage ({d[0]:.0f}, {d[1]:.0f} px)')
        # a very old browser gets no broken film
        pg = await page(init="delete Element.prototype.animate")
        ok(not await visible(pg, '#stage') and not await visible(pg, '.fm-note') and not await visible(pg, '#stage-stop'), 'without animations there is no broken film')

        g2 = await p.chromium.launch(executable_path=CHROME, args=['--disable-gpu', '--disable-3d-apis'])
        # the brands are a quiet line under the film, and the bar is slim, but its buttons are still easy to hit with a finger
        for w, h, bar, brand, row in ((1440, 900, 58, 38, 132), (390, 780, 54, 34, 112)):
            pg = await page(w=w, h=h, on=g2)
            await pg.wait_for_timeout(500)
            a = await pg.evaluate("[document.querySelector('.bar').offsetHeight,Math.max(...[...document.querySelectorAll('.nm-track canvas')].map(x=>x.offsetHeight)),document.querySelector('#trust').offsetHeight,document.querySelectorAll('.nm-track canvas').length]")
            ok(a[0] <= bar and a[1] <= brand and a[2] <= row and a[3] > 14, f'{w}: a slim bar and small brands (bar {a[0]}, tallest brand {a[1]}, both lines {a[2]} px)')
        ok(await pg.evaluate("[...document.querySelectorAll('.bar .btn,.bar .langbtn')].every(b=>{const r=b.getBoundingClientRect(),x=r.left+r.width/2,y=r.top+r.height/2;return[y-21,y+21].every(v=>document.elementFromPoint(x,v)===b)})"), 'the buttons in the slim bar take a finger 42 px high')
        await g2.close()

        # everything under the three cards is small and quick to pass, but its text can still be read and its buttons still hit
        for w, h, low, high in ((1440, 900, 3400, 50), (390, 780, 4800, 40)):
            for en in (False, True):
                g3 = await p.chromium.launch(executable_path=CHROME, args=['--disable-gpu', '--disable-3d-apis'])
                pg = await page(w=w, h=h, on=g3)
                if en: await pg.evaluate("document.querySelector('.bar [data-lang-toggle]').click()")
                await pg.wait_for_timeout(400)
                q = await pg.evaluate("""(()=>{const f=e=>parseFloat(getComputedStyle(e).fontSize),t=[],S='#paths~section',all=s=>[...document.querySelectorAll(s)].filter(e=>e.offsetParent);
                  for(const e of all(S+' *,.site-foot *'))if(!e.closest('.sr,svg,.mono,.m-code')&&[...e.childNodes].some(n=>n.nodeType===3&&n.data.trim()))t.push(f(e));
                  return{long:document.documentElement.scrollHeight-scrollY-document.querySelector('#paths').getBoundingClientRect().bottom,tall:Math.max(...all(S+':not(#plans)').map(e=>e.offsetHeight)),h2:Math.max(...all(S+' .h2').map(f)),least:Math.min(...t),box:f(document.querySelector('.hero-scan input')),links:Math.min(...all('.foot-map li a,.plans-note a').map(e=>e.offsetHeight)),
                  hit:all(S+' .btn,.show-tabs button,.foot-map .btn').filter(e=>!e.closest('.hero')).every(b=>{b.scrollIntoView({block:'center',behavior:'instant'});const r=b.getBoundingClientRect(),x=r.left+r.width/2,y=r.top+r.height/2;return[y-21,y+21].every(v=>b.contains(document.elementFromPoint(x,v)))})}})()""")
                ok(q['long'] <= low and q['tall'] <= 640 and q['h2'] <= high, f'{"English" if en else "Arabic"}, {w}: the part under the cards is low {q}')
                ok(q['least'] >= 13 and q['box'] >= 16 and (w > 900 or q['hit'] and q['links'] >= 36), f'{"English" if en else "Arabic"}, {w}: its text is not under 13 px, and a finger finds the buttons')
                await g3.close()

        # the three cards under the names: a free test, the accounts, and a special order for a big project
        for en in (False, True):
            who = 'English' if en else 'Arabic'
            async def fresh(path='', **k):
                pg = await page(path, **k)
                if en: await pg.evaluate("document.querySelector('.bar [data-lang-toggle]').click()")
                return pg
            CARDS = "[...document.querySelectorAll('#paths .path')]"
            for w in (320, 390, 700, 1024, 1440, 1920):
                pg = await fresh(w=w, h=900)
                await pg.evaluate("document.querySelectorAll('#paths img').forEach(i=>{i.loading='eager'})")
                q = await pg.evaluate("(c=>({n:c.length,l:Math.min(...c.map(r=>r.left)),r:Math.max(...c.map(r=>r.right)),row:new Set(c.map(r=>Math.round(r.top))).size,h:Math.max(...c.map(r=>r.height)),w:document.documentElement.scrollWidth-innerWidth,iw:document.documentElement.clientWidth}))(" + CARDS + ".map(x=>x.getBoundingClientRect()))")
                ok(q['n'] == 3 and q['l'] <= 30 and q['iw'] - q['r'] <= 30 and q['w'] <= 0, f'{who}, {w}: three cards from one side of the page to the other {q}')
                ok(q['row'] == (1 if w >= 640 else 3) and q['h'] <= (275 if w == 1920 else 225), f'{who}, {w}: {"in one row" if w >= 640 else "one under the other"}, and low ({q["h"]:.0f} px)')
                q = await pg.evaluate(CARDS + ".map(x=>{const a=x.getBoundingClientRect(),i=x.querySelector('.path-p').getBoundingClientRect(),t=x.querySelector('.path-t').getBoundingClientRect();return[i.width*i.height/(a.width*a.height),t.width*t.height/(a.width*a.height),t.left>=a.left&&t.right<=a.right&&t.top>=a.top&&t.bottom<=a.bottom]})")
                ok(all(i > .96 and t < .45 and inside for i, t, inside in q), f'{who}, {w}: the picture fills its card, and the words stay small in its corner {[[round(i, 2), round(t, 2)] for i, t, _ in q]}')
            try:
                pg = await fresh()
                t = await pg.evaluate(CARDS + ".map(x=>x.innerText)")
                ok(all(a.lower() in b.lower() for a, b in zip(('Test your project for free', 'Secure your accounts', 'Special order for big projects') if en else ('افحص مشروعك مجاناً', 'احمي حساباتك', 'طلب خاص للمشاريع الكبيرة'), t)), who + ': a free test, the accounts, a special order')
                ok(await pg.evaluate(CARDS + ".map(x=>x.querySelector('a').getAttribute('href')).join()") == '#check-name,#console,#deals', who + ': each leads to its own place')
                ok(await pg.evaluate("[...document.querySelectorAll('#paths img')].every(i=>i.naturalWidth>700&&i.alt.length>9&&/[a-z]/i.test(i.alt)===%s)" % ('true' if en else 'false')), who + ': the pictures load, and are described in the language of the page')
                BG = "getComputedStyle(x).backgroundColor.match(/[0-9.]+/g).slice(0,3).map(Number)"
                ok(await pg.evaluate(CARDS + ".every(c=>[c,...c.querySelectorAll('.path-p,.path-p *')].every(x=>{const v=getComputedStyle(x).backgroundColor.match(/[0-9.]+/g).map(Number);return v[3]===0||Math.min(...v.slice(0,3))>225}))"), who + ': no black and no green panel behind the pictures')
                # the ring of the keyboard stands around the card, on the grey paper, so no photo can hide it
                pg = await fresh()
                await pg.focus('#trust [tabindex],.fm-note a,.bar .btn')
                for i in range(40):
                    await pg.keyboard.press('Tab')
                    if await pg.evaluate("!!document.activeElement.closest('.path')"): break
                ok(await pg.evaluate("(c=>c&&(z=>z.outlineStyle==='solid'&&parseFloat(z.outlineWidth)>=3&&parseFloat(z.outlineOffset)>=2)(getComputedStyle(c)))(document.activeElement.closest('.path'))"), who + ': the keyboard shows which card it is on')
                ok(await pg.evaluate("[...document.querySelectorAll('.path a')].every(a=>{const d=document.getElementById(a.getAttribute('aria-describedby'));return d&&d.closest('.path')===a.closest('.path')&&d.innerText.length>5})"), who + ': a screen reader hears what each card is about')
                here = await pg.evaluate("location.href")
                await pg.evaluate("document.querySelector('#path-deal a').addEventListener('click',e=>e.preventDefault())")
                await pg.click('#path-deal a', modifiers=['Control'])
                ok(await pg.evaluate("location.href") == here, who + ': opening a card in a new tab leaves this one alone')
                for w, h in ((390, 780), (1440, 900)):
                    for k, to in ((0, '#check .h1'), (1, '#app'), (2, '#deals .h1')):
                        for part in ('img', 'h2'):
                            pg = await fresh(w=w, h=h)
                            await pg.evaluate("([k,q])=>document.querySelectorAll('.path')[k].querySelector(q).scrollIntoView({block:'center',behavior:'instant'})", [k, part])
                            q = await pg.evaluate("([k,q])=>{const r=document.querySelectorAll('.path')[k].querySelector(q).getBoundingClientRect();return[r.left+r.width/2,r.top+r.height/2]}", [k, part])
                            await pg.mouse.click(*q)
                            await pg.wait_for_timeout(250)
                            ok(await visible(pg, to), f'{who}, {w}: the {"picture" if part == "img" else "title"} of card {k + 1} leads there too')
                pg = await page('#check-dev')
                await pg.evaluate("location.hash=''")
                await pg.wait_for_timeout(200)
                await pg.click('#paths a')
                await pg.wait_for_timeout(300)
                ok(await visible(pg, '#ns-q'), who + ': the free test opens on the business name, whatever was open before')
                for link in ('#paths a[href="#deals"]', '#paths a[href="#console"]', '.doors li:nth-child(3) a'):
                    pg = await page(w=390, h=844)
                    await pg.click(link)
                    await pg.wait_for_timeout(400)
                    if 'doors' in link: await pg.evaluate("location.hash='#help'"); await pg.wait_for_timeout(200); await pg.go_back()
                    await pg.go_back()
                    await pg.wait_for_timeout(700)
                    ok(await pg.evaluate("q=>(r=>r.top>=0&&r.bottom<=innerHeight)(document.querySelector(q).getBoundingClientRect())", link), who + ': Back shows the button that was pressed ' + link)
                pg = await fresh(w=390, h=780)
                asked = []
                pg.on('request', lambda q, asked=asked: asked.append(q.url))
                await pg.click('#paths a[href="#deals"]')
                await pg.wait_for_timeout(300)
                ok(await visible(pg, '#deals .h1') and not await visible(pg, '#home') and await pg.evaluate("document.activeElement===document.querySelector('#deals .h1')") and ('Armor' in await pg.title()), who + ': the special order has its page, and that is read out')
                href = "decodeURIComponent(document.querySelector('#dl-go').href)"
                mail = "decodeURIComponent(document.querySelector('#dl-mail').href)"
                ok((await pg.evaluate(href)).startswith('https://wa.me/9647817647634?text=') and (await pg.evaluate(mail)).startswith('mailto:armor@radiant-iraq.com?subject='), who + ': it goes to the WhatsApp or the email of Armor')
                ok('armor@radiant-iraq.com' in await pg.inner_text('#deals') and await visible(pg, '#dl-go') and await visible(pg, '#dl-mail'), who + ': the address can be read and copied, and both buttons are there')
                await pg.click('#dl-what [data-v=sites]')
                await pg.click('#dl-what [data-v=pentest]')
                await pg.click('#dl-size [data-v=m]')
                await pg.fill('#dl-name', 'شركة & دجلة #1')
                await pg.fill('#dl-note', 'a\nb')
                m, e = await pg.evaluate(href), await pg.evaluate(mail)
                want = ('شركة & دجلة #1',) + (('Sites and apps, An ethical hacking test', '10 to 50') if en else ('المواقع والتطبيقات، اختبار اختراق أخلاقي', '10 إلى 50'))
                ok(all(x in m and x in e for x in want) and 'a\nb' in m and 'a\r\nb' in e, who + ': both messages carry what was chosen ' + m[38:])
                ok(await pg.evaluate("document.querySelector('#dl-msg').innerText") == m.split('?text=')[1], who + ': and it is shown before it is sent')
                await pg.click('#dl-what [data-v=pentest]')
                ok(not re.search('ethical|اختراق', await pg.evaluate(href) + await pg.evaluate(mail)), who + ': a choice can be taken back')
                await pg.evaluate("document.querySelector('.bar [data-lang-toggle]').click()")
                m2 = await pg.evaluate(href)
                ok('شركة & دجلة #1' in m2 and ('المواقع' if en else 'Sites and apps') in m2, who + ': a change of language keeps the choices')
                await pg.evaluate("document.querySelector('.bar [data-lang-toggle]').click()")
                ok(not [u for u in asked if ':3100' in u] and await pg.evaluate("document.documentElement.scrollWidth<=innerWidth") and not pg.errs, who + ': nothing is sent to the server, and the page fits a phone ' + str(pg.errs or ''))
                ok(not en or not re.search('[\u0600-\u06ff]', (await pg.evaluate("document.querySelector('#deals').innerText")).replace('شركة', '').replace('دجلة', '')), who + ': no Arabic left on the English page')
                # a mail link over about 2000 characters is dropped by Windows without a word: every order must stay under it
                for one in ('sites', 'pages', 'devices', 'pentest'):
                    if await pg.get_attribute(f'#dl-what [data-v={one}]', 'aria-pressed') != 'true': await pg.click(f'#dl-what [data-v={one}]')
                await pg.fill('#dl-name', 'ش' * 80)
                await pg.fill('#dl-note', 'نريد نحمي ' * 30)
                m, e, l = await pg.evaluate(href), await pg.evaluate(mail), await pg.evaluate("document.querySelector('#dl-mail').href.length")
                ok(l <= 2000 and 'ش' * 80 in e and '…' in e and await visible(pg, '#dl-cut') and ('نريد نحمي ' * 30).strip() in m, who + f': the longest order still opens in a mail program ({l} characters), and the page says that the note was shortened')
                await pg.fill('#dl-name', 'شركة')
                await pg.fill('#dl-note', 'ملاحظة قصيرة')
                ok('ملاحظة قصيرة' in await pg.evaluate(mail) and not await visible(pg, '#dl-cut'), who + ': a short note goes whole')
                await pg.evaluate("Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async t=>{window.__copied=t}}})")
                await pg.click('#dl-copy')
                ok(await pg.evaluate("window.__copied===document.querySelector('#dl-msg').textContent"), who + ': the whole message can be copied')
                # the browser may put the text back in the boxes by itself, after a visit to another page
                await pg.evaluate("document.querySelector('#dl-name').value='رجعت';dispatchEvent(new PageTransitionEvent('pageshow'))")
                ok('رجعت' in await pg.evaluate(href) and 'رجعت' in await pg.evaluate(mail), who + ': text that the browser restores is in the message too')
                await pg.fill('#dl-note', '\n'.join('x' * 150))
                ok(await pg.evaluate("document.querySelector('#dl-msg').offsetHeight") < 420, who + ': many short lines do not push the send buttons away')
                pg = await page('#deals')
                ok(await visible(pg, '#deals .h1') and not await visible(pg, '#home'), who + ': #deals works as an address')
            except Exception as x: ok(False, who + ': the cards and the special order can be used to their end (' + str(x).split('\n')[0][:140] + ')')

        # the scan on the banner: a lost answer is not a lost scan, and the last one typed is the one shown
        HD = {'access-control-allow-origin': base[:-1], 'access-control-allow-credentials': 'true', 'access-control-allow-headers': 'content-type'}
        def view(state, r, q): return {**r, 'query': q, 'status': state, 'report': r['report'] if state == 'done' else None}
        two = scan(pages=[MINE], counts={'danger': 0, 'warn': 4, 'info': 0}, problems=[{'level': 'warn', 'area': 'site', 'about': 'x', 'title': T(f'م{k}', f'P{k}'), 'fix': None} for k in range(4)])
        try:
            pg = await page()
            say = {'v': None}
            async def polled(r):
                if say['v'] is None: return await r.abort()
                await r.fulfill(json=say['v'], headers=HD)
            await pg.route('**/api/namescan/ns_*', polled)
            await pg.fill('#hero-q', 'dijla')
            await pg.press('#hero-q', 'Enter')
            await pg.wait_for_timeout(1800)
            say['v'] = view('done', two, 'dijla')
            await pg.wait_for_timeout(3500)
            ok('4' in await pg.inner_text('#hero-live'), 'a dropped connection for a moment does not end the scan')
            pg = await page()
            first = asyncio.Event()
            async def started(r):
                if r.request.method != 'POST': return await r.fallback()
                q = r.request.post_data
                if 'first' in q: await first.wait()
                await r.fulfill(json={'id': 'ns_' + ('1' if 'first' in q else '2') * 24}, headers=HD)
            async def which(r):
                one = '1' * 24 in r.request.url
                await r.fulfill(json=view('done', scan(pages=[MINE]) if one else two, 'first' if one else 'second'), headers=HD)
            await pg.route('**/api/namescan', started)
            await pg.route('**/api/namescan/ns_*', which)
            for v in ('first', 'second'):
                await pg.evaluate("v=>{const i=document.querySelector('#hero-q');i.value=v;i.form.requestSubmit()}", v)
                await pg.wait_for_timeout(300)
            await pg.wait_for_timeout(1500)
            first.set()
            await pg.wait_for_timeout(1500)
            ok('4' in await pg.inner_text('#hero-live') and '222222' in pg.url, 'an older scan that answers late does not replace the newer one')
        except Exception as x: ok(False, 'the scan on the banner can be checked (' + str(x).split('\n')[0][:140] + ')')

        # one way in, and the plans
        pg = await page()
        ok(await pg.get_attribute('.doors li:last-child a', 'href') == '#plans', 'a guard every day leads to the plans: a free account is not scanned every day')
        ok(await pg.evaluate("(a=>a.length===1&&a[0].getAttribute('href')==='#console'&&a[0].textContent==='ابدأ هسه'&&a[0].dataset.en==='Get started')([...document.querySelectorAll('.bar .btn')])"), 'the button in the bar says "get started" and opens an account')
        ok(not await pg.evaluate("!!document.querySelector('.calc,#pricing')||/شكد يكلّفك/.test(document.body.textContent)"), 'the section about what it costs is gone')
        P = await pg.evaluate("[...document.querySelectorAll('#plans .plan')].map(x=>({n:x.querySelector('h3').textContent,p:x.querySelector('.amt').textContent.trim(),t:x.textContent,a:[...x.querySelectorAll('a')].map(a=>[a.textContent,decodeURIComponent(a.href)])}))")
        ok([x['n'] for x in P] == ['المجاني', 'البداية', 'النمو'] and all(len(x['a']) == 1 for x in P), 'three plans, one button each')
        ok(len(P) == 3 and P[0]['a'][0][1].endswith('#console') and all('wa.me/9647817647634' in x['a'][0][1] and x['n'] in x['a'][0][1] and x['a'][0][0] == 'اشترك' for x in P[1:]), 'the paid ones subscribe on WhatsApp, with the name of the plan in the message')
        ok(len(P) == 3 and all('قريب' in x['p'] and not any(c.isdigit() for c in x['p']) for x in P[1:]) and 'مجانية' in await pg.inner_text('#plans .plans-note'), 'no price is shown before there is one, and it says that all of them are free for now')
        await pg.evaluate("document.querySelector('.bar [data-lang-toggle]').click()")
        ok(await pg.evaluate("[...document.querySelectorAll('#plans .plan a')].slice(1).every(a=>/subscribe to the Armor (Starter|Growth) plan/.test(decodeURIComponent(a.href)))&&!/[\\u0600-\\u06ff]/.test(document.querySelector('#plans').innerText)"), 'the plans are whole in English too')

        # the banner's story: one object after another, a black moment that the lock ends, and only the lock while the visitor uses the box
        g = await p.chromium.launch(executable_path=CHROME, args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
        for w, h in ((1366, 660), (1440, 900), (390, 664), (390, 780)):
            pg = await page(w=w, h=h, on=g)
            await pg.clock.run_for(300)
            d, f = await pg.evaluate("(k=>[(getComputedStyle(k).display==='none'?innerHeight:k.getBoundingClientRect().top)-document.querySelector('#trust').getBoundingClientRect().bottom,document.querySelector('#stage').offsetHeight/innerHeight])(document.querySelector('.dock'))")
            ok(d >= 0 and f < .42, f'{w} by {h}: the film is short and the logos are on the first screen under it ({d:.0f} px to spare, film {f:.0%})')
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
        for i in range(75):
            await pg.clock.run_for(400)
            a, t, d = await pg.evaluate(f"[document.querySelector('.hero').dataset.act,document.querySelector('.hero-tag.on b')?.textContent||'',{dim}]")
            if not seen or seen[-1] != a: seen.append(a)
            words.setdefault(a, set()).add(t)
            black = black or (a == 'robot' and d == 3)
            if len(seen) == 8: break
        ok(seen == ['lock', 'phone', 'laptop', 'shield', 'server', 'robot', 'lock', 'phone'], 'the banner shows what is guarded, one after another: ' + ' '.join(map(str, seen)))
        ok(words.get('laptop', set()) >= {'نفحص أجهزتك'} and words.get('shield', set()) >= {'نكشف الصفحات المزيفة'} and words.get('lock', set()) >= {'انصدّ الهجوم'}, 'each has its own line of words')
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
        # the graphics chip can go away: the words stay readable, and the banner comes back with it
        pg = await page(on=g)
        await down(pg)
        await pg.evaluate("window.LC=document.querySelector('#wall').getContext('webgl2').getExtension('WEBGL_lose_context');LC.loseContext()")
        lime = 0
        for i in range(60):
            await pg.clock.run_for(400)
            lime += await pg.evaluate("document.querySelectorAll('.on-dark,.hero-tag.on').length")
        ok(lime == 0, 'without the graphics chip the words never turn lime on lime')
        await pg.evaluate('LC.restoreContext()')
        await pg.wait_for_timeout(200)
        for i in range(20): await pg.clock.run_for(400)
        ok(await pg.evaluate("document.querySelector('.hero').classList.contains('live')") and not pg.errs, 'and the banner comes back with it ' + str(pg.errs or ''))
        # the film waits for its pictures
        pg = await page(on=g)
        gate = asyncio.Event()

        async def slow(q):
            await gate.wait()
            await q.fallback()
        await pg.route('**/assets/film/*', slow)
        await pg.reload(wait_until='domcontentloaded')
        state = "(document.querySelector('.fm-world')?.getAnimations()[0]||{}).playState"
        for i in range(8):
            await pg.clock.run_for(100)
            await pg.wait_for_timeout(100)
        a = await pg.evaluate(state)
        gate.set()
        for i in range(8):
            await pg.wait_for_timeout(100)
            await pg.clock.run_for(50)
        ok(a == 'paused' and await pg.evaluate(state) == 'running', f'the film waits for its pictures, then plays ({a})')
        # a change of language in the middle of the film keeps what has happened in it, and the button keeps telling the truth
        pg = await page(on=g)
        for i in range(40):
            await pg.clock.run_for(100)
            await pg.wait_for_timeout(100)
            if await pg.inner_text('.q-name') == 'fr33_iph0ne': break
        await pg.evaluate("document.querySelector('#stage-stop').click();document.querySelector('.bar [data-lang-toggle]').click()")
        await pg.clock.run_for(200)
        ok(await pg.evaluate("document.querySelector('.q-name').textContent") == 'fr33_iph0ne', 'the taken page keeps its new name when the language changes')
        ok(await pg.evaluate("document.querySelector('#stage-stop').textContent") == 'Play the film', 'and a stopped film says that it can be played')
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
        ok(await pg.evaluate("document.querySelector('#faq').compareDocumentPosition(document.querySelector('.doors-sec'))&4"), 'and after the questions')
        pg = await page('#story')
        a = await pg.evaluate(now)
        await pg.wait_for_timeout(300)
        ok(await pg.evaluate(now) == a and await visible(pg, '.fm-took'), 'with less motion one picture stands still, showing how both sides end')
        ok(a > 3000 and await pg.inner_text('.q-name') == 'fr33_iph0ne' and not await visible(pg, '#stage-stop'), f'and it is the end of the first attack, not an empty start ({a:.0f} ms)')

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

        # an email address in the domain check: a personal one is not the domain of a business, and the leak check is one tap away
        LEAKED = {'level': 'danger', 'total': 1, 'withPasswords': 1, 'breaches': [{'name': 'ShopDump', 'year': 2023, 'data': ['passwords', 'emails'], 'password': 'plain'}], 'source': 'XposedOrNot'}
        for on in (True, False):
            for w in (390, 1440):
                who, sent, asked = f'email in the domain check, {w}, leak check {"on" if on else "off"}', [], []
                pg = await page('#check-dom', w=w, h=800, apis={'/api/checkup': {'leak': on, 'ai': False}, '/api/checkup/leak': LEAKED}, sent=sent)
                pg.on('request', lambda q, asked=asked: asked.append(q.url))
                await pg.fill('#dom', 'Someone.Here@Gmail.com')
                await pg.press('#dom', 'Enter')
                await pg.wait_for_timeout(300)
                said = await pg.inner_text('#dom-result')
                ok('مو دومين' in said and 'DMARC' not in said and not await visible(pg, '#dom-fix') and not await visible(pg, '#dom-cta'), who + ': a Gmail address is not judged as if gmail.com were the business')
                ok(not [u for u in asked if 'dns' in u or 'omeone' in u.lower()] and not sent, who + ': and nothing is asked anywhere, nor is the address sent')
                ok(await visible(pg, '#dom-leak') == on and ('متوقف' in said) == (not on) and await visible(pg, '#dom-mail a[href="#check-dev"]') == (not on), who + ': it offers the leak check when there is one, and says so when there is not')
                ok(await pg.evaluate("document.documentElement.scrollWidth<=innerWidth"), who + ': it fits')
                if on:
                    await pg.click('#dom-leak')
                    await pg.wait_for_timeout(400)
                    v = await pg.inner_text('#lk-result')
                    ok(await visible(pg, '#pt-leak') and await pg.input_value('#lk-email') == 'Someone.Here@Gmail.com' and sent == ['POST /api/checkup/leak'] and 'ShopDump' in v, who + ': one tap checks that same address for leaks')
                    ok('posedOrNot' not in await pg.inner_text('body') and 'omeone' not in pg.url, who + ': the database is not named, and the address is in no address bar')
                ok(not pg.errs, who + ': no script errors ' + ' '.join(pg.errs))
            for typed, judged in (('gmail.com', False), ('me@hotmail.com', False), ('me@yahoo.co.uk', False), ('info@yourshop.iq', True), ('yourshop.iq', True), ('live.iq', True), ('mail.iq', True)):
                asked = []
                pg = await page('#check-dom', w=390, h=800, apis={'/api/checkup': {'leak': on, 'ai': False}}, sent=[])
                pg.on('request', lambda q, asked=asked: asked.append(q.url))
                await pg.fill('#dom', typed)
                await pg.press('#dom', 'Enter')
                await pg.wait_for_timeout(300)
                ok(bool([u for u in asked if 'dns' in u]) == judged and await visible(pg, '#dom-leak') == (on and '@' in typed), f'{typed}, leak check {"on" if on else "off"}: {"a domain of a business is checked" if judged else "a mail provider is not"}, and an address can go on to the leak check')
        pg = await page('#check-dom', w=390, h=800, leak=True)
        await pg.click('.bar [data-lang-toggle]')
        await pg.fill('#dom', 'me@gmail.com')
        await pg.press('#dom', 'Enter')
        await pg.wait_for_timeout(300)
        ok('not your business domain' in await pg.inner_text('#dom-result') and not re.search('[\u0600-\u06ff]', await pg.inner_text('#dom-result')), 'the same in English')
        ok('Is my email leaked?' in await pg.inner_text('.picker') and 'Fake email in my name' in await pg.inner_text('.picker'), 'the two email checks are told apart by their names')

        # the domain check on what public DNS really answered for these domains on 29 December 2026
        REAL = {
            'freezone-iq.com': {'TXT': ['v=spf1 include:_spf.mail.hostinger.com ~all'], 'MX': ['10 mx2.hostinger.com.', '5 mx1.hostinger.com.'], 'D': ['v=DMARC1; p=none']},
            'radiant-iraq.com': {'TXT': [], 'MX': [], 'D': ['v=DMARC1; p=quarantine']},
            'qi.iq': {'TXT': ['MS=ms60981222', 'v=spf1 include:%{ir}.%{v}.%{d}.spf.has.pphosted.com include:transmail.net ~all'], 'MX': ['10 mxb-00a95701.gslb.pphosted.com.'], 'D': ['CNAME', 'v=DMARC1; p=reject; sp=reject; fo=1; rua=mailto:dmarc_rua@emaildefense.proofpoint.com;']},
            'asiacell.com': {'TXT': ['v=spf1 include:spf-00938f01.pphosted.com ip4:91.213.191.18 ~all'], 'MX': ['10 mx.example.'], 'D': ['v=DMARC1;p=none;sp=none;pct=100;rua=mailto:DMARC@asiacell.com;ri=86400;aspf=r;']},
            'vono.pro': {'TXT': [], 'MX': [], 'D': None},
            'handed.example': {'TXT': ['v=spf1 redirect=_spf.handed.example'], 'MX': ['5 mail.handed.example.'], 'D': ['v=DMARC1; p=none']},
            '_spf.handed.example': {'TXT': ['v=spf1 ip4:10.0.0.1 ?all']},
            'twice.example': {'TXT': ['v=spf1 mx ~all', 'v=spf1 a ~all'], 'MX': ['5 mail.twice.example.'], 'D': None},
            'mailed.example': {'TXT': [], 'MX': ['5 mx1.hostinger.com.'], 'D': ['v=DMARC1; p=reject']},
            'wide.example': {'TXT': ['v=spf1 a +all'], 'MX': ['1 smtp.google.com.'], 'D': ['v=DMARC1; p=reject']},
            'own.example': {'TXT': [], 'MX': ['5 mail.own.example.'], 'D': None},
            'lost.example': {'TXT': ['v=spf1 mx redirect=_spf.gone.example'], 'MX': ['5 mx1.hostinger.com.'], 'D': None},
            'farwide.example': {'TXT': ['v=spf1 redirect=_all.farwide.example'], 'MX': ['5 mail.farwide.example.'], 'D': None},
            '_all.farwide.example': {'TXT': ['v=spf1 +all']},
            'loop.example': {'TXT': ['v=spf1 redirect=loop.example'], 'MX': ['5 mx1.hostinger.com.'], 'D': None},
            'oldlist.example': {'TXT': ['v=spf1 a ip4:10.1.2.3 +all'], 'MX': ['5 mail.oldlist.example.'], 'D': None},
            'nobody.example': {'TXT': ['v=spf1 ?all'], 'MX': ['5 mail.nobody.example.'], 'D': None},
            'quiet.example': {'TXT': ['v=spf1 a ?all'], 'MX': ['5 mx1.hostinger.com.'], 'D': ['v=DMARC1; p=reject']},
            'under.example': {'TXT': ['v=spf1 mx ~all'], 'MX': ['5 mail.under.example.'], 'D': ['v=DMARC1; p=reject; sp=none; rua=mailto:d@under.example']},
        }

        def dns(name, kind):
            who = name[7:] if name.startswith('_dmarc.') else name
            if who == 'failing.example': return {'Status': 2, 'Comment': 'DNSSEC validation failure.'}
            if who not in REAL: return {'Status': 3}
            v = REAL[who].get('D' if name != who else kind)
            if v is None: return {'Status': 3}
            return {'Status': 0, 'Answer': [{'name': name, 'type': 5 if x == 'CNAME' else 16 if kind == 'TXT' else 15, 'data': x} for x in v]} if v else {'Status': 0}

        async def with_dns(pg, google='ok', cloudflare='ok'):
            pg.asked = []

            async def answer(r):
                u = r.request.url
                how = google if 'dns.google' in u else cloudflare
                pg.asked.append(u)
                if how == 'down': return await r.abort()
                if how == 'slow': await asyncio.sleep(5)
                if how == 'html': return await r.fulfill(body='<html>blocked</html>', headers={'access-control-allow-origin': '*'})
                q = parse_qs(urlparse(u).query)
                try: await r.fulfill(json=dns(q['name'][0], q['type'][0]), headers={'access-control-allow-origin': '*'})
                except Exception: pass
            await pg.route(re.compile(r'https://(dns\.google|cloudflare-dns\.com|one\.one\.one\.one)/'), answer)

        async def check(pg, d, wait=350):
            await pg.fill('#dom', d)
            await pg.press('#dom', 'Enter')
            await pg.wait_for_timeout(wait)
            return await pg.get_attribute('#dom-result', 'data-level'), await pg.inner_text('#dom-result')
        for w, en in ((390, False), (1440, False), (320, True)):
            who = f'domain check, {w}, {"English" if en else "Arabic"}'
            pg = await page('#check-dom', w=w, h=800)
            await with_dns(pg)
            if en: await pg.evaluate("document.querySelector('.bar [data-lang-toggle]').click()")
            for d, lvl in (('freezone-iq.com', 'warn'), ('radiant-iraq.com', 'clear'), ('qi.iq', 'clear'), ('asiacell.com', 'warn'), ('vono.pro', 'danger'), ('handed.example', 'danger'), ('twice.example', 'danger'), ('mailed.example', 'clear')):
                got, said = await check(pg, 'https://www.' + d.upper() + '/about' if d == 'qi.iq' else 'info@' + d if d == 'asiacell.com' else d)
                ok(got == lvl and d in said, f'{who}: {d} is {lvl}, and the answer names it (got {got})')
                ok(await pg.evaluate("document.documentElement.scrollWidth<=innerWidth"), f'{who}: {d} fits')
                ok(not re.search('SPF|DMARC|TXT', (await pg.evaluate("[...document.querySelectorAll('#dom-result h3,#dom-result p')].filter(e=>e.offsetParent).map(e=>e.innerText).join(' ')"))), f'{who}: {d}: the answer is in plain words, the records are folded away')
                if en: ok(not re.search('[\u0600-\u06ff]', said), f'{who}: {d}: no Arabic left')
                mailless = 'does not receive email' in said or 'ما يستقبل إيميل' in said
                ok(mailless == (d in ('radiant-iraq.com', 'vono.pro')), f'{who}: {d}: a domain with no mailbox is told so, and only that')
                ok(await visible(pg, '#dom-fix-b') == (d not in ('radiant-iraq.com', 'qi.iq')), f'{who}: {d}: a fix is offered where there is something to fix')
            ok(not pg.errs, who + ': no script errors ' + ' '.join(pg.errs))
        pg = await page('#check-dom', w=390, h=800)
        await with_dns(pg)
        await check(pg, 'freezone-iq.com')
        ok(not await visible(pg, '#dom-fix'), 'domain check: the record to copy waits in a fold')
        href = await pg.evaluate("decodeURIComponent(document.querySelector('#dom-send').href)")
        ok(href.startswith('https://wa.me/?text=') and 'freezone-iq.com' in href and 'p=quarantine' in href and '_dmarc' in href and 'DKIM' in href and '#check-dom' in href, 'domain check: the fix can be sent whole to whoever runs the domain')
        await pg.click('#dom-fix-b summary')
        ok('p=quarantine' in await pg.inner_text('#dom-fix') and 'SPF' not in await pg.inner_text('#dom-fix [data-fix]'), 'domain check: and it opens, with only the record that is missing')
        await check(pg, 'twice.example')
        ok('SPF' in await pg.evaluate("document.querySelector('#dom-tech').textContent") and await pg.evaluate("document.querySelector('#dom-fix').textContent.includes('سجل واحد')"), 'domain check: two SPF records: keep one')
        # a suggested record must not leave the owner's own mail company out
        async def fix(d, pick=None):
            await check(pg, d)
            if pick: await pg.click('#fix-ask [data-host=' + pick + ']')
            return await pg.evaluate("[document.querySelector('#dom-result').dataset.level,[...document.querySelectorAll('#dom-fix .fix-rec')].map(r=>r.querySelectorAll('code')[2].textContent).join(' | '),decodeURIComponent(document.querySelector('#dom-send').href),document.querySelector('#dom-fix-b').hidden?'':document.querySelector('#fix-ask').innerText]")
        v = await fix('wide.example')
        ok(v[:2] == ['danger', 'v=spf1 a include:_spf.google.com ~all'] and 'DKIM' in v[2], f'domain check: a list open to all is closed around the mail company in use {v[:2]}')
        v = await fix('lost.example')
        ok(v[:2] == ['danger', 'v=spf1 mx include:_spf.mail.hostinger.com ~all | v=DMARC1; p=quarantine'], f'domain check: a list that points to nothing is replaced, not doubled {v[:2]}')
        v = await fix('loop.example')
        ok(v[:2] == ['danger', 'v=spf1 include:_spf.mail.hostinger.com ~all | v=DMARC1; p=quarantine'], f'domain check: a list that points to itself is a broken one {v[:2]}')
        ok(await pg.is_hidden('#dom-again'), 'domain check: and that is an answer, not a failure')
        await check(pg, 'own.example')
        ok(await pg.is_hidden('#dom-send'), 'domain check: with an unknown mail company it asks before it writes anything')
        v = await fix('own.example', 'other')
        ok(v[1] == 'v=DMARC1; p=quarantine' and 'SPF' in v[2] and v[2].index('SPF') < v[2].index('DMARC1') and await pg.is_visible('#dom-send'), 'domain check: another company: the message says to ask it for its SPF record first')
        v = await fix('oldlist.example', 'other')
        ok(v[1] == 'v=DMARC1; p=quarantine' and 'بمكان سجل SPF' in v[2] and 'a ip4:10.1.2.3' in v[2] and 'أضفه للدومين' not in v[2], 'domain check: another company, with a list already there: replace it and keep who is on it, never a second one')
        await check(pg, 'nobody.example')
        ok(await pg.is_hidden('#dom-send') and await pg.is_visible('#fix-ask [data-host=google]'), 'domain check: a list with nobody on it: it asks where the mail is before it closes it')
        v = await fix('farwide.example')
        ok(v[0] == 'danger' and 'جهة ثانية' in v[2] and 'DMARC1' in v[2], 'domain check: when the open list is held by somebody else, the message says so too')
        v = await fix('quiet.example')
        ok(v[0] == 'clear' and await pg.is_hidden('#dom-fix-b'), 'domain check: nothing is suggested that would not help')
        v = await fix('mail.under.example')
        ok(v[:2] == ['warn', 'v=DMARC1; p=reject; sp=quarantine; rua=mailto:d@under.example'] and 'under.example' in await pg.inner_text('#dom-why') and 'الدومين الرئيسي' in await pg.inner_text('#dom-why-b'), f'domain check: a domain that leaves the names under it open {v[:2]}')
        v = await fix('asiacell.com')
        ok('sp=none' not in v[1] and 'rua=mailto:DMARC@asiacell.com' in v[1] and v[1].startswith('v=DMARC1; p=quarantine'), f'domain check: the rest of their record is kept {v[1]}')
        ok(re.search(r'\n_dmarc\n', v[2]) and not re.search('[\u2066-\u2069\u200e\u200f]', v[2]), 'domain check: names and values stand on their own lines in the message, with nothing hidden in them')
        v = await fix('vono.pro', 'none')
        ok(v[1] == 'v=spf1 -all | v=DMARC1; p=reject' and 'متأكد' in v[2] and 'متأكد' in v[3], 'domain check: a domain that sends nothing: refuse all, with the warning in both places')
        # when DNS cannot be asked, it says that and nothing else
        for g, c, d, lvl, t in (('down', 'ok', 'freezone-iq.com', 'warn', 500), ('html', 'ok', 'freezone-iq.com', 'warn', 500), ('slow', 'ok', 'radiant-iraq.com', 'clear', 2600), ('down', 'down', 'freezone-iq.com', 'idle', 900), ('ok', 'ok', 'failing.example', 'idle', 900), ('ok', 'ok', 'no-such.example', 'idle', 500)):
            pg = await page('#check-dom', w=390, h=800)
            await with_dns(pg, g, c)
            got, said = await check(pg, d, t)
            ok(got == lvl and (lvl != 'idle' or 'أي أحد' not in said), f'domain check: first service {g}, second {c}, {d}: {lvl} (got {got}: {said[:60]!r})')
            if lvl == 'idle':
                ok(await visible(pg, '#dom-again') == (d != 'no-such.example') and not await visible(pg, '#dom-fix-b'), f'domain check: {g}, {c}, {d}: it can be tried again, and no records are suggested')
                if g == 'down':
                    await pg.unroute_all(behavior='ignoreErrors')
                    await with_dns(pg)
                    await pg.click('#dom-again')
                    await pg.wait_for_timeout(500)
                    ok(await pg.get_attribute('#dom-result', 'data-level') == 'warn' and await pg.evaluate("document.activeElement.id") == 'dom-result', 'domain check: and trying again works, and the keyboard stays with the answer')
        # a second question while the first is still open: the last one asked is the one answered
        pg = await page('#check-dom', w=390, h=800)
        await with_dns(pg, 'slow', 'slow')
        await check(pg, 'vono.pro', 50)
        await pg.unroute_all(behavior='ignoreErrors')
        await with_dns(pg)
        await check(pg, 'qi.iq', 6500)
        ok(await pg.get_attribute('#dom-result', 'data-level') == 'clear' and 'qi.iq' in await pg.inner_text('#dom-result'), 'domain check: a late answer about another domain does not take the place of this one')
        # an address on a platform is not a domain of their own
        for typed in ('instagram.com/dijlacoffee', 'https://www.tiktok.com/@dijla', 'dijla.netlify.app', 'dijla.myshopify.com', 'facebook.com', 'dijla.webflow.io', 'sites.google.com/view/dijla'):
            pg = await page('#check-dom', w=390, h=800)
            await with_dns(pg)
            got, said = await check(pg, typed)
            ok(got == 'idle' and not pg.asked and await visible(pg, '#dom-mail a[href="#check-copy"]') and 'منصة' in said, f'domain check: {typed} belongs to a platform, so it is not judged')

        # the check of messages was taken out: no trace on any page, and an address people may still have opens the checks
        GONE = re.compile('رسالة مشبوهة|شاك بيها|تشك بيها|تخوّف|الرسائل الاحتيالية|الرسايل اللي توصلك|messages you get|الرسايل المزيفة|fake messages|suspicious message|not sure about|message worries|scam-message', re.I)
        for w in (390, 1440):
            for en in (False, True):
                who = f'message check gone, {w}, {"English" if en else "Arabic"}'
                pg = await page(w=w, h=850)
                if en: await pg.evaluate("document.querySelector('.bar [data-lang-toggle]').click()")
                ok(not GONE.search(await pg.evaluate("document.body.textContent.replace(document.querySelector('script')?.textContent||'','')+[...document.querySelectorAll('meta[content]')].map(m=>m.content).join()")), who + ': nothing on the site speaks of it')
                ok(await pg.locator('[href="#check-msg"],[data-tool=msg],#msg,#pane-msg,#ask-msg,textarea:not(#dl-note):not(.hp-note)').count() == 0, who + ': no link, no box')
                ok(not pg.errs and await pg.evaluate("document.documentElement.scrollWidth<=innerWidth"), who + ': no errors, nothing sideways ' + ' '.join(pg.errs))
        pg = await page('#check-msg', w=390, h=850)
        ok(await visible(pg, '#pane-name') and not pg.errs, 'an old link to it opens the checks')
        await pg.evaluate("caches.open('armor-shared').then(c=>c.put('/shared/text',new Response('x')))")
        await pg.reload()
        await pg.wait_for_timeout(500)
        ok(await pg.evaluate("caches.keys()") == [], 'a message left on the phone by the old version is deleted')
        ok(await pg.evaluate("navigator.serviceWorker.getRegistrations().then(r=>r.length)") == 0, 'a plain visit installs nothing')
        # a phone that still shows Armor in its Share menu: dropped on the phone, and home
        await pg.evaluate("navigator.serviceWorker.register('/sw.js',{scope:'/'}).then(()=>navigator.serviceWorker.ready).then(()=>1)")
        await pg.wait_for_timeout(300)
        await pg.evaluate("(()=>{const f=document.createElement('form');f.method='POST';f.action='/share';f.enctype='multipart/form-data';const i=document.createElement('input');i.name='text';i.value='SECRET-TEXT';f.append(i);document.body.append(f);f.submit()})()")
        await pg.wait_for_timeout(1200)
        ok(await visible(pg, '#hero-scan') and 'SECRET' not in pg.url and await pg.evaluate("caches.keys()") == [] and 'SECRET' not in await pg.evaluate("document.body.textContent"), 'something shared from an old copy is dropped and the home page opens')

        # from a free check to a guarded page: one path, one question at a time
        class Account:
            """A stand-in server that remembers: signed in or not, the name, the pages, the sites, the ticks."""
            def __init__(me, **k):
                me.inn, me.name, me.pages, me.sites, me.done, me.alerts, me.people, me.scans, me.refuse, me.wires, me.fail, me.running = False, '', [], [], set(), [], [], 0, '', [], (), False
                me.__dict__.update(k)
            def __call__(me, m, q, b):
                if q == '/api/checkup': return 200, {'leak': False, 'ai': False}
                if q == '/api/namescan': me.scans += 1; return 200, {'id': SID}
                if q.startswith('/api/namescan/') and me.running: me.tick = getattr(me, 'tick', 0) + 1; return 200, {'status': 'running', 'log': [T(f'خطوة {me.tick}', f'step {me.tick}')]}
                if q.startswith('/api/namescan/'): return 200, scan(pages=[MINE], sites=[{'domain': 'dijla.example', 'final': 'dijla.example', 'title': '', 'how': 'named', 'https': True}])
                if q == '/api/auth/code': return 200, {'ok': True, 'devCode': '123456'}
                if q == '/api/auth/verify': me.inn = True; return 200, {'ok': True}
                if q == '/api/auth/logout': me.inn = False; return 200, {'ok': True}
                if not me.inn: return 401, {'error': 'signed_out'}
                if q in me.fail: return 500, {'error': 'server_error'}
                CK = [('c1', 22, 'التحقق بخطوتين', 'Two-step login'), ('c2', 18, 'شلنا الموظفين السابقين', 'Former staff are removed')]
                if q == '/api/business': me.name = b['name']; return 200, {'name': me.name}
                if q == '/api/checklist': (me.done.add if b['done'] else me.done.discard)(b['id']); return 200, {'ok': True}
                if q == '/api/overview':
                    left = [c for c in CK if c[0] not in me.done]
                    sc = sum(c[1] for c in CK if c[0] in me.done)
                    return 200, {'business': {'name': me.name, 'phone': '+9647800000000', 'plan': 'free', 'planUntil': None, 'limits': {'sites': 1, 'tripwires': 3, 'watchEmails': 1}}, 'score': sc, 'parts': {'site': None, 'hygiene': sc},
                                 'next': T(left[0][2], left[0][3]) if left else None, 'checklist': [{'id': c[0], 'w': c[1], 'title': T(c[2], c[3]), 'done': c[0] in me.done} for c in CK], 'alerts': me.alerts, 'counts': {}}
                if q == '/api/sites' and m == 'POST':
                    me.sites.append({'id': 's1', 'domain': b['domain'], 'verified': False, 'scan': None, 'proof': {'dnsHost': '_armor', 'dnsName': '_armor.' + b['domain'], 'dnsValue': 'tok-1', 'fileUrl': f"https://{b['domain']}/.well-known/armor-verify.txt", 'fileBody': 'tok-1', 'meta': '<meta name="armor-verify" content="tok-1">'}})
                    return 200, {'ok': True}
                if q == '/api/sites': return 200, {'sites': me.sites, 'deepscan': 'off'}
                if q == '/api/registry' and m == 'POST':
                    if me.refuse: return 409, {'error': me.refuse}
                    me.pages.append({'id': f'r{len(me.pages)}', 'kind': 'handle', 'platform': b['platform'], 'value': b['value'].lstrip('@'), 'status': 'pending', 'createdAt': 1})
                    return 200, me.pages[-1]
                if q == '/api/registry': return 200, {'entries': me.pages, 'link': None, 'copycats': []}
                if q == '/api/access': return 200, {'platforms': {}, 'people': me.people}
                if q == '/api/tripwires': return 200, {'tripwires': me.wires}
                if q == '/api/leakwatch': return 200, {'watching': False, 'emails': [], 'limit': 0}
                if q == '/api/summary': return 200, {'weekly': True, 'lastAt': None, 'channels': {'whatsapp': 'not_in_plan', 'push': 0}, 'preview': T('ابدأ باسم مشروعك', 'Start with your name')}
                return 404, {'error': 'not_found'}

        async def sign_in(pg):
            await pg.fill('#g-phone', '07800000000')
            await pg.click('#gate-phone button')
            await pg.wait_for_timeout(250)
            await pg.click('#gate-code button')
            await pg.wait_for_timeout(500)
        SEEN = "[...document.querySelectorAll('#pane-console>*')].filter(e=>e.offsetParent).map(e=>e.id||e.className).join()"
        for w, en in ((390, False), (1440, True), (390, True)):
            who, me, sent = ('English' if en else 'Arabic') + f', {w}', Account(), []
            pg = await page('#check-name', w=w, h=800, apis=me, sent=sent)
            if en: await pg.evaluate("document.querySelector('.bar [data-lang-toggle]').click()")
            await pg.fill('#ns-q', 'dijla')
            await pg.press('#ns-q', 'Enter')
            await pg.wait_for_selector('[data-ns=watch]')
            await pg.click('[data-ns=watch]')
            await pg.wait_for_timeout(400)
            ok(await visible(pg, '#gate-phone') and 'dijla' in await pg.inner_text('#gate-from'), who + ': after a free check the button opens the account, which says that the check is kept')
            ok(await visible(pg, '.gate-see') and await pg.locator('.gate-see li').count() == 3 and ('An example' if en else 'مثال') in await pg.inner_text('.gate-ex'), who + ': and it says what comes after signing in, with an alert marked as an example')
            await pg.reload()
            await pg.wait_for_timeout(500)
            if en: await pg.evaluate("document.querySelector('.bar [data-lang-toggle]').click()")
            ok('dijla' in await pg.inner_text('#gate-from'), who + ': a reload does not lose it')
            await sign_in(pg)
            ok(await pg.evaluate(SEEN) == 'start-panel' and await pg.input_value('#start-q') == 'dijla', who + ': a new account sees one question, with the name already in it')
            ok(await pg.evaluate("(s=>s.every(x=>x.scrollWidth<=x.clientWidth+1)&&document.documentElement.scrollWidth<=innerWidth)([...document.querySelectorAll('#start-panel .btn')])"), who + ': and it fits')
            await pg.click('#start-panel [type=submit]')
            await pg.wait_for_timeout(400)
            ok(me.name == 'dijla' and me.scans == 1, who + ': the name is saved, and the scan is not made twice')
            ok(await pg.evaluate("document.activeElement.id") == 'start-h', who + ': the next question is read out')
            k = await pg.get_attribute('[data-add^="page:"]', 'data-add')
            await pg.click(f'[data-add="{k}"]')
            await pg.click('[data-add="site:dijla.example"]')
            await pg.wait_for_timeout(300)
            ok(len(me.pages) == 1 and len(me.sites) == 1 and await pg.locator('#start-panel [data-added]').count() == 2, who + ': one tap adds a page, one adds a site')
            me.refuse = 'already_listed'
            await pg.select_option('#start-plat', 'facebook')
            await pg.fill('#start-add', '@dijla.cafe')
            await pg.press('#start-add', 'Enter')
            await pg.wait_for_timeout(300)
            ok(await visible(pg, '[data-start=adderr]') and await pg.input_value('#start-add') == '@dijla.cafe' and await pg.input_value('#start-plat') == 'facebook', who + ': a page that could not be added says why, and what was typed stays')
            me.refuse = ''
            await pg.press('#start-add', 'Enter')
            await pg.wait_for_timeout(300)
            ok(me.pages[-1]['value'] == 'dijla.cafe' and me.pages[-1]['platform'] == 'facebook' and await pg.input_value('#start-add') == '', who + ': a page can be added by hand')
            await pg.click('[data-start=next]')
            await pg.wait_for_timeout(200)
            ok(await visible(pg, '[data-start=alerts]'), who + ': the last question is where alerts go')
            await pg.click('[data-start=finish]')
            await pg.wait_for_timeout(500)
            v = await pg.inner_text('#guard-panel')
            ok(await pg.evaluate("document.activeElement.id") == 'guard-h' and not await visible(pg, '#start-panel') and '@dijla.cafe' in v and 'dijla.example' in v, who + ': then the overview opens with what Armor watches')
            ok(('waiting for our team' in v and 'we look every day' not in v) if en else ('بانتظار فريقنا' in v and 'ندوّر كل يوم' not in v), who + ': a page nobody confirmed yet is not called watched')
            v = await pg.inner_text('.hud')
            ok(('Not measured yet' in v and 'Weak' not in v) if en else ('ما انقاست بعد' in v and 'ضعيف' not in v), who + ': a score nobody measured is not a zero')
            await pg.click('[data-next]')
            await pg.wait_for_timeout(300)
            ok(me.done == {'c1'} and '22' in await pg.inner_text('.hud') and await pg.get_attribute('[data-next]', 'data-next') == 'c2', who + ': the next step is ticked where it is read, and the one after it comes')
            href = "decodeURIComponent(document.querySelector('[data-proof=send]').href)"
            v = await pg.evaluate(href)
            ok(v.startswith('https://wa.me/?text=') and 'tok-1' in v and 'dijla.example' in v and not await visible(pg, '.proof ol'), who + ': the steps to prove a site can be sent to who built it, and the technical ones are folded')
            await pg.click('.proof .fold summary')
            ok(await visible(pg, '.proof ol'), who + ': and they open')
            ok(not pg.errs and await pg.evaluate("document.documentElement.scrollWidth<=innerWidth"), who + ': no errors, nothing sideways ' + str(pg.errs or ''))
            if en: ok(not re.search('[\u0600-\u06ff]', await pg.inner_text('#pane-console')), who + ': no Arabic left on the English overview')
            await pg.reload()
            await pg.wait_for_timeout(600)
            ok(await visible(pg, '#guard-panel') and not await visible(pg, '#start-panel'), who + ': the start does not come back')
            # one more page later, from the overview
            await pg.click('[data-guard-act=more]')
            await pg.wait_for_timeout(200)
            await pg.fill('#start-add', 'dijla_iq')
            await pg.click('[data-start=add] button')
            await pg.wait_for_timeout(300)
            await pg.click('[data-start=next]')
            await pg.wait_for_timeout(500)
            ok('@dijla_iq' in await pg.inner_text('#guard-panel') and not await visible(pg, '#start-panel'), who + ': one more page can be added later')
        # the start gives way: to a skip, to something worth seeing, to a sign-out
        me, sent = Account(), []
        pg = await page('#console', apis=me, sent=sent)
        ok(not await visible(pg, '#gate-from'), 'without a check the sign-in claims none')
        await sign_in(pg)
        await pg.fill('#start-q', 'my shop')
        await pg.evaluate("loadAll()") if await pg.evaluate("typeof loadAll==='function'") else await pg.evaluate("dispatchEvent(new Event('pageshow'))")
        await pg.wait_for_timeout(400)
        ok(await pg.input_value('#start-q') == 'my shop', 'a refresh in the background does not take away what is being typed')
        await pg.click('[data-start=skip]')
        await pg.wait_for_timeout(500)
        ok(await visible(pg, '#guard-panel') and await visible(pg, '.hud') and await visible(pg, '#c-tabs') and await visible(pg, '#bn-form'), 'who skips it sees the whole overview, and can still give the name')
        await pg.reload()
        await pg.wait_for_timeout(500)
        ok(not await visible(pg, '#start-panel'), 'and is not asked again')
        for what, me in (('an alert', Account(inn=True, alerts=[{'id': 'a', 'kind': 'x', 'level': 'danger', 'text': T('تنبيه', 'An alert'), 'read': False, 'at': 1}])), ('a person on the access list', Account(inn=True, people=[{'id': 'p1', 'person': 'Ali', 'role': 'editor', 'platform': 'instagram', 'asset': '@d', 'status': 'active', 'stale': False, 'confirmedAt': 1}]))):
            pg = await page('#console', apis=me, sent=[])
            await pg.wait_for_timeout(300)
            ok(await visible(pg, '#start-panel') and await visible(pg, '#al-list') and await visible(pg, '#c-tabs'), f'an account with {what} is never hidden behind the start')
        # an account that already has something: a server hiccup, or data of another kind, never puts the start in its way
        PAGE1 = {'id': 'r1', 'kind': 'handle', 'platform': 'instagram', 'value': 'dijla', 'status': 'verified', 'createdAt': 1}
        for down in ('/api/sites', '/api/registry', '/api/access', '/api/tripwires'):
            me = Account(inn=True, name='Dijla', pages=[PAGE1], fail=(down,))
            pg = await page('#console', apis=me, sent=[])
            await pg.wait_for_timeout(300)
            ok(not await visible(pg, '#start-panel') and await visible(pg, '#c-tabs') and await visible(pg, '#c-sync') and 'بعدها ما نراقب' not in await pg.inner_text('#pane-console'), f'{down} fails on opening: the account is not taken for a new one, and nothing untrue is said about it')
            me.fail = ()
            await pg.evaluate("window.dispatchEvent(new Event('pageshow'))")
            await pg.evaluate("document.querySelector('.bar [data-lang-toggle]').click()")
            await pg.wait_for_timeout(300)
            ok(not await visible(pg, '#start-panel') and await visible(pg, '#c-tabs'), f'{down} fails, then a language switch: still the whole console')
        for what, me in (('ticked steps', Account(inn=True, done={'c1'})), ('a decoy', Account(inn=True, wires=[{'id': 'w1', 'kind': 'email', 'label': 'x', 'value': 'a@b.example', 'hits': 1, 'lastHit': 1, 'createdAt': 1}])), ('a name', Account(inn=True, name='Dijla'))):
            pg = await page('#console', apis=me, sent=[])
            await pg.wait_for_timeout(300)
            ok(await visible(pg, '#c-tabs') and await visible(pg, '.hud'), f'an account with only {what} is never hidden behind the start')
        old = {'id': 'a', 'kind': 'x', 'level': 'danger', 'text': T('تنبيه', 'An alert'), 'read': False, 'at': int(time.time() * 1000) - 8 * 864 * 10 ** 5}
        SITE = lambda n: {'id': 's1', 'domain': 'dijla.example', 'verified': True, 'scan': {'id': 'k', 'status': 'done' if n else 'failed', 'score': n, 'finishedAt': 1}, 'proof': {}}
        for what, me, tone, has in (('an old alert', Account(inn=True, name='D', pages=[PAGE1], alerts=[old]), 'ok', 'آخر 7 أيام'), ('a site that scored 12', Account(inn=True, name='D', sites=[SITE(12)]), 'bad', 'يحتاج شغل'), ('a site whose scan failed', Account(inn=True, name='D', sites=[SITE(0)]), 'wait', 'ما كمل')):
            pg = await page('#console', apis=me, sent=[])
            await pg.wait_for_timeout(400)
            ok(await pg.get_attribute('[data-guard=say]', 'data-tone') == tone and has in await pg.inner_text('#guard-panel'), f'what Armor watches, {what}: it promises no more than it knows ({await pg.inner_text("[data-guard=say]") if await visible(pg, "[data-guard=say]") else "nothing"})')
        # a phone keyboard at work in the hand field while the scan runs
        me = Account(inn=True, running=True)
        pg = await page('#console', w=320, h=700, apis=me, sent=[])
        await pg.wait_for_timeout(300)
        ok(await pg.evaluate("document.documentElement.scrollWidth<=innerWidth"), 'the start fits a phone 320 wide, question 1')
        await pg.fill('#start-q', 'dijla')
        await pg.click('#start-panel [type=submit]')
        await pg.wait_for_timeout(500)
        ok(await pg.evaluate("document.documentElement.scrollWidth<=innerWidth"), 'the start fits a phone 320 wide, question 2')
        await pg.fill('#start-add', '@dijla')
        await pg.evaluate("(e=>{e.focus();e.setSelectionRange(2,2);window.field=e;window.log1=document.querySelector('.st-log').textContent})(document.querySelector('#start-add'))")
        await pg.wait_for_timeout(1700)
        ok(await pg.evaluate("[window.field.isConnected,window.field.selectionStart,document.activeElement===window.field,document.querySelector('.st-log').textContent!==window.log1]") == [True, 2, True, True], 'while the scan runs its news changes, and the field being typed in is left alone')
        await pg.evaluate("window.field.dispatchEvent(new CompositionEvent('compositionstart',{bubbles:true}))")
        me.running = False
        await pg.wait_for_timeout(1700)
        ok(await pg.evaluate("window.field.isConnected"), 'and a word half typed on a phone keyboard is not broken off when the scan ends')
        await pg.evaluate("window.field.dispatchEvent(new CompositionEvent('compositionend',{bubbles:true}))")
        await pg.wait_for_timeout(300)
        k = await pg.get_attribute('[data-add^="page:"]', 'data-add')
        ok(bool(k), 'the results show as soon as the word is finished')
        await pg.focus(f'[data-add="{k}"]')
        await pg.keyboard.press('Enter')
        await pg.wait_for_timeout(400)
        ok(await pg.evaluate("document.activeElement.dataset.added") == k, 'after "This is mine" the focus stays at that page')
        # the browser keeps nothing: the start can still be ended
        pg = await page('#console', apis=Account(inn=True), sent=[])
        await pg.evaluate("Object.defineProperty(window,'localStorage',{get(){throw new Error('blocked')}})")
        await pg.wait_for_timeout(200)
        await pg.click('[data-start=skip]')
        await pg.wait_for_timeout(500)
        ok(not await visible(pg, '#start-panel') and await visible(pg, '#c-tabs'), 'with the browser storage blocked, a skip is still a skip')
        # signed out elsewhere: the check made here does not wait for the next person
        me = Account()
        pg = await page('#check-name', apis=me, sent=[])
        await pg.fill('#ns-q', 'dijla')
        await pg.press('#ns-q', 'Enter')
        await pg.wait_for_selector('[data-ns=watch]')
        await pg.click('[data-ns=watch]')
        await pg.wait_for_timeout(300)
        await sign_in(pg)
        me.inn = False
        await pg.click('#start-panel [type=submit]')
        await pg.wait_for_timeout(400)
        ok(await visible(pg, '#gate-phone') and not await visible(pg, '#gate-from') and await pg.evaluate("sessionStorage.getItem('armor-from')") is None, 'signed out from elsewhere: the check is forgotten too')
        me, sent = Account(), []
        pg = await page('#check-name', apis=me, sent=sent)
        await pg.fill('#ns-q', 'dijla')
        await pg.press('#ns-q', 'Enter')
        await pg.wait_for_selector('[data-ns=watch]')
        await pg.click('[data-ns=watch]')
        await pg.wait_for_timeout(300)
        await sign_in(pg)
        await pg.click('#c-auth')
        await pg.wait_for_timeout(400)
        ok(await visible(pg, '#gate-phone') and not await visible(pg, '#gate-from') and await pg.evaluate("sessionStorage.getItem('armor-from')") is None, 'signing out forgets the check: the next person on this phone does not see it')

        # a phone: the way to a check is always in reach, and the bar covers nothing that has the focus
        pg = await page(w=390, h=664)
        ok(await visible(pg, '.dock [data-dock=check]'), 'a phone has the way to the checks on the first screen')
        for a in ('#help-stolen', '#check-dom', '#help-fake', ''):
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
