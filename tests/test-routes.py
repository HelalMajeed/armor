"""The site's pages, in a real browser: every address, Back and Forward, the scan's wording, tabs by keyboard, and the phone bar.
Needs Playwright (pip install playwright) and Chrome. The API is a stand-in inside this test; nothing leaves the computer.
Run: python3 tests/test-routes.py [path to Chrome]"""
import asyncio, functools, http.server, os, re, shutil, sys, threading
from urllib.parse import unquote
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
        ok(a == ['story', 'trust', 'doors-sec', 'how', 'tools', 'plans', 'hero', 'faq', 'closing'], 'the film is first and the banner stands above the questions: ' + ' '.join(a))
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
            ok(await pg.evaluate("!document.querySelector('dialog[open] [data-kit=case],dialog[open] [data-kit=ask]')"), 'in the console the kit offers no case and no WhatsApp help, as before, in ' + ('English' if en else 'Arabic'))
            ok(not re.search('prepares your evidence|يجهّز دليلك|follows? the report|يتابع', v), 'in the console the kit promises only what is in it: no evidence prepared, no follow-up, in ' + ('English' if en else 'Arabic'))
        # a case is offered only where the server opens one (CASE_PLATFORMS in the API's cases.ts); for every other platform the site searches, help on WhatsApp
        CASES = ('instagram', 'facebook', 'tiktok')
        # the number that the page itself prints
        NUMBER = 'https://wa.me/' + re.sub(r'\D', '', re.search(r'class="wa-num">([^<]+)<', open(os.path.join(ROOT, 'index.html'), encoding='utf8').read())[1]) + '?text='
        KIT = "(d=>({kase:!!d.querySelector('[data-kit=case]'),ask:(d.querySelector('[data-kit=ask]')||{}).href||'',team:(d.querySelector('[data-kit=team]')||{}).innerText||'',report:!!d.querySelector('[data-kit=report] li')}))(document.querySelector('dialog[open]'))"
        def fake(plat): return scan(pages=[MINE], problems=[{'area': 'copycat', 'level': 'danger', 'about': plat + ':@dijla_x', 'title': T('حساب يقلّدك', 'An account copies you'), 'fix': T('بلّغ عنه', 'Report it')}], counts={'danger': 1, 'warn': 0, 'info': 0})
        # every platform the page knows by name, read from the page, so a new one is tested the day it is added
        plats = re.findall(r"(\w+):'", re.search(r'const NPN=\{([^}]*)\}', open(os.path.join(ROOT, 'index.html'), encoding='utf8').read())[1])
        ok(set(plats) >= {*CASES, 'telegram', 'youtube', 'snapchat', 'linktree', 'x'}, f'{len(plats)} platforms are checked: ' + ' '.join(plats))
        for plat in plats:
            for en in (False, True):
                pg = await page('?scan=' + SID + '#check', result=fake(plat))
                await pg.wait_for_selector('[data-ns=takedown]')
                if en: await pg.evaluate("document.querySelector('.bar [data-lang-toggle]').click()")
                await pg.evaluate("document.querySelector('[data-ns=takedown]').click()")
                v, lang = await pg.evaluate(KIT), 'English' if en else 'Arabic'
                if plat in CASES:
                    await pg.evaluate("(document.querySelector('dialog[open] [data-kit=case]')||document.body).click()")
                    await pg.wait_for_timeout(300)
                    f = await pg.evaluate("[location.hash,document.querySelector('#hf-fake').value]")
                    ok(v['kase'] and not v['ask'] and f[0] == '#help-fake' and plat in f[1] and f[1].endswith('dijla_x'), f'{plat}: a case can be opened, and the form has the account filled in, in {lang}')
                else:
                    said = unquote(v['ask'])
                    ok(not v['kase'] and said.startswith(NUMBER) and ('need help reporting' in said if en else 'أحتاج مساعدة بالإبلاغ' in said) and v['report'], f'{plat}: no case button, the report steps stay, and WhatsApp offers help, in {lang}')
                    ok(all(x in v['team'] for x in (('Instagram', 'Facebook', 'TikTok', 'WhatsApp') if en else ('انستغرام', 'فيسبوك', 'تيك توك', 'واتساب'))), f'{plat}: it says where a case can be opened, in {lang}')
        for plat in ('tiktok', 'telegram'):
            pg = await page('', result=fake(plat))
            await pg.fill('#hero-q', 'dijla')
            await pg.evaluate("document.querySelector('#hero-scan').requestSubmit()")
            await pg.wait_for_selector('[data-hl=takedown]')
            await pg.evaluate("document.querySelector('[data-hl=takedown]').click()")
            v = await pg.evaluate(KIT)
            ok(v['kase'] == (plat in CASES) and bool(v['ask']) == (plat not in CASES), f'{plat}: the same from the answer on the banner')

        # the fake page form: a page from anywhere it does not take gets a clear answer and help on WhatsApp, and is never sent as a case
        def forms(answer=None, status=201):
            # the stand-in server keeps what the form sends, and answers as the API does
            sent = []

            async def api(r):
                h = {'access-control-allow-origin': base[:-1], 'access-control-allow-credentials': 'true', 'access-control-allow-headers': 'content-type', 'access-control-allow-methods': 'POST'}
                if r.request.method == 'OPTIONS': return await r.fulfill(status=204, headers=h)
                sent.append(r.request.post_data_json)
                await r.fulfill(status=status, json=answer or {'code': 'AR-TESTCASE', 'platform': 'tiktok', 'target': 'dijla', 'seen': None}, headers=h)
            return sent, api
        OUT = "(b=>({level:b.dataset.level,text:b.innerText,ask:(b.querySelector('[data-hf=ask]')||{}).href||'',apart:(a=>a.target==='_blank'&&/noopener/.test(a.rel))(b.querySelector('[data-hf=ask]')||{}),imgs:b.querySelectorAll('img,script').length}))(document.querySelector('#hf-result'))"

        async def fill(pg, fake_page, real, en):
            if en: await pg.evaluate("document.documentElement.lang==='en'||document.querySelector('.bar [data-lang-toggle]').click()")
            for box, v in (('#hf-fake', fake_page), ('#hf-real', real), ('#hf-phone', '07701234567')): await pg.fill(box, v)
            await pg.evaluate("document.querySelector('#hf-form').requestSubmit()")
            await pg.wait_for_timeout(250)
            return await pg.evaluate(OUT)
        ELSEWHERE = ('https://t.me/dijla_x', 't.me/dijla_x', 'https://www.youtube.com/@dijla.x', 'https://youtu.be/abc', 'https://www.snapchat.com/add/dijla_x', 'https://linktr.ee/dijla_x', 'https://x.com/dijla_x', 'https://dijla-shop.com/', 'dijla-shop.com/offers',
                     'https://instagram.com@t.me/dijla_x', 'https://instagram.com.evil.example/dijla_x', 'https://evil.example/<img src=x onerror=alert(1)>')
        for en in (False, True):
            lang = 'English' if en else 'Arabic'
            for box in ('fake', 'real'):
                sent, api = forms()
                pg = await page('#help-fake')
                await pg.route('**/api/help/fake', api)
                wrong = []
                for u in ELSEWHERE:
                    v = await fill(pg, u if box == 'fake' else '@dijla_x', '@dijla' if box == 'fake' else u, en)
                    told = all(x in v['text'] for x in (('Instagram', 'Facebook', 'TikTok', 'WhatsApp') if en else ('انستغرام', 'فيسبوك', 'تيك توك', 'واتساب')))
                    if not (told and v['ask'].startswith(NUMBER.split('?')[0]) and v['apart'] and v['level'] == 'idle' and not v['imgs'] and not re.search('Type the fake page|اكتب رابط الصفحة المزيفة|case is open|انفتح البلاغ', v['text'])): wrong.append((u, v['text'][:90]))
                ok(not wrong, f'the form, {box} page from elsewhere: it says what it takes and offers WhatsApp, in {lang} ' + str(wrong[:2] or ''))
                ok(not sent and not pg.errs, f'the form, {box} page from elsewhere: nothing is sent as a case, in {lang} {len(sent) or ""}')
            # what the form does take still goes through as it was typed
            sent, api = forms()
            pg = await page('#help-fake')
            await pg.route('**/api/help/fake', api)
            for u in ('https://www.instagram.com/dijla_x/', 'instagram.com/dijla_x', 'https://m.facebook.com/dijla.x', 'https://fb.com/dijla.x', 'https://www.facebook.com/profile.php?id=1000123', 'https://www.tiktok.com/@dijla_x?lang=ar', 'https://vm.tiktok.com/ZMabc/', '@dijla_x', 'dijla.x'):
                v = await fill(pg, u, '@dijla', en)
            ok(len(sent) == 9 and sent[0] == {'fake': 'https://www.instagram.com/dijla_x/', 'handle': '@dijla', 'phone': '07701234567', 'platform': 'instagram'} and 'AR-TESTCASE' in v['text'], f'the form: pages it takes are sent as they were typed, in {lang} {len(sent)}')
            # the server's own answers
            for answer, en_has, ar_has, en_not in (({'error': 'bad_fake'}, 'on Instagram, Facebook or TikTok', 'على انستغرام أو فيسبوك أو تيك توك', None), ({'error': 'same_page', 'reason': 'link'}, 'paste the full link of both pages', 'الصق الرابط الكامل للصفحتين', None), ({'error': 'same_page'}, 'Check both', 'تأكد من', 'full link')):
                sent, api = forms(answer, 400)
                pg = await page('#help-fake')
                await pg.route('**/api/help/fake', api)
                v = await fill(pg, '@dijla', '@dijla', en)
                ok((en_has if en else ar_has) in v['text'] and not (en_not and en_not in v['text']), f'the form: {answer} is explained, in {lang}: ' + v['text'][:110])

        # a copycat with exactly the owner's name on another platform: the form gets a full link to each page, and every text says which page is which
        for en in (False, True):
            lang = 'English' if en else 'Arabic'
            sent, api = forms()
            pg = await page('?scan=' + SID + '#check', result=scan(pages=[{'platform': 'instagram', 'handle': 'dijla', 'how': 'given', 'title': ''}], problems=[{'area': 'copycat', 'level': 'danger', 'about': 'tiktok:@dijla', 'title': T('حساب يقلّدك', 'An account copies you'), 'fix': T('بلّغ عنه', 'Report it')}], counts={'danger': 1, 'warn': 0, 'info': 0}))
            await pg.route('**/api/help/fake', api)
            await pg.wait_for_selector('[data-ns=takedown]')
            if en: await pg.evaluate("document.querySelector('.bar [data-lang-toggle]').click()")
            await pg.evaluate("document.querySelector('[data-ns=takedown]').click()")
            v = await pg.evaluate("document.querySelector('dialog[open] [data-kit=report]').innerText")
            ok('Our only official account is @dijla on Instagram.' in v, f'same name: the report text says where the real page is, in {lang}')
            await pg.evaluate("document.querySelector('dialog[open] [data-kit=case]').click()")
            await pg.wait_for_timeout(300)
            v = await pg.evaluate("['#hf-fake','#hf-real'].map(x=>document.querySelector(x).value)")
            ok(v == ['https://www.tiktok.com/@dijla', 'https://www.instagram.com/dijla'], f'same name: the form is filled with a full link to each page, in {lang}: {v}')
            v = await fill(pg, *v, en)
            ok(len(sent) == 1 and sent[0]['handle'] == 'https://www.instagram.com/dijla' and 'https://www.instagram.com/dijla is the original account' in v['text'], f'same name: the case and its text name both pages, in {lang}')
        # the team sees on which platform the real page is, and that two pages with one name are only a claim until someone checks
        row = {'id': 'cs_1', 'code': 'AR-SAMENAME', 'kind': 'fake', 'platform': 'tiktok', 'handle': 'dijla', 'target': 'dijla', 'phone': '9647701234567', 'note': '', 'answers': {'realPlatform': 'instagram'}, 'status': 'new', 'publicNote': '', 'teamNote': '', 'targetSeen': None, 'checkedAt': None, 'createdAt': 1, 'updatedAt': 1}
        team = {'/api/admin/cases': {'cases': [row, {**row, 'id': 'cs_2', 'code': 'AR-OTHERNAM', 'target': 'dijla_x', 'answers': {}}]}, '/api/admin/registry': {'entries': []}, '/api/admin/reports': {'reports': []}, '/api/admin/businesses': {'businesses': []}}
        for en in (False, True):
            pg = await page('#team', apis=team, sent=[])
            if en: await pg.evaluate("document.querySelector('[data-lang-toggle]').click()")
            await pg.evaluate("document.querySelector('#tm-token').value='x';document.querySelector('#tm-gate').requestSubmit()")
            await pg.wait_for_selector('.tm-case')
            v = await pg.evaluate("[...document.querySelectorAll('.tm-case')].map(x=>x.innerText)")
            warn = 'confirm which page is real' if en else 'تأكد أي صفحة هي الحقيقية'
            ok(len(v) == 2 and 'dijla (Instagram)' in v[0] and warn in v[0] and 'Instagram' not in v[1] and warn not in v[1], 'the team sees where the real page is, and to check a same-name claim first, in ' + ('English' if en else 'Arabic') + ('' if len(v) == 2 else str(v)))
        # a different name keeps the short form it had
        pg = await page('?scan=' + SID + '#check', result=fake('tiktok'))
        await pg.wait_for_selector('[data-ns=takedown]')
        await pg.evaluate("document.querySelector('[data-ns=takedown]').click()")
        await pg.evaluate("document.querySelector('dialog[open] [data-kit=case]').click()")
        await pg.wait_for_timeout(300)
        ok(await pg.evaluate("document.querySelector('#hf-real').value") == '@dijla', 'a different name: the form is filled as before')

        # the domain check: the owner makes the change, Armor shows what to change and offers help, and nothing says that Armor does it
        DOM = "(c=>({level:document.querySelector('#dom-result').dataset.level,shown:c.offsetParent!==null,text:c.innerText,href:(c.querySelector('a')||{}).href||'',apart:(a=>a.target==='_blank'&&/noopener/.test(a.rel))(c.querySelector('a')||{})}))(document.querySelector('#dom-cta'))"
        SPF, REJECT, NONE = '"v=spf1 include:_spf.google.com -all"', '"v=DMARC1; p=reject"', '"v=DMARC1; p=none"'
        for name, spf, dmarc, level in (('open to anyone', None, None, 'danger'), ('half closed', SPF, NONE, 'warn'), ('closed', SPF, REJECT, 'clear')):
            pg = await page('#check-dom')

            async def dns(r):
                u = r.request.url
                a = None if 'type=MX' in u else dmarc if '_dmarc' in u else spf
                await r.fulfill(json={'Status': 0, 'Answer': [{'type': 16, 'data': a}] if a else []}, headers={'access-control-allow-origin': '*'})
            await pg.route('https://dns.google/**', dns)
            await pg.fill('#dom', 'dijla.iq')
            await pg.evaluate("document.querySelector('#dom-form').requestSubmit()")
            await pg.wait_for_function("document.querySelector('#dom-result').dataset.level!=='idle'")
            for en in (False, True):
                if en: await pg.evaluate("document.querySelector('.bar [data-lang-toggle]').click()")
                v, lang = await pg.evaluate(DOM), 'English' if en else 'Arabic'
                if level == 'clear':
                    ok(v['level'] == 'clear' and not v['shown'], f'domain {name}: no change is asked for, in {lang}')
                    continue
                said = unquote(v['href'])
                ok(v['level'] == level and v['shown'] and all(x in v['text'] for x in (("domain’s owner", 'manages it', 'explains what needs to change', 'cannot change it for you') if en else ('صاحب الدومين', 'يديره', 'يشرحلك شنو لازم يتغيّر', 'ما يكدر يغيّره بدالك'))), f'domain {name}: it says who makes the change, in {lang}')
                ok(said.startswith(NUMBER) and v['apart'] and ('need help with the change' in said if en else 'أحتاج مساعدة بالتعديل' in said) and ('WhatsApp' in v['text'] if en else 'واتساب' in v['text']), f'domain {name}: help is on WhatsApp, in {lang}')
                ok(not re.search('Let Armor|automatic|(?:Armor|[Oo]ur team|[Ww]e)(?: will| can)? (?:close|fix|change|add|do)|خلّي Armor|يسدّها|تلقائي|لحاله|فريقنا', v['text']), f'domain {name}: nothing says that Armor makes the change, in {lang}')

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
