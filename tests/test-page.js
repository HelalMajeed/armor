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
const links=[...new Set([...html.matchAll(/href="#([^"]*)"/g)].map(m=>m[1]))],dead=links.filter(h=>!known.has(h)&&!has.has(h));
ok(links.length>15&&!dead.length,'every inside link lands somewhere ('+links.length+' addresses)'+(dead.length?': '+dead:''));
const made=new Set([...[...s.matchAll(/<script[^>]*\sid="([^"]+)"/g)].map(m=>m[1]),...[...script.matchAll(/\bid:'([\w-]+)'/g)].map(m=>m[1])]),asked=[...new Set([...script.matchAll(/\$\('#([\w-]+)'\)/g)].map(m=>m[1]))],lost=asked.filter(x=>!has.has(x)&&!made.has(x));
ok(asked.length>50&&!lost.length,'every element the script looks up exists ('+asked.length+')'+(lost.length?': '+lost:''));
const used=[...new Set([...s.matchAll(/<use href="#([\w-]+)"/g)].map(m=>m[1]))],none=used.filter(x=>!has.has(x));
ok(used.length>10&&!none.length,'every icon exists ('+used.length+')'+(none.length?': '+none:''));
for(const [a,p,k] of[['data-tool',['name','dom','msg','leak','dev','copy'],'check'],['data-hp',['stolen','fake','track'],'kind of help']])for(const x of p)ok(html.includes(a+'="'+x+'"'),k+' "'+x+'" has its button');
for(const t of tabs)ok(html.includes('data-tab="'+t+'"')&&has.has('pane-'+t),'console page "'+t+'" has its button and its pane');
const pw=[...html.matchAll(/<input[^>]*type="password"[^>]*>/g)].map(m=>m[0]).filter(x=>!x.includes('id="tm-token"'));
ok(!pw.length&&!/type:'password'/.test(script),'no form asks for a password (the team page token is the only hidden field)');
const visible=html.replace(/<svg[\s\S]*?<\/svg>/g,''),enless=[...visible.matchAll(/<(a|button|h1|h2|h3|p|b|small|span|label|li|summary)\b([^>]*)>([^<]*[\u0600-\u06FF][^<]*)</g)].filter(m=>!/data-en|data-ar|lang=/.test(m[2])&&m[3].trim()!=='د').map(m=>m[3].trim().slice(0,40));
ok(!enless.length,'every Arabic line has its English'+(enless.length?': '+enless.length+' without: '+enless.slice(0,12).join(' | '):''));
console.log(n-bad+' passed, '+bad+' failed');process.exit(bad?1:0);
