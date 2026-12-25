// The page holds together: every inside link lands somewhere, every id is used once, everything the script looks up exists,
// and no form on the site asks for a password. Run: node tests/test-page.js [index.html]
const fs=require('fs'),path=require('path');
const s=fs.readFileSync(process.argv[2]||path.join(__dirname,'..','index.html'),'utf8');
let bad=0,n=0;const ok=(c,m)=>{n++;if(!c)bad++;console.log((c?'ok   ':'FAIL ')+m)};
const script=[...s.matchAll(/<script(?![^>]*(?:type="application|src=))[^>]*>([\s\S]*?)<\/script>/g)].map(m=>m[1]).join('\n'),html=s.replace(/<script[\s\S]*?<\/script>/g,'').replace(/<style[\s\S]*?<\/style>/g,'');
const ids=[...html.matchAll(/\sid="([^"]+)"/g)].map(m=>m[1]),has=new Set(ids),twice=ids.filter((x,i)=>ids.indexOf(x)!==i);
ok(!twice.length,'every id is used once'+(twice.length?': '+twice:''));
// addresses the router knows, beside the ids on the page
const tabs=JSON.parse(script.match(/const TABS=(\[[^\]]*\])/)[1].replace(/'/g,'"')),known=new Set(['','team','about','privacy','terms','check','help',...tabs]);
for(const k of['name','dom','msg','leak','dev','copy'])known.add('check-'+k);for(const k of['stolen','fake','track'])known.add('help-'+k);
// a plain #name only scrolls to something on the home page: an id inside a hidden page is not an address
const home=html.slice(html.indexOf('<main id="home"'),html.indexOf('</main>',html.indexOf('<main id="home"'))),parts=new Set([...home.matchAll(/\sid="([^"]+)"/g)].map(m=>m[1]));
const links=[...new Set([...[...html.matchAll(/<a\b[^>]*\shref="#([^"]*)"/g)].map(m=>m[1]),...[...script.matchAll(/(?:href:|goPage\(|setHash\(|location\.hash=)'#?([\w-]*)'/g)].map(m=>m[1])])].filter(h=>h!=='check-'&&h!=='help-'),dead=links.filter(h=>!known.has(h)&&!parts.has(h));
ok(links.length>15&&!dead.length,'every inside link lands somewhere ('+links.length+' addresses)'+(dead.length?': '+dead:''));
const made=new Set([...[...s.matchAll(/<script[^>]*\sid="([^"]+)"/g)].map(m=>m[1]),...[...script.matchAll(/\bid:'([\w-]+)'/g)].map(m=>m[1])]),asked=[...new Set([...script.matchAll(/\$\('#([\w-]+)'\)/g)].map(m=>m[1]))],lost=asked.filter(x=>!has.has(x)&&!made.has(x));
ok(asked.length>50&&!lost.length,'every element the script looks up exists ('+asked.length+')'+(lost.length?': '+lost:''));
const used=[...new Set([...s.matchAll(/<use href="#([\w-]+)"/g)].map(m=>m[1]))],none=used.filter(x=>!has.has(x));
ok(used.length>10&&!none.length,'every icon exists ('+used.length+')'+(none.length?': '+none:''));
for(const [a,p,k] of[['data-tool',['name','dom','msg','leak','dev','copy'],'check'],['data-hp',['stolen','fake','track'],'kind of help']])for(const x of p)ok(html.includes(a+'="'+x+'"'),k+' "'+x+'" has its button');
for(const t of tabs)ok(html.includes('data-tab="'+t+'"')&&has.has('pane-'+t),'console page "'+t+'" has its button and its pane');
const secret=/type="password"|autocomplete="(?:current-password|new-password|cc-)|(?:name|id|placeholder|data-ph-en)="[^"]*(?:passw|passcode|secret|api.?key|card.?num|كلمة السر|كلمة سر)/i;
const pw=[...html.matchAll(/<(?:input|textarea)[^>]*>/g)].map(m=>m[0]).filter(x=>secret.test(x)&&!x.includes('id="tm-token"')),pl=[...html.matchAll(/<label[^>]*>([^<]*)</g)].map(m=>m[1]).filter(x=>/كلمة (?:ال)?سر|password/i.test(x));
ok(!pw.length&&!pl.length&&!/type:'password'/.test(script),'no field asks for a password, a key or a card (the team page token is the only hidden field)'+(pw.length||pl.length?': '+pw.concat(pl):''));
ok(/addEventListener\('hashchange',/.test(script)&&/addEventListener\('popstate',/.test(script),'the router hears Back and Forward');
const visible=html.replace(/<svg[\s\S]*?<\/svg>/g,''),enless=[...visible.matchAll(/<(a|button|h1|h2|h3|p|b|small|span|label|li|summary)\b([^>]*)>([^<]*[\u0600-\u06FF][^<]*)</g)].filter(m=>!/data-en|data-ar|lang=/.test(m[2])&&m[3].trim()!=='د').map(m=>m[3].trim().slice(0,40));
ok(!enless.length,'every Arabic line has its English'+(enless.length?': '+enless.length+' without: '+enless.slice(0,12).join(' | '):''));
// what the site promises is what Armor does. Email leak checks are off, and Armor never removes a page, an account or a person itself: the platform or the owner does.
const said=(re,m)=>{const x=s.match(re);ok(!x,m+(x?': "'+x[0].slice(0,70)+'"':''))};
said(/weekly watch|check them (?:every|once a) week|leaks? (?:checks?|watch) (?:run|runs) (?:every week|weekly)|نفحصها كل أسبوع|كل أسبوع[^<'"]{0,40}تسريب|تسريب[^<'"]{0,40}كل أسبوع/i,'nothing says email leaks are checked every week');
said(/one tap removes|ضغطة وحدة تشيل|take (?:it|them) down|'Take down '|'شيله بخطوات|have it removed|L\('شيل وصوله'|L\('شيل '\+fake|Revoke access|Access revoked|اقطع الوصول|prepares your evidence|يجهّز دليلك/i,'nothing promises that Armor removes a page or a person by itself');
said(/Let Armor (?:close|fix|do) it|خلّي Armor (?:يسدّها|يصلّحها|يسوّيها)/i,'nothing promises that Armor changes a domain by itself');
const caseOn=(script.match(/const CASE_ON=(\[[^\]]*\])/)||[])[1],picks=[...(html.match(/id="hf-plat"[\s\S]*?<\/div>/)||[''])[0].matchAll(/data-v="(\w+)"/g)].map(m=>m[1]);
ok(!!caseOn&&picks.length>0&&JSON.stringify(JSON.parse(caseOn.replace(/'/g,'"')).sort())===JSON.stringify([...picks].sort()),'a case is offered for the platforms the fake page form takes, and no other ('+picks+')');
const host=(script.match(/const CASE_HOST=\/(.+?)\/;/)||[])[1],takes=h=>!!host&&new RegExp(host).test(h);
ok(['www.instagram.com','m.facebook.com','fb.com','www.tiktok.com','vm.tiktok.com'].every(takes)&&!['t.me','youtube.com','youtu.be','snapchat.com','linktr.ee','x.com','instagram.com.evil.example','notinstagram.com','dijla.iq'].some(takes),'the fake page form knows the sites it takes, and no look-alike of them');
ok(/temporarily unavailable/.test(html)&&/متوقفة مؤقتاً/.test(html),'the leak watch says it is temporarily unavailable, in both languages');
console.log(n-bad+' passed, '+bad+' failed');process.exit(bad?1:0);
