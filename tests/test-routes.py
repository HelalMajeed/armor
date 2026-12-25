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
        ring = await pg.evaluate('''(()=>{const bg=x=>{for(;x;x=x.parentElement){const c=getComputedStyle(x).backgroundColor;if(!/^rgba\\(.*, 0\\)$|transparent/.test(c))return c}return ''},out=[];for(const b of document.querySelectorAll('#home .btn,.bar .btn,.site-foot .btn')){if(!b.offsetParent)continue;b.focus({preventScroll:true});const c=getComputedStyle(b),p=bg(b.parentElement);const lime='rgb(196, 255, 0)',ink='rgb(0, 0, 0)';if(c.outlineStyle==='none'||c.outlineColor===p||(c.outlineColor===lime&&p!==ink))out.push(b.textContent+' '+c.outlineColor+' on '+p)}return out})()''')
        ok(not ring, 'the ring around a button in use stands out from its ground ' + str(ring or ''))
        for w in (824, 860, 921, 985, 1100):
            pg = await page(w=w)
            await pg.evaluate("document.querySelector('.bar [data-lang-toggle]').click()")
            ok(await pg.evaluate("(b=>b.offsetHeight<52&&b.getBoundingClientRect().right<=innerWidth-8&&document.documentElement.scrollWidth<=innerWidth&&document.querySelector('.bar').offsetHeight<76)(document.querySelector('.bar .btn'))"), f'"Get started" stays whole and on one line at {w}')

        # the home page opens with the film; the banner comes later, right before the questions
        pg = await page()
        a = await pg.evaluate("[...document.querySelectorAll('#home>section')].map(x=>x.id||x.className.split(' ').pop())")
        ok(a == ['story', 'trust', 'try', 'how', 'tools', 'plans', 'hero', 'faq', 'doors-sec', 'closing'], 'the film is first, the free test is under the names, and the three cards are under the questions: ' + ' '.join(a))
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

        # the free test starts with a real one: a field for the business, the answer on the spot, and a way to keep it watched
        bad4 = scan(pages=[MINE], copycats=[{'handle': 'dijla', 'platforms': [{'id': 'tiktok', 'checked': True, 'looked': 9, 'found': [{'value': 'dijla.x', 'name': 'Dijla', 'level': 'danger'}]}]}],
                    counts={'danger': 1, 'warn': 3, 'info': 1}, problems=[
            {'level': 'danger', 'area': 'copycat', 'about': 'tiktok:@dijla.x', 'title': T('حساب على TikTok يقلّد اسمكم: @dijla.x', 'An account on TikTok copies your name: @dijla.x'), 'fix': T('افتحه', 'Open it')}] + [
            {'level': 'warn', 'area': 'site', 'about': 'dijla.iq', 'title': T(f'مشكلة {k}', f'Problem {k}'), 'fix': None} for k in (1, 2, 3)] + [
            {'level': 'info', 'area': 'registry', 'about': 'dijla', 'title': T('مو موثّق', 'Not verified'), 'fix': None}])
        for en in (False, True):
            who = 'English, phone' if en else 'Arabic, computer'
            async def fresh(**k):
                pg = await page(w=390 if en else 1440, h=780 if en else 900, **k)
                if en: await pg.evaluate("document.querySelector('.bar [data-lang-toggle]').click()")
                return pg
            WORDS = "document.querySelector('#try').innerText"
            try:
                pg = await fresh(result=bad4)
                ok(await visible(pg, '#try-q,#try-form button[type=submit]') and await pg.get_attribute('#try-q', 'type') in (None, 'text') and not await visible(pg, '#try-main .try-a'), who + ': the section opens with a field for the business')
                if not en:
                    g3 = await p.chromium.launch(executable_path=CHROME, args=['--disable-gpu', '--disable-3d-apis'])   # the page as it moves: with less motion the names stand in more lines
                    for w, h in ((1440, 900), (1366, 680)):
                        pg = await page(w=w, h=h, result=bad4, on=g3)
                        for lang in ('Arabic', 'English'):
                            ok(await pg.evaluate("document.querySelector('#try-form button[type=submit]').getBoundingClientRect().bottom<=innerHeight"), f'{lang}: the field is on the first screen of a computer, {w} by {h}')
                            await pg.evaluate("document.querySelector('.bar [data-lang-toggle]').click()")
                    await g3.close()
                    pg = await fresh(result=bad4)
                ok(('Example' in await pg.inner_text('#try-eg')) if en else ('مثال' in await pg.inner_text('#try-eg')), who + ': what a report looks like is shown, and called an example')
                asked = []
                pg.on('request', lambda q, asked=asked: asked.append((q.method, q.url.split(':3100')[-1], q.post_data)))
                await pg.fill('#try-q', 'dijla', timeout=3000)
                await pg.press('#try-q', 'Enter')
                ok(await pg.evaluate("document.activeElement.id==='try-t'&&!document.querySelector('#try-form').offsetParent"), who + ': the field gives way to the scan, and that is read out')
                await pg.wait_for_selector('#try [data-tl=verdict]', timeout=6000)
                ok([a for a in asked if a[0] == 'POST'] == [('POST', '/api/namescan', '{"q":"dijla"}')], who + ': the name is sent to the scan once, and nothing else is ' + str([a for a in asked if a[0] == 'POST']))
                v = await pg.evaluate(WORDS)
                ok('4' in await pg.inner_text('#try [data-tl=verdict]') and '@dijla.x' in v and not await visible(pg, '#hero-live'), who + ': the answer is right there, and not on the banner as well')
                ok(await pg.evaluate("[...document.querySelectorAll('#try .try-found li')].map(x=>x.dataset.level).join()") == 'danger,warn,warn' and ('1 more' in v if en else 'وحدة بعد' in v), who + ': the three worst things, and how many more there are')
                ok(await pg.get_attribute('#try [data-tl=watch]', 'href') == '#plans' and ('today' in v if en else 'اليوم' in v), who + ': then it offers to keep watch, and leads to the plans')
                ok(await pg.evaluate("document.documentElement.scrollWidth<=innerWidth") and not pg.errs, who + ': the answer fits the screen ' + str(pg.errs or ''))
                await pg.click('#try [data-tl=takedown]')
                ok(await visible(pg, 'dialog[open]') and 'dijla.x' in await pg.inner_text('dialog[open]'), who + ': a copycat can be reported from there')
                await pg.keyboard.press('Escape')
                await pg.evaluate("document.querySelector('.bar [data-lang-toggle]').click()")
                ok('4' in await pg.inner_text('#try [data-tl=verdict]') and v != await pg.evaluate(WORDS), who + ': the answer is still there after a change of language')
                await pg.evaluate("document.querySelector('.bar [data-lang-toggle]').click()")
                ok(not en or not re.search('[\u0600-\u06ff]', await pg.evaluate(WORDS)), who + ': no Arabic left in the English answer')
                await pg.click('#try [data-tl=report]')
                await pg.wait_for_timeout(200)
                await at(pg, 'check', who + ': the full report opens')
                await pg.go_back()
                await pg.wait_for_timeout(600)
                ok(await pg.evaluate("(r=>r.top<innerHeight*.5&&r.bottom>60)(document.querySelector('#try').getBoundingClientRect())") and await visible(pg, '#try [data-tl=verdict]'), who + ': Back returns to the answer')
                await pg.click('#try [data-tl=again]')
                ok(await pg.evaluate("document.activeElement.id==='try-q'") and await visible(pg, '#try-eg'), who + ': another name can be typed')
                # nothing found is not good news
                pg = await fresh(result=scan())
                await pg.fill('#try-q', 'dijla')
                await pg.press('#try-q', 'Enter')
                await pg.wait_for_selector('#try [data-tl=verdict]', timeout=6000)
                v = await pg.evaluate(WORDS)
                ok(('does not mean you are safe' in v if en else 'مو معناه إنكم بأمان' in v) and not await visible(pg, '#try [data-tl=watch]'), who + ': when nothing was found it says that this is not good news, and sells nothing')
                # the server does not answer
                pg = await fresh(apis={'/api/namescan': 'broken'}, sent=[])
                await pg.fill('#try-q', 'dijla')
                await pg.press('#try-q', 'Enter')
                await pg.wait_for_timeout(500)
                ok(await visible(pg, '#try-form') and await pg.input_value('#try-q') == 'dijla' and len(await pg.inner_text('#try-err')) > 9 and await visible(pg, '#try-form [data-try=quiz]'), who + ': when the scan does not answer it says so, keeps the name, and the questions still work')
                # the questions fill the wait
                pg = await fresh(result=bad4, delay=1.5)
                await pg.fill('#try-q', 'dijla')
                await pg.press('#try-q', 'Enter')
                await pg.click('#try [data-try=quiz]:visible')
                t1 = await pg.evaluate("document.querySelector('#try-t').textContent")
                await pg.wait_for_selector('#try-wait button', timeout=8000)
                ok(await pg.evaluate("document.activeElement.id==='try-t'&&document.querySelector('#try-t').textContent") == t1, who + ': a scan that ends in the middle of the questions does not take them away')
                await pg.click('#try-wait button')
                ok(await visible(pg, '#try [data-tl=verdict]'), who + ': its answer is one tap away')
            except Exception as x: ok(False, who + ': the scan in the free test can be taken to its end (' + str(x).split('\n')[0][:140] + ')')

        # what a second review found in the field: each of these failed before
        HD = {'access-control-allow-origin': base[:-1], 'access-control-allow-credentials': 'true', 'access-control-allow-headers': 'content-type'}
        def view(state, r=None, q='dijla'): return {**(r or bad4), 'id': SID, 'query': q, 'status': state, 'report': (r or bad4)['report'] if state == 'done' else None}
        async def held(w=390, h=780, en=False, **k):
            """a page whose scan answers what the test says, when it says it"""
            pg = await page(w=w, h=h, **k)
            pg.say, pg.polls = view('running'), 0
            async def polled(r):
                pg.polls += 1
                if pg.say is None: return await r.abort()
                if isinstance(pg.say, int): return await r.fulfill(status=pg.say, json={'error': 'server'}, headers=HD)
                await r.fulfill(json=pg.say, headers=HD)
            await pg.route('**/api/namescan/ns_*', polled)
            if en: await pg.evaluate("document.querySelector('.bar [data-lang-toggle]').click()")
            return pg
        async def typed(pg, q='dijla'):
            await pg.fill('#try-q', q)
            await pg.press('#try-q', 'Enter')
            await pg.wait_for_timeout(300)
        try:
            for w, h in ((1366, 680), (390, 780)):
                pg = await held(w, h)
                await typed(pg)
                await pg.evaluate("document.querySelector('#plans').scrollIntoView({behavior:'instant'})")
                await pg.wait_for_timeout(100)
                y = await pg.evaluate('scrollY')
                pg.say = view('done')
                await pg.wait_for_selector('#try [data-tl=verdict]', state='attached', timeout=6000)
                await pg.wait_for_timeout(500)
                off = await pg.evaluate("Math.round(document.querySelector('#plans').getBoundingClientRect().top)")
                ok(-40 <= off <= 160, f'{w}: a scan that ends does not pull the reader back from further down ({off} px off)')
            for w in (320, 360, 390):
                for q in ('https://www.instagram.com/dijla.coffee', 'www.dijlacoffeeshop.com', 'https://www.instagram.com/' + 'd' * 80):
                    pg = await held(w)
                    await typed(pg, q)
                    a = await pg.evaluate('document.documentElement.scrollWidth-innerWidth')
                    pg.say = view('done', q=q)
                    await pg.wait_for_selector('#try [data-tl=verdict]', timeout=6000)
                    ok(a <= 0 and await pg.evaluate('document.documentElement.scrollWidth-innerWidth') <= 0, f'{w}: a link of {len(q)} letters does not push the page wider')
            for en in (False, True):
                who = 'English' if en else 'Arabic'
                pg = await held(en=en)
                ok(('link' if en else 'رابط') in await pg.inner_text('#try-hint'), who + ': the hint asks for the link of the page, which works for an Instagram page too')
                await typed(pg)
                off = scan(pages=[MINE], limits=['instagram', 'platforms_off'])
                pg.say = view('done', off)
                await pg.wait_for_selector('#try [data-tl=verdict]', timeout=6000)
                v = await pg.inner_text('#try')
                ok(await pg.evaluate("document.querySelectorAll('#try .try-stats b')[1].textContent") == '–', who + ': no zero for look-alikes that nobody looked for')
                ok(('Instagram cannot be checked' if en else 'انستغرام ما ينفحص') in v and 'dijla' in await pg.inner_text('#try .try-n'), who + ': it says that Instagram was not checked, and whose result this is')
                pg.say = None
            # the answer comes in the order it is seen
            pg = await held()
            await typed(pg)
            pg.say = view('done')
            await pg.wait_for_selector('#try [data-tl=verdict]', timeout=6000)
            ys = await pg.evaluate("[...document.querySelectorAll('#try a,#try button')].filter(x=>x.offsetParent).map(x=>Math.round(x.getBoundingClientRect().top))")
            ok(len(ys) > 4 and all(b2 >= a2 - 14 for a2, b2 in zip(ys, ys[1:])), 'on a phone Tab goes down the answer, never back up ' + str(ys))
            await pg.click('#try [data-tl=again]')
            await pg.click('#try-form [data-try=result]')
            ok(await visible(pg, '#try [data-tl=verdict]'), 'from "another name" there is a way back to the answer')
            # a lost answer is not a lost scan
            pg = await held()
            await typed(pg)
            pg.say = None
            await pg.wait_for_timeout(1800)
            pg.say = view('done')
            await pg.wait_for_timeout(3500)
            ok(await visible(pg, '#try [data-tl=verdict]') and '4' in await pg.inner_text('#try [data-tl=verdict]'), 'a dropped connection for a moment does not end the scan')
            # a scan that stops while the questions are open
            for how in (view('failed'), 404):
                pg = await held()
                await typed(pg)
                await pg.click('#try-main [data-try=quiz]')
                if how == 404: await pg.route('**/api/namescan/ns_*', lambda r: r.fulfill(status=404, json={'error': 'not_found'}, headers=HD))
                pg.say = how
                await pg.wait_for_selector('#try-wait button', timeout=8000)
                t = await pg.inner_text('#try-wait')
                await pg.click('#try-wait button')
                await pg.wait_for_timeout(200)
                ok('خلص' not in t and not pg.errs, 'a scan that stopped is not called done ' + t + str(pg.errs or ''))
            # an error leaves the focus on the field, and says what is wrong with it
            pg = await page(apis={'/api/namescan': 'broken'}, sent=[])
            await typed(pg)
            ok(await pg.evaluate("document.activeElement.id==='try-q'&&document.activeElement.getAttribute('aria-invalid')==='true'"), 'after an error the focus is back on the field')
            await pg.fill('#try-q', '   ')
            await pg.press('#try-q', 'Enter')
            ok(len(await pg.inner_text('#try-err')) > 9, 'spaces alone get an answer too')
            # two scans at once: the last one typed is the one shown
            pg = await held()
            first = asyncio.Event()
            async def started(r):
                if r.request.method != 'POST': return await r.fallback()
                q = r.request.post_data
                if 'first' in q: await first.wait()
                await r.fulfill(json={'id': 'ns_' + ('1' if 'first' in q else '2') * 24}, headers=HD)
            async def which(r):
                n1 = '1' * 24 in r.request.url
                await r.fulfill(json=view('done', scan(pages=[MINE]) if n1 else bad4, 'first' if n1 else 'second'), headers=HD)
            await pg.route('**/api/namescan', started)
            await pg.route('**/api/namescan/ns_*', which)
            await pg.evaluate("(i=>{i.value='first';i.form.requestSubmit()})(document.querySelector('#hero-q'))")
            await typed(pg, 'second')
            await pg.wait_for_selector('#try [data-tl=verdict]', timeout=6000)
            first.set()
            await pg.wait_for_timeout(1500)
            ok('4' in await pg.inner_text('#try [data-tl=verdict]') and '222222' in pg.url, 'an older scan that answers late does not replace the newer one')
            # the report's address opens the answer in its place, and the count is the scan's own
            many = scan(pages=[MINE], problems=[{'level': 'warn', 'area': 'site', 'about': 'x', 'title': T(f'م{k}', f'P{k}'), 'fix': None} for k in range(40)], counts={'danger': 0, 'warn': 62, 'info': 0})
            pg = await page('?scan=' + SID + '#try', result={**many, 'query': 'dijla'})
            await pg.wait_for_selector('#try [data-tl=verdict]', timeout=6000)
            ok('59' in await pg.inner_text('#try'), 'a shared address with #try shows the answer there, with the right count of what is left')
        except Exception as x: ok(False, 'the checks of the field after the second review can be taken to their end (' + str(x).split('\n')[0][:160] + ')')

        # the free test: five taps, no typing, nothing sent, and an honest result
        for en in (False, True):
            pg = await page(w=390 if en else 1440, h=780 if en else 900)
            if en: await pg.evaluate("document.querySelector('.bar [data-lang-toggle]').click()")
            asked = []
            pg.on('request', lambda q, asked=asked: asked.append(q.method + ' ' + q.url))
            KEPT = 'JSON.stringify([{...localStorage},{...sessionStorage},document.cookie])'
            kept = await pg.evaluate(KEPT)
            async def tap(i): await pg.click(f'#try-main .try-a button:nth-child({i + 1})', timeout=3000)
            WORDS = "document.querySelector('#try').innerText"
            LT = "[...document.querySelectorAll('#try-word .tl')].map(x=>x.dataset.s).join()"
            who = 'English, phone' if en else 'Arabic, computer'
            try:
                await pg.click('#try [data-try=quiz]:visible', timeout=3000)
                ok(not await visible(pg, '#try-form') and await pg.evaluate("document.querySelectorAll('#try-main .try-a button').length===3&&document.activeElement.id==='try-t'"), who + ': the five questions are taps only')
                await pg.click('#try [data-try=back]')
                ok(await visible(pg, '#try-form') and not await visible(pg, '#try-main .try-a'), who + ': Back from the first question returns to the field')
                await pg.click('#try [data-try=quiz]:visible')
                ok(await pg.evaluate("(t=>{const d=(t.getAttribute('aria-describedby')||'').split(' ').map(i=>document.getElementById(i)?.textContent||'');return d.length===2&&/1/.test(d[0])&&/5/.test(d[0])&&d[1].length>9})(document.querySelector('#try-t'))") and await pg.evaluate("(a=>a.getAttribute('role')==='group'&&a.getAttribute('aria-labelledby')==='try-t')(document.querySelector('#try .try-a'))"), who + ': the place in the test and the hint are read out with the question')
                # a finger that taps twice answers one question, and never the page behind the last one
                for q in range(5):
                    box = await pg.locator('#try-main .try-a button').first.bounding_box()
                    if box['y'] > (780 if en else 900) - 140 or box['y'] < 70:
                        await pg.evaluate("document.querySelector('#try-main .try-a').scrollIntoView({block:'center',behavior:'instant'})")
                        box = await pg.locator('#try-main .try-a button').first.bounding_box()
                    x, y = box['x'] + box['width'] / 2, box['y'] + box['height'] / 2
                    await pg.mouse.click(x, y)
                    await pg.wait_for_timeout(110)
                    await pg.mouse.click(x, y)
                    await pg.wait_for_timeout(500)
                    done = await pg.evaluate("[...document.querySelectorAll('#try-word .tl')].filter(x=>['shut','open','check'].includes(x.dataset.s)).length")
                    if done != q + 1: break
                ok(done == 5 and await visible(pg, '#try [data-try=again]'), f'{who}: a double tap answers one question only ({done} after {q + 1})')
                await pg.click('#try [data-try=again]')
                seen, ys = [], []
                for i, a in enumerate((0, 1, 1, 1, 0)):   # the good answers
                    seen.append(await pg.evaluate("document.querySelector('#try-t').textContent"))
                    ys.append(await pg.evaluate("Math.round(document.querySelector('#try .try-a').getBoundingClientRect().top-document.querySelector('#try .try').getBoundingClientRect().top)"))
                    if i == 2: ok('verify.example' in await pg.evaluate("document.getElementById(document.querySelector('#try-t').getAttribute('aria-describedby').split(' ')[1]).textContent"), who + ': the message to judge is read out with its question')
                    await tap(a)
                    ok(await pg.evaluate("document.activeElement.id==='try-t'") and (await pg.evaluate(LT)).split(',')[i] == 'shut', f'{who}: answer {i + 1} shuts its letter, and the next words are read out')
                ok(len(set(seen)) == 5, who + ': five different questions')
                if en: ok(max(ys) - min(ys) < 4, who + ': the answers stay under the finger from one question to the next ' + str(ys))
                v = await pg.evaluate(WORDS)
                ok(await pg.evaluate("document.querySelectorAll('#try .try-list li').length") == 0 and ('not a scan' in v if en else 'مو فحص' in v) and ('does not mean' in v if en else 'ما معناه' in v), who + ': all doors shut is still not called safe')
                await pg.click('#try [data-try=again]')
                for a in (1, 2, 0, 0, 1): await tap(a)   # nothing good
                v = await pg.evaluate(WORDS)
                ok(await pg.evaluate("document.querySelectorAll('#try .try-list li').length") == 5 and 'shut' not in await pg.evaluate(LT), who + ': five open doors, five things to do')
                ok(await pg.evaluate("document.querySelectorAll('#try .try-list li[data-s=check]').length") == 1, who + ': "not sure" is something to check, not a door called open')
                v = await pg.evaluate("[document.querySelector('#try-t').textContent,...[...document.querySelectorAll('#try .try-list b')].map(b=>b.textContent)].join('|')")
                ok(v == ('4 doors to close, 1 to check.|Two-step loginStart here|The page’s email|The page’s passwordCheck this|Old access|Fake messages' if en else '4 أبواب لازم تنسد، وباب تتأكد منه.|التحقق بخطوتينابدأ بهذا|إيميل الصفحة|كلمة سر الصفحةتأكد منه|الوصول القديم|الرسائل المزيفة'), who + ': the most important door comes first ' + v)
                await pg.click('#try [data-try=again]')
                for a in (2, 1, 1, 1, 0): await tap(a)
                v = await pg.evaluate("document.querySelector('#try-t').textContent+'|'+document.querySelector('#try .try-list').textContent")
                ok(v.startswith('One door to check.|') if en else v.startswith('باب واحد لازم تتأكد منه.|'), who + ': one "not sure" alone is a door to check, not one to close: ' + v[:60])
                ok(await pg.evaluate("(a=>a.join()==='#console')([...document.querySelectorAll('#try-main a')].map(x=>x.getAttribute('href')))"), who + ': the result leads to a free account')
                await pg.click('#try [data-try=scan]')
                ok(await visible(pg, '#try-form') and await pg.evaluate("document.activeElement.id==='try-q'"), who + ': or to a real check, right there')
                await pg.click('#try [data-try=quiz]:visible')
                ok(await visible(pg, '#try [data-try=again]'), who + ': the answers are still there')
                await pg.click('#try-main a[href="#console"]')
                await pg.wait_for_timeout(200)
                await pg.go_back()
                await pg.wait_for_timeout(700)
                ok(await pg.evaluate("(r=>r.top<innerHeight*.5&&r.bottom>60)(document.querySelector('#try').getBoundingClientRect())&&!!document.querySelector('#try [data-try=again]')"), who + ': Back from the console returns to the result')
                await pg.click('#try [data-try=again]')
                await tap(1)
                await pg.click('#try [data-try=back]')
                ok(await pg.evaluate("document.querySelector('#try-t').textContent") == seen[0] and await pg.evaluate(LT) == 'now,,,,', who + ': one step back opens the first question again')
                await tap(0)
                await pg.evaluate("document.querySelector('.bar [data-lang-toggle]').click()")
                ok((await pg.evaluate(LT)).startswith('shut,now') and await pg.evaluate("document.querySelector('#try-t').textContent") != seen[1], who + ': a change of language keeps the place in the test')
                ok(await pg.evaluate("document.documentElement.scrollWidth<=innerWidth") and not pg.errs, who + ': nothing is wider than the screen ' + str(pg.errs or ''))
                ok(not [u for u in asked if not u.startswith('GET ')] and not [u for u in asked if 'namescan' in u or 'checkup' in u] and await pg.evaluate(KEPT) == kept, who + ': the answers are sent nowhere and kept nowhere ' + str([u for u in asked if not u.startswith('GET ' + base)][:4] or ''))
                await pg.evaluate("document.querySelector('.bar [data-lang-toggle]').click()")
                ok(not en or not re.search('[\u0600-\u06ff]', await pg.evaluate(WORDS)), who + ': no Arabic left in the English test')
            except Exception as x: ok(False, who + ': the free test can be taken to its end (' + str(x).split('\n')[0][:120] + ')')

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
